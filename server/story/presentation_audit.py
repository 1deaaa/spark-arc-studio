"""按网页演出的实际取值核对显式素材引用，不按标题猜测身份。"""
from collections import defaultdict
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


def image_references(user_id: str, project: str, *, asset: str, cursor: str, limit: int) -> ImageReferencePage:
    """定位显式演出指令，不把默认立绘和沿用画面当作作者指定的素材。"""
    from story.arc_compatibility import inspect_arc
    from story.arc_parser import iter_arc_objects
    from story.arc_references import scan_arc_references

    index = _asset_index(load_manifest_from_root(get_project_path(user_id, project), strict=True)["assets"])
    found = index.get(asset, [])
    if len(found) != 1:
        raise ValueError("素材不存在或标识不唯一")
    key, record = found[0]
    bindings = empty_manifest()["runtime"]["web"]["cueBindings"]
    tracks = {name for name, spec in bindings.items() if spec["type"] == record.get("type")}
    if not tracks:
        raise ValueError("不支持的演出素材类型")

    def collect(content):
        parsed = inspect_arc(content, track_lines=True)
        if parsed.issue:
            return None
        rows = []
        for scene in parsed.scenes:
            for obj in iter_arc_objects([scene]):
                if obj.kind != "show" or obj.name not in tracks or not obj.cue or _is_directive(obj.name, obj.cue):
                    continue
                matches = index.get(obj.cue, [])
                if len(matches) > 1 and any(candidate == key for candidate, _ in matches):
                    return None
                if matches and matches[0][0] == key:
                    if not obj.line:
                        return None
                    rows.append((obj.line, dict(scene=scene["scene"], quote=(obj.dialogue or "")[:120])))
        return sorted(rows, key=lambda row: row[0])

    return scan_arc_references(user_id, project, cursor, limit, ImageReferencePage(), ImageReference, collect)
