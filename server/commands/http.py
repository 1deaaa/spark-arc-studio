"""命令传输与 MCP 共用密钥验证，仅接受目录中可执行的命令。"""

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from mcp_server.shared.host import verify_mcp_api_key
from story.changes import ChangeBook, ChangeConflict
from .catalog import COMMANDS, INSPECT, STATUS, PROPOSE
from .reading import execute as read

router = APIRouter(prefix="/api/commands/v1")


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str | None = None
    args: dict = Field(default_factory=dict)


def execute(command, user_id, project, args):
    if command in (INSPECT, PROPOSE, STATUS):
        values = command.arguments.model_validate(args)
        operation = command.name.split(".")[1]
        return ChangeBook(user_id, project).external(operation, **values.model_dump())
    return read(command, user_id, project, args)


@router.post("/{name}")
async def run_command(name: str, request: Request, authorization: str = Header(default="")):
    def failure(status: int, code: str, message: str):
        return JSONResponse(status_code=status, content={
            "schema_version": "1", "command": name, "status": "error",
            "error": {"code": code, "message": message},
        })

    user = await verify_mcp_api_key(authorization.strip()) if authorization.strip() else None
    if not user or not user.get("user_id"):
        return failure(401, "auth_required", "缺少有效的 MCP 凭证")
    command = COMMANDS.get(name)
    if not command or command.local:
        return failure(404, "not_found", "命令不可用")
    try:
        data = await run_in_threadpool(
            execute, command, str(user["user_id"]), request.project, request.args,
        )
    except PermissionError:
        return failure(403, "permission_denied", "请作者检查项目授权")
    except ChangeConflict:
        return failure(409, "conflict", "请求编号已使用或基线已变化")
    except LookupError:
        return failure(404, "not_found", "资源不存在或不可访问")
    except ValueError:
        return failure(400, "invalid_request", "项目或参数无效")
    except OSError:
        return failure(500, "storage_failed", "存储操作失败，请查询状态")
    return {"schema_version": "1", "command": name, "status": "completed", "data": data}
