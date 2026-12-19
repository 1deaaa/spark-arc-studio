"""模拟执行器事件与原生导演共存，禁止联网或真实账号。"""
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.messages.utils import convert_to_openai_messages

from agents.context_budget import rebudget_existing_messages
from llm.agen_matchbox.tool_protocol import validate_tool_message_history
from llm.external_session import ExternalSession, Grant


def ready():
    session = ExternalSession(Grant("1", "demo", frozenset({"scene.read"}), True))
    session.account_changed(signed_in=True)
    session.models = frozenset({"fake"})
    session.quota = "available"
    return session


def test_login_quota_and_tool_scope_are_independent():
    session = ready()
    with pytest.raises(ValueError):
        session.begin("1", "demo", "not-listed", "t")
    with pytest.raises(PermissionError):
        session.begin("2", "demo", "fake", "t")
    with pytest.raises(PermissionError):
        session.begin("1", "other", "fake", "t")
    no_consent = ExternalSession(Grant("1", "demo", frozenset(), False), signed_in=True, quota="available")
    with pytest.raises(PermissionError):
        no_consent.check("1", "demo")
    session.begin("1", "demo", "fake", "t")
    with pytest.raises(PermissionError):
        session.accept("t", "tool", tool="scene.write", call_id="x")
    assert session.state == "denied"


@pytest.mark.parametrize("reason", ["logout", "revoke", "exhausted", "unknown", "disconnected"])
def test_lost_access_does_not_retry_or_replace_the_result(reason):
    session = ready()
    session.begin("1", "demo", "fake", "t")
    session.accept("t", "delta", text="草稿")
    if reason == "logout":
        session.account_changed(signed_in=False)
    elif reason == "revoke":
        session.revoke()
    elif reason == "disconnected":
        session.accept("t", "disconnected")
    else:
        session.quota = reason
    session.accept("t", "completed")
    session.accept("t", "delta", text="迟到")
    assert session.state in {"authorization_changed", "quota_unavailable", "disconnected"}
    assert session.parts == ["草稿"]
    with pytest.raises((ValueError, PermissionError)):
        session.begin("1", "demo", "fake", "another")


def test_unclosed_tool_call_rejected():
    session = ready()
    session.begin("1", "demo", "fake", "t")
    session.accept("t", "tool", call_id="x", tool="scene.read")
    session.accept("t", "completed")
    assert session.state == "invalid_tool_history"


def test_complete_tool_turn_can_be_rebudgeted_by_native_director(monkeypatch):
    session = ready()
    session.begin("1", "demo", "fake", "t")
    session.accept("other", "delta", text="其他任务")
    session.accept("t", "delta", text="读")
    session.accept("t", "tool", call_id="x", tool="scene.read")
    session.accept("t", "result", call_id="x")
    session.accept("t", "delta", text="完")
    session.accept("t", "completed")
    assert session.state == "completed" and "".join(session.parts) == "读完"
    monkeypatch.setattr("agents.context_budget.estimate_tokens", lambda text, model=None: len(text))
    messages = [
        HumanMessage(content="查看场景"),
        AIMessage(content="", tool_calls=[{"name": "read_chapter_scene", "id": "x", "args": {"chapter_index": 0}}]),
        ToolMessage(content="雾港", tool_call_id="x"),
        AIMessage(content="".join(session.parts)),
    ]
    result = rebudget_existing_messages(
        user_id="1", project_name="demo", agent_id="agent_director", messages=messages,
        llm_client=SimpleNamespace(model_name="fake", max_context_tokens=32000, max_output_tokens=1024),
    )
    assert result.original_tokens > 0
    validate_tool_message_history(convert_to_openai_messages(result.messages))
