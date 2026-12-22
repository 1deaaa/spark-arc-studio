"""根据已发生的工具终态与后台启动事件生成聊天和导演工单的交付摘要。"""
from copy import deepcopy


class TaskDelivery:
    def __init__(self):
        self._writes = {}
        self._children = {}
        self.handed_off = False

    @property
    def has_writes(self) -> bool:
        return bool(self._writes)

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
            kind = "partial" if self.has_writes or self.handed_off else "none"
        elif self.handed_off:
            kind = "background_started"
        elif self.has_writes:
            kind = "write_reported"
        elif status == "completed" and answered:
            kind = "answered"
        else:
            kind = "none"
        return {
            "kind": kind,
            "children": deepcopy(list(self._children.values())),
            "writes": deepcopy(list(self._writes.values())),
        }
