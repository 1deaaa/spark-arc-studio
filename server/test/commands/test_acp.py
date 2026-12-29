"""本机助手初始化不应触发创作、审批或披露工作区。"""
import asyncio
import json

import pytest

from commands import acp
from commands.__main__ import main
from commands.catalog import AGENT_PROBE


class Outbox:
    def __init__(self):
        self.requests = []

    def write(self, data):
        self.requests.append(json.loads(data))

    async def drain(self):
        pass


def response(payload):
    async def run():
        reader = asyncio.StreamReader()
        writer = Outbox()
        reader.feed_data(b'{"jsonrpc":"2.0","method":"notice"}\n')
        reader.feed_data(json.dumps({"jsonrpc": "2.0", "id": 1, **payload}).encode() + b"\n")
        reader.feed_eof()
        data = await acp.initialize(reader, writer)
        assert len(writer.requests) == 1
        request, = writer.requests
        assert request["method"] == "initialize"
        assert request["params"]["clientCapabilities"] == {}
        return data

    return asyncio.run(run())


def test_desktop_launcher(tmp_path):
    for version in ("2.9.1-x64", "2.10.1-x64", "3.0.0-other"):
        folder = tmp_path / version
        folder.mkdir()
        (folder / "opencode-cli.exe").touch()
    assert acp._desktop_cli(tmp_path) == str(tmp_path / "2.10.1-x64" / "opencode-cli.exe")


def test_capabilities_only(monkeypatch):
    monkeypatch.setenv("SPARKARC_MCP_KEY", "private")
    monkeypatch.setenv("OPENAI_API_KEY", "private")
    env = acp._environment("work")
    assert env["HOME"] == "work" and "private" not in env.values()
    data = response({"result": {"protocolVersion": 1, "agentInfo": {"name": "private"},
                                 "agentCapabilities": {"loadSession": True, "promptCapabilities": {"image": True}}}})
    assert data == {"image_input": True, "load_session": True}
    assert response({"result": {"protocolVersion": 1}}) == {"image_input": False, "load_session": False}


@pytest.mark.parametrize("payload", [
    {"id": True, "result": {"protocolVersion": 1}},
    {"error": {"message": "private"}},
    {"method": "session/request_permission", "params": {}},
    {"result": {"protocolVersion": 2}},
    {"result": {"protocolVersion": 1, "agentCapabilities": {"loadSession": "yes"}}},
])
def test_invalid_reply(payload):
    with pytest.raises(ValueError):
        response(payload)


def test_probe_local_only(monkeypatch, capsys):
    assert AGENT_PROBE.local and not AGENT_PROBE.mcp_name
    monkeypatch.setattr(acp, "_executable", lambda name: None)
    assert main(["agent", "probe", "--host", "codebuddy", "--json"]) == 5
    report = json.loads(capsys.readouterr().out)["data"]
    assert report["status"] == "missing" and report["image_input"] is None
    assert report["load_session"] is None


def _brief():
    return acp.LineBrief(format="sparkarc.rehearsal.line.v1", tone="restrained", heard=[],
                         line={"speaker": "甲", "text": "我想等一等。"})


def _report():
    return acp.LineReport(status="preview", request=_brief())


def _frame(reader, **data):
    reader.feed_data(json.dumps({"jsonrpc": "2.0", **data}).encode() + b"\n")


def _session(reader, model="deepseek-v4.1-flash"):
    _frame(reader, method="session/update", params={"update": {"sessionUpdate": "config_option_update"}})
    _frame(reader, id=2, result={"sessionId": "test", "models": {"currentModelId": model}})


def test_preview_without_host(monkeypatch):
    monkeypatch.setattr(acp, "_executable", lambda _: pytest.fail("不应启动助手"))
    assert acp.rewrite_line(acp.LineInput(input=_brief())).status == "preview"


def test_only_completed_public_text():
    async def run():
        reader, writer = asyncio.StreamReader(), Outbox()
        _session(reader)
        for kind, part in [("agent_thought_chunk", "不转发"), ("agent_message_chunk", "再等"),
                           ("agent_message_chunk", "一刻。")]:
            _frame(reader, method="session/update", params={"sessionId": "test", "update": {
                "sessionUpdate": kind, "content": {"type": "text", "text": part}}})
        _frame(reader, id=3, result={"stopReason": "end_turn"})
        assert await acp._line_turn(reader, writer, "/tmp", _report()) == "再等一刻。"
        assert writer.requests[0]["params"]["mcpServers"] == []

    asyncio.run(run())


@pytest.mark.parametrize("event", ["permission", "interrupted", "model", "stop"])
def test_never_accept_partial_or_tool(event):
    async def run():
        reader, writer = asyncio.StreamReader(), Outbox()
        if event == "model":
            _session(reader, "other")
        else:
            _session(reader)
        if event == "permission":
            _frame(reader, id=77, method="session/request_permission", params={})
        elif event == "stop":
            _frame(reader, id=3, result={"stopReason": "max_tokens"})
        report = _report()
        task = asyncio.create_task(acp._line_turn(reader, writer, "/tmp", report))
        if event == "interrupted":
            await asyncio.sleep(0)
            task.cancel()
            _frame(reader, id=3, result={"stopReason": "cancelled"})
        elif event == "permission":
            _frame(reader, id=3, result={"stopReason": "end_turn"})
        with pytest.raises((acp.TurnError, asyncio.CancelledError)):
            await task
        assert report.cancellation == {"permission": "unconfirmed", "interrupted": "acknowledged"}.get(event,"none")
        if event == "model":
            assert len(writer.requests) == 1
        if event == "permission":
            assert writer.requests[-2]["result"]["outcome"] == {"outcome": "cancelled"}
        if event in ("permission", "interrupted"):
            assert writer.requests[-1]["method"] == "session/cancel"

    asyncio.run(run())

def test_thread_preview_and_readonly_reference(monkeypatch):
    monkeypatch.setattr(acp, "_executable", lambda _: pytest.fail("预览不能启动助手"))
    seed = dict(position=1, role="setup", quote="银", draft="铜", reference=True)
    rows = [seed, dict(position=3, role="payoff", quote="银锁")]
    request = "b"*32
    args = acp.ThreadInput(input={"request":request, "passages":rows})
    report = acp.rewrite_line(args)
    assert report.status == "preview"
    for invalid in ([seed], rows[::-1], [dict(seed, reference=False), rows[1]], [dict(rows[1], path="x")]):
        with pytest.raises(ValueError):
            acp.ThreadBrief(request=request, passages=invalid)

    async def turn(position):
        reader, writer = asyncio.StreamReader(), Outbox()
        _session(reader)
        text = json.dumps(dict(request=request, changes=[dict(position=position, replacement="铜锁", reason="呼应")]))
        _frame(reader, method="session/update", params={"sessionId":"test","update":{
            "sessionUpdate":"agent_message_chunk","content":{"type":"text","text":text}}})
        _frame(reader, id=3, result={"stopReason":"end_turn"})
        return await acp._line_turn(reader, writer, "/tmp", report)

    assert json.loads(asyncio.run(turn(3)))["changes"][0]["replacement"] == "铜锁"
    for position in (1,2):
        with pytest.raises(ValueError):
            asyncio.run(turn(position))
