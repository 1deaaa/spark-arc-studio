"""引火命令行。帮助与结构说明可离线使用，项目操作通过已认证服务执行。"""

import argparse
import ipaddress
import json
import os
import sys
from urllib.parse import urlsplit

import httpx
from pydantic import TypeAdapter

from .catalog import COMMANDS, PREFLIGHT, REPLAY


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sparkarc")
    root = parser.add_subparsers(required=True)
    schema = root.add_parser("schema", help="显示命令的输入与输出结构")
    schema.add_argument("name", choices=COMMANDS)
    schema.set_defaults(action="schema")
    root.add_parser("capabilities", help="列出本客户端支持的命令").set_defaults(action="list")
    root.add_parser("reference", help="从命令目录生成 Markdown 速查表").set_defaults(action="reference")
    groups = {}
    for command in COMMANDS.values():
        group, verb = command.name.split(".")
        if group not in groups:
            groups[group] = root.add_parser(group).add_subparsers(required=True)
        sub = groups[group].add_parser(verb, help=command.description, description=command.description,
                                       epilog="示例 sparkarc " + " ".join(command.example()))
        sub.set_defaults(action="call", name=command.name)
        sub.add_argument("--json", action="store_true", help="输出机器可读结果")
        if command.project:
            sub.add_argument("--project", required=True, help="目标项目名称")
        for key, field in command.arguments.model_fields.items():
            sub.add_argument("--" + key.replace("_", "-"), required=field.is_required(),
                             default=argparse.SUPPRESS, help=field.description,
                             action="store_true" if field.annotation is bool else "store")
    return parser


def service_url() -> str:
    url = os.environ.get("SPARKARC_URL", "http://127.0.0.1:6688").rstrip("/")
    parts = urlsplit(url)
    if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError
    if parts.scheme != "https":
        if parts.scheme != "http" or not ipaddress.ip_address(parts.hostname).is_loopback:
            raise ValueError
    return url


def main(argv=None, *, transport=None) -> int:
    options = build_parser().parse_args(argv)
    if options.action == "reference":
        print("# 引火命令速查\n")
        print("示例使用客户端启动参数。请替换项目和文件名，并根据工作目录调整样例路径。")
        print("先核对项目授权。改稿示例仅预览，游戏编译会新建文件。\n")
        for item in COMMANDS.values():
            print(f"## {item.name}\n\n{item.description}\n")
            print("使用范围", "离线" if item.local else "已认证服务")
            if item.mcp_name:
                print(f"\n统一 MCP 工具 `control_{item.mcp_name}`")
            print("\n```text\n" + " ".join(item.example()) + "\n```\n")
        return 0
    if options.action == "list":
        print(json.dumps([c.describe() for c in COMMANDS.values()], ensure_ascii=False))
        return 0
    command = COMMANDS[options.name]
    if options.action == "schema":
        print(json.dumps(command.describe(), ensure_ascii=False))
        return 0

    def fail(code: int, reason: str, message: str) -> int:
        if options.json:
            print(json.dumps({"schema_version": "1", "command": command.name, "status": "error",
                              "error": {"code": reason, "message": message}}, ensure_ascii=False))
        else:
            print(message, file=sys.stderr)
        return code

    try:
        if "input" in command.arguments.model_fields and hasattr(options, "input"):
            from pathlib import Path
            limit = command.input_limit
            if options.input == "-":
                raw = sys.stdin.buffer.read(limit + 1)
            else:
                with Path(options.input).open("rb") as stream:
                    raw = stream.read(limit + 1)
            if len(raw) > limit:
                raise ValueError
            options.input = json.loads(raw.decode("utf-8-sig"))
        args = command.arguments.model_validate({
            k: vars(options)[k] for k in command.arguments.model_fields if k in vars(options)
        })
        if command.local:
            from .offline import execute_local
            from story.game_package import PackageError

            try:
                report, exit_code = execute_local(command, args)
            except PackageError as error:
                return fail(2, "invalid_game_package", str(error))
            except (ValueError, OSError, RecursionError):
                return fail(2, "invalid_bundle", "请检查本地文件、编码和输入参数")
            payload = {"schema_version": "1", "command": command.name, "status": "completed",
                       "data": report}
            if isinstance(report, str) and not options.json:
                print(report)
            else:
                print(json.dumps(payload if options.json else report, ensure_ascii=False,
                                 indent=None if options.json else 2))
            return exit_code
        url = service_url()
    except (ValueError, OSError, RecursionError):
        return fail(2, "invalid_request", "请检查输入参数与实例地址，远程连接要求 HTTPS")
    token = os.environ.get("SPARKARC_MCP_KEY", "").strip()
    if not token:
        return fail(3, "auth_required", "请在当前环境配置 SPARKARC_MCP_KEY")
    try:
        with httpx.Client(transport=transport, follow_redirects=False, trust_env=False, timeout=30) as client:
            response = client.post(
                url + "/api/commands/v1/" + command.name,
                headers={"Authorization": token},
                json={"project": getattr(options, "project", None), "args": args.model_dump()},
            )
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        return fail(6, "unavailable", "连接失败或响应无效，请检查服务版本")
    if not isinstance(payload, dict) or payload.get("schema_version") != "1" or payload.get("command") != command.name:
        return fail(6, "invalid_response", "服务响应与当前命令不匹配")
    if not response.is_success or payload.get("status") != "completed" or "data" not in payload:
        error = payload.get("error")
        if not isinstance(error, dict):
            return fail(6, "invalid_response", "错误响应格式无效")
        code = {400: 2, 401: 3, 403: 3, 404: 4, 409: 5}.get(response.status_code, 1)
        return fail(code, error.get("code", "failed"), error.get("message", "命令执行失败"))
    try:
        data = TypeAdapter(command.result_type).validate_json(json.dumps(payload["data"]), strict=True)
    except ValueError:
        return fail(6, "invalid_response", "返回内容与命令契约不匹配")
    print(json.dumps(payload, ensure_ascii=False) if options.json else
          "\n".join(data) if isinstance(data, list) else data if isinstance(data, str) else json.dumps(payload["data"], ensure_ascii=False, indent=2))
    if command == PREFLIGHT and data.problem is not None:
        return 5
    if command == REPLAY:
        if data.state in {"invalid", "stale"} or data.pause or data.conflicts or data.unknowns:
            return 5
        if any(not verdict.passed for verdict in data.verdicts or []):
            return 5
        if data.survey and (data.survey.limited or any(
            trial.reason != "end" or trial.failed for trial in data.survey.trials
        )):
            return 5
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
