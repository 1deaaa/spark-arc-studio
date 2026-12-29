"""将已授权的内容读取命令投影为兼容的原生工具。"""

from langchain.tools import tool

from commands.catalog import CONTEXT, CHAPTERS, OUTLINE, SCENE, Command, ReadChapterOutlineRawInput, ReadChapterSceneInput
from commands.reading import execute
from .common import ToolExecutionContext


def _read(command: Command, **args) -> str:
    user_id, project_name = ToolExecutionContext.get_context()
    try:
        return str(execute(command, user_id, project_name, args))
    except (LookupError, ValueError) as exc:
        return str(exc)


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
