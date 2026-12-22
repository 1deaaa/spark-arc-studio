"""仅限已登录作者向自己的项目导入稿件。"""
from pathlib import Path

from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile

from core.auth import get_current_user
from story.workspace_check import WorkspaceCheck, check_workspace
from story.sample import SamplePreview, SampleRequest, copy_sample, preview_sample
from story.novel_archive import ArchiveConflict, create_archive
from story.manuscript import MAX_BYTES, Layout, Preview, import_manuscript

router = APIRouter()


@router.post("/api/manuscript/{project}", response_model=Preview)
def manuscript(project: str, file: UploadFile, layout: str = Form("{}"),
               approval: str | None = Form(None), user: dict = Depends(get_current_user)):
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "原稿超过 16 MiB")
    try:
        return import_manuscript(str(user["user_id"]), project, raw, Path(file.filename or "").suffix.lower(),
                                 Layout.model_validate_json(layout), approval)
    except ValueError:
        raise HTTPException(400, "请核对项目类型、文件编码和章节范围") from None
    except FileExistsError:
        raise HTTPException(409, "稿件重复或预览已过期") from None
    except OSError:
        raise HTTPException(500, "导入失败，请检查存储空间与权限") from None


@router.get("/api/manuscript/{project}/archive")
def download_archive(project: str, user: dict = Depends(get_current_user)):
    try:
        stream = create_archive(str(user["user_id"]), project)
    except LookupError:
        raise HTTPException(404, "没有可归档的小说") from None
    except ArchiveConflict:
        raise HTTPException(409, "稿件已变化，请重新导出") from None
    except (ValueError, RecursionError):
        raise HTTPException(422, "请核对存档容量、章节编码和原稿完整性") from None
    except OSError:
        raise HTTPException(500, "读取稿件失败") from None
    return StreamingResponse(
        iter(lambda: stream.read(65536), b""), media_type="application/zip",
        background=BackgroundTask(stream.close),
        headers={"Cache-Control": "private, no-store", "Content-Disposition": 'attachment; filename="novel-archive.zip"'},
    )


@router.get("/api/sample/{project}", response_model=SamplePreview)
def sample_preview(project: str, user: dict = Depends(get_current_user)):
    return _sample(str(user["user_id"]), project)


@router.post("/api/sample/{project}", response_model=SamplePreview)
def sample_copy(project: str, data: SampleRequest, user: dict = Depends(get_current_user)):
    return _sample(str(user["user_id"]), project, data)


def _sample(user_id: str, project: str, data: SampleRequest | None = None):
    try:
        return copy_sample(user_id, project, data.approval) if data else preview_sample(user_id, project)
    except FileExistsError:
        raise HTTPException(409, "同名稿件已存在或预览已失效") from None
    except PermissionError:
        raise HTTPException(403, "请检查正文目录权限") from None
    except LookupError:
        raise HTTPException(404, "未找到项目") from None
    except (OSError, ValueError):
        raise HTTPException(500, "请检查内置示例与存储状态") from None


@router.get("/api/workspace-check/{project}", response_model=WorkspaceCheck)
def workspace_check(project: str, revision: str = Query(min_length=1, max_length=80),
                    user: dict = Depends(get_current_user)):
    try:
        return check_workspace(str(user["user_id"]), project, revision=revision)
    except (LookupError, ValueError, OSError):
        raise HTTPException(404, "工作区不可用") from None
