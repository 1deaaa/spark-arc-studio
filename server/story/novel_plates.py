"""小说版本中的插页只持有选中图片的净副本和可见段落坐标。"""
import hashlib
import io
from pathlib import Path
import re

from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field

from core.utils import project_instance_key
from story import presentation_manifest as pm
from story.passage import text_digest


class PlateError(ValueError):
    pass


class PlateQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    quote: str = Field(min_length=1, max_length=128, pattern=r"^[^\r\n]+$")
    asset: str = Field(min_length=1, max_length=160)


class Plate(PlateQuery):
    paragraph: int = Field(ge=0, strict=True)
    offset: int = Field(ge=0, strict=True)
    version: str = Field(pattern="^[0-9a-f]{64}$")
    alt: str = Field(default="", max_length=120)


def _paragraphs(content: str):
    # 与阅读器分段一致。保留标题所占下标，不能让书名和正文里的同一句串位。
    return [p.strip() for p in re.split(r"\n{2,}", content.replace("\r\n", "\n")) if p.strip()]


def _heading(line: str) -> bool:
    return bool(re.fullmatch(r"#{1,3}\s+.+|(?:第[0-9零一二三四五六七八九十百千万两〇]+[章节卷回部篇]|chapter\s+\d+)(?:\s*[：:\-.·]\s*.+)?",
                             line, re.I))


def _source(user: str, project: str, key: str) -> tuple[bytes, str]:
    manifest = pm.load_project_manifest(user, project)
    asset = pm.web_manifest(manifest)["assets"].get(key)
    if not asset or asset["type"] not in ("scene_illustration", "background"):
        raise PlateError("插图需要重新选择")
    path = Path(pm.get_project_asset_path(user, project, asset["path"]))
    if path.resolve() != path.absolute() or not path.is_file() or path.stat().st_size > 25 * 1024 * 1024:
        raise PlateError("插图文件不可用")
    try:
        return path.read_bytes(), pm.image_origin(manifest["assets"][key])
    except OSError as exc:
        raise PlateError("读取选图失败") from exc


def _scope(user: str, project: str, content: str) -> str:
    return text_digest(project_instance_key(user, project) + text_digest(content))


def _version(text_hash: str, data: bytes) -> str:
    return text_digest(text_hash + hashlib.sha256(data).hexdigest())


def find_plates(user: str, project: str, content: str, query: PlateQuery):
    data, _ = _source(user, project, query.asset)
    version = _version(_scope(user, project, content), data)
    matches = []
    title = ""
    for number, paragraph in enumerate(_paragraphs(content)):
        if _heading(paragraph):
            title = paragraph[:100]
            continue
        start = 0
        while (pos := paragraph.find(query.quote, start)) >= 0:
            if len(matches) >= 20:
                return dict(matches=matches, more=True)
            start = pos + len(query.quote)
            matches.append(dict(paragraph=number, offset=pos, version=version, title=title,
                                before=paragraph[max(0, pos-32):pos], after=paragraph[start:start+32]))
    return dict(matches=matches, more=False)


def _save_image(data: bytes, destination: Path):
    # 上传图可能含提示词、位置和 EXIF。公开版仅保留按正确方向显示的像素。
    try:
        with Image.open(io.BytesIO(data), formats=["PNG","JPEG","WEBP"]) as original:
            if original.width * original.height > 24_000_000 or getattr(original, "is_animated", False):
                raise PlateError("插页需要静态图片")
            image = ImageOps.exif_transpose(original).convert("RGBA")
            image.thumbnail((2400,2400), Image.Resampling.LANCZOS)
            image.info.clear()
            destination.parent.mkdir(parents=True, exist_ok=True)
            image.save(destination, "WEBP", quality=90)
    except (OSError, Image.DecompressionBombError, ValueError) as exc:
        raise PlateError("请更换插图或核对文件") from exc


def snapshot_plates(user: str, project: str, snapshot: str, content: str, plates: list[Plate]):
    if not plates:
        return
    paragraphs = _paragraphs(content)
    text_hash = _scope(user, project, content)
    root = pm.snapshot_sidecar_dir(snapshot)
    manifest = pm.empty_manifest()
    bindings = []
    seen = set()
    for index, plate in enumerate(plates):
        if plate.paragraph in seen or plate.paragraph >= len(paragraphs):
            raise PlateError("每段只能放一张插图")
        seen.add(plate.paragraph)
        paragraph = paragraphs[plate.paragraph]
        data, origin = _source(user, project, plate.asset)
        if (plate.version != _version(text_hash, data) or _heading(paragraph)
                or not paragraph.startswith(plate.quote, plate.offset)):
            raise PlateError("插图或原文变化，请重新核对")
        key = f"plate_{index}"
        path = f"{pm.ILLUSTRATION_DIR}/{key}.webp"
        _save_image(data, Path(pm.get_snapshot_asset_path(snapshot, path)))
        manifest["assets"][key] = dict(id=key, path=path, type="scene_illustration", targets=["web"],
                                       mimeType="image/webp", source=origin)
        bindings.append(dict(paragraph=plate.paragraph, offset=plate.offset, quote=plate.quote, alt=plate.alt, id=key))
    manifest["runtime"]["web"]["plates"] = bindings
    pm.save_manifest_to_root(root, manifest)
    pm.seal_web_images(snapshot)


def reader_plates(snapshot: str, content: str):
    source = pm.load_snapshot_manifest(snapshot)
    bindings = source["runtime"]["web"].get("plates")
    if not isinstance(bindings, list) or not bindings:
        return []
    assets = pm.web_manifest(source)["assets"]
    paragraphs = _paragraphs(content)
    result = []
    for plate in bindings[:12]:
        if (not isinstance(plate, dict) or type(plate.get("paragraph")) is not int
                or type(plate.get("offset")) is not int or plate["offset"] < 0
                or not all(isinstance(plate.get(key), str) for key in ("quote", "id", "alt"))):
            continue
        number = plate["paragraph"]
        asset = assets.get(plate["id"])
        if (asset and 0 <= number < len(paragraphs) and paragraphs[number].startswith(plate["quote"], plate["offset"])):
            result.append(dict(paragraph=number, quote=plate["quote"], offset=plate["offset"],
                               alt=plate["alt"], path=asset["path"]))
    return result
