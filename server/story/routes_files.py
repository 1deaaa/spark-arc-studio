from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from typing import List, Optional, Any, Literal
import os
import json
import shutil
from urllib.parse import quote

from core.auth import get_current_user, get_optional_user
from core.request_context import normalize_project_name
from core.utils import (
    ensure_project_stories_directory,
    get_project_stories_path,
    get_project_path,
    safe_join,
    UnsafePathError,
)
from core.manuscript_identity import ManuscriptIdentities
from core.text_revision import RevisionConflict, commit_text, read_manuscript_snapshot, read_text_snapshot, read_text_source
from story.change_impact import merge_dialogues, preserve_dialogue_layout
from story.rename_service import RenameRequest, folder_revision, rename_story
from story.rename_recovery import RecoveryConflict, pending_rename, recover_rename
from story.arc_references import ReferenceInput, ReferencePage, scene_references
from story.arc_objects import enable_objects, preview_objects
from story.presentation_audit import ImageReferenceInput, ImageReferencePage, image_references
from story.work_search import SearchInput, SearchPage, search_manuscripts
from story.arc_replay import Recording, ReplayReport, replay_manuscript
from story.arc_compatibility import editor_fields, editor_projection, editor_warnings, first_arc_issue, restore_directives
from story.arc_parser import serialize_to_arc
from story.reading_order import ReadingOrder
from story.file_naming import (
    resolve_manuscript,
    StoryRenameConflictError,
    build_display_story_path,
    build_story_filename,
    set_story_order,
    next_story_order,
    parse_story_filename,
    rebuild_story_filename,
    resolve_story_file_path,
    sanitize_story_display_name,
    story_sort_key,
    strip_story_filename_meta,
)
from story.importer import import_project_stories_to_db
from story.runtime_response import source_problem
from story.scene_loader import RuntimeSourceError
from story.novel_parser import aggregate_novel, get_novel_chapter_list
from story.novel_submission_export import (
    NovelSubmissionExportError,
    generate_novel_submission_zip,
)

files_router = APIRouter()


def _recovery_required(stories_path: str) -> JSONResponse | None:
    if not os.path.isdir(stories_path):
        return None
    try:
        recovery = pending_rename(stories_path)
    except (RecoveryConflict, OSError, ValueError):
        return JSONResponse(status_code=503, content={"error": "rename_unavailable"})
    if recovery:
        return JSONResponse(status_code=409, content={"error": "rename_pending", "recovery": recovery})
    return None


def _split_story_filename(item: str) -> Optional[tuple[str, str]]:
    """返回故事文件的显示名与格式，仅识别 .arc / .md。"""
    parsed = parse_story_filename(item)
    if not parsed:
        return None
    return parsed['display_name'], parsed['format']


def _resolve_story_file_path(stories_path: str, path: str) -> tuple[Optional[str], Optional[str]]:
    """根据路径解析真实故事文件，兼容 .arc / .md。"""
    resolved_path, file_format, _ = resolve_story_file_path(stories_path, path)
    return resolved_path, file_format


def _record_story_memory_after_story_save(
    *,
    user_id: str,
    project_name: str,
    stories_path: str,
    file_path: str,
    content: str,
    file_format: str,
) -> Any:
    """显式手动吸收入口：普通保存接口默认不调用。"""
    from agents.story_memory import enqueue_story_content_memory_write

    return enqueue_story_content_memory_write(
        user_id=user_id,
        project_name=project_name,
        stories_path=stories_path,
        file_path=file_path,
        content=content,
        file_format=file_format,
        label="手动保存显式吸收",
    )


class FileOperation(BaseModel):
    projectName: str
    path: str
    type: Optional[str] = None
    sourcePath: Optional[str] = None
    targetPath: Optional[str] = None
    oldPath: Optional[str] = None
    newPath: Optional[str] = None

class StoryData(BaseModel):
    projectName: str
    filename: str
    data: Any
    expectedRevision: str | None = None
    preserveDialogueLayout: bool = False

class StoryMemoryAbsorbData(BaseModel):
    projectName: str
    filename: str
    expectedRevision: str | None = None

class SaveOrder(BaseModel):
    projectName: str
    dirPath: str = ""
    order: List[str]

class ExportRequest(BaseModel):
    projectName: str
    reset: bool = True

@files_router.get('/api/story-files/{project_name}')
async def get_story_files(
    project_name: str,
    format: Optional[str] = Query(None),
    user: Optional[dict] = Depends(get_optional_user),
):
    """返回用户项目 stories 目录下的文件树结构"""
    try:
        if not user:
            return []
        user_id = str(user['user_id'])
        stories_path = ensure_project_stories_directory(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked

        try:
            reading_order = ReadingOrder(user_id, project_name)
        except (OSError, ValueError):
            return JSONResponse(status_code=503, content={"error": "order_unavailable"})
        identities = ManuscriptIdentities(user_id, project_name)
        normalized_filter = (format or '').strip().lower()
        if normalized_filter not in {'arc', 'novel'}:
            normalized_filter = ''

        def scan_directory(path, relative_path=''):
            folders = []
            files = []
            if not os.path.exists(path):
                return []

            for item in os.listdir(path):
                if item.startswith('.'):
                    continue
                try:
                    item_path = safe_join(stories_path, os.path.join(relative_path, item))
                except UnsafePathError:
                    continue
                if os.path.isdir(item_path):
                    rel_dir = os.path.join(relative_path, item) if relative_path else item
                    web_dir = rel_dir.replace(os.sep, '/')
                    children = scan_directory(item_path, rel_dir)
                    folders.append({
                        'name': item,
                        'type': 'folder',
                        'path': web_dir,
                        'revision': folder_revision(item_path),
                        'children': children,
                    })
                elif os.path.isfile(item_path):
                    parsed = parse_story_filename(item)
                    if not parsed:
                        continue
                    name = parsed['display_name']
                    file_type = parsed['format']
                    if normalized_filter and file_type != normalized_filter:
                        continue
                    web_path = build_display_story_path(relative_path, item)
                    scene_count = 0
                    if file_type == 'arc':
                        try:
                            with open(item_path, 'r', encoding='utf-8') as f:
                                content = f.read()
                                scene_count = len([line for line in content.split('\n') if line.strip().startswith('# ')])
                        except Exception:
                            scene_count = 0
                    files.append({
                        'name': name,
                        'type': 'story',
                        'path': web_path,
                        'unit_id': identities.identify(os.stat(item_path)),
                        'sceneCount': scene_count,
                        'format': file_type,
                        'filename': strip_story_filename_meta(item),
                        'meta': parsed['meta'],
                        'sortKey': story_sort_key(os.path.join(relative_path, item) if relative_path else item),
                    })

            parent = relative_path.replace(os.sep, '/')
            folders_sorted = sorted(folders, key=lambda item: reading_order.folder(parent, item['name']))
            files_sorted = sorted(files, key=lambda entry: entry.get('sortKey') or story_sort_key(entry.get('filename', '')))
            return folders_sorted + files_sorted

        files = scan_directory(stories_path)
        identities.verify_current()
        return files
    except (LookupError, OSError, ValueError):
        return JSONResponse(status_code=503, content={"error": "tree_unavailable"})
    except Exception as exc:
        print(f"Failed to get JSON file list: {exc}")
        return []


@files_router.post("/api/story-files/{project_name}/recover/{receipt}")
def recover_story_paths(project_name: str, receipt: str, user: dict = Depends(get_current_user)):
    try:
        result = recover_rename(str(user["user_id"]), project_name, receipt)
        return {"success": True, "result": result}
    except (ValueError, RecoveryConflict, FileNotFoundError):
        return JSONResponse(status_code=409, content={"error": "rename_conflict"})
    except OSError:
        return JSONResponse(status_code=503, content={"error": "rename_unavailable"})


@files_router.post("/api/story-images/{project_name}", response_model=ImageReferencePage)
def saved_image_references(project_name: str, data: ImageReferenceInput, user: dict = Depends(get_current_user)):
    try:
        return image_references(str(user["user_id"]), project_name, **data.model_dump())
    except (LookupError, OSError):
        return JSONResponse(status_code=404, content={"error": "稿件或素材不可用"})
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "请核对项目和素材清单"})


@files_router.post("/api/story-references/{project_name}", response_model=ReferencePage)
def saved_references(project_name: str, data: ReferenceInput, user: dict = Depends(get_current_user)):
    try:
        return scene_references(str(user["user_id"]), project_name, **data.model_dump())
    except (LookupError, OSError):
        return JSONResponse(status_code=404, content={"error": "稿件不可用"})
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "请检查场景名和项目名称"})


class EnableReferences(BaseModel, extra="forbid"):
    unit_id: str = Field(pattern="^[a-f0-9]{64}$")
    revision: str = Field(pattern="^[a-f0-9]{64}$")


@files_router.get("/api/story-objects/{project_name}/{path:path}")
def story_objects(project_name: str, path: str, offset: int = Query(0, ge=0), user: dict = Depends(get_current_user)):
    try:
        return preview_objects(str(user["user_id"]), project_name, path=path, unit_id=None,
                               offset=offset, limit=50, exact=False)
    except (ValueError, LookupError, OSError):
        return JSONResponse(status_code=400, content={"error": "objects_unavailable"})


@files_router.post("/api/story-objects/{project_name}/{path:path}")
def add_story_objects(project_name: str, path: str, data: EnableReferences, user: dict = Depends(get_current_user)):
    try:
        owner = str(user["user_id"])
        if blocked := _recovery_required(get_project_stories_path(owner, project_name)):
            return blocked
        return {"revision": enable_objects(owner, project_name, path, data.unit_id, data.revision)}
    except (RevisionConflict, LookupError):
        return JSONResponse(status_code=409, content={"error": "objects_stale"})
    except ValueError:
        return JSONResponse(status_code=422, content={"error": "objects_invalid"})
    except OSError:
        return JSONResponse(status_code=500, content={"error": "objects_unsaved"})


@files_router.post("/api/story-search/{project_name}", response_model=SearchPage)
def search_story(project_name: str, data: SearchInput, user: dict = Depends(get_current_user)):
    try:
        return search_manuscripts(str(user["user_id"]), project_name, **data.model_dump())
    except (LookupError, OSError):
        return JSONResponse(status_code=404, content={"error": "稿件不可用"})
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "请检查检索词和项目名称"})


@files_router.post("/api/story-replay/{project_name}/{path:path}", response_model=ReplayReport)
def diagnose_route(project_name: str, path: str, recording: Recording,
                   offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                   user: dict = Depends(get_current_user)):
    try:
        return replay_manuscript(str(user["user_id"]), project_name, path=path, input=recording.model_dump(),
                                 offset=offset, limit=limit, exact=False)
    except (LookupError, OSError):
        return JSONResponse(status_code=404, content={"error": "稿件不可用"})
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "请检查稿件和路线记录"})


@files_router.get('/api/file-content/{project_name}/{path:path}')
async def get_file_content(project_name: str, path: str, user: Optional[dict] = Depends(get_optional_user),
                           revision_only: bool = False):
    """获取故事文件内容，兼容 .arc 与 .md。"""
    try:
        if not user:
            return JSONResponse(status_code=401, content={"error": "需要登录"})
        user_id = str(user['user_id'])
        stories_path = get_project_stories_path(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked

        safe_join(stories_path, path)
        resolved_path, file_format = _resolve_story_file_path(stories_path, path)
        if resolved_path:
            snapshot, unit_id = read_manuscript_snapshot(user_id, project_name, resolved_path)
            if revision_only:
                return JSONResponse({"revision": snapshot.revision}, headers={"Cache-Control": "private, no-store"})
            rel_dir = os.path.dirname(os.path.relpath(resolved_path, stories_path))
            return {
                "content": snapshot.content,
                "unit_id": unit_id,
                "revision": snapshot.revision,
                **(editor_fields(snapshot.content) if file_format == "arc" else {"edit_issue": None}),
                "format": file_format,
                "path": build_display_story_path('' if rel_dir == '.' else rel_dir, os.path.basename(resolved_path)),
            }

        return JSONResponse(status_code=404, content={"error": "文件不存在"})
    except StoryRenameConflictError:
        return JSONResponse(status_code=400, content={"error": "无效的故事路径"})
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    except (LookupError, ValueError):
        return JSONResponse(status_code=503, content={"error": "manuscript_unavailable"})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": f"读取文件失败: {exc}"})


class DialogueMergeRequest(BaseModel):
    projectName: str
    filename: str
    expectedRevision: str = Field(min_length=1)
    base: str = Field(max_length=2097152)
    draft: str = Field(max_length=2097152)
    decisions: dict[str, Literal["draft", "current"]] | None = None


@files_router.post('/api/story-dialogue-merge')
async def merge_story_dialogue(data: DialogueMergeRequest, user: dict = Depends(get_current_user)):
    """省略决策时只预览。提交必须再次提供同一版号和每个冲突位置的选择。"""
    try:
        owner = str(user["user_id"])
        project = normalize_project_name(data.projectName)
        if blocked := _recovery_required(get_project_stories_path(owner, project)):
            return blocked
        path = resolve_manuscript(owner, project, data.filename)
        if not path.lower().endswith(".arc"):
            raise ValueError("需要 ARC")
        current, source = read_text_source(path)
        if current.revision != data.expectedRevision:
            raise RevisionConflict(current)
        rows, result = merge_dialogues(source, data.base, data.draft, data.decisions)
        if data.decisions is None:
            return {"rows": rows}
        saved = commit_text(path, result, expected=current.revision)
        return {**vars(saved), **editor_fields(saved.content)}
    except RevisionConflict:
        return JSONResponse(status_code=409, content={"code": "revision_conflict"})
    except (ValueError, RecursionError, UnsafePathError):
        return JSONResponse(status_code=422, content={"code": "arc_merge"})
    except (LookupError, OSError):
        return JSONResponse(status_code=409, content={"code": "manuscript_unavailable"})


@files_router.post('/api/save-story')
async def save_story(data: StoryData, user: dict = Depends(get_current_user)):
    """保存 stories 目录下的故事文件，兼容 .arc 与 .md。"""
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        filename = data.filename
        story_data = data.data

        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少项目名称"})
        if not filename:
            return JSONResponse(status_code=400, content={"success": False, "message": "文件名不能为空"})

        stories_path = (get_project_stories_path(user_id, project_name) if data.expectedRevision
                        else ensure_project_stories_directory(user_id, project_name))
        if blocked := _recovery_required(stories_path):
            return blocked

        safe_join(stories_path, filename)
        normalized_filename = str(filename).replace('\\', '/')
        file_ext = os.path.splitext(normalized_filename)[1].lower()
        if file_ext not in {'.arc', '.md'}:
            normalized_filename += '.arc'
            file_ext = '.arc'

        resolved_existing_path, _, _ = resolve_story_file_path(stories_path, normalized_filename)
        if resolved_existing_path:
            file_path = resolved_existing_path
        else:
            rel_dir = os.path.dirname(normalized_filename)
            display_name = sanitize_story_display_name(os.path.splitext(os.path.basename(normalized_filename))[0])
            file_path = os.path.join(
                stories_path,
                rel_dir,
                build_story_filename(
                    display_name,
                    file_format='novel' if file_ext == '.md' else 'arc',
                    order=next_story_order(stories_path, rel_dir),
                    free=True,
                ),
            )
        safe_join(stories_path, os.path.relpath(file_path, stories_path))

        if file_ext == '.md':
            content = story_data if isinstance(story_data, str) else str(story_data or '')
        else:
            # 确保数据以 ARC 文本格式保存
            if isinstance(story_data, (list, dict)):
                # 如果是结构化数据，序列化为 ARC 格式
                if isinstance(story_data, dict):
                    story_data = [story_data]
                try:
                    from story.project_files import load_character_id_name_map

                    chr_map = {
                        int(cid): name
                        for cid, name in load_character_id_name_map(user_id, project_name).items()
                        if str(cid).lstrip("-").isdigit()
                    }
                except Exception:
                    chr_map = {}
                content = serialize_to_arc(story_data, chr_map=chr_map)
            else:
                # 已经是字符串
                content = str(story_data)
            
        expected = data.expectedRevision
        submitted = content
        skipped = []
        if file_ext == ".arc" and resolved_existing_path:
            original, source = read_text_source(file_path)
            if expected is not None and expected != original.revision:
                raise RevisionConflict(original)
            issue = first_arc_issue(original.content)
            if issue and content == original.content:
                return {"success": True, "message": "原稿未变化", "revision": original.revision}
            if issue and data.preserveDialogueLayout and expected and isinstance(story_data, str):
                projected, skipped = editor_projection(source)
                if skipped and not first_arc_issue(projected):
                    content = preserve_dialogue_layout(projected, content)
                    issue = None
                else:
                    skipped = []
            if issue:
                return JSONResponse(status_code=422, content={
                    "success": False, "code": "arc_layout_required", "edit_issue": issue.model_dump(),
                    "message": f"第 {issue.line} 行含无法安全回写的指令，已保留原稿",
                })
            if not skipped and data.preserveDialogueLayout and expected and isinstance(story_data, str):
                content = preserve_dialogue_layout(source, content)
        if file_ext == ".arc" and "@ref" in content and (issue := first_arc_issue(content)):
            return JSONResponse(status_code=422, content={
                "success": False, "code": "arc_invalid", "edit_issue": issue.model_dump(),
                "message": f"请检查第 {issue.line} 行的剧本结构和标识，原稿未修改",
            })
        if skipped:
            content_before_restore = content
            content = restore_directives(source, projected, content, skipped)
            check, preserved = editor_projection(content)
            if check != content_before_restore or len(preserved) != len(skipped):
                return JSONResponse(status_code=422, content={"success": False, "code": "arc_merge",
                                                             "message": "指令位置有歧义，原稿未修改"})
        saved = commit_text(file_path, content, expected=expected)
        result = {"success": True, "message": "保存成功", "revision": saved.revision}
        if skipped:
            result["edit_issues"] = editor_warnings(saved.content, preserved)
        if content != submitted:
            result["savedContent"] = saved.content
        return result
    except StoryRenameConflictError:
        return JSONResponse(status_code=400, content={"success": False, "message": "无效的故事路径"})
    except RevisionConflict as exc:
        current = vars(exc.current).copy() if exc.current else None
        if current and file_ext == ".arc":
            # 正常原稿沿用旧版冲突响应，存在兼容性问题时才附加编辑视图和提示。
            metadata = editor_fields(current["content"])
            if metadata["edit_issue"] is not None:
                current.update(metadata)
        return JSONResponse(status_code=409, content={
            "success": False, "code": "revision_conflict", "message": str(exc),
            "current": current,
        })
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"保存失败: {exc}"})


@files_router.post('/api/story-memory/absorb-story')
async def absorb_story_memory(data: StoryMemoryAbsorbData, user: dict = Depends(get_current_user)):
    """显式把指定故事文件提交到 StoryMemory 后台吸收队列。"""
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        filename = str(data.filename or '').replace('\\', '/')

        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少项目名称"})
        if not filename:
            return JSONResponse(status_code=400, content={"success": False, "message": "文件名不能为空"})

        stories_path = ensure_project_stories_directory(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked
        file_path, file_format = _resolve_story_file_path(stories_path, filename)
        if not file_path or not file_format:
            return JSONResponse(status_code=404, content={"success": False, "message": "文件不存在"})

        snapshot = read_text_snapshot(file_path)
        if data.expectedRevision is not None and data.expectedRevision != snapshot.revision:
            return JSONResponse(status_code=409, content={
                "success": False, "code": "revision_conflict", "message": "稿件已变化，请核对后再更新记忆",
            })
        future = _record_story_memory_after_story_save(
            user_id=user_id,
            project_name=project_name,
            stories_path=stories_path,
            file_path=file_path,
            content=snapshot.content,
            file_format=file_format,
        )
        if future is None or (future.done() and (future.cancelled() or future.exception() is not None)):
            return JSONResponse(status_code=503, content={
                "success": False, "queued": False, "message": "故事记忆任务未能入队",
            })
        return {
            "success": True,
            "queued": True,
            "revision": snapshot.revision,
            "message": "已提交记忆吸收任务",
        }
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except (LookupError, ValueError, FileNotFoundError):
        return JSONResponse(status_code=409, content={
            "success": False, "queued": False, "code": "revision_conflict", "message": "请重新读取稿件后再更新记忆",
        })
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"提交记忆吸收失败: {exc}"})


@files_router.get('/api/story-memory/{project_name}/state')
async def get_story_memory_state(project_name: str, user: dict = Depends(get_current_user)):
    """返回项目 StoryMemory 的有界只读总览，供写作界面状态面板使用。"""
    try:
        user_id = str(user['user_id'])
        normalized = normalize_project_name(project_name)
        if not normalized:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少项目名称"})

        from agents.story_memory import StoryMemoryFacade

        overview = StoryMemoryFacade(user_id, normalized).compose_state_overview()
        return {"success": True, "state": overview}
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"获取故事记忆失败: {exc}"})


@files_router.post('/api/file-operations/create')
async def create_file_or_folder(data: FileOperation, user: dict = Depends(get_current_user)):
    """创建文件或文件夹"""
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少项目名称"})

        stories_path = ensure_project_stories_directory(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked
        file_type = data.type
        normalized_path = str(data.path or '').replace('\\', '/')
        file_path = safe_join(stories_path, normalized_path)

        if file_type == 'folder':
            if os.path.exists(file_path):
                return JSONResponse(status_code=409, content={"success": False, "message": f"分卷 '{os.path.basename(file_path)}' 已存在"})
            os.makedirs(file_path, exist_ok=True)
        else:
            file_ext = os.path.splitext(file_path)[1].lower()
            if file_ext not in {'.arc', '.txt', '.md'}:
                file_ext = '.arc'
                file_path += '.arc'
            if file_ext in {'.arc', '.md'}:
                rel_dir = os.path.dirname(normalized_path)
                display_name = sanitize_story_display_name(os.path.splitext(os.path.basename(normalized_path))[0])
                file_path = os.path.join(
                    stories_path,
                    rel_dir,
                    build_story_filename(
                        display_name,
                        file_format='novel' if file_ext == '.md' else 'arc',
                        order=next_story_order(stories_path, rel_dir),
                        free=True,
                    ),
                )
            safe_join(stories_path, os.path.relpath(file_path, stories_path))
            if os.path.exists(file_path):
                return JSONResponse(status_code=409, content={"success": False, "message": f"文件 '{os.path.basename(file_path)}' 已存在"})
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            if file_path.endswith('.arc'):
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("# 新场景\n\n[旁白]\n在这里开始你的创作...")
            elif file_path.endswith('.md'):
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("# 新章节\n\n在这里开始你的小说创作……")
            elif file_path.endswith('.txt'):
                with open(file_path, 'w', encoding='utf-8') as f:
                    pass

        return {"success": True, "message": "创建成功"}
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"创建失败: {exc}"})


@files_router.post('/api/file-operations/delete')
async def delete_file_or_folder(data: FileOperation, user: dict = Depends(get_current_user)):
    """删除文件或文件夹"""
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少项目名称"})

        stories_path = ensure_project_stories_directory(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked
        normalized_path = str(data.path or '').replace('\\', '/')
        file_path = safe_join(stories_path, normalized_path)
        if os.path.isdir(file_path):
            shutil.rmtree(file_path)
            return {"success": True, "message": "删除成功"}

        resolved_story_path, _, _ = resolve_story_file_path(stories_path, normalized_path)
        if resolved_story_path and os.path.exists(resolved_story_path):
            os.remove(resolved_story_path)
            return {"success": True, "message": "删除成功"}
        txt_relative = normalized_path if normalized_path.endswith('.txt') else normalized_path + '.txt'
        txt_path = safe_join(stories_path, txt_relative)
        if os.path.exists(txt_path):
            os.remove(txt_path)
            return {"success": True, "message": "删除成功"}

        return JSONResponse(status_code=404, content={"success": False, "message": "文件或文件夹不存在"})
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"删除失败: {exc}"})


def _extract_chapter_number(dir_rel_path: str, stories_path: str) -> Optional[int]:
    import re
    cleaned_dir = str(dir_rel_path).replace('\\', '/').strip('/')
    if not cleaned_dir:
        return None
    
    # 1. 尝试从最内层文件夹名中直接匹配首个连续数字
    folder_name = os.path.basename(cleaned_dir)
    match = re.search(r'(\d+)', folder_name)
    if match:
        return int(match.group(1))
        
    # 2. 兜底：扫描同级所有文件夹，找到自己在其中的排序索引 + 1
    parent_dir = os.path.dirname(cleaned_dir)
    parent_abs_path = safe_join(stories_path, parent_dir, allow_root=True)
    if not os.path.exists(parent_abs_path) or not os.path.isdir(parent_abs_path):
        return None
        
    try:
        subdirs = []
        for item in os.listdir(parent_abs_path):
            if item.startswith('.'):
                continue
            if os.path.isdir(os.path.join(parent_abs_path, item)):
                subdirs.append(item)
        subdirs.sort() # 按默认排序
        if folder_name in subdirs:
            return subdirs.index(folder_name) + 1
    except Exception:
        pass
    return None


@files_router.post('/api/file-operations/move')
async def move_file_or_folder(data: FileOperation, user: dict = Depends(get_current_user)):
    """移动或移动重命名文件/文件夹"""
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        source = data.sourcePath
        target = data.targetPath
        if not project_name or not source or not target:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少参数"})

        stories_path = ensure_project_stories_directory(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked
        source_path = safe_join(stories_path, source)
        target_path = safe_join(stories_path, target)

        if os.path.isdir(source_path):
            target_dir = os.path.dirname(target_path)
            if target_dir:
                os.makedirs(target_dir, exist_ok=True)
            shutil.move(source_path, target_path)
            return {"success": True, "message": "移动成功"}

        resolved_source_path, _, parsed = resolve_story_file_path(stories_path, source)
        if resolved_source_path and parsed:
            target_dir_rel = os.path.dirname(str(target).replace('\\', '/').strip('/'))
            target_display_name = sanitize_story_display_name(os.path.splitext(os.path.basename(target))[0])
            
            # 动态计算并纠正移动后的目标章节号
            target_chapter_num = _extract_chapter_number(target_dir_rel, stories_path)
            
            final_target_path = os.path.join(
                stories_path,
                target_dir_rel,
                rebuild_story_filename(
                    os.path.basename(resolved_source_path),
                    display_name=target_display_name,
                    chapter_num=target_chapter_num
                ),
            )
            safe_join(stories_path, os.path.relpath(final_target_path, stories_path))
            os.makedirs(os.path.dirname(final_target_path), exist_ok=True)
            shutil.move(resolved_source_path, final_target_path)
            return {"success": True, "message": "移动成功"}

        target_dir = os.path.dirname(target_path)
        if target_dir:
            os.makedirs(target_dir, exist_ok=True)
        shutil.move(source_path, target_path)
        return {"success": True, "message": "移动成功"}
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"移动失败: {exc}"})


@files_router.post('/api/file-operations/rename')
def rename_file_or_folder(data: RenameRequest, user: dict = Depends(get_current_user)):
    try:
        owner = str(user["user_id"])
        if blocked := _recovery_required(get_project_stories_path(owner, data.projectName)):
            return blocked
        return rename_story(owner, data)
    except (StoryRenameConflictError, RecoveryConflict, LookupError, FileNotFoundError):
        return JSONResponse(status_code=409, content={"success": False, "message": "稿件或目录已变化，请刷新核对"})
    except ValueError:
        return JSONResponse(status_code=400, content={"success": False, "message": "请核对稿件名称"})
    except (OSError, RuntimeError):
        return JSONResponse(status_code=500, content={"success": False, "message": "请刷新目录核对改名结果"})


@files_router.post('/api/file-operations/save-order')
async def save_stories_order(data: SaveOrder, user: dict = Depends(get_current_user)):
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        dir_path = data.dirPath or ''
        order = data.order or []
        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "缺少项目名称"})

        project_path = get_project_path(user_id, project_name)
        order_file = safe_join(project_path, 'stories_order.json')
        stories_path = ensure_project_stories_directory(user_id, project_name)
        if blocked := _recovery_required(stories_path):
            return blocked
        safe_join(stories_path, dir_path, allow_root=True)
        set_story_order(stories_path, order_file, dir_path, order)
        return {"success": True, "message": "排序保存成功"}
    except UnsafePathError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except StoryRenameConflictError:
        return JSONResponse(status_code=409, content={"success": False, "message": "目录或顺序清单冲突，请刷新核对"})
    except Exception:
        return JSONResponse(status_code=500, content={"success": False, "message": "保存排序失败，请核对目录和存储状态"})


@files_router.post('/api/export-to-sqlite')
async def export_to_sqlite(data: ExportRequest, user: dict = Depends(get_current_user)):
    """将项目剧本导出为 SQLite 数据库"""
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        reset = data.reset
        
        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "项目名称不能为空"})
            
        result = import_project_stories_to_db(user_id, project_name, reset=reset)
        return {"success": True, "message": "导出成功", "result": result}
    except RuntimeSourceError as exc:
        return source_problem(exc)
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"导出失败: {exc}"})


@files_router.post('/api/export-to-sqlite/download')
async def export_and_download_sqlite(data: ExportRequest, user: dict = Depends(get_current_user)):
    """将项目剧本导出为 SQLite 数据库并返回文件供下载"""
    from fastapi.responses import FileResponse
    
    try:
        user_id = str(user['user_id'])
        project_name = normalize_project_name(data.projectName)
        reset = data.reset
        
        if not project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "项目名称不能为空"})
            
        result = import_project_stories_to_db(user_id, project_name, reset=reset)
        db_path = result.get('db_path')
        
        if not db_path or not os.path.exists(db_path):
            return JSONResponse(status_code=500, content={"success": False, "message": "数据库文件生成失败"})
        
        # 返回文件供下载
        filename = f"{project_name}_stories.db"
        return FileResponse(
            path=db_path,
            media_type='application/x-sqlite3',
            filename=filename,
            headers={
                "X-Chapters": str(result.get('chapters', 0)),
                "X-Scenes": str(result.get('scenes', 0)),
            }
        )
    except RuntimeSourceError as exc:
        return source_problem(exc)
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"导出失败: {exc}"})


@files_router.get('/api/story-novel/{project_name}/toc')
async def get_novel_toc(project_name: str, user: dict = Depends(get_current_user)):
    """获取当前项目小说的章节目录（TOC）"""
    try:
        user_id = str(user['user_id'])
        toc = get_novel_chapter_list(user_id, project_name, export_format="md")
        return {"success": True, "toc": toc}
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"获取小说目录失败: {exc}"})


@files_router.get('/api/story-novel/{project_name}/export')
async def export_novel_markdown(project_name: str, user: dict = Depends(get_current_user)):
    """聚合该项目下所有的场景 Markdown，返回完整的小说文本供下载"""
    try:
        user_id = str(user['user_id'])
        full_markdown = aggregate_novel(user_id, project_name, export_format="md")
        
        # 将聚合结果写入临时文件以便下载
        project_path = get_project_path(user_id, project_name)
        export_dir = os.path.join(project_path, "exports")
        os.makedirs(export_dir, exist_ok=True)
        export_file = os.path.join(export_dir, f"{project_name}_novel.md")
        
        with open(export_file, "w", encoding="utf-8") as f:
            f.write(full_markdown)

        from fastapi.responses import FileResponse
        return FileResponse(
            path=export_file,
            media_type='text/markdown',
            filename=f"{project_name}_novel.md"
        )
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"导出小说失败: {exc}"})


@files_router.get('/api/story-novel/{project_name}/submission-export')
async def export_novel_submission_package(
    project_name: str,
    platform: str = Query(..., description="投稿平台标识"),
    user: dict = Depends(get_current_user),
):
    """导出面向小说平台作者后台的投稿 zip 包。"""
    try:
        user_id = str(user['user_id'])
        normalized_project_name = normalize_project_name(project_name)
        if not normalized_project_name:
            return JSONResponse(status_code=400, content={"success": False, "message": "项目名称不能为空"})

        toc = get_novel_chapter_list(user_id, normalized_project_name, export_format="md")
        package = generate_novel_submission_zip(normalized_project_name, toc, platform)
        encoded_filename = quote(package.filename, safe="")
        return Response(
            content=package.content,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
                "X-Novel-Submission-Platform": package.platform.key,
                "X-Novel-Submission-Chapters": str(package.chapter_count),
            },
        )
    except NovelSubmissionExportError as exc:
        return JSONResponse(status_code=400, content={"success": False, "message": str(exc)})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"success": False, "message": f"导出投稿包失败: {exc}"})
