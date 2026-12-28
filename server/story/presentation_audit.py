"""按网页演出的实际取值核对显式素材引用，不按标题猜测身份。"""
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
    kind: Literal["explicit", "automatic"]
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


def _automatic_lines(nodes, owner):
    for node in nodes:
        show = node.get("show") or node.get("presentation") or {}
        if ("sprite" not in show and _character_key(node.get("chr")) == owner
                and node.get("speaker") not in {"旁白", "-1"}):
            yield node
        for option in node.get("opt", []):
            yield from _automatic_lines(option["dia"], owner)


def image_references(user_id: str, project: str, *, asset: str, cursor: str, limit: int) -> ImageReferencePage:
    """区分作者指定的素材与网页播放器为每句对白选取的默认立绘。"""
    from core.character_store import existing_character_records
    from story.presentation_manifest import web_manifest
    from story.arc_compatibility import inspect_arc
    from story.arc_parser import iter_arc_objects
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
    owner = _default_owner(web_manifest(manifest)["assets"], key) if "sprite" in tracks else None
    characters = {int(cid): value["name"] for cid, value in existing_character_records(user_id, project).items()} if owner else None

    def collect(content):
        parsed = inspect_arc(content, track_lines=True, chr_map=characters)
        if parsed.issue:
            return None
        rows = []
        for scene in parsed.scenes:
            if owner:
                for node in _automatic_lines(scene["dia"], owner):
                    if not node.get("source_line"):
                        return None
                    rows.append((node["source_line"], dict(kind="automatic", scene=scene["scene"], quote=node["txt"][:120])))
            for obj in iter_arc_objects([scene]):
                if obj.kind != "show" or obj.name not in tracks or not obj.cue or _is_directive(obj.name, obj.cue):
                    continue
                matches = index.get(obj.cue, [])
                if len(matches) > 1 and any(candidate == key for candidate, _ in matches):
                    return None
                if matches and matches[0][0] == key:
                    if not obj.line:
                        return None
                    rows.append((obj.line, dict(kind="explicit", scene=scene["scene"], quote=(obj.dialogue or "")[:120])))
        return sorted(rows, key=lambda row: row[0])

    return scan_arc_references(user_id, project, cursor, limit, ImageReferencePage(), ImageReference, collect)
