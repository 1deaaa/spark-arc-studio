"""根据已发生的工具终态与后台启动事件生成聊天和导演工单的交付摘要。"""
import json
import re
from copy import deepcopy


def _payload(value) -> dict | None:
    try:
        payload = value if isinstance(value, dict) else json.loads(str(value or ""))
    except (TypeError, ValueError, RecursionError):
        return None
    return payload if isinstance(payload, dict) else None


def parse_saved_payload(value) -> dict | None:
    payload = _payload(value)
    return payload if payload and payload.get("status") == "saved" else None


def _is_proposal_id(key) -> bool:
    return isinstance(key, str) and re.fullmatch(r"native-[0-9a-f]{32}", key) is not None


def pending_proposal(value) -> str:
    payload = _payload(value)
    key = payload.get("request_id") if payload and payload.get("status") == "pending" else None
    return key if _is_proposal_id(key) else ""


def _valid_revision(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def saved_revision(value) -> str:
    """仅传递可校验的版本号，正文、路径和完整工具结果不进入交付摘要。"""
    payload = parse_saved_payload(value)
    revision = payload.get("revision") if payload else None
    return revision if _valid_revision(revision) else ""


class TaskDelivery:
    def __init__(self):
        self._proposals = {}
        self._writes = {}
        self._children = {}
        self._versions = {}
        self.handed_off = False

    @property
    def has_writes(self) -> bool:
        return bool(self._writes)

    @property
    def has_delivery(self) -> bool:
        return self.handed_off or self.has_writes or bool(self._proposals)

    def observe(self, event, seq: int):
        if not isinstance(event, dict):
            return
        if event.get("event") == "director_auto_write_started":
            self.handed_off = True
            child = event.get("runId")
            if isinstance(child, str) and child:
                self._children.setdefault(child, {"kind": "auto_write", "runId": child, "seq": seq})
            return
        if event.get("event") != "tool_exec_finished":
            return
        from agents.tools.registry import CONTENT_WRITE_TOOL_NAMES

        name = event.get("tool_name")
        if name == "submit_manuscript_review":
            key = event.get("proposal_id")
            if _is_proposal_id(key):
                self._proposals.setdefault(key, {"request_id": key, "seq": seq})
            return
        if name not in CONTENT_WRITE_TOOL_NAMES:
            return
        scope = str(event.get("ui_scope") or "").strip()
        target = str(event.get("ui_target") or "").strip()
        refresh = event.get("ui_refresh_events")
        key = (scope, target, name)
        item = self._writes.setdefault(key, {
            "scope": scope, "target": target, "tool_name": name,
            "refresh_events": list(refresh) if isinstance(refresh, list) else [],
            "first_seq": seq, "last_seq": seq,
        })
        item["last_seq"] = seq
        revision = event.get("saved_revision")
        if name == "create_or_rewrite_script" and _valid_revision(revision):
            self._versions.setdefault(revision, {"revision": revision, "seq": seq, "tool_name": name})

    def changed_artifacts(self) -> list[dict]:
        """保留旧 MCP 按刷新目标合并的结构。"""
        targets = {}
        for item in self._writes.values():
            if item["scope"] or item["refresh_events"]:
                targets.setdefault((item["scope"], item["target"]), {
                    key: deepcopy(item[key]) for key in ("scope", "target", "tool_name", "refresh_events")
                })
        return list(targets.values())

    def report(self, status: str, *, answered: bool) -> dict:
        # 工具终态只能证明写工具报告成功。具体文件版本应由业务写入服务另行提供。
        if status in {"error", "cancelled"}:
            kind = "partial" if self.has_delivery else "none"
        elif self.handed_off:
            kind = "background_started"
        elif self._versions:
            kind = "committed"
        elif self.has_writes:
            kind = "write_reported"
        elif self._proposals:
            kind = "review_pending"
        elif status == "completed" and answered:
            kind = "answered"
        else:
            kind = "none"
        return {
            "kind": kind,
            **({"proposals": deepcopy(list(self._proposals.values()))} if self._proposals else {}),
            "versions": deepcopy(list(self._versions.values())),
            "children": deepcopy(list(self._children.values())),
            "writes": deepcopy(list(self._writes.values())),
        }
