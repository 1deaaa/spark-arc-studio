"""只允许把同一素材的显式演出指令逐处换为另一份已入库素材。"""
import hashlib
import json
import re
from pathlib import Path

from core.utils import get_project_path
from story.arc_compatibility import inspect_arc
from story.change_contract import ChangeImpact, Edit, ImageComparison, ImageDraft, ImageSwap, ReviewImage, ReviewShot
from story.change_impact import _visible_changes
from story.presentation_audit import _asset_index, _frame_references, _is_directive
from story.presentation_manifest import empty_manifest, get_project_asset_path, load_manifest_from_root, web_manifest


_IMAGE_LINE = re.compile(r"([ \t]*@show +(\w+):[ \t]*)([\w-]+)([ \t]*)", re.I)


def image_edits(original: str, draft: ImageDraft) -> list[Edit]:
    """前端只选原稿行。服务端按版本定位，保留缩进与指令的原始拼写。"""
    selected = set(draft.lines)
    offset = 0
    edits = []
    for number, line in enumerate(original.split("\n"), 1):
        if number in selected:
            match = _IMAGE_LINE.fullmatch(line)
            if not match or match[3] != draft.before:
                raise ValueError("所选来源和原稿不一致")
            edits.append(Edit(search=line, replacement=match[1] + draft.after + match[4], offset=offset))
        offset += len(line) + 1
    if len(edits) != len(draft.lines):
        raise ValueError("换图行号重复或已失效")
    return edits


def _pair(edit: Edit):
    old, new = (_IMAGE_LINE.fullmatch(text) for text in (edit.search, edit.replacement))
    if (edit.offset is None or not old or not new or old[1] != new[1] or old[4] != new[4]):
        raise ValueError("换图请按原稿偏移提交完整指令行，仅替换素材编号")
    return old[2].lower(), old[3], new[3]


def _preview(asset):
    return ReviewImage(id=asset["id"], type=asset["type"], path=asset["path"],
                       title=str(asset.get("title") or asset["id"])[:128])


def _eligible(track, key, index, public):
    kind = empty_manifest()["runtime"]["web"]["cueBindings"].get(track, {}).get("type")
    asset = public.get(key)
    return (asset and kind and asset.get("id") == key and asset.get("type") == kind
            and len(index.get(key, [])) == 1 and not _is_directive(track, key)
            and re.fullmatch(r"[\w-]{1,512}", key) is not None)


def _compatible(track, before, after):
    return track != "sprite" or (before.get("characterId") and before["characterId"] == after.get("characterId"))


def image_options(user: str, project: str, source: str) -> list[ReviewImage]:
    manifest = load_manifest_from_root(get_project_path(user, project), strict=True)
    index = _asset_index(manifest["assets"])
    public = web_manifest(manifest)["assets"]
    bindings = empty_manifest()["runtime"]["web"]["cueBindings"]
    track = next((name for name in bindings if _eligible(name, source, index, public)), None)
    if not track:
        return []
    return [_preview(asset) for key, asset in public.items()
            if key != source and _eligible(track, key, index, public) and _compatible(track, public[source], asset)]


def _binding(user, project, track, key, index, public):
    asset = public.get(key)
    if not _eligible(track, key, index, public):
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


def image_impact(user: str, project: str, original: str, candidate: str, edits: list[Edit],
                 images: ImageComparison | None = None) -> ChangeImpact:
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
    if not _compatible(track, before[0], after[0]):
        raise ValueError("仅可替换同一角色的显式立绘")
    fingerprint = hashlib.sha256(json.dumps([before, after], sort_keys=True).encode()).hexdigest()

    def affected(content, key, details: ImageComparison | None = None):
        parsed = inspect_arc(content, track_lines=True)
        if parsed.issue:
            raise ValueError("请先核对剧本结构")
        displayed_sources, visible = set(), set()
        for scene in parsed.scenes:
            for line, row in _frame_references(scene, track, key, None, index, web_index):
                origins = row["shown_origins"]
                if origins is None:
                    raise ValueError("分支过多，无法确认画面来源")
                if details is not None and line in lines and row["kind"] == "explicit":
                    details.sources[line] = row["choices"]
                selected = lines.intersection(origins)
                if selected:
                    visible.add(line)
                    displayed_sources.update(selected)
                    if details is not None:
                        details.shots.append(ReviewShot(
                            line=line, scene=row["scene"], choices=row["choices"], speaker=row["speaker"],
                            quote=row["quote"], sources=sorted(selected),
                            conditional=row["visibility"] != "shown" or selected != set(row["origins"] or []),
                        ))
        if displayed_sources != lines:
            raise ValueError("仅可替换实际显示的显式演出指令")
        return sorted(visible)

    affected_lines = affected(original, old, images)
    if affected_lines != affected(candidate, new):
        raise ValueError("换图后演出范围不一致")

    return ChangeImpact(kind="arc", lines=len(lines), image_swap=ImageSwap(
        before=_preview(before[0]), after=_preview(after[0]), fingerprint=fingerprint,
        affected_lines=affected_lines[:64], affected_count=len(affected_lines)))
