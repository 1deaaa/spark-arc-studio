"""读取命令只接受已认证的主体，不从命令参数获取用户身份。"""

from pathlib import Path

from pydantic import BaseModel

from agents import reading_service
from agents.outline_export import plan_outline
from agents.auto_write_state import writing_receipts
from .catalog import OUTLINE_PLAN, RECEIPTS
from core.character_store import CHARACTER_STORE_FILENAME
from core.utils import get_user_projects_root, get_project_path, validate_project_name
from story.arc_references import preview_links, scene_references
from story.arc_objects import preview_objects
from story.presentation_audit import image_references
from story.arc_recut import preview_arc_cut
from story.arc_replay import replay_manuscript
from story.workspace_check import check_workspace
from story.scene_loader import check_publication
from story.sample import preview_sample
from story.novel_recut import preview_recut
from story.novel_excerpts import inspect_passages, passage_impact
from story.passage import locate_passage
from story.work_search import search_manuscripts
from story.context_pack import read_context
from story.visual_brief import prepare_art_brief
from .catalog import WORLDVIEW, SYNOPSIS, BEATS, CHARACTER, CONTEXT, ART
from story.work_inventory import inspect_manuscript, inventory
from .catalog import Command, MANUSCRIPTS, RECUT, ARC_CUT, PREFLIGHT, LINKS, OBJECTS, PASSAGE, PASSAGE_IMPACT, IMPACTS, REFERENCES, IMAGES, SEARCH, REPLAY, SUMMARY, SAMPLE, DOCTOR, PROJECTS, CHAPTERS, SCENE, OUTLINE


def list_projects(user_id: str) -> list[str]:
    root = Path(get_user_projects_root(user_id))
    if not root.is_dir():
        return []
    return sorted(
        project.name for project in root.iterdir()
        if project.is_dir() and (project / "chr" / CHARACTER_STORE_FILENAME).is_file()
    )


_HANDLERS = {
    WORLDVIEW: reading_service.read_worldview,
    SYNOPSIS: reading_service.read_synopsis,
    BEATS: reading_service.read_beat_sheet,
    CHARACTER: reading_service.read_character,
    CONTEXT: read_context,
    ART: prepare_art_brief,
    DOCTOR: check_workspace,
    SAMPLE: preview_sample,
    MANUSCRIPTS: inventory,
    RECUT: preview_recut,
    ARC_CUT: preview_arc_cut,
    PREFLIGHT: check_publication,
    LINKS: preview_links,
    OBJECTS: preview_objects,
    PASSAGE: locate_passage,
    PASSAGE_IMPACT: passage_impact,
    IMPACTS: inspect_passages,
    REFERENCES: scene_references,
    IMAGES: image_references,
    SEARCH: search_manuscripts,
    SUMMARY: inspect_manuscript,
    REPLAY: replay_manuscript,
    CHAPTERS: reading_service.list_chapters,
    SCENE: reading_service.read_chapter_scene,
    OUTLINE: reading_service.read_chapter_outline_raw,
    OUTLINE_PLAN: plan_outline,
    RECEIPTS: writing_receipts,
}


def supports(command: Command) -> bool:
    return command == PROJECTS or command in _HANDLERS


def execute(command: Command, user_id: str, project: str | None, args: dict) -> str | list[str] | BaseModel:
    if not user_id:
        raise PermissionError("缺少用户身份")
    values = command.arguments.model_validate(args)
    if command == PROJECTS:
        return list_projects(user_id)
    name = validate_project_name(project)
    if not Path(get_project_path(user_id, name)).is_dir():
        raise LookupError("未找到项目")
    return _HANDLERS[command](user_id, name, **values.model_dump())
