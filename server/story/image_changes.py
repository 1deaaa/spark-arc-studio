"""只允许把同一素材的显式演出指令逐处换为另一份已入库素材。"""
import hashlib
import json
import re
from pathlib import Path

from core.utils import get_project_path
from story.arc_compatibility import inspect_arc
from story.change_contract import ChangeImpact, Edit, ImageSwap, ReviewImage
from story.change_impact import _visible_changes
from story.presentation_audit import _asset_index, _frame_references, _is_directive
from story.presentation_manifest import empty_manifest, get_project_asset_path, load_manifest_from_root, web_manifest


def _pair(edit: Edit):
    pattern = r"([ \t]*@show +(\w+):[ \t]*)([\w-]+)([ \t]*)"
    old, new = (re.fullmatch(pattern, text, re.I) for text in (edit.search, edit.replacement))
    if (edit.offset is None or not old or not new or old[1] != new[1] or old[4] != new[4]):
        raise ValueError("换图请按原稿偏移提交完整指令行，仅替换素材编号")
    return old[2].lower(), old[3], new[3]


def _binding(user, project, track, key, index, public):
    kind = empty_manifest()["runtime"]["web"]["cueBindings"].get(track, {}).get("type")
    asset = public.get(key)
    if (not asset or not kind or asset.get("id") != key or asset.get("type") != kind
            or len(index.get(key, [])) != 1 or _is_directive(track, key)):
        raise ValueError("请选用项目中同类、唯一且可用于网页演出的素材")
    try:
        path = Path(get_project_asset_path(user, project, asset["path"]))
        if path.resolve() != path.absolute() or not path.is_file() or not path.stat().st_size:
            raise ValueError("素材文件不可用")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    except (OSError, RuntimeError):
        raise ValueError("无法核对换图素材") from None
    return asset, digest


def image_impact(user: str, project: str, original: str, candidate: str, edits: list[Edit]) -> ChangeImpact:
    pairs = {_pair(edit) for edit in edits}
    if len(pairs) != 1:
        raise ValueError("一份提案只处理一对素材")
    track, old, new = pairs.pop()
    lines = {n for n, _, _ in _visible_changes(original, candidate)}
    for edit in edits:
        start = edit.offset
        end = start + len(edit.search)
        if (start and original[start - 1] != "\n") or original[end:end + 1] not in ("", "\r", "\n"):
            raise ValueError("换图须指定完整指令行")
    manifest = load_manifest_from_root(get_project_path(user, project), strict=True)
    index = _asset_index(manifest["assets"])
    public = web_manifest(manifest)["assets"]
    web_index = _asset_index(public)
    before, after = [_binding(user, project, track, key, index, public) for key in (old, new)]
    if track == "sprite" and (not before[0].get("characterId") or before[0]["characterId"] != after[0].get("characterId")):
        raise ValueError("仅可替换同一角色的显式立绘")
    fingerprint = hashlib.sha256(json.dumps([before, after], sort_keys=True).encode()).hexdigest()

    def affected(content, key):
        parsed = inspect_arc(content, track_lines=True)
        if parsed.issue:
            raise ValueError("请先核对剧本结构")
        direct, visible = set(), set()
        for scene in parsed.scenes:
            for line, row in _frame_references(scene, track, key, None, index, web_index):
                origins = row["shown_origins"]
                if origins is None:
                    raise ValueError("分支过多，无法确认画面来源")
                if lines.intersection(origins):
                    visible.add(line)
                    if row["kind"] == "explicit":
                        direct.add(line)
        if direct != lines:
            raise ValueError("仅可替换实际显示的显式演出指令")
        return sorted(visible)

    affected_lines = affected(original, old)
    if affected_lines != affected(candidate, new):
        raise ValueError("换图后演出范围不一致")
    def preview(asset):
        return ReviewImage(id=asset["id"], type=asset["type"], path=asset["path"],
                           title=str(asset.get("title") or asset["id"])[:128])

    return ChangeImpact(kind="arc", lines=len(lines), image_swap=ImageSwap(
        before=preview(before[0]), after=preview(after[0]), fingerprint=fingerprint,
        affected_lines=affected_lines[:64], affected_count=len(affected_lines)))
