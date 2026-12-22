"""作者授权的单文件改稿。请求和原文保存在个人状态目录，不随项目导出。"""
import hashlib
import json
import time
from contextlib import contextmanager
from pathlib import Path

from core.json_state import json_state_lock, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.text_patch import PatchPlan, plan_patch
from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from core.project_private import private_folder
from story.change_contract import REQUEST, Channel, Decision, Edit, Proposal
from story.file_naming import resolve_manuscript


class ChangeConflict(Exception):
    pass


GRANT_SECONDS = 3600


def _digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _candidate(path: str, original: str, edits: list[Edit]) -> PatchPlan:
    for edit in edits:
        if edit.search == edit.replacement or any(c in edit.search + edit.replacement for c in "\r\n\0\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
            raise ValueError("仅允许单行正文修改")
    plan = plan_patch(original, [(e.search, e.replacement) for e in edits], offsets=[e.offset for e in edits])
    if path.lower().endswith(".arc"):
        for old, new in zip(original.split("\n"), plan.content.split("\n"), strict=True):
            if old != new and any(line.lstrip().startswith(("@", "[", "#", "__CHOICE_")) or "<" in line or not line.strip()
                                  for line in (old, new)):
                raise ValueError("不得变更受保护的演出、标记或分支")
    return plan


class ChangeBook:
    def __init__(self, user: str, project: str):
        self.user, self.project = user, project
        self.folder = private_folder(user, project, "changes")
        self.grant = self.folder / "access.json"

    @contextmanager
    def _locked_project(self):
        # 排队等待审批期间同名目录可能已重建，旧授权与提案不随名称迁移。
        with json_state_lock(str(self.grant)), manuscript_lock(str(self.grant), "review"):
            if private_folder(self.user, self.project, "changes") != self.folder:
                raise ChangeConflict("项目已变化，请重新授权")
            yield

    def _record(self, key: str) -> Path:
        import re

        if not re.fullmatch(REQUEST, key):
            raise ValueError("无效的请求编号")
        return self.folder / ("change-" + _digest(key) + ".json")

    def _load(self, key: str) -> dict:
        path = self._record(key)
        if not path.is_file():
            raise LookupError("提案不存在")
        item = json.loads(path.read_text(encoding="utf-8"))
        if item["status"] in {"applying", "verify"}:
            proposal = Proposal.model_validate(item["proposal"])
            snapshot = read_text_snapshot(resolve_manuscript(self.user, self.project, proposal.path))
            # 崩溃可能发生在原子替换和保存回执之间。此处仅核对，不重放写入。
            if snapshot.revision == proposal.base:
                item["status"] = "pending"
            elif _digest(snapshot.content) == item["candidate_digest"]:
                item.update(status="committed", revision=snapshot.revision)
            else:
                item["status"] = "conflict"
            save_json_file_atomic(str(path), item)
        return item

    def _access(self) -> dict:
        try:
            data = json.loads(self.grant.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        latest = time.time() + GRANT_SECONDS
        return {key: value for key, value in data.items()
                if key in {"until", "mcp_until"} and type(value) in (int, float)
                and 0 <= value <= latest}

    @staticmethod
    def _field(channel: Channel) -> str:
        return {"cli": "until", "mcp": "mcp_until"}[channel]

    def _enabled(self, channel: Channel) -> bool:
        return self._access().get(self._field(channel), 0) > time.time()

    def enabled(self, channel: Channel) -> bool:
        with self._locked_project():
            return self._enabled(channel)

    def authorize(self, enabled: bool, channel: Channel = "cli"):
        with self._locked_project():
            access = self._access()
            access[self._field(channel)] = time.time() + GRANT_SECONDS if enabled else 0
            save_json_file_atomic(str(self.grant), access)

    def external(self, operation: str, *, channel: Channel = "cli", **args):
        with self._locked_project():
            if not self._enabled(channel):
                raise PermissionError("项目未授权")
            if operation == "inspect":
                snapshot = read_text_snapshot(resolve_manuscript(self.user, self.project, args["path"]))
                return vars(snapshot)
            if operation == "status":
                return self._load(args["request_id"])
            if operation == "propose":
                proposal = Proposal.model_validate(args["input"])
                return self._propose(proposal, args["request_id"], args["dry_run"], channel)
            raise ValueError("无效操作")

    def _propose(self, proposal: Proposal, key: str, preview: bool, source: str):
        record = self._record(key)
        fingerprint = _digest([proposal.model_dump(exclude_none=True), source])
        if not preview and record.exists():
            previous = self._load(key)
            # 两个外部入口重试共享回执，并保留首次提交来源。逆向提案仅允许作者流程复用。
            origin = previous["source"]
            if ((origin == "reverse") != (source == "reverse")
                    or previous["digest"] != _digest([proposal.model_dump(exclude_none=True), origin])):
                raise ChangeConflict("请求编号已被使用")
            return previous
        path = resolve_manuscript(self.user, self.project, proposal.path)
        current = read_text_snapshot(path)
        if current.revision != proposal.base:
            raise ChangeConflict("基线已变更")
        plan = _candidate(path, current.content, proposal.edits)
        locations = [{"line": current.content.count("\n", 0, pos) + 1,
                      "column": pos - current.content.rfind("\n", 0, pos)} for pos in plan.starts]
        item = {"request_id": key, "digest": fingerprint, "proposal": proposal.model_dump(exclude_none=True),
                "source": source, "locations": locations, "status": "preview" if preview else "pending"}
        if not preview:
            if sum(1 for _ in self.folder.glob("change-*.json")) >= 1000:
                raise ValueError("项目提案数量超限")
            save_json_file_atomic(str(record), item)
        return item

    def inbox(self, offset: int = 0):
        with self._locked_project():
            paths = sorted(self.folder.glob("change-*.json"), key=lambda f: f.stat().st_mtime_ns, reverse=True)
            items = []
            for path in paths[offset:offset + 10]:
                item = json.loads(path.read_text(encoding="utf-8"))
                if item["status"] in {"applying", "verify"}:
                    item = self._load(item["request_id"])
                items.append(item)
            return {"enabled": self._enabled("cli"), "mcp_enabled": self._enabled("mcp"),
                    "items": items, "total": len(paths)}

    def decide(self, decision: Decision):
        with self._locked_project():
            item = self._load(decision.request_id)
            proposal = Proposal.model_validate(item["proposal"])
            if decision.digest != item["digest"] or decision.digest != _digest([proposal.model_dump(exclude_none=True), item["source"]]):
                raise ChangeConflict("提案已变化")
            record = str(self._record(decision.request_id))
            selected = sorted(decision.selected)
            if decision.action == "reverse" and item["status"] == "committed":
                offsets = item.get("result_starts", [None] * len(item["selected"]))
                reverse = Proposal(path=proposal.path, base=item["revision"], edits=[
                    Edit(search=proposal.edits[i].replacement, replacement=proposal.edits[i].search, offset=pos)
                    for i, pos in zip(item["selected"], offsets, strict=True)])
                return self._propose(reverse, "undo-" + _digest(decision.request_id)[:32], False, "reverse")
            if item["status"] != "pending":
                if (item["status"] == "committed" and decision.action == "apply" and selected == item["selected"]
                        or item["status"] == "rejected" and decision.action == "reject"):
                    return item
                raise ChangeConflict("提案已处理或需要核对")
            if decision.action == "reject":
                item["status"] = "rejected"
                save_json_file_atomic(record, item)
                return item
            if (decision.action != "apply" or not selected or len(set(selected)) != len(selected)
                    or selected[0] < 0 or selected[-1] >= len(proposal.edits)):
                raise ValueError("请选择有效修改")
            path = resolve_manuscript(self.user, self.project, proposal.path)
            current = read_text_snapshot(path)
            if current.revision != proposal.base:
                raise ChangeConflict("基线已变更")
            plan = _candidate(path, current.content, [proposal.edits[i] for i in selected])
            item.update(status="applying", selected=selected, candidate_digest=_digest(plan.content),
                        result_starts=plan.result_starts)
            save_json_file_atomic(record, item)
            try:
                saved = commit_text(path, plan.content, expected=proposal.base)
            except RevisionConflict as exc:
                item["status"] = "conflict"
                save_json_file_atomic(record, item)
                raise ChangeConflict("文件已变更") from exc
            except OSError:
                item["status"] = "verify"
                save_json_file_atomic(record, item)
                raise
            item.update(status="committed", revision=saved.revision)
            save_json_file_atomic(record, item)
            return item
