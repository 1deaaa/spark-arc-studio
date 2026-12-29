"""
Spark Control MCP Server

远程操控主入口：通过 MCP 协议远程操控 SparkArc 创作项目。

P0 第一层：导演任务入口（非阻塞远程工单）
  - submit_director_task 立即返回 task_id
  - get_task_status / read_task_events / read_task_result 轮询进度和结果
  - cancel_task 可取消正在运行的导演工单

P0 第二层：纯查询工具（从 tools/registry.py 白名单派生）
  - 12 个只读查询工具，安全无副作用
  - 从 TOOLS_BY_NAME 真相源派生，保持单一注册表

辅助工具：list_projects / get_project_overview / get_all_work_status
"""

import json
import os
from typing import Literal

from fastmcp import FastMCP

from story.passage import PassageReference
from commands.catalog import (
    OUTLINE_PLAN,
    RECEIPTS,
    DISCOVER, INSPECT, MANUSCRIPTS, RECUT, ARC_CUT, PREFLIGHT, PROPOSE, LINKS, OBJECTS, PASSAGE, PASSAGE_IMPACT, IMPACTS, REFERENCES, IMAGES, REPLAY, SEARCH, STATUS, SUMMARY, ProposeInput,
)
from story.changes import ChangeConflict
from story.manuscript import RecutPlan
from story.arc_recut import ArcCutPlan
from story.arc_replay import Recording
from story.context_pack import ContextQuery
from commands.catalog import ART, CONTEXT
from story.visual_brief import ArtRequest
from commands.service import execute as execute_command
from commands.guides import Topic, read_guide
from commands.reading import list_projects as _list_user_projects
from core.utils import get_project_path, validate_project_name
from core.request_context import current_user_id
from mcp_server.spark_control.director_tasks import (
    cancel_director_task,
    get_director_task,
    list_director_tasks,
    read_director_task_events,
    read_director_task_result,
    submit_director_task as submit_director_task_impl,
)
from mcp_server.spark_control.query_tools import register_query_tools
from mcp_server.shared.host import verify_mcp_api_key


# 保留旧导出名，兼容现有宿主和外部集成。
verify_api_key = verify_mcp_api_key


mcp = FastMCP(
    "Spark Control",
    instructions="""用于远程操控 SparkArc 创作项目。

【核心工具】
- read_creation_guide: 按需读取公开的创作流程、专家方法、小说、互动、游戏与接入指南
- submit_director_task: 提交非阻塞导演工单，立即返回 task_id
- get_task_status / read_task_events / read_task_result: 查询导演工单进度、事件和最终结果
- cancel_task: 取消正在运行的导演工单
- get_all_work_status: 查询所有后台工作进度（导演工单、自动写作、语义索引、知识图谱）
- list_projects: 列出你的所有项目
- workspace_capabilities: 核对本项目当前允许的共享命令
- inspect_change_base / propose_change / get_change_status: 仅在作者临时授权 MCP 后读取基线、提交待审提案和核对结果。不能审批
- list_manuscripts: 查看项目中小说和剧本稿件的相对路径
- check_publication: 发布前核对已保存剧本和跨稿跳转
- check_writing_receipts: 只读核对自动写作保存记录，按待处理项筛选
- plan_outline_files: 只读核对小说或剧本底稿的文件名、同名正文和稿件版本
- replay_manuscript: 复现工作台导出的路线记录
- search_manuscripts: 检索可见正文，使用 next_cursor 继续
- inspect_manuscript: 检查指定稿件的场景、分支、动作和背景引用
- get_project_overview: 获取项目控制台快照

【查询工具（只读）】
list_chapters / read_chapter_scene / read_chapter_outline_raw / read_worldview / read_character /
read_synopsis / read_beat_sheet / search_project / semantic_search / list_inspirations /
read_inspiration / check_scriptwriter_status

【工作流建议】
1. 先用 list_projects 查看可用项目
2. 用 get_project_overview 获取项目控制台快照
3. 可直接查询并起草建议。用户明确授权原生模型代办时，用 submit_director_task 提交导演工单
4. 用 get_task_status 或 get_all_work_status 轮询进度，用 read_task_events 查看事件
5. 完成后用 read_task_result 获取结果，再用查询工具验证项目内容

【多步流水线】
导演可编排多步任务，但这类任务通常耗时较长。请提交后台工单，不要期待单次工具调用同步返回完整创作结果。
""",
)


@mcp.tool()
def read_creation_guide(topic: Topic = "start") -> str:
    """按需读取 SparkArc 官方指南。仅提供公开文本，不读取私人技能、项目或凭据。"""
    return read_guide(topic)


@mcp.tool()
def list_projects() -> str:
    """列出当前用户的所有项目。

    Returns:
        项目名称列表文本（按字母排序）。合法项目至少包含角色仓库文件。
    """
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"

    projects = _list_user_projects(str(user_id))
    if not projects:
        return "暂无项目。"
    return "项目列表：\n" + "\n".join(f"- {p}" for p in projects)


@mcp.tool(name=ARC_CUT.mcp_name)
def preview_arc_recut(project_name: str, plan: ArcCutPlan) -> str:
    """按场景预览剧本重编，检查同名及缺失跳转。不会下载或修改稿件。"""
    return _work_query(ARC_CUT, project_name, input=plan)


@mcp.tool(name=RECUT.mcp_name)
def preview_chapter_recut(project_name: str, plan: RecutPlan) -> str:
    """预览已保存小说章节重编后的原文范围，不返回正文或写入新卷。"""
    return _work_query(RECUT, project_name, input=plan)


@mcp.tool(name=ART.mcp_name)
def prepare_art_brief(project_name: str, input: ArtRequest) -> str:
    """按项目画风准备画面要求与有序参考图清单。只读，不传图片或调用模型。先读 art 指南核对当前宿主能力。"""
    return _work_query(ART, project_name, input=input)


@mcp.tool(name=CONTEXT.mcp_name)
def read_story_context(project_name: str, input: ContextQuery) -> str:
    """按需批量核对项目资料。cast 查姓名与 ID，characters 按 ID 取档案，question 查故事记忆，assets 查 Web 素材，missing_sprites 查缺立绘的角色。"""
    return _work_query(CONTEXT, project_name, input=input)


@mcp.tool(name=MANUSCRIPTS.mcp_name)
def list_manuscripts(project_name: str, offset: int = 0, limit: int = 50, unit_id: str | None = None) -> str:
    """分页读取作品内小说和剧本清单。可用 unit_id 找回改名、重排后的稿件。"""
    return _work_query(MANUSCRIPTS, project_name, offset=offset, limit=limit, unit_id=unit_id)


@mcp.tool(name=RECEIPTS.mcp_name)
def check_writing_receipts(project_name: str, attention_only: bool = False,
                           offset: int = 0, limit: int = 50) -> str:
    """按实际回执核对本轮自动写作。只对已核实身份的稿件返回 unit_id，未核实不等于缺稿。"""
    return _work_query(RECEIPTS, project_name, attention_only=attention_only, offset=offset, limit=limit)


@mcp.tool(name=OUTLINE_PLAN.mcp_name)
def plan_outline_files(project_name: str, format: Literal["novel", "arc"], offset: int = 0, limit: int = 50) -> str:
    """按大纲顺序预览将生成的文件，已有同名正文标注版本。只读，不返回正文。"""
    return _work_query(OUTLINE_PLAN, project_name, format=format, offset=offset, limit=limit)


@mcp.tool(name=PREFLIGHT.mcp_name)
def check_publication(project_name: str) -> str:
    """检查全项目已保存的 ARC。先处理 problem 并复查，核对 ignored_visuals。不会发布或执行动作。"""
    return _work_query(PREFLIGHT, project_name)


@mcp.tool(name=IMPACTS.mcp_name)
def inspect_novel_impacts(project_name: str, passages: list[PassageReference]) -> str:
    """按输入顺序核对最多 50 条小说选段，单独标出不可用和超界项。"""
    return _work_query(IMPACTS, project_name, input=passages)


@mcp.tool(name=PASSAGE_IMPACT.mcp_name)
def inspect_novel_impact(project_name: str, unit_id: str, body_digest: str, offset: int, length: int) -> str:
    """只读核对小说选段关联的改编、锁定行和分支规则名称。"""
    return _work_query(PASSAGE_IMPACT, project_name, unit_id=unit_id, body_digest=body_digest,
                       offset=offset, length=length)


@mcp.tool(name=PASSAGE.mcp_name)
def locate_novel_passage(project_name: str, unit_id: str, body_digest: str, offset: int, length: int,
                         archive: str | None = None) -> str:
    """按身份、正文摘要和码点范围定位。指定 archive 时按原身份查恢复副本，正文改变后不再返回行列。"""
    return _work_query(PASSAGE, project_name, unit_id=unit_id, body_digest=body_digest, offset=offset,
                       length=length, archive=archive)


@mcp.tool(name=OBJECTS.mcp_name)
def list_arc_objects(project_name: str, path: str | None = None, unit_id: str | None = None,
                     ref_id: str | None = None, offset: int = 0, limit: int = 50) -> str:
    """只读检查稿内标识。跨改名和排序跟踪对象时同时使用 unit_id 与 ref_id。"""
    return _work_query(OBJECTS, project_name, path=path, unit_id=unit_id, ref_id=ref_id, offset=offset, limit=limit)


@mcp.tool(name=LINKS.mcp_name)
def preview_scene_links(project_name: str, path: str, offset: int = 0, limit: int = 50) -> str:
    """按单稿标题精确匹配预览场景引用，不写入身份或修复跳转。"""
    return _work_query(LINKS, project_name, path=path, offset=offset, limit=limit)


@mcp.tool(name=IMAGES.mcp_name)
def list_image_references(project_name: str, asset: str, cursor: str = "0:0", limit: int = 30) -> str:
    """查已保存 ARC 的指定画面、默认立绘和沿用画面，按分支核对遮挡。检查 skipped 并按 next_cursor 继续。"""
    return _work_query(IMAGES, project_name, asset=asset, cursor=cursor, limit=limit)


@mcp.tool(name=REFERENCES.mcp_name)
def list_scene_references(project_name: str, scene: str, cursor: str = "0:0", limit: int = 50) -> str:
    """查找已保存的同名场景与跳转声明，核对 skipped 和 next_cursor。同名不代表跨文件绑定。"""
    return _work_query(REFERENCES, project_name, scene=scene, cursor=cursor, limit=limit)


@mcp.tool(name=SEARCH.mcp_name)
def search_manuscripts(project_name: str, query: str, scope: str = "all", cursor: str = "0:0",
                       limit: int = 20, before: str | None = None, windows: int = 1) -> str:
    """检索可见正文，windows 为 1 至 3，可跨空页，核对 skipped 与 next_cursor。novel 可传 before 为 unit_id:revision:正文码点位置，仅查此前。"""
    return _work_query(SEARCH, project_name, query=query, scope=scope, cursor=cursor, limit=limit, before=before, windows=windows)


@mcp.tool(name=SUMMARY.mcp_name)
def inspect_manuscript(project_name: str, path: str | None = None, offset: int = 0, limit: int = 50,
                       unit_id: str | None = None) -> str:
    """按 path 或 unit_id 分页检查场景和引用。两者同时传入时需指向同一份稿件。"""
    return _work_query(SUMMARY, project_name, path=path, offset=offset, limit=limit, unit_id=unit_id)


@mcp.tool(name=REPLAY.mcp_name)
def replay_manuscript(project_name: str, path: str, recording: Recording, offset: int = 0, limit: int = 50) -> str:
    """使用清单路径和工作台复制的路线记录复现访问次序。仅检查结构，不执行动作。"""
    return _work_query(REPLAY, project_name, path=path, input=recording, offset=offset, limit=limit)


@mcp.tool(name=DISCOVER.mcp_name)
def workspace_capabilities(project_name: str) -> str:
    """查询当前项目已获授权的共享命令。mcp_name 为控制服务原名，统一入口使用 control_ 前缀。"""
    return _work_query(DISCOVER, project_name)


@mcp.tool(name=INSPECT.mcp_name)
def inspect_change_base(project_name: str, path: str, review_scope: str | None = None) -> str:
    """作者临时授权后按稿件路径或 character:数字编号 读取改稿基线和版本，可能含构思。仅在用户要求改稿时调用。保留 review_scope，后续请求原样带回。"""
    return _work_query(INSPECT, project_name, path=path, review_scope=review_scope)


@mcp.tool(name=PROPOSE.mcp_name)
def propose_change(project_name: str, request: ProposeInput) -> str:
    """作者临时授权后提出待审改稿。request.input 携带读取时的 review_scope 和提案正文，dry_run=true 仅预览，提交不会修改正文。"""
    return _work_query(PROPOSE, project_name, **request.model_dump())


@mcp.tool(name=STATUS.mcp_name)
def get_change_status(project_name: str, request_id: str, review_scope: str | None = None) -> str:
    """带回 review_scope 按请求编号查询提案，仅 committed 表示作者已采纳，须核对 selected 和实际正文。"""
    return _work_query(STATUS, project_name, request_id=request_id, review_scope=review_scope)


def _work_query(command, project_name, **args):
    try:
        user = current_user_id.get()
        result = execute_command(command, str(user or ""), project_name, args, channel="mcp")
        return _json_dumps(result) if isinstance(result, dict) else result.model_dump_json()
    except PermissionError:
        return _json_dumps({"error": "permission_denied"})
    except ChangeConflict:
        return _json_dumps({"error": "conflict"})
    except (LookupError, ValueError, OSError):
        return _json_dumps({"error": "请检查访问权限、项目名称和参数"})


@mcp.tool()
def get_project_overview(project_name: str) -> str:
    """获取项目控制台快照。

    Returns:
        JSON 文本，包含项目是否存在、章节概览、自动写作、索引和最近导演工单状态。
    """
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    try:
        safe_project_name = validate_project_name(project_name)
    except ValueError as exc:
        return _json_dumps({"error": f"非法项目名称：{exc}"})
    return _json_dumps(_build_project_overview(str(user_id), safe_project_name))


@mcp.tool()
def submit_director_task(
    project_name: str,
    instruction: str,
    intent: Literal["discuss", "plan", "execute"] = "execute",
    return_style: Literal["brief", "report"] = "brief",
    request_id: str | None = None,
) -> str:
    """提交非阻塞导演工单。

    适用场景：生成、修改、评审、规划、多 Agent 流水线编排。
    重试时复用原 request_id 与所有参数。编号在账号内唯一，允许 1 到 64 位英文字母、数字、下划线和连字符。
    本工具立即返回 task_id，不等待导演长流程结束。
    Returns:
        JSON 文本，包含 task_id、初始状态和轮询建议。
    """
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    try:
        payload = submit_director_task_impl(
            user_id=str(user_id),
            project_name=project_name,
            instruction=instruction,
            intent=intent,
            return_style=return_style,
            request_id=request_id,
        )
    except ValueError as exc:
        return _json_dumps({"error": f"非法项目名称：{exc}"})
    if not payload.get("task_id"):
        return _json_dumps(payload)
    payload["next"] = {
        "status": f"调用 get_task_status(task_id='{payload.get('task_id')}') 查询当前进度",
        "events": f"调用 read_task_events(task_id='{payload.get('task_id')}', after_seq=0) 读取事件",
        "result": "任务完成后调用 read_task_result(task_id=...) 获取最终结果",
    }
    return _json_dumps(payload)


@mcp.tool()
def get_task_status(task_id: str) -> str:
    """查询导演工单状态。"""
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    return _json_dumps(get_director_task(task_id, user_id=str(user_id)))


@mcp.tool()
def list_tasks(
    project_name: str = "",
    status: Literal["", "queued", "running", "completed", "cancelled", "error"] = "",
) -> str:
    """列出当前用户的导演工单。"""
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    return _json_dumps(list_director_tasks(
        user_id=str(user_id),
        project_name=project_name or None,
        status=status or None,
    ))


@mcp.tool()
def read_task_events(task_id: str, after_seq: int = 0, limit: int = 50) -> str:
    """读取导演工单事件日志，支持 after_seq 游标回放。"""
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    return _json_dumps(read_director_task_events(
        task_id,
        user_id=str(user_id),
        after_seq=after_seq,
        limit=limit,
    ))


@mcp.tool()
def read_task_result(task_id: str) -> str:
    """读取导演工单最终结果摘要、工具调用和改动范围。"""
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    return _json_dumps(read_director_task_result(task_id, user_id=str(user_id)))


@mcp.tool()
def cancel_task(task_id: str) -> str:
    """取消正在运行的导演工单。"""
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    return _json_dumps(cancel_director_task(task_id, user_id=str(user_id)))


@mcp.tool()
def get_all_work_status(project_name: str = "") -> str:
    """查询所有后台工作进度。

    包含：导演工单、自动写作、语义索引、知识图谱。
    project_name 为空时返回当前用户所有项目的总览；传入项目名时只返回该项目的总览。
    """
    user_id = current_user_id.get()
    if not user_id:
        return "错误：缺少用户上下文（MCP 鉴权未通过）。"
    if project_name:
        try:
            safe_project_name = validate_project_name(project_name)
        except ValueError as exc:
            return _json_dumps({"error": f"非法项目名称：{exc}"})
        payload = _build_project_background_status(str(user_id), safe_project_name)
        payload["director_tasks"] = list_director_tasks(
            user_id=str(user_id),
            project_name=safe_project_name,
        )
        payload["project_name"] = safe_project_name
        return _json_dumps(payload)

    projects = _list_user_projects(str(user_id))
    return _json_dumps({
        "projects": [
            {
                "project_name": name,
                **_build_project_background_status(str(user_id), name),
                "director_tasks": list_director_tasks(user_id=str(user_id), project_name=name),
            }
            for name in projects
        ]
    })


# 注册纯查询工具（P0 第二层）
register_query_tools(mcp)


__all__ = ["mcp", "verify_api_key", "current_user_id"]


def _json_dumps(payload) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build_project_overview(user_id: str, project_name: str) -> dict:
    project_path = get_project_path(str(user_id), project_name)
    exists = (
        bool(project_name)
        and os.path.isdir(project_path)
        and os.path.isfile(os.path.join(project_path, "chr", CHARACTER_STORE_FILENAME))
    )
    payload = {
        "project_name": project_name,
        "exists": exists,
        "background": _build_project_background_status(user_id, project_name) if exists else {},
        "recent_director_tasks": list_director_tasks(user_id=user_id, project_name=project_name)[:5],
    }
    if not exists:
        payload["message"] = "项目不存在，或不是合法 SparkArc 项目。"
        return payload

    try:
        from mcp_server.shared.tool_adapter import invoke_langchain_tool

        payload["chapters"] = invoke_langchain_tool("list_chapters", project_name, {})
    except Exception as exc:
        payload["chapters_error"] = str(exc)
    return payload


def _build_project_background_status(user_id: str, project_name: str) -> dict:
    status = {}
    try:
        from agents.auto_write_service import load_auto_write_status

        status["auto_write"] = load_auto_write_status(user_id, project_name)
    except Exception as exc:
        status["auto_write"] = {"status": "unknown", "error": str(exc)}

    try:
        from agents.vector_index import VectorIndexService

        status["semantic_index"] = VectorIndexService(user_id, project_name).get_build_state()
    except Exception as exc:
        status["semantic_index"] = {"status": "unknown", "error": str(exc), "progress": {}}

    try:
        from agents.graphrag.service import GraphRAGService

        status["graphrag"] = GraphRAGService(user_id=user_id, project_name=project_name).get_build_state()
    except Exception as exc:
        status["graphrag"] = {"status": "unknown", "error": str(exc), "progress": {}}

    return {"background_status": status}
from core.character_store import CHARACTER_STORE_FILENAME
