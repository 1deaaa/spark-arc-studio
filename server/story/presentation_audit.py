"""按网页演出的实际取值核对显式素材引用，不按标题猜测身份。"""
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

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
    index = defaultdict(list)
    for key, asset in assets.items():
        if isinstance(asset, dict):
            for alias in {key, str(asset.get("id") or "").strip()}:
                if alias:
                    index[alias].append((key, asset))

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
