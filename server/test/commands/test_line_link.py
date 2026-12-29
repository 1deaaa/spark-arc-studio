"""使用真实回环套接字，替身只代替外部模型进程。"""
import asyncio
import hmac
import json

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus, ConnectionClosed

from commands import line_link
from commands.catalog import LineReport, AgentLinkInput, AGENT_LINK

ORIGIN = "http://127.0.0.1:12346"
LINE = dict(format="sparkarc.rehearsal.line.v1", tone="urgent", heard=[], line=dict(speaker="甲", text="停。"))


def test_local_only():
    assert AGENT_LINK.local and not AGENT_LINK.mcp_name
    for origin in ("https://example.com", "http://localhost:8/path", "http://127.0.0.1.example:9"):
        with pytest.raises(ValueError):
            AgentLinkInput(origin=origin)


async def _pair(socket, key):
    challenge = await socket.recv()
    payload = (challenge + "b"*32).encode()
    await socket.send("b"*32 + hmac.digest(key, b"client:" + payload, "sha256").hex())
    assert await socket.recv() == hmac.digest(key, b"server:" + payload, "sha256").hex()
    assert await socket.recv() == "5"


def test_pair_cancel_disconnect(monkeypatch):
    calls = []

    async def worker(args):
        calls.append(args.input)
        if len(calls) == 1:
            return LineReport(status="completed", request=args.input, candidate="等等。")
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            calls.append("stopped")
            return LineReport(status="cancelled", request=args.input, cancellation="acknowledged")

    monkeypatch.setattr(line_link, "run_line", worker)

    async def run():
        ready = asyncio.get_running_loop().create_future()
        server = asyncio.create_task(line_link.serve_link(ORIGIN, ready.set_result, lifetime=5))
        port, key = (await ready).split("-")
        url = f"ws://127.0.0.1:{port}/line"
        with pytest.raises(InvalidStatus):
            async with connect(url, origin="http://localhost:12346", proxy=None):
                pass
        async with connect(url, origin=ORIGIN, proxy=None) as socket:
            await socket.recv()
            await socket.send("0"*96)
            with pytest.raises(ConnectionClosed):
                await socket.recv()
        async with connect(url, origin=ORIGIN, proxy=None) as socket:
            await _pair(socket, bytes.fromhex(key))
            assert not calls
            await socket.send(json.dumps(LINE))
            assert await socket.recv() == "started"
            assert json.loads(await socket.recv())["candidate"] == "等等。"
            await socket.send(json.dumps(LINE))
            assert await socket.recv() == "started"
            await socket.send("cancel")
            assert json.loads(await socket.recv())["cancellation"] == "acknowledged"
            await socket.send(json.dumps(LINE))
            assert await socket.recv() == "started"
        assert (await server).attempts == 3
        assert calls.count("stopped") == 2

    asyncio.run(asyncio.wait_for(run(), 10))

def test_thread_session_never_accepts_line_requests(monkeypatch):
    from commands.catalog import ThreadReport

    calls = []
    async def worker(args):
        calls.append(args.input)
        return ThreadReport(status="completed", request=args.input,
                            candidate=json.dumps(dict(request=args.input.request, changes=[])))

    monkeypatch.setattr(line_link, "run_line", worker)

    async def run():
        ready = asyncio.get_running_loop().create_future()
        server = asyncio.create_task(line_link.serve_link(ORIGIN, ready.set_result, purpose="thread", lifetime=5))
        port, key = (await ready).split("-")
        url = f"ws://127.0.0.1:{port}"
        async with connect(url+"/line", origin=ORIGIN, proxy=None) as socket:
            with pytest.raises(ConnectionClosed):
                await socket.recv()
        async with connect(url+"/thread", origin=ORIGIN, proxy=None) as socket:
            await _pair(socket, bytes.fromhex(key))
            assert not calls
            brief = dict(request="a"*32, passages=[dict(position=2, role="payoff", quote="钥匙。")])
            await socket.send(json.dumps(brief))
            assert await socket.recv() == "started"
            assert json.loads(await socket.recv())["request"] == brief
            await socket.send(json.dumps(LINE))
            with pytest.raises(ConnectionClosed):
                await socket.recv()
        assert (await server).attempts == len(calls) == 1

    asyncio.run(asyncio.wait_for(run(), 10))
