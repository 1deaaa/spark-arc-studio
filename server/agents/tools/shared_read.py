"""将已授权的内容读取命令投影为兼容的原生工具。"""

from langchain.tools import tool

from commands.catalog import ART, CONTEXT, SEARCH, PASSAGE_IMPACT, IMPACTS, CHAPTERS, OUTLINE, SCENE, Command, ReadChapterOutlineRawInput, ReadChapterSceneInput
from commands.reading import execute
from story.visual_brief import ArtRequest
from .common import ToolExecutionContext


def _read(command: Command, **args) -> str:
    user_id, project_name = ToolExecutionContext.get_context()
    try:
        return str(execute(command, user_id, project_name, args))
    except (LookupError, ValueError) as exc:
        return str(exc)


def _query_json(command: Command, args: dict) -> str:
    user_id, project_name = ToolExecutionContext.get_context()
    return execute(command, user_id, project_name, args).model_dump_json()


@tool(args_schema=SEARCH.arguments)
def search_manuscripts(**args) -> str:
    """检索项目可见正文。查小说改编前选 scope=novel，按 next_cursor 续查并报告 skipped。命中位置以 Unicode 码点计。"""
    return _query_json(SEARCH, args)


@tool(args_schema=IMPACTS.arguments)
def inspect_novel_impacts(**args) -> str:
    """批量核对已获授权的改编影响。input 为选段引用数组。按顺序对照改编标识与版本；遇到来源缺口或版本变化请注明，不推断游戏工程已同步。"""
    return _query_json(IMPACTS, args)


@tool(args_schema=PASSAGE_IMPACT.arguments)
def inspect_novel_impact(**args) -> str:
    """用 search_manuscripts 的小说命中身份、摘要、offset 和 matched 的码点数 length 查已存改编和分支规则。changed 时重新检索；unchecked 是未核实来源数。不能据此断言引擎工程已同步。"""
    return _query_json(PASSAGE_IMPACT, args)


@tool
def preview_art_brief(input: ArtRequest) -> str:
    """核对背景、场景插画、立绘或参考图的绘图委托。input 与 work art 一致，只带获准的原文与素材编号。返回提示词和规格，不附图片、不出图、不保存。"""
    return _art_preview(input)


def _art_preview(request: ArtRequest) -> str:
    user_id, project_name = ToolExecutionContext.get_context()
    return execute(ART, user_id, project_name, {"input": request}).model_dump_json()


@tool
def preview_sprite_brief(character_id: str, prompt: str, use_references: bool = True) -> str:
    """按角色编号与画面要求核对单人立绘的已存档案、画风及提示词。仅返回资料，参考图未附带，不出图。纯文字绘制时关闭 use_references。"""
    return _art_preview(ArtRequest(assetType="character_sprite", characterIds=[character_id],
                                   prompt=prompt, useReferences=use_references))


@tool
def list_missing_sprites(offset: int = 0) -> str:
    """查当前项目尚未绑定立绘的角色 ID 和姓名。首次从 0 开始，按 next_missing_sprites 续查，空值表示已查完。只读，不生成或上传图片。"""
    user_id, project_name = ToolExecutionContext.get_context()
    pack = execute(CONTEXT, user_id, project_name, {
        "input": {"missing_sprites": True, "limit": 20, "offset": offset},
    })
    return pack.model_dump_json(include={"missing_sprites", "next_missing_sprites"})


@tool
def list_chapters() -> str:
    """列出逻辑大纲结构及其对应的物理故事分组文件夹/正文文件结构。"""
    return _read(CHAPTERS)


@tool(args_schema=ReadChapterSceneInput)
def read_chapter_scene(chapter_index: int, scene_index: int | None = None) -> str:
    """按逻辑大纲索引读取对应故事分组/故事单元，并返回匹配的物理正文文件。"""
    return _read(SCENE, chapter_index=chapter_index, scene_index=scene_index)


@tool(args_schema=ReadChapterOutlineRawInput)
def read_chapter_outline_raw(chapter_index: int) -> str:
    """读取指定逻辑大纲故事分组的原文，不代表物理故事分组文件夹或正文文件。"""
    return _read(OUTLINE, chapter_index=chapter_index)
