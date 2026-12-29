from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional
from contextlib import nullcontext
from pathlib import Path
import uuid
import os
import shutil
import re
from datetime import datetime, timezone

from core.auth import get_current_user
from core.compliance_features import is_force_public_share_review_effective
from core.models import UserInfoSession, ProjectVersion
from core.utils import SHARES_DIR, get_project_path, safe_join
from core.manuscript_lock import manuscript_lock
from story.image_permissions import CreditEdit, Edit, Inventory, ReviewConflict, review_images
from core.system_settings import get_disable_public_share
from story.public_share_review import (
    PublicShareReviewRejectedError,
    ensure_public_share_allowed, review_share_text,
)
from story.importer import import_project_stories_to_db
from story.runtime_response import source_problem
from story.scene_loader import RuntimeSourceError
from story.novel_plates import Plate, PlateError, PlateQuery, find_plates, snapshot_plates
from story.novel_parser import aggregate_novel
from story.presentation_manifest import (
    copy_presentation_snapshot,
    remove_presentation_snapshot,
    runtime_lock,
)

from story.version_restore import RuntimeRestore, RestoreConflict

version_router = APIRouter()


def _get_shares_dir() -> str:
    os.makedirs(SHARES_DIR, exist_ok=True)
    return SHARES_DIR


FORMAT_MARKER_RE = re.compile(r'^\[\[format:(script|novel)\]\]\n?', re.IGNORECASE)
DIRECTORY_MARKER_RE = re.compile(r'^\[\[directory:(full|progressive)\]\]\n?', re.IGNORECASE)
PREVIEW_VERSION_PREFIX = '__preview__'


def _normalize_content_format(value: Optional[str]) -> str:
    return 'novel' if str(value or '').strip().lower() == 'novel' else 'script'


def _encode_version_description(
    description: Optional[str],
    content_format: str,
    show_full_directory: bool = True,
) -> str:
    desc = str(description or '')
    stripped = FORMAT_MARKER_RE.sub('', desc)
    stripped = DIRECTORY_MARKER_RE.sub('', stripped).strip()
    directory_mode = 'full' if show_full_directory else 'progressive'
    return (
        f"[[format:{_normalize_content_format(content_format)}]]\n"
        f"[[directory:{directory_mode}]]\n"
        f"{stripped}"
    ).strip()


def _decode_version_description(description: Optional[str]) -> tuple[str, str]:
    raw = str(description or '')
    match = FORMAT_MARKER_RE.match(raw)
    content_format = _normalize_content_format(match.group(1) if match else 'script')
    clean_description = FORMAT_MARKER_RE.sub('', raw, count=1)
    clean_description = DIRECTORY_MARKER_RE.sub('', clean_description, count=1).strip()
    return clean_description, content_format


def _decode_version_show_full_directory(description: Optional[str]) -> bool:
    raw = FORMAT_MARKER_RE.sub('', str(description or ''), count=1)
    match = DIRECTORY_MARKER_RE.match(raw)
    return not match or match.group(1).lower() == 'full'


def _is_preview_version(version_name: Optional[str]) -> bool:
    return str(version_name or '').startswith(PREVIEW_VERSION_PREFIX)


def _build_preview_version_name() -> str:
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    return f'{PREVIEW_VERSION_PREFIX}{stamp}'


def _create_snapshot_for_format(user_id: str, project_name: str, content_format: str,
                                version_id: str, plates: list[Plate] | None = None):
    if content_format == 'novel':
        snapshot_path = os.path.join(_get_shares_dir(), f'ver_{version_id}.md')
        try:
            content = aggregate_novel(user_id, project_name, export_format='md')
            snapshot_plates(user_id, project_name, snapshot_path, content, plates or [])
            with open(snapshot_path, 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception:
            if os.path.exists(snapshot_path):
                try:
                    os.remove(snapshot_path)
                except OSError:
                    pass
            remove_presentation_snapshot(snapshot_path)
            raise
        return snapshot_path, None

    try:
        import_project_stories_to_db(user_id, project_name, reset=True)
    except RuntimeSourceError as exc:
        return None, source_problem(exc)

    project_path = get_project_path(user_id, project_name)
    db_path = os.path.join(project_path, 'stories.db')
    if not os.path.exists(db_path):
        return None, JSONResponse(status_code=404, content={'error': '项目数据库尚未生成'})

    snapshot_path = os.path.join(_get_shares_dir(), f'ver_{version_id}.db')
    try:
        with runtime_lock(project_path):
            shutil.copy2(db_path, snapshot_path)
            copy_presentation_snapshot(user_id, project_name, snapshot_path)
    except Exception:
        if os.path.exists(snapshot_path):
            try:
                os.remove(snapshot_path)
            except OSError:
                pass
        remove_presentation_snapshot(snapshot_path)
        raise
    return snapshot_path, None

class VersionCreate(BaseModel):
    versionName: str
    description: Optional[str] = ""
    contentFormat: Optional[str] = 'script'
    showFullDirectory: bool = True
    plates: list[Plate] = Field(default_factory=list, max_length=12)

class VersionUpdate(BaseModel):
    versionName: Optional[str] = None
    description: Optional[str] = None
    is_shared: Optional[bool] = None
    showFullDirectory: Optional[bool] = None


class VersionPreviewCreate(BaseModel):
    contentFormat: Optional[str] = 'script'

@version_router.get('/api/versions/{project_name}')
async def list_versions(project_name: str, user: dict = Depends(get_current_user)):
    """列出项目的所有版本"""
    user_id = str(user['user_id'])
    session = UserInfoSession()
    try:
        versions = session.query(ProjectVersion).filter_by(
            user_id=int(user_id),
            project_name=project_name
        ).order_by(ProjectVersion.created_at.desc()).all()

        visible_versions = [item for item in versions if not _is_preview_version(item.version_name)]
        
        return [
            {
                'id': item.id,
                'version_name': item.version_name,
                'description': _decode_version_description(item.description)[0],
                'content_format': _decode_version_description(item.description)[1],
                'show_full_directory': _decode_version_show_full_directory(item.description),
                'created_at': item.created_at.isoformat(),
                'is_shared': item.is_shared,
                'share_id': item.share_id
            }
            for item in visible_versions
        ]
    finally:
        session.close()


@version_router.post('/api/versions/{project_name}/plate-locations')
def plate_locations(project_name: str, query: PlateQuery, user: dict = Depends(get_current_user)):
    owner = str(user["user_id"])
    try:
        content = aggregate_novel(owner, project_name, export_format="md")
        return find_plates(owner, project_name, content, query)
    except (ValueError, OSError, LookupError):
        return JSONResponse(status_code=409, content={"error": "请重新核对正文与插图"})


@version_router.post('/api/versions/{project_name}')
def create_version(project_name: str, data: VersionCreate, user: dict = Depends(get_current_user)):
    """为当前项目创建一个新版本快照"""
    user_id = str(user['user_id'])
    try:
        version_id = str(uuid.uuid4())
        content_format = _normalize_content_format(data.contentFormat)

        if data.plates and content_format != "novel":
            return JSONResponse(status_code=422, content={"error": "只有小说版本可以附插页"})
        snapshot_path, error_response = _create_snapshot_for_format(user_id, project_name, content_format, version_id,
                                                                    data.plates)
        if error_response:
            return error_response

        # 3. 记录到数据库
        session = UserInfoSession()
        try:
            version = ProjectVersion(
                id=version_id,
                user_id=int(user_id),
                project_name=project_name,
                version_name=data.versionName,
                description=_encode_version_description(
                    data.description,
                    content_format,
                    data.showFullDirectory,
                ),
                snapshot_path=snapshot_path,
                is_shared=False
            )
            session.add(version)
            session.commit()
            return {'success': True, 'version_id': version_id}
        except Exception as exc:
            session.rollback()
            return JSONResponse(status_code=500, content={'error': str(exc)})
        finally:
            session.close()
    except PlateError:
        return JSONResponse(status_code=409, content={"error": "请核对插图与原句"})
    except Exception as exc:
        return JSONResponse(status_code=500, content={'error': f'创建版本失败: {exc}'})


@version_router.post('/api/versions/{project_name}/preview')
async def create_preview_version(project_name: str, data: VersionPreviewCreate, user: dict = Depends(get_current_user)):
    """创建仅用于试玩的临时快照，不进入版本列表。"""
    user_id = str(user['user_id'])
    try:
        version_id = str(uuid.uuid4())
        content_format = _normalize_content_format(data.contentFormat)
        snapshot_path, error_response = _create_snapshot_for_format(user_id, project_name, content_format, version_id)
        if error_response:
            return error_response

        session = UserInfoSession()
        try:
            version = ProjectVersion(
                id=version_id,
                user_id=int(user_id),
                project_name=project_name,
                version_name=_build_preview_version_name(),
                description=_encode_version_description('临时试玩快照', content_format),
                snapshot_path=snapshot_path,
                is_shared=False,
                share_id=None,
            )
            session.add(version)
            session.commit()
            return {'success': True, 'version_id': version_id}
        except Exception as exc:
            session.rollback()
            if snapshot_path and os.path.exists(snapshot_path):
                try:
                    os.remove(snapshot_path)
                except OSError:
                    pass
            remove_presentation_snapshot(snapshot_path)
            return JSONResponse(status_code=500, content={'error': str(exc)})
        finally:
            session.close()
    except Exception as exc:
        return JSONResponse(status_code=500, content={'error': f'创建试玩快照失败: {exc}'})


def _version_images(version_id: str, user: dict, response: Response, edit: Edit | CreditEdit | None = None):
    response.headers["Cache-Control"] = "private, no-store"
    with UserInfoSession() as session:
        version = session.query(ProjectVersion).filter_by(id=version_id, user_id=int(user["user_id"])).first()
        if not version or _is_preview_version(version.version_name):
            raise HTTPException(404, "版本不存在")
        snapshot = version.snapshot_path
    try:
        if not snapshot or os.path.abspath(snapshot) not in {
            safe_join(SHARES_DIR, f"ver_{version_id}.{ext}") for ext in ("md", "db")
        }:
            raise ValueError("版本路径不匹配")
        if isinstance(edit, CreditEdit) and edit.text:
            if get_disable_public_share():
                raise HTTPException(403, "管理员已禁用公开分享")
            # 先核对作者预览，再在锁外送审。落盘时按同一版本再次检查，拒绝审核期间的变更。
            inventory = review_images(snapshot)
            if inventory.revision != edit.revision or inventory.credit_text() != edit.text:
                raise ReviewConflict()
            if is_force_public_share_review_effective():
                try:
                    result = review_share_text(str(user["user_id"]), edit.text, "版本图片署名")
                except Exception as exc:
                    raise HTTPException(503, "署名审核暂不可用") from exc
                if result.decision != "PASS":
                    raise HTTPException(403, "署名未通过公开审核")
        return review_images(snapshot, edit)
    except ReviewConflict:
        raise HTTPException(409, "图片或记录已变化，请重新核对") from None
    except (OSError, ValueError, RecursionError):
        raise HTTPException(422, "无法核对版本图片或授权记录") from None


@version_router.get("/api/versions/{version_id}/images", response_model=Inventory)
def version_images(version_id: str, response: Response, user: dict = Depends(get_current_user)):
    return _version_images(version_id, user, response)


@version_router.get("/api/versions/{version_id}/images/summary")
def version_image_summary(version_id: str, response: Response, user: dict = Depends(get_current_user)):
    return _version_images(version_id, user, response).summary()


@version_router.put("/api/versions/{version_id}/images/credits", response_model=Inventory)
def set_version_credits(version_id: str, data: CreditEdit, response: Response, user: dict = Depends(get_current_user)):
    return _version_images(version_id, user, response, data)


@version_router.put("/api/versions/{version_id}/images", response_model=Inventory)
def record_version_images(version_id: str, data: Edit, response: Response, user: dict = Depends(get_current_user)):
    return _version_images(version_id, user, response, data)


@version_router.put('/api/versions/{version_id}')
async def update_version(version_id: str, data: VersionUpdate, user: dict = Depends(get_current_user)):
    """更新版本信息或分享状态"""
    user_id = str(user['user_id'])
    session = UserInfoSession()
    try:
        version = session.query(ProjectVersion).filter_by(id=version_id, user_id=int(user_id)).first()
        if not version:
            return JSONResponse(status_code=404, content={'error': '版本不存在'})
            
        if data.versionName is not None:
            version.version_name = data.versionName
        if data.description is not None:
            _, current_format = _decode_version_description(version.description)
            show_full_directory = _decode_version_show_full_directory(version.description)
            version.description = _encode_version_description(
                data.description,
                current_format,
                show_full_directory,
            )
        if data.showFullDirectory is not None:
            current_description, current_format = _decode_version_description(version.description)
            version.description = _encode_version_description(
                current_description,
                current_format,
                data.showFullDirectory,
            )
        if data.is_shared is not None:
            if data.is_shared and get_disable_public_share():
                return JSONResponse(status_code=403, content={'error': '管理员已禁用公开分享'})
            if data.is_shared and not version.is_shared and is_force_public_share_review_effective():
                try:
                    content_format = _decode_version_description(version.description)[1]
                    ensure_public_share_allowed(user_id, version.project_name, content_format)
                except PublicShareReviewRejectedError as exc:
                    return JSONResponse(
                        status_code=403,
                        content={
                            'error': f'公开前审核未通过：{exc.result.reason}',
                            'review': {
                                'decision': exc.result.decision,
                                'reason': exc.result.reason,
                                'risk_tags': exc.result.risk_tags,
                                'evidence': exc.result.evidence,
                                'rejected_chunk_index': exc.result.rejected_chunk_index,
                                'total_chunks': exc.result.total_chunks,
                            },
                        },
                    )
                except RuntimeSourceError as exc:
                    return source_problem(exc)
                except Exception as exc:
                    return JSONResponse(status_code=503, content={'error': f'公开前审核失败：{exc}'})
            version.is_shared = data.is_shared
            if version.is_shared and not version.share_id:
                version.share_id = str(uuid.uuid4())
        
        session.commit()
        return {'success': True, 'share_id': version.share_id}
    except Exception as exc:
        session.rollback()
        return JSONResponse(status_code=500, content={'error': str(exc)})
    finally:
        session.close()


@version_router.delete('/api/versions/{version_id}')
async def delete_version(version_id: str, user: dict = Depends(get_current_user)):
    """删除版本及其快照文件"""
    user_id = str(user['user_id'])
    session = UserInfoSession()
    try:
        version = session.query(ProjectVersion).filter_by(id=version_id, user_id=int(user_id)).first()
        if not version:
            return JSONResponse(status_code=404, content={'error': '版本不存在'})
            
        snapshot_path = version.snapshot_path
        with manuscript_lock(snapshot_path, "review") if snapshot_path and Path(snapshot_path).parent.is_dir() else nullcontext():
            session.delete(version)
            session.commit()
            if snapshot_path and os.path.exists(snapshot_path):
                try:
                    os.remove(snapshot_path)
                except OSError:
                    pass
            remove_presentation_snapshot(snapshot_path)
        return {'success': True}
    except Exception as exc:
        session.rollback()
        return JSONResponse(status_code=500, content={'error': str(exc)})
    finally:
        session.close()


class RestoreRequest(BaseModel):
    token: str


def _restore_response(action):
    try:
        return action()
    except RestoreConflict as exc:
        return JSONResponse(status_code=409, content={"error": str(exc)})
    except LookupError:
        return JSONResponse(status_code=404, content={"error": "项目或版本不存在"})
    except (OSError, ValueError, RuntimeError):
        return JSONResponse(status_code=500, content={"error": "操作失败，请检查快照、运行库与恢复点"})


def _restore_owned_version(version_id: str, user_id: str, data: RestoreRequest | None):
    session = UserInfoSession()
    try:
        version = session.query(ProjectVersion).filter_by(id=version_id, user_id=int(user_id)).first()
        if not version:
            raise LookupError
        if _decode_version_description(version.description)[1] == 'novel':
            return JSONResponse(status_code=400, content={"error": "小说快照不包含剧情运行库"})
        if not version.snapshot_path:
            raise LookupError
        project, snapshot = version.project_name, Path(version.snapshot_path)
    finally:
        session.close()
    service = RuntimeRestore(user_id, project)
    if data is None:
        return service.preview(snapshot, version_id)
    return service.apply(snapshot, version_id, data.token)


@version_router.get('/api/versions/{version_id}/restore-plan')
def preview_restore(version_id: str, user: dict = Depends(get_current_user)):
    return _restore_response(lambda: _restore_owned_version(version_id, str(user['user_id']), None))


@version_router.post('/api/versions/{version_id}/restore')
def restore_version(version_id: str, data: RestoreRequest, user: dict = Depends(get_current_user)):
    return _restore_response(lambda: _restore_owned_version(version_id, str(user['user_id']), data))


@version_router.get('/api/versions/{project_name}/restore-point')
def restore_point(project_name: str, user: dict = Depends(get_current_user)):
    return _restore_response(lambda: RuntimeRestore(str(user['user_id']), project_name).point())


@version_router.post('/api/versions/{project_name}/restore-point/{operation}/undo')
def undo_restore(project_name: str, operation: str, user: dict = Depends(get_current_user)):
    return _restore_response(lambda: RuntimeRestore(str(user['user_id']), project_name).undo(operation))


@version_router.get('/api/versions/{version_id}/download')
async def download_version_snapshot(version_id: str, user: dict = Depends(get_current_user)):
    from fastapi.responses import FileResponse

    user_id = str(user['user_id'])
    session = UserInfoSession()
    try:
        version = session.query(ProjectVersion).filter_by(id=version_id, user_id=int(user_id)).first()
        if not version:
            return JSONResponse(status_code=404, content={'error': '版本不存在'})

        if not version.snapshot_path or not os.path.exists(version.snapshot_path):
            return JSONResponse(status_code=404, content={'error': '版本快照不存在'})

        _, content_format = _decode_version_description(version.description)
        safe_name = version.version_name.replace('/', '_').replace('\\', '_')
        if content_format == 'novel':
            return FileResponse(
                path=version.snapshot_path,
                media_type='text/markdown',
                filename=f'{safe_name}.md',
            )

        return FileResponse(
            path=version.snapshot_path,
            media_type='application/x-sqlite3',
            filename=f'{safe_name}.db',
        )
    finally:
        session.close()
