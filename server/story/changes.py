"""作者授权的改稿。请求和原文保存在个人状态目录，不随项目导出。"""
import hashlib
import json
import time
from contextlib import contextmanager
from dataclasses import dataclass
from graphlib import TopologicalSorter
from pathlib import Path, PurePosixPath

from core.json_state import json_state_lock, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.text_patch import PatchPlan, plan_patch
from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from core.project_private import private_folder
from story.change_impact import check_impact, replay_edit
from story.change_contract import ChangeImpact, REQUEST, BatchDecision, Channel, Decision, Edit, Proposal, ReplayEdit
from story.file_naming import build_display_story_path, resolve_manuscript


class ChangeConflict(Exception):
    pass


GRANT_SECONDS = 3600


def _digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _selected_edits(proposal: Proposal, selected: list[int]) -> list[Edit]:
    if (not selected or len(set(selected)) != len(selected)
            or min(selected) < 0 or max(selected) >= len(proposal.edits)):
        raise ValueError("请选择有效修改")
    return [proposal.edits[i] for i in sorted(selected)]


def _candidate(path: str, original: str, edits: list[Edit], *, replay: ReplayEdit | None = None) -> tuple[PatchPlan, ChangeImpact]:
    for edit in edits:
        if edit.search == edit.replacement or any(c in edit.search + edit.replacement for c in "\r\n\0\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
            raise ValueError("仅允许单行正文修改")
    plan = plan_patch(original, [(e.search, e.replacement) for e in edits], offsets=[e.offset for e in edits])
    return plan, check_impact(path, original, plan.content, replay=replay)


@dataclass
class _Prepared:
    path: str
    original: str
    plan: PatchPlan
    item: dict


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
            try:
                snapshot = read_text_snapshot(resolve_manuscript(self.user, self.project, proposal.path))
            except (LookupError, ValueError, FileNotFoundError):
                # 稿件移走或暂时超限时保留待核对记录，其他稿件仍可审阅。
                return {**item, "status": "verify"}
            # 崩溃可能发生在原子替换和保存回执之间。此处仅核对，不重放写入。
            if snapshot.revision == proposal.base:
                item["status"] = "pending"
                if "proposal_impact" in item:
                    item["impact"] = item.pop("proposal_impact")
                item.pop("selected", None)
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

    def propose_native(self, proposal: Proposal):
        """同一版本的相同建议重试沿用原提案；审批始终由作者完成。"""
        key = "native-" + _digest(proposal.model_dump(exclude_none=True))[:32]
        with self._locked_project():
            return self._propose(proposal, key, False, "native")

    def propose_replay_edit(self, data: ReplayEdit):
        with self._locked_project():
            path = resolve_manuscript(self.user, self.project, data.path)
            if not path.lower().endswith(".arc"):
                raise ValueError("仅支持剧本对白")
            snapshot = read_text_snapshot(path)
            if snapshot.revision != data.base:
                raise ChangeConflict("原稿已变化")
            edit = replay_edit(snapshot.content, data)
            proposal = Proposal(path=data.path, base=data.base, edits=[edit])
            return self._propose(proposal, data.request_id, False, "author", replay=data)

    def _propose(self, proposal: Proposal, key: str, preview: bool, source: str, *, replay: ReplayEdit | None = None):
        record = self._record(key)
        fingerprint = _digest([proposal.model_dump(exclude_none=True), source])
        if not preview and record.exists():
            previous = self._load(key)
            # 两个外部入口重试共享回执，并保留首次提交来源。逆向提案仅允许作者流程复用。
            origin = previous["source"]
            if ((origin != source and {origin, source} != {"cli", "mcp"})
                    or previous["digest"] != _digest([proposal.model_dump(exclude_none=True), origin])):
                raise ChangeConflict("请求编号已被使用")
            return previous
        prerequisites = proposal.requires or []
        if key in prerequisites or len(prerequisites) != len(set(prerequisites)):
            raise ValueError("先行提案不能重复或依赖自身")
        for dependency in prerequisites:
            if self._load(dependency)["status"] not in {"pending", "committed"}:
                raise ChangeConflict("先行提案已不可用")
        path = resolve_manuscript(self.user, self.project, proposal.path)
        current = read_text_snapshot(path)
        if current.revision != proposal.base:
            raise ChangeConflict("基线已变更")
        plan, impact = _candidate(path, current.content, proposal.edits, replay=replay)
        locations = [{"line": current.content.count("\n", 0, pos) + 1,
                      "column": pos - current.content.rfind("\n", 0, pos)} for pos in plan.starts]
        item = {"request_id": key, "digest": fingerprint, "proposal": proposal.model_dump(exclude_none=True),
                "source": source, "impact": impact.model_dump(), "locations": locations, "status": "preview" if preview else "pending"}
        if not preview:
            if sum(1 for _ in self.folder.glob("change-*.json")) >= 1000:
                raise ValueError("项目提案数量超限")
            # 提案提交后作者可能立即改稿，等到审批才保存就无法还原三方对照。
            self._save_baseline(item, current.content)
            save_json_file_atomic(str(record), item)
        return item

    def inbox(self, offset: int = 0, pinned: list[str] | None = None):
        with self._locked_project():
            paths = sorted(self.folder.glob("change-*.json"), key=lambda f: f.stat().st_mtime_ns, reverse=True)
            items = []
            for path in paths[offset:offset + 10]:
                item = json.loads(path.read_text(encoding="utf-8"))
                if item["status"] in {"applying", "verify"}:
                    item = self._load(item["request_id"])
                items.append(item)
            result = {"enabled": self._enabled("cli"), "mcp_enabled": self._enabled("mcp"),
                      "items": items, "total": len(paths)}
            # 跨页只跟踪作者已勾选的编号。排序会随审批变化，每次返回本次快照中的页码。
            if pinned and len(pinned) > 10:
                raise ValueError("单批最多十份提案")
            pages = {path: index // 10 + 1 for index, path in enumerate(paths)}
            visible = {item["request_id"] for item in items}
            retained = []
            for key in dict.fromkeys(pinned or []):
                if key not in visible and self._record(key) in pages:
                    item = self._load(key)
                    if item["status"] == "pending":
                        retained.append(item)
            if pinned:
                result["pinned"] = retained
            parents = dict.fromkeys(key for item in [*items, *retained] if item["status"] == "pending"
                                    for key in item["proposal"].get("requires") or [])
            if parents:
                result["dependencies"] = {key: self._dependency_status(key) for key in parents}
            if pinned or parents:
                result["pages"] = {key: pages[path] for key in {*parents, *(pinned or [])}
                                   if (path := self._record(key)) in pages}
            return result

    def _verified(self, key: str, digest: str):
        item = self._load(key)
        proposal = Proposal.model_validate(item["proposal"])
        if digest != item["digest"] or digest != _digest([proposal.model_dump(exclude_none=True), item["source"]]):
            raise ChangeConflict("提案已变化")
        return item, proposal

    def _dependency_status(self, key: str, prepared: dict[str, _Prepared] | None = None) -> str:
        try:
            if prepared and key in prepared:
                parent = prepared[key].item
            else:
                parent = self._load(key)
                if parent["status"] != "committed":
                    return parent["status"]
                path = resolve_manuscript(self.user, self.project, parent["proposal"]["path"])
                if read_text_snapshot(path).revision != parent["revision"]:
                    return "stale"
            if len(parent["selected"]) != len(parent["proposal"]["edits"]):
                return "partial"
            return "committed"
        except (LookupError, OSError, ValueError):
            if prepared is not None:
                raise
            return "unavailable"

    def _check_dependencies(self, proposal: Proposal, prepared: dict[str, _Prepared]):
        for key in proposal.requires or []:
            status = self._dependency_status(key, prepared)
            if status == "stale":
                raise ChangeConflict("先行提案的正文已变化")
            if status == "partial":
                raise ChangeConflict("先行提案只采纳了一部分")
            if status != "committed":
                raise ChangeConflict("请先完整采纳先行提案")

    def _prepare(self, decision: Decision, item: dict, proposal: Proposal):
        selected = sorted(decision.selected)
        if item["status"] == "committed" and selected == item["selected"]:
            return None
        if item["status"] != "pending":
            raise ChangeConflict("提案已处理或需要核对")
        edits = _selected_edits(proposal, selected)
        path = resolve_manuscript(self.user, self.project, proposal.path)
        current = read_text_snapshot(path)
        if current.revision != proposal.base:
            raise ChangeConflict("基线已变更")
        plan, impact = _candidate(path, current.content, edits)
        if "impact" in item and len(selected) != len(proposal.edits):
            item["proposal_impact"] = item["impact"]
        item.update(status="applying", impact=impact.model_dump(), selected=selected, candidate_digest=_digest(plan.content),
                    result_starts=plan.result_starts)
        return _Prepared(path, current.content, plan, item)

    def _commit(self, change: _Prepared):
        item = change.item
        proposal = Proposal.model_validate(item["proposal"])
        self._check_dependencies(proposal, {})
        record = str(self._record(item["request_id"]))
        save_json_file_atomic(record, item)
        try:
            saved = commit_text(change.path, change.plan.content, expected=proposal.base)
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

    def decide(self, decision: Decision):
        with self._locked_project():
            item, proposal = self._verified(decision.request_id, decision.digest)
            if decision.action == "reverse" and item["status"] == "committed":
                offsets = item.get("result_starts", [None] * len(item["selected"]))
                reverse = Proposal(path=proposal.path, base=item["revision"], edits=[
                    Edit(search=proposal.edits[i].replacement, replacement=proposal.edits[i].search, offset=pos)
                    for i, pos in zip(item["selected"], offsets, strict=True)])
                return self._propose(reverse, "undo-" + _digest(decision.request_id)[:32], False, "reverse")
            if decision.action == "apply":
                change = self._prepare(decision, item, proposal)
                if not change:
                    return item
                self._check_dependencies(proposal, {})
                self._save_original(change)
                return self._commit(change)
            if decision.action != "reject" or item["status"] not in {"pending", "rejected"}:
                raise ChangeConflict("提案已处理或需要核对")
            if item["status"] == "pending":
                item["status"] = "rejected"
                save_json_file_atomic(str(self._record(decision.request_id)), item)
            return item

    def _backup(self, key: str) -> Path:
        return self.folder / ("base-" + _digest(key) + ".json")

    def _save_baseline(self, item: dict, content: str):
        save_json_file_atomic(str(self._backup(item["request_id"])), {
            "digest": item["digest"], "checksum": _digest(content), "content": content,
        })

    def _save_original(self, change: _Prepared):
        self._save_baseline(change.item, change.original)
        change.item["has_backup"] = True

    def _read_baseline(self, item: dict) -> str:
        path = self._backup(item["request_id"])
        if not path.is_file():
            raise LookupError("没有恢复点")
        saved = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(saved, dict) or saved.get("digest") != item["digest"]
                or not isinstance(saved.get("content"), str) or _digest(saved["content"]) != saved.get("checksum")):
            raise ChangeConflict("恢复点无法核对")
        return saved["content"]

    def original(self, key: str):
        with self._locked_project():
            item = self._load(key)
            return {"content": self._read_baseline(item), "path": item["proposal"]["path"]}

    def compare(self, key: str, digest: str, selected: list[int] | None = None):
        """作者按需读取三份文本。旧记录只有当前版本仍等于基线时才能补出原文。"""
        with self._locked_project():
            item, proposal = self._verified(key, digest)
            target = resolve_manuscript(self.user, self.project, proposal.path)
            current = read_text_snapshot(target)
            stale = current.revision != proposal.base
            try:
                original = self._read_baseline(item)
            except LookupError:
                if stale:
                    raise ChangeConflict("旧提案缺少可核对的原稿") from None
                original = current.content
            edits = proposal.edits
            if item["status"] == "committed":
                edits = [edits[i] for i in item["selected"]]
                stale = current.revision != item["revision"]
            if selected is not None:
                if item["status"] != "pending":
                    raise ChangeConflict("提案状态已变化，请重新核对")
                edits = _selected_edits(proposal, selected)
            plan, impact = _candidate(target, original, edits)
            directory = PurePosixPath(proposal.path.replace("\\", "/")).parent
            display_path = build_display_story_path("" if directory == PurePosixPath(".") else str(directory), Path(target).name)
            result = {"display_path": display_path, "original": original, "current": current.content, "candidate": plan.content,
                      "stale": stale, "status": item["status"]}
            if selected is not None:
                result.update(impact=impact.model_dump(), selected=sorted(selected))
            return result

    def apply_batch(self, batch: BatchDecision):
        """按依赖预检全部稿件，先存恢复点，再逐份提交；遇到中断保留各自回执。"""
        with self._locked_project():
            requests = {d.request_id: d for d in batch.items}
            if len(requests) != len(batch.items) or any(d.action != "apply" for d in batch.items):
                raise ValueError("批量审批只接受不同编号的采纳请求")
            records = {key: self._verified(key, d.digest) for key, d in requests.items()}
            graph = TopologicalSorter({key: [p for p in proposal.requires or [] if p in records]
                                       for key, (_, proposal) in records.items()})
            prepared = {}
            paths = set()
            order = tuple(graph.static_order())
            for key in order:
                item, proposal = records[key]
                change = self._prepare(requests[key], item, proposal)
                if not change:
                    continue
                path = Path(change.path).resolve()
                if path in paths:
                    raise ChangeConflict("每份正文只能选择一个提案")
                paths.add(path)
                self._check_dependencies(proposal, prepared)
                prepared[key] = change

            for change in prepared.values():
                self._save_original(change)

            results = []
            halted = False
            for key in order:
                status = "committed"
                if key in prepared:
                    if halted:
                        status = "skipped"
                    else:
                        try:
                            self._commit(prepared[key])
                        except (ChangeConflict, LookupError, ValueError):
                            status, halted = "conflict", True
                        except OSError:
                            status, halted = "verify", True
                results.append({"request_id": key, "status": status})
            return {"items": results, "complete": not halted}
