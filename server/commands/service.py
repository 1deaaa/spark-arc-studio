"""已认证终端和 MCP 共用的服务端命令入口。入口类型由调用方绑定。"""
from core.utils import validate_project_name
from story.change_contract import Channel
from story.changes import ChangeBook
from . import reading
from .catalog import COMMANDS, DISCOVER, INSPECT, STATUS, PROPOSE, Capability, Command, Discovery

_REVIEW = {INSPECT: "inspect", PROPOSE: "propose", STATUS: "status"}


def _discover(user_id: str, project: str, channel: Channel) -> Discovery:
    allowed = ChangeBook(user_id, project).enabled(channel)
    commands = [
        Capability(name=item.name, description=item.description, effect=item.effect, mcp_name=item.mcp_name)
        for item in COMMANDS.values()
        if not item.local and (channel == "cli" or item.mcp_name)
        and (reading.supports(item) or item == DISCOVER or (allowed and item in _REVIEW))
    ]
    return Discovery(channel=channel, project=project, commands=commands)


def execute(command: Command, user_id: str, project: str | None, args: dict, *, channel: Channel):
    if not user_id or command.local or (channel == "mcp" and not command.mcp_name):
        raise PermissionError("命令不可用")
    if reading.supports(command):
        return reading.execute(command, user_id, project, args)
    name = validate_project_name(project)
    values = command.arguments.model_validate(args)
    if command == DISCOVER:
        return _discover(user_id, name, channel)
    if command in _REVIEW:
        return ChangeBook(user_id, name).external(_REVIEW[command], channel=channel, **values.model_dump())
    raise PermissionError("命令不可用")
