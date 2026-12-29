"""单个本机工作台与指定试写用途的临时连接，不注册到站点服务。"""
import asyncio
import hmac
import secrets
import sys

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from .acp import run_line
from .catalog import LineBrief, LineInput, ThreadBrief, ThreadInput, AgentLinkInput, LinkReport

_LIMIT = 5
_IDLE = 300


async def _pair(socket, secret):
    # 双向核对，避免旧端口被其他程序占用后向它发送原稿。
    challenge = secrets.token_hex(16)
    await socket.send(challenge)
    answer = await socket.recv()
    if not isinstance(answer, str) or not answer.isascii() or len(answer) != 96:
        return False
    nonce, signature = answer[:32], answer[32:]
    payload = (challenge + nonce).encode()
    if not hmac.compare_digest(signature, hmac.digest(secret, b"client:" + payload, "sha256").hex()):
        return False
    await socket.send(hmac.digest(secret, b"server:" + payload, "sha256").hex())
    return True


async def _serve_lines(socket, state, purpose):
    while state.attempts < _LIMIT:
        raw = await asyncio.wait_for(socket.recv(), _IDLE)
        if not isinstance(raw, str):
            return
        if purpose == "thread":
            args = ThreadInput(input=ThreadBrief.model_validate_json(raw), run=True)
        else:
            args = LineInput(input=LineBrief.model_validate_json(raw), run=True)
        state.attempts += 1
        task = asyncio.create_task(run_line(args))
        control = asyncio.create_task(socket.recv())
        try:
            await socket.send("started")
            done, _ = await asyncio.wait((task, control), return_when=asyncio.FIRST_COMPLETED)
            if control in done:
                if control.result() != "cancel":
                    return
                task.cancel()
            result = await task
            await socket.send(result.model_dump_json())
        finally:
            for pending in (task, control):
                if not pending.done():
                    pending.cancel()
            await asyncio.gather(task, control, return_exceptions=True)


async def serve_link(origin, announce, *, purpose="line", lifetime=300):
    state = LinkReport(status="expired")
    secret = secrets.token_bytes(16)
    paired = asyncio.Event()
    closed = asyncio.Event()

    async def accept(socket):
        if paired.is_set() or socket.request.path != "/" + purpose:
            return
        try:
            valid = await asyncio.wait_for(_pair(socket, secret), 5)
        except (ConnectionClosed, asyncio.TimeoutError):
            return
        if not valid or paired.is_set():
            return
        paired.set()
        state.status = "closed"
        try:
            await socket.send(str(_LIMIT))
            await _serve_lines(socket, state, purpose)
        except asyncio.TimeoutError:
            state.status = "expired"
        except (ValueError, ConnectionClosed, RecursionError):
            pass
        finally:
            closed.set()

    async with serve(accept, "127.0.0.1", 0, origins=[origin], compression=None,
                     max_size=65536, max_queue=2, open_timeout=5, close_timeout=2) as server:
        port = server.sockets[0].getsockname()[1]
        announce(f"{port}-{secret.hex()}")
        try:
            await asyncio.wait_for(paired.wait(), lifetime)
            await closed.wait()
        except asyncio.TimeoutError:
            pass
    return state


def connect(args: AgentLinkInput):
    if not sys.stderr.isatty() or int(args.origin.rsplit(":", 1)[1]) > 65535:
        return LinkReport(status="unavailable")

    def announce(code):
        panel = "伏笔试改" if args.purpose == "thread" else "两人对戏"
        print(f"仅在 {args.origin} 的{panel}中输入此临时配对码，勿转发或记录。"
              f"五分钟内有效，每次连接最多 {_LIMIT} 次试写。\n{code}", file=sys.stderr, flush=True)

    try:
        return asyncio.run(serve_link(args.origin, announce, purpose=args.purpose))
    except KeyboardInterrupt:
        return LinkReport(status="cancelled")
