"""仅限已登录作者向自己的项目导入稿件。"""
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from fastapi import APIRouter, Body, Response, Depends, Form, HTTPException, Query, UploadFile

from core.auth import get_current_user
from story.idea_drafts import IdeaBook, IdeaDraft, IdeaWrite, read_ideas, save_idea
from story.game_package import GamePackage, PackageError, PackageReceipt, compile_package
from story.workspace_check import WorkspaceCheck, check_workspace
from story.sample import SamplePreview, SampleRequest, copy_sample, preview_sample
from story.novel_excerpts import Excerpt, Excerpts, ExcerptRequest, SourceCheck, check_sources, read_excerpts, save_excerpt
from story.novel_notes import Note, Notebook, NoteConflict, NoteWrite, read_notes, save_note
from story.novel_archive import ArchiveConflict, create_archive
from story.novel_restore import RestorePreview, restore_archive
from story.manuscript import MAX_BYTES, Layout, Preview, RecutPlan, import_manuscript
from story.novel_recut import recut
from story.arc_recut import ArcCutPlan, CutReport, SceneSpan, assemble, download_arc_cut, scene_spans
from story.passage import PassageQuery, PassageLocation, locate_passage

router = APIRouter()


class GamePreview(BaseModel):
    package: GamePackage
    receipt: PackageReceipt


@router.post("/api/manuscript/game-package", response_model=GamePreview)
def preview_game_package(response: Response, source: str = Body(embed=True, min_length=1, max_length=65536),
                         user: dict = Depends(get_current_user)):
    """只编译作者显式提交的 ARC 文本，不读取项目或写入服务器文件。"""
    response.headers["Cache-Control"] = "private, no-store"
    try:
        package, receipt = compile_package(source)
    except (PackageError, RecursionError):
        raise HTTPException(422, "无法编译这份剧本，请检查内容和分支层级") from None
    return GamePreview(package=package, receipt=receipt)


@router.post("/api/manuscript/{project}/passage", response_model=PassageLocation)
def passage(project: str, data: PassageQuery, user: dict = Depends(get_current_user)):
    try:
        return locate_passage(str(user["user_id"]), project, **data.model_dump())
    except (LookupError, OSError) as exc:
        raise HTTPException(404, "找不到原稿") from exc
    except ValueError as exc:
        raise HTTPException(422, "请核对原稿身份和选段范围") from exc


@router.get("/api/manuscript/{project}/arc-scenes/{unit_id}", response_model=list[SceneSpan])
def available_scenes(project: str, unit_id: str, response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return scene_spans(str(user["user_id"]), project, unit_id)
    except (LookupError, OSError):
        raise HTTPException(404, "原稿不可用") from None
    except ValueError:
        raise HTTPException(422, "请先检查剧本结构") from None


@router.post("/api/manuscript/{project}/arc-recut", response_model=CutReport)
def recut_scenes(project: str, plan: ArcCutPlan, response: Response, digest: str | None = Query(None),
                 user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        owner = str(user["user_id"])
        if digest is None:
            return assemble(owner, project, plan)[0]
        return Response(download_arc_cut(owner, project, plan, digest), media_type="application/zip",
                        headers={"Cache-Control": "private, no-store",
                                 "Content-Disposition": "attachment; filename=story.zip"})
    except LookupError:
        raise HTTPException(409, "原稿或预览已变化") from None
    except (ValueError, OSError):
        raise HTTPException(422, "请检查所选场景、原稿结构和容量") from None


@router.post("/api/manuscript/{project}/recut", response_model=Preview)
def recut_chapters(project: str, plan: RecutPlan, response: Response, approval: str | None = Body(None),
                   user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return recut(str(user["user_id"]), project, plan, approval)
    except (FileExistsError, LookupError):
        raise HTTPException(409, "章节已变化或该编排已存在，请刷新预览") from None
    except ValueError:
        raise HTTPException(422, "请检查所选章节、容量和分章位置") from None
    except OSError:
        raise HTTPException(500, "重编失败，请检查存储空间与权限") from None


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


@router.post("/api/manuscript/{project}/restore", response_model=RestorePreview)
def restore(project: str, file: UploadFile, response: Response, approval: str | None = Form(None),
            user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return restore_archive(str(user["user_id"]), project, file.file, approval)
    except (LookupError, FileExistsError):
        raise HTTPException(409, "预览已变化或该存档已经恢复") from None
    except (ValueError, RecursionError):
        raise HTTPException(422, "请检查存档完整性、章节容量和项目类型") from None
    except OSError:
        raise HTTPException(500, "未能恢复新卷，请检查存储空间和权限") from None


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


@router.get("/api/manuscript/{project}/notes", response_model=Notebook)
def notes(project: str, response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return read_notes(str(user["user_id"]), project)
    except (ValueError, LookupError):
        raise HTTPException(404, "未找到项目") from None
    except OSError:
        raise HTTPException(500, "读取批注失败") from None


@router.put("/api/manuscript/{project}/notes/{key}", response_model=Note)
def put_note(project: str, key: UUID, data: NoteWrite, user: dict = Depends(get_current_user)):
    try:
        return save_note(str(user["user_id"]), project, key, data)
    except NoteConflict:
        raise HTTPException(409, "正文或批注有更新，请重新核对") from None
    except LookupError:
        raise HTTPException(404, "项目或章节不存在") from None
    except ValueError:
        raise HTTPException(422, "请核对定位及批注数量") from None
    except OSError:
        raise HTTPException(500, "保存批注失败") from None


@router.get("/api/manuscript/{project}/ideas", response_model=IdeaBook)
def ideas(project: str, response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return read_ideas(str(user["user_id"]), project)
    except (ValueError, LookupError):
        raise HTTPException(404, "找不到项目") from None
    except OSError:
        raise HTTPException(500, "读取试演草稿失败") from None


@router.put("/api/manuscript/{project}/ideas/{key}", response_model=IdeaDraft)
def put_idea(project: str, key: UUID, data: IdeaWrite, response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return save_idea(str(user["user_id"]), project, key, data)
    except NoteConflict:
        raise HTTPException(409, "试演草稿已更新") from None
    except LookupError:
        raise HTTPException(404, "找不到项目") from None
    except ValueError:
        raise HTTPException(422, "请检查试演内容与草稿数量") from None
    except OSError:
        raise HTTPException(500, "保存试演草稿失败") from None


@router.get("/api/manuscript/{project}/excerpts", response_model=Excerpts)
def excerpts(project: str, response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return read_excerpts(str(user["user_id"]), project)
    except (ValueError, LookupError):
        raise HTTPException(404, "未找到项目") from None
    except OSError:
        raise HTTPException(500, "读取选段草稿失败") from None


@router.get("/api/manuscript/{project}/excerpts/{key}/sources", response_model=list[SourceCheck])
def excerpt_sources(project: str, key: UUID, version: int, response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return check_sources(str(user["user_id"]), project, key, version)
    except NoteConflict:
        raise HTTPException(409, "草稿已更新，请重新打开") from None
    except (LookupError, ValueError):
        raise HTTPException(404, "未找到草稿") from None
    except OSError:
        raise HTTPException(500, "核对出处失败") from None


@router.put("/api/manuscript/{project}/excerpts/{key}", response_model=Excerpt)
def put_excerpt(project: str, key: UUID, data: ExcerptRequest, user: dict = Depends(get_current_user)):
    try:
        return save_excerpt(str(user["user_id"]), project, key, data)
    except NoteConflict:
        raise HTTPException(409, "原稿或改编有更新，请重新核对") from None
    except LookupError:
        raise HTTPException(404, "项目或章节不存在") from None
    except ValueError:
        raise HTTPException(422, "请核对选段及草稿数量") from None
    except OSError:
        raise HTTPException(500, "保存选段草稿失败") from None
