"""按网页演出的实际取值核对素材引用，不按标题猜测身份。"""
from collections import defaultdict
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from core.utils import get_project_path
from story.presentation_manifest import (
    PresentationAssetError, empty_manifest, get_project_asset_path, load_manifest_from_root,
)


class AssetCheck(BaseModel):
    reference: str
    status: Literal["id", "legacy", "missing", "ambiguous", "wrong_type", "unavailable", "invalid"]
    title: str | None = None


def _is_directive(name: str, value: str) -> bool:
    if name != "bg":
        return value.lower() in {"clear", "none", "hide", "off"}
    from PIL.ImageColor import colormap

    color = value.lower()
    return (color in colormap or color in {"transparent", "currentcolor", "inherit", "unset", "initial"}
            or color.startswith(("#", "rgb(", "rgba(", "hsl(", "hsla(", "hwb(", "lab(", "lch(",
                                 "oklab(", "oklch(", "color(", "color-mix(", "var(")))


def audit_cues(user: str, project: str, objects) -> dict[int, AssetCheck]:
    bindings = empty_manifest()["runtime"]["web"]["cueBindings"]
    cues = {obj.line: (bindings[obj.name]["type"], obj.cue) for obj in objects
            if obj.cue and obj.name in bindings and not _is_directive(obj.name, obj.cue)}
    if not cues:
        return {}
    try:
        assets = load_manifest_from_root(get_project_path(user, project), strict=True)["assets"]
    except PresentationAssetError:
        return {line: AssetCheck(reference=value, status="invalid") for line, (_, value) in cues.items()}

    # 清单键与旧版内嵌 ID 都可能被引用。两者指向不同记录时不能按排列顺序选择。
    index = _asset_index(assets)

    def check(kind, value):
        matches = index.get(value)
        if not matches:
            return AssetCheck(reference=value, status="missing")
        if len(matches) != 1:
            return AssetCheck(reference=value, status="ambiguous")
        key, asset = matches[0]
        if asset.get("type") != kind:
            return AssetCheck(reference=value, status="wrong_type")
        try:
            path = Path(get_project_asset_path(user, project, asset.get("path")))
            if path.resolve() != path.absolute() or not path.is_file() or not path.stat().st_size:
                return AssetCheck(reference=value, status="unavailable")
        except (OSError, RuntimeError, ValueError):
            return AssetCheck(reference=value, status="unavailable")
        return AssetCheck(reference=value, title=str(asset.get("title") or "")[:128] or None,
                          status="id" if key == value == asset.get("id") else "legacy")

    checks = {pair: check(*pair) for pair in set(cues.values())}
    return {line: checks[pair] for line, pair in cues.items()}


def _asset_index(assets):
    index = defaultdict(list)
    for key, asset in assets.items():
        if isinstance(asset, dict):
            for alias in {key, str(asset.get("id") or "").strip()}:
                if alias:
                    index[alias].append((key, asset))
    return index


class ImageReferenceInput(BaseModel, extra="forbid"):
    asset: str = Field(min_length=1, max_length=512, description="素材清单键或唯一的旧版 ID")
    cursor: str = Field(default="0:0", pattern=r"^[0-9]{1,9}:[0-9]{1,9}$")
    limit: int = Field(default=30, ge=1, le=100)


class ImageReference(BaseModel):
    origins: list[int] | None = Field(default=None, description="这句可能沿用的同稿画面指令行，空列表表示没有指令，null 表示来源过多")
    shown_origins: list[int] | None = Field(default=None, description="在至少一条到达路线中实际露出的来源行")
    kind: Literal["explicit", "automatic", "inherited"]
    visibility: Literal["shown", "covered", "conditional", "off_path", "unavailable"]
    speaker: str
    choices: list[str]
    path: str
    display_path: str
    revision: str
    line: int
    scene: str
    quote: str


class ImageReferencePage(BaseModel):
    items: list[ImageReference] = Field(default_factory=list)
    scanned: int = 0
    skipped: list[str] = Field(default_factory=list)
    next_cursor: str | None = None


def _character_key(value):
    raw = str(value if value is not None else "").strip()
    if re.fullmatch(r"-?[0-9]+", raw):
        if len(raw) > 16 or abs(int(raw)) > 2**53 - 1:
            raise ValueError("角色编号超出网页播放器的精确范围")
        return str(int(raw))
    return raw


def _default_owner(assets, key):
    """与网页播放器 selectDefaultCharacterSprite 使用同一默认优先级。"""
    record = assets.get(key)
    if not record or record.get("type") != "character_sprite":
        return None
    owner = _character_key(record.get("characterId"))
    if owner in {"", "-1", "旁白"}:
        return None
    candidates = {}
    for name, item in assets.items():
        if item.get("type") != "character_sprite" or _character_key(item.get("characterId")) != owner:
            continue
        base = str(item.get("expression") or "").strip().lower() in {"", "default", "base"}
        candidates[name] = base, str(item.get("createdAt") or "").strip()
    best = max(candidates.values())
    tied = [name for name, score in candidates.items() if score == best]
    # 旧库若使用自定义键，浏览器的区域排序可能不同，不能猜测胜出者。
    if len(tied) > 1 and any(not re.fullmatch(r"[a-z0-9_]+", name) for name in tied):
        raise ValueError("同一时间存在多个无法确认优先级的立绘")
    if max(tied) != key:
        return None
    alias = str(record.get("id") or "").strip() or key
    if len(_asset_index(assets).get(alias, [])) != 1:
        raise ValueError("默认立绘标识不唯一")
    return owner


def _cue_text(value):
    if isinstance(value, list):
        value = value[0] if value else None
    return value.strip() if isinstance(value, str) else ""


def _frame_references(scene, track, key, owner, index, web_index):
    """跟踪当前查询的素材来源与遮挡状态。汇合按指令行去重，不枚举路线。"""
    from story.arc_parser import format_speaker_marker

    result = []

    def matches(cue):
        if not cue or _is_directive(track, cue):
            return False
        found = index.get(cue, [])
        if len(found) > 1 and any(candidate == key for candidate, _ in found):
            raise ValueError("素材引用不唯一")
        return bool(found and found[0][0] == key)

    def web_key(cue, kind):
        found = web_index.get(cue, [])
        if len(found) == 1 and found[0][1].get("type") == kind:
            return found[0][0]
        return None

    # 第三项为本素材最近一次有效指令。0 无来源，-1 表示汇合处超出展示预算。
    def bounded(states):
        if len(states) <= 64:
            return states
        return {(active, layer, -1 if origin else 0) for active, layer, origin in states}

    def visit(nodes, states, choices):
        for node in nodes:
            show = node.get("show") or node.get("presentation") or {}
            binding = node.get("show_lines", {}).get(track)
            bg = _cue_text(show.get("bg"))
            if bg:
                active = track == "bg" and matches(bg) and web_key(bg, "background") == key
                states = {(active, None, binding if active else 0)} if states else set()
            if "illustration" in show:
                cue = _cue_text(show["illustration"])
                art = None if _is_directive("illustration", cue) else web_key(cue, "scene_illustration")
                layer = ("target" if art == key else "other") if art else None
                if track == "illustration":
                    states = {(False, layer, binding if layer == "target" else 0)} if states else set()
                else:
                    states = {(background, layer, origin) for background, _, origin in states}

            direct = matches(_cue_text(show.get(track)))
            automatic = (owner is not None and "sprite" not in show and _character_key(node.get("chr")) == owner
                         and node.get("speaker") not in {"旁白", "-1"})
            if track == "sprite":
                # 网页播放器逐句解析立绘。主动隐藏、旁白或另一位角色不会沿用上一句立绘。
                present = automatic or (direct and web_key(_cue_text(show.get(track)), "character_sprite") == key)
                frames = {(present, present and layer is None, binding if direct and present else 0)
                          for _, layer, _ in states}
            elif track == "bg":
                frames = {(active, active and layer is None, origin) for active, layer, origin in states}
            else:
                frames = {(layer == "target", layer == "target", origin) for _, layer, origin in states}
            uses = {(active, visible) for active, visible, _ in frames}

            if direct or automatic or any(active for active, _ in uses):
                line = binding if direct else node.get("source_line")
                if not line:
                    raise ValueError("缺少原稿行号")
                if not uses:
                    visibility = "off_path"
                elif len(uses) > 1:
                    visibility = "conditional"
                elif (True, True) in uses:
                    visibility = "shown"
                elif (True, False) in uses:
                    visibility = "covered"
                else:
                    visibility = "unavailable"
                kind = "explicit" if direct else "automatic" if automatic else "inherited"
                origins = {origin for _, _, origin in frames if origin}
                shown = {origin for _, visible, origin in frames if visible and origin}
                result.append((line, dict(kind=kind, visibility=visibility, choices=list(choices),
                                          origins=None if -1 in origins else sorted(origins),
                                          shown_origins=None if -1 in shown else sorted(shown),
                                          speaker=format_speaker_marker(node.get("chr"), node.get("speaker") or "")[1:-1],
                                          scene=scene["scene"], quote=(node.get("txt") or "")[:120])))
            if node.get("opt"):
                merged = set()
                for option in node["opt"]:
                    merged.update(visit(option["dia"], states, (*choices, option["optn"])))
                    merged = bounded(merged)
                states = merged
            elif node.get("next"):
                states = set()
        return states

    visit(scene["dia"], {(False, None, 0)}, ())
    return result


def image_references(user_id: str, project: str, *, asset: str, cursor: str, limit: int) -> ImageReferencePage:
    """按场景推演网页画面。仅核对清单绑定，不判断素材能否下载或场景能否从入口抵达。"""
    from core.character_store import existing_character_records
    from story.presentation_manifest import web_manifest
    from story.arc_compatibility import inspect_arc
    from story.arc_references import scan_arc_references

    manifest = load_manifest_from_root(get_project_path(user_id, project), strict=True)
    index = _asset_index(manifest["assets"])
    found = index.get(asset, [])
    if len(found) != 1:
        raise ValueError("素材不存在或标识不唯一")
    key, record = found[0]
    bindings = empty_manifest()["runtime"]["web"]["cueBindings"]
    tracks = {name for name, spec in bindings.items() if spec["type"] == record.get("type")}
    if not tracks:
        raise ValueError("不支持的演出素材类型")
    track, = tracks
    web_assets = web_manifest(manifest)["assets"]
    web_index = _asset_index(web_assets)
    owner = _default_owner(web_assets, key) if track == "sprite" else None
    characters = {int(cid): value["name"] for cid, value in existing_character_records(user_id, project).items()} if owner else None

    def collect(content):
        parsed = inspect_arc(content, track_lines=True, chr_map=characters)
        if parsed.issue:
            return None
        try:
            rows = [row for scene in parsed.scenes
                    for row in _frame_references(scene, track, key, owner, index, web_index)]
        except (ValueError, RecursionError):
            return None
        return sorted(rows, key=lambda row: row[0])

    return scan_arc_references(user_id, project, cursor, limit, ImageReferencePage(), ImageReference, collect)
