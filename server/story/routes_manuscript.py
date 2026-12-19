"""仅限已登录作者导入到自己的小说项目。"""
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile

from core.auth import get_current_user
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
