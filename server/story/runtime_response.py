"""分享、预览、版本与运行库下载共用发布诊断，保留旧客户端的消息字段。"""
from fastapi.responses import JSONResponse

from story.scene_loader import RuntimeSourceError


def source_problem(error: RuntimeSourceError):
    return JSONResponse(status_code=422, content={
        "success": False,
        "message": str(error),
        "error": str(error),
        "code": "runtime_source_invalid",
        "source": {"path": error.path, "line": error.line, "scene": error.scene, "reason": error.reason},
    })
