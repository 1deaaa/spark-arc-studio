"""作者授权的单文件改稿。请求和原文保存在个人状态目录，不随项目导出。"""
import hashlib
import json
import os
import time
from pathlib import Path

from core.json_state import json_state_lock, save_json_file_atomic
from core.text_patch import exact_patch
from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from core.utils import get_project_path, get_project_stories_path, get_user_projects_root
from story.change_contract import REQUEST, Decision, Edit, Proposal
from story.file_naming import resolve_story_file_path


class ChangeConflict(Exception):
    pass


def _digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _file(user: str, project: str, name: str) -> str:
    stories = Path(get_project_stories_path(user, project))
    if stories.resolve() != stories.absolute() or ":" in name or name.startswith(("/", "\\")) or any(part.startswith(".") for part in name.replace("\\", "/").split("/")):
        raise ValueError("无效路径")
    path, _, _ = resolve_story_file_path(str(stories), name)
    if not path or not os.path.isfile(path):
        raise LookupError("正文不存在")
    if os.path.getsize(path) > 2_097_152:
        raise ValueError("单文件超限")
    return path


def _candidate(path: str, original: str, edits: list[Edit]) -> str:
    for edit in edits:
        if edit.search == edit.replacement or any(c in edit.search + edit.replacement for c in "\r\n\0\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
            raise ValueError("仅允许单行正文修改")
    candidate = exact_patch(original, [(e.search, e.replacement) for e in edits])
    if path.lower().endswith(".arc"):
        for old, new in zip(original.split("\n"), candidate.split("\n"), strict=True):
            if old != new and any(line.lstrip().startswith(("@", "[", "#", "__CHOICE_")) or "<" in line or not line.strip()
                                  for line in (old, new)):
                raise ValueError("不得变更受保护的演出、标记或分支")
    return candidate


class ChangeBook:
    def __init__(self, user: str, project: str):
        root = Path(get_project_path(user, project))
        if not root.is_dir() or root.resolve() != root.absolute():
            raise LookupError("项目不存在")
        info = root.stat()
        self.user, self.project = user, project
        identity = [user, str(root), info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None)]
        self.folder = Path(get_user_projects_root(user)).parent / ".sparkarc" / "changes" / _digest(identity)
        self.grant = self.folder / "access.json"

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
            snapshot = read_text_snapshot(_file(self.user, self.project, proposal.path))
            # 崩溃可能发生在原子替换和保存回执之间。此处仅核对，不重放写入。
            if snapshot.revision == proposal.base:
                item["status"] = "pending"
            elif _digest(snapshot.content) == item["candidate_digest"]:
                item.update(status="committed", revision=snapshot.revision)
            else:
                item["status"] = "conflict"
            save_json_file_atomic(str(path), item)
        return item

    def _enabled(self) -> bool:
        return self.grant.exists() and json.loads(self.grant.read_text(encoding="utf-8"))["until"] > time.time()

    def authorize(self, enabled: bool):
        with json_state_lock(str(self.grant)):
            save_json_file_atomic(str(self.grant), {"until": time.time() + 3600 if enabled else 0})

    def external(self, operation: str, **args):
        with json_state_lock(str(self.grant)):
            if not self._enabled():
                raise PermissionError("项目未授权")
            if operation == "inspect":
                snapshot = read_text_snapshot(_file(self.user, self.project, args["path"]))
                return vars(snapshot)
            if operation == "status":
                return self._load(args["request_id"])
            if operation == "propose":
                proposal = Proposal.model_validate(args["input"])
                return self._propose(proposal, args["request_id"], args["dry_run"], "cli")
            raise ValueError("无效操作")

    def _propose(self, proposal: Proposal, key: str, preview: bool, source: str):
        record = self._record(key)
        fingerprint = _digest([proposal.model_dump(), source])
        if not preview and record.exists():
            previous = self._load(key)
            if previous["digest"] != fingerprint:
                raise ChangeConflict("请求编号已被使用")
            return previous
        path = _file(self.user, self.project, proposal.path)
        current = read_text_snapshot(path)
        if current.revision != proposal.base:
            raise ChangeConflict("基线已变更")
        _candidate(path, current.content, proposal.edits)
        item = {"request_id": key, "digest": fingerprint, "proposal": proposal.model_dump(),
                "source": source, "status": "preview" if preview else "pending"}
        if not preview:
            if sum(1 for _ in self.folder.glob("change-*.json")) >= 1000:
                raise ValueError("项目提案数量超限")
            save_json_file_atomic(str(record), item)
        return item

    def inbox(self, offset: int = 0):
        with json_state_lock(str(self.grant)):
            paths = sorted(self.folder.glob("change-*.json"), key=lambda f: f.stat().st_mtime_ns, reverse=True)
            items = []
            for path in paths[offset:offset + 10]:
                item = json.loads(path.read_text(encoding="utf-8"))
                if item["status"] in {"applying", "verify"}:
                    item = self._load(item["request_id"])
                items.append(item)
            return {"enabled": self._enabled(), "items": items, "total": len(paths)}

    def decide(self, decision: Decision):
        with json_state_lock(str(self.grant)):
            item = self._load(decision.request_id)
            proposal = Proposal.model_validate(item["proposal"])
            if decision.digest != item["digest"] or decision.digest != _digest([proposal.model_dump(), item["source"]]):
                raise ChangeConflict("提案已变化")
            record = str(self._record(decision.request_id))
            selected = sorted(decision.selected)
            if decision.action == "reverse" and item["status"] == "committed":
                reverse = Proposal(path=proposal.path, base=item["revision"], edits=[
                    Edit(search=proposal.edits[i].replacement, replacement=proposal.edits[i].search)
                    for i in item["selected"]])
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
            path = _file(self.user, self.project, proposal.path)
            current = read_text_snapshot(path)
            if current.revision != proposal.base:
                raise ChangeConflict("基线已变更")
            candidate = _candidate(path, current.content, [proposal.edits[i] for i in selected])
            item.update(status="applying", selected=selected, candidate_digest=_digest(candidate))
            save_json_file_atomic(record, item)
            try:
                saved = commit_text(path, candidate, expected=proposal.base)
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
