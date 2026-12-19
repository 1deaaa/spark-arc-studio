"""外部执行器的离线协议实验。未注册到模型供应商，不持有上游凭据。"""
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Grant:
    user: str
    project: str
    tools: frozenset[str]
    use_subscription: bool


@dataclass
class ExternalSession:
    grant: Grant
    signed_in: bool = False
    quota: Literal["available", "exhausted", "unknown"] = "unknown"
    models: frozenset[str] = frozenset()
    revoked: bool = False
    turn: str = ""
    state: str = "idle"
    parts: list[str] = field(default_factory=list)
    pending: set[str] = field(default_factory=set)
    finished: set[str] = field(default_factory=set)

    def account_changed(self, *, signed_in: bool):
        self.signed_in = signed_in
        self.models = frozenset()
        self.quota = "unknown"
        if self.state == "running":
            self.state = "authorization_changed"

    def revoke(self):
        self.revoked = True
        self.account_changed(signed_in=False)

    def check(self, user: str, project: str, tool: str | None = None):
        if self.revoked or not self.signed_in:
            raise PermissionError("外部登录已失效")
        if not self.grant.use_subscription or self.quota != "available":
            raise PermissionError("额度未经授权、未知或已用尽")
        if not user or not project or (user, project) != (self.grant.user, self.grant.project):
            raise PermissionError("项目未授权")
        if tool is not None and tool not in self.grant.tools:
            raise PermissionError("工具未授权")

    def begin(self, user: str, project: str, model: str, turn: str):
        self.check(user, project)
        if self.state != "idle" or not turn or model not in self.models:
            raise ValueError("会话不可用或模型未列出")
        self.turn = turn
        self.state = "running"

    def accept(self, turn: str, kind: str, *, text: str = "", call_id: str = "", tool: str = ""):
        """消费已适配的单轮事件，调用工具仍须走项目工具门面。"""
        if self.state != "running" or turn != self.turn:
            return
        if self.quota != "available":
            self.state = "quota_unavailable"
            return
        if kind == "delta":
            self.parts.append(text)
        elif kind == "tool":
            if not call_id or call_id in self.pending or call_id in self.finished:
                self.state = "invalid_tool_history"
                return
            try:
                self.check(self.grant.user, self.grant.project, tool)
            except PermissionError:
                self.state = "denied"
                raise
            self.pending.add(call_id)
        elif kind == "result":
            if call_id not in self.pending:
                self.state = "invalid_tool_history"
                return
            self.pending.remove(call_id)
            self.finished.add(call_id)
        elif kind == "completed":
            if self.pending:
                self.state = "invalid_tool_history"
            elif not self.finished and not "".join(self.parts).strip():
                self.state = "empty"
            else:
                self.state = "completed"
        elif kind in {"failed", "cancelled", "disconnected"}:
            self.state = kind
        else:
            self.state = "unsupported_event"
