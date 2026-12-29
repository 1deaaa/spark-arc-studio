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
