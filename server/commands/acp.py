"""只供本机 CLI 使用的 ACP 初始化检查。宿主输出不直接进入报告。"""
import asyncio
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .catalog import AgentProbeReport, ProbeHost

_HOSTS = {"codebuddy": ("cbc", "--acp"), "opencode": ("opencode", "acp"),
          "opencode-desktop": ("opencode-desktop", "acp")}


def _desktop_cli(directory: Path):
    # 仅在作者明确选桌面版时查找已安装的版本目录，不向子进程传递原始配置路径。
    versions = {}
    if directory.is_absolute() and directory.is_dir():
        for entry in directory.iterdir():
            match = re.fullmatch(r"(\d{1,6}\.\d{1,6}\.\d{1,6})-(?:x64|arm64)", entry.name)
            binary = entry / "opencode-cli.exe"
            if match and binary.is_file() and binary.resolve().is_relative_to(directory.resolve()):
                versions[tuple(map(int, match[1].split(".")))] = str(binary)
    return versions[max(versions)] if versions else None


def _executable(name):
    if name == "opencode-desktop":
        if os.name != "nt" or not os.environ.get("APPDATA"):
            return None
        return _desktop_cli(Path(os.environ["APPDATA"]) / "ai.opencode.desktop" / "cli")
    # 不在作品目录或相对路径里自动寻找同名程序。
    for entry in os.get_exec_path():
        root = Path(entry)
        if not root.is_absolute() or root.resolve() == Path.cwd().resolve():
            continue
        suffixes = (".exe", "-cli.exe", ".cmd") if name == "opencode" else (".exe", ".cmd")
        for suffix in (suffixes if os.name == "nt" else ("",)):
            path = root / (name + suffix)
            if path.is_file() and os.access(path, os.X_OK):
                return str(path)
    return None


def _environment(folder):
    env = {key: os.environ[key] for key in (
        "PATH", "PATHEXT", "SYSTEMROOT", "COMSPEC", "WINDIR", "LANG", "LC_ALL",
    ) if key in os.environ}
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMPDIR", "TEMP", "TMP",
                "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        env[key] = folder
    return env


async def initialize(reader, writer):
    request = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": 1, "clientCapabilities": {},
                          "clientInfo": {"name": "sparkarc", "version": "1"}}}
    writer.write(json.dumps(request).encode() + b"\n")
    await writer.drain()
    for _ in range(16):
        line = await reader.readline()
        if not line:
            raise ConnectionError("宿主在返回握手前退出")
        message = json.loads(line)
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            break
        if "id" not in message and "method" in message:
            continue
        if type(message.get("id")) is not int or message["id"] != 1 or "method" in message or "error" in message:
            break
        data = message.get("result")
        if not isinstance(data, dict) or type(data.get("protocolVersion")) is not int or data["protocolVersion"] != 1:
            break
        caps = data.get("agentCapabilities", {})
        if not isinstance(caps, dict) or not isinstance(caps.get("promptCapabilities", {}), dict):
            break
        image = caps.get("promptCapabilities", {}).get("image", False)
        resume = caps.get("loadSession", False)
        if isinstance(image, bool) and isinstance(resume, bool):
            return {"image_input": image, "load_session": resume}
        break
    raise ValueError("握手响应无效")


async def _check(command, folder):
    process = await asyncio.create_subprocess_exec(
        *command, cwd=folder, env=_environment(folder), limit=256 * 1024,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        return await asyncio.wait_for(initialize(process.stdout, process.stdin), timeout=15)
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=2)
        except asyncio.TimeoutError:
            if process.returncode is None:
                if os.name == "nt":
                    # Windows 上 npm 的 cmd 启动器会留下实际处理协议的子进程。
                    killer = Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"
                    await asyncio.to_thread(subprocess.run, [str(killer), "/PID", str(process.pid), "/T", "/F"],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                else:
                    process.kill()
            await asyncio.wait_for(process.wait(), timeout=2)


def probe(host: ProbeHost) -> AgentProbeReport:
    name, flag = _HOSTS[host]
    try:
        path = _executable(name)
        if not path:
            return AgentProbeReport(host=host, status="missing")
        with TemporaryDirectory(prefix="sparkarc-acp-") as folder:
            capabilities = asyncio.run(_check((path, flag), folder))
        return AgentProbeReport(host=host, status="ready", **capabilities)
    except (asyncio.TimeoutError, subprocess.TimeoutExpired):
        status = "timeout"
    except (ValueError, RecursionError):
        status = "incompatible"
    except OSError:
        status = "failed"
    return AgentProbeReport(host=host, status=status)
