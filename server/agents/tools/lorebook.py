from __future__ import annotations

import os

from langchain.tools import tool
from pydantic import BaseModel, Field

from core.character_store import CharacterSelectionError, update_profile_by_name
from core.utils import get_project_path

from .common import ToolExecutionContext, _apply_patch


class RewriteWorldviewInput(BaseModel):
    overwrite_content: str = Field(description="完整的世界观 Markdown 覆盖文本。首行使用 # 标题，按实际内容使用 ## 模块、### 子体系，并保留字段行 - 字段名：内容；调用后将直接覆盖世界观文件")


class RewriteAllCharactersInput(BaseModel):
    overwrite_content: str = Field(description='一批完整的角色设定文本。推荐 XML: <character><name>角色名</name><content>角色设定</content></character>；也支持 JSON: {"characters":[{"name":"角色名","content":"角色设定"}]}；或兼容旧的纯文本格式：角色名+空行+角色内容，多个角色用 --- 分隔。角色较多时应分批调用，通常每批最多约 5 个角色；默认会按名称更新已有角色并追加新角色，不会删除其他角色。5 个只是防止超长调用截断的软建议，必须根据每个角色的实际设定长度调整，绝不能为了凑批次或满足数量而压缩、删减角色设定，角色质量与完整度优先')
    append: bool = Field(default=True, description="角色集合写入策略。默认 true，按角色名更新已有角色并追加新角色，不删除本批未包含的角色；只有用户明确要求清空重做或整体替换全部普通角色时，才允许显式传 false")


class UpdateCharacterInput(BaseModel):
    character_id: str | None = Field(default=None, description="同名时必须提供已核对的角色编号")
    character_name: str = Field(description="要修改的角色名称")
    overwrite_content: str = Field(description="该角色的完整覆盖文本。调用后将直接覆盖该角色内容")


class CreateCharacterRelationInput(BaseModel):
    source_id: str | None = Field(default=None, description="同名时提供起点角色编号")
    target_id: str | None = Field(default=None, description="同名时提供终点角色编号")
    source_character: str = Field(description="关系起点角色的准确名称，必须是已落盘角色")
    target_character: str = Field(description="关系终点角色的准确名称，必须是已落盘角色")
    relation: str = Field(description="简短、稳定的关系名称，例如‘师徒’‘竞争对手’‘互相利用’")
    note: str = Field(default="", description="关系的长期事实备注，可选；不要写当前章节临时状态")


class PatchWorldviewInput(BaseModel):
    search_text: str = Field(description="需要被替换的世界观 Markdown 原文片段（必须精确匹配连续文字，优先包含所属 ## 模块标题或完整字段行；不要用过短片段）。传入空字符串可将 replace_text 追加到文件末尾")
    replace_text: str = Field(description="修改后的 Markdown 片段：保留原模块层级，新增模块使用 ##，子体系使用 ###，字段使用 - 字段名：内容；不要覆盖未涉及的其他模块")


@tool(args_schema=RewriteWorldviewInput)
def rewrite_worldview(overwrite_content: str) -> str:
    """覆盖世界观全文，正文必须遵循世界观 Markdown 结构协议。"""
    import logging

    from agents.agent_lorebook import WorldviewAgent

    logger = logging.getLogger("agent_tools")
    logger.info(
        f"[TOOL CALL] rewrite_worldview 被调用, overwrite_content={overwrite_content[:100]}..."
    )

    user_id, project_name = ToolExecutionContext.get_context()
    agent = WorldviewAgent(int(user_id))
    agent.write_result(
        overwrite_content,
        operation="overwrite_worldview",
        user_id=user_id,
        project_name=project_name,
    )
    return "已使用工具参数中的完整文本覆盖世界观。"


@tool(args_schema=RewriteAllCharactersInput)
def rewrite_all_characters(overwrite_content: str, append: bool = True) -> str:
    """分批写入角色设定；按名称更新已有角色，并追加新角色。"""
    from agents.agent_lorebook import WorldviewAgent

    user_id, project_name = ToolExecutionContext.get_context()
    agent = WorldviewAgent(int(user_id))
    return agent.write_result(
        overwrite_content,
        operation="overwrite_characters",
        user_id=user_id,
        project_name=project_name,
        overwrite_content=overwrite_content,
        append=append,
    )


@tool(args_schema=UpdateCharacterInput)
def update_character(character_name: str, overwrite_content: str, character_id: str | None = None) -> str:
    """覆盖单个角色设定。"""
    user_id, project_name = ToolExecutionContext.get_context()
    content = (overwrite_content or "").strip()
    if not content:
        return "修改角色失败：overwrite_content 为空。"

    try:
        update_profile_by_name(user_id, project_name, character_name, content, character_id)
    except CharacterSelectionError as exc:
        return f"修改角色失败：{exc}"
    return f"已成功修改角色 '{character_name}' 的设定。"


@tool(args_schema=CreateCharacterRelationInput)
def create_character_relation(
    source_character: str,
    target_character: str,
    relation: str,
    note: str = "",
    source_id: str | None = None,
    target_id: str | None = None,
) -> str:
    """为两个已存在角色创建作者确认关系。"""
    from core.character_relations import create_character_relation as persist_relation
    from story.project_files import lookup_character_id_by_name

    user_id, project_name = ToolExecutionContext.get_context()
    try:
        source_id = lookup_character_id_by_name(user_id, project_name, source_character, source_id)
        target_id = lookup_character_id_by_name(user_id, project_name, target_character, target_id)
    except CharacterSelectionError as exc:
        return f"创建角色关系失败：{exc}"
    if not source_id:
        return f"创建角色关系失败：未找到起点角色‘{source_character}’。请先落盘角色设定。"
    if not target_id:
        return f"创建角色关系失败：未找到终点角色‘{target_character}’。请先落盘角色设定。"
    try:
        persist_relation(
            user_id,
            project_name,
            source=str(source_id),
            target=str(target_id),
            relation=relation,
            note=note,
        )
    except (KeyError, ValueError) as exc:
        return f"创建角色关系失败：{exc}"
    return f"已创建角色关系：{source_character} → {target_character}（{relation}）。"


@tool(args_schema=PatchWorldviewInput)
def patch_worldview(search_text: str, replace_text: str) -> str:
    """按精确片段局部修改世界观 Markdown，保留未涉及的模块。"""
    user_id, project_name = ToolExecutionContext.get_context()
    worldview_path = os.path.join(get_project_path(user_id, project_name), "世界观.txt")
    return _apply_patch(worldview_path, search_text, replace_text, file_label="世界观.txt")
