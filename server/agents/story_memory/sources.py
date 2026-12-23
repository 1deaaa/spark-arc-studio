"""把整份来源的文件版本与按场抽取的内容摘要分开核对。"""
from pathlib import Path

from core.manuscript_identity import ManuscriptIdentities, manuscript_file_key
from core.text_revision import read_text_snapshot
from story.file_naming import resolve_manuscript
from story.work_inventory import manuscript_versions


def capture_source(user: str, project: str, relative: str, content: str) -> dict:
    path = Path(resolve_manuscript(user, project, relative, exact=True))
    identities = ManuscriptIdentities(user, project)
    info = path.stat()
    unit = identities.identify(info)
    version = manuscript_file_key(identities.instance, info)
    snapshot = read_text_snapshot(str(path))
    identities.verify_current()
    if (not unit or snapshot.content != content.replace("\r\n", "\n").replace("\r", "\n")
            or version != manuscript_file_key(identities.instance, path.stat())):
        raise ValueError("记忆来源已变化，请重新提交当前稿件")
    return {"unit": unit, "version": version}


def source_current(user: str, project: str, relative: str, binding: dict) -> bool:
    """耗时提取后只复核本稿，避免逐场扫描全书。"""
    try:
        identities = ManuscriptIdentities(user, project)
        info = Path(resolve_manuscript(user, project, relative, exact=True)).stat()
        identities.verify_current()
        return (identities.identify(info) == binding["unit"]
                and manuscript_file_key(identities.instance, info) == binding["version"])
    except (LookupError, OSError, ValueError):
        return False


def stale_sources(user: str, project: str, scenes: list[dict]) -> dict[str, str]:
    bound = [(row["scene_id"], row["source_binding"]) for row in scenes if row.get("source_binding")]
    if not bound:
        return {}
    try:
        versions = manuscript_versions(user, project)
    except (LookupError, OSError, ValueError):
        return {sid: "unavailable" for sid, _ in bound}
    stale = {}
    for sid, source in bound:
        if not isinstance(source, dict) or not isinstance(source.get("unit"), str) or not source.get("version"):
            stale[sid] = "unavailable"
            continue
        unit = source["unit"]
        if unit not in versions:
            stale[sid] = "missing"
        elif not versions[unit]:
            stale[sid] = "unavailable"
        elif versions[unit] != source["version"]:
            stale[sid] = "changed"
    return stale
