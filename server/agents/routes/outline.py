"""
Outline API - 大纲管理
"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from story.passage import text_digest

from core.auth import get_current_user
from agents.outline_export import export_outline

from agents.structure_artifacts import (
    outline_history, delete_outline_entry, restore_outline_entry, read_outline, OutlineConflict,
    save_outline_to_history,
    save_project_outline,
)

outline_router = APIRouter()


@outline_router.get('/api/outline/{project_name}')
async def get_outline(project_name: str, user: dict = Depends(get_current_user)):
    user_id = str(user['user_id'])
    markup = read_outline(user_id, project_name)
    return {'success': True, 'markup': markup, 'revision': text_digest(markup)}


@outline_router.post('/api/outline/{project_name}')
async def save_outline(project_name: str, request: Request, user: dict = Depends(get_current_user)):
    user_id = str(user['user_id'])
    data = await request.json()
    markup = data.get('markup', '')
    save_to_history = data.get('saveToHistory', False)

    try:
        save_project_outline(user_id, project_name, markup, base=data.get('base'), archive=save_to_history)
        return {'success': True, 'message': '大纲已保存', 'revision': text_digest(markup)}
    except OutlineConflict:
        return JSONResponse(status_code=409, content={'success': False, 'error': '大纲已变化，请先核对'})
    except Exception as exc:
        return JSONResponse(status_code=500, content={'success': False, 'error': str(exc)})


@outline_router.get('/api/history/outline/{project_name}')
async def get_outline_history(project_name: str, user: dict = Depends(get_current_user)):
    user_id = str(user['user_id'])
    return {'success': True, 'history': outline_history(user_id, project_name)}


@outline_router.post('/api/history/outline/{project_name}')
async def save_outline_history_endpoint(project_name: str, request: Request, user: dict = Depends(get_current_user)):
    user_id = str(user['user_id'])
    data = await request.json()
    markup = data.get('markup', '')
    save_outline_to_history(user_id, project_name, markup)
    return {'success': True}


@outline_router.delete('/api/history/outline/{project_name}/{entry_id}')
async def delete_outline_history(project_name: str, entry_id: int, user: dict = Depends(get_current_user)):
    user_id = str(user['user_id'])
    if not delete_outline_entry(user_id, project_name, entry_id):
        return JSONResponse(status_code=404, content={'success': False, 'error': '记录不存在'})
    return {'success': True}


@outline_router.post('/api/history/outline/{project_name}/{entry_id}/restore')
async def restore_outline_from_history(project_name: str, entry_id: int, user: dict = Depends(get_current_user),
                                       base: str | None = None):
    user_id = str(user['user_id'])
    try:
        markup = restore_outline_entry(user_id, project_name, entry_id, base)
    except OutlineConflict:
        return JSONResponse(status_code=409, content={'success': False, 'error': '大纲已变化，请重新对照'})
    except ValueError:
        return JSONResponse(status_code=422, content={'success': False, 'error': '大纲历史无法读取'})
    if markup is None:
        return JSONResponse(status_code=404, content={'success': False, 'error': '记录不存在'})
    return {'success': True, 'markup': markup, 'revision': text_digest(markup)}


@outline_router.post('/api/outline/{project_name}/export-to-files')
async def export_outline_to_files(
    project_name: str, 
    request: Request,
    user: dict = Depends(get_current_user)
):
    user_id = str(user['user_id'])
    data = await request.json() or {}
    try:
        result = export_outline(user_id, project_name, data)
    except (ValueError, OSError):
        return JSONResponse(status_code=400, content={"success": False, "error": "大纲或正文目录无法安全导出"})
    return JSONResponse(status_code=200 if result["success"] else 409, content=result)
