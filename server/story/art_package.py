"""作者主动下载的单张绘图委托。只读取重新核对过的项目资料。"""
import base64
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import SpooledTemporaryFile
from zipfile import ZipFile

from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field

from core.utils import get_project_path
from story.presentation_manifest import (
    MAX_IMAGE_BYTES, SUPPORTED_IMAGE_TYPES, get_project_asset_path, load_manifest_from_root,
)
from story.visual_brief import ArtBrief, ArtRequest, prepare_art_brief


class ArtPackageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job: ArtRequest
    expected: ArtBrief
    digests: list[str] = Field(default_factory=list, max_length=10)


class BriefChanged(ValueError):
    """作者核对后，项目资料发生了变化。"""


def _reference_files(user_id, project, brief):
    if not brief.references:
        return
    assets = load_manifest_from_root(get_project_path(user_id, project), strict=True)["assets"]
    for ref in brief.references:
        asset = assets.get(ref.assetId)
        if not isinstance(asset, dict):
            raise BriefChanged()
        path = Path(get_project_asset_path(user_id, project, str(asset.get("path") or "")))
        if path.resolve(strict=True) != path.absolute() or not path.is_file():
            raise ValueError("参考图不可用")
        with path.open("rb") as source:
            data = source.read(MAX_IMAGE_BYTES + 1)
        if not 0 < len(data) <= MAX_IMAGE_BYTES:
            raise ValueError("参考图大小异常")
        yield ref, data, hashlib.sha256(data).hexdigest()


def _inspect_image(data, *, preview):
    """预览和导出使用相同的文件类型与像素限制。"""
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > 24_000_000 or getattr(image, "is_animated", False):
                raise ValueError("只支持静态参考图，最多 2400 万像素")
            if not preview:
                ext = SUPPORTED_IMAGE_TYPES[image.get_format_mimetype()]
                image.verify()
                return ext
            image.thumbnail((240, 240))
            thumb = ImageOps.exif_transpose(image).convert("RGBA")
            thumb.info.clear()
            result = BytesIO()
            thumb.save(result, format="PNG")
            return base64.b64encode(result.getvalue()).decode("ascii")
    except (Image.DecompressionBombError, SyntaxError, KeyError) as exc:
        raise ValueError("参考图格式异常") from exc


def build_art_package(user_id: str, project: str, request: ArtPackageRequest, *, preview: bool):
    brief = prepare_art_brief(user_id, project, request.job.model_dump())
    if brief != request.expected:
        raise BriefChanged()
    images = _reference_files(user_id, project, brief)
    if preview:
        return [{"digest": digest, "png": _inspect_image(data, preview=True)} for _, data, digest in images]
    if len(request.digests) != len(brief.references):
        raise BriefChanged()
    # 先完整打包，缺图时不能把半份委托当成可交付结果。大量原图转入临时文件。
    output = SpooledTemporaryFile(max_size=4 * 1024 * 1024)
    try:
        with ZipFile(output, "w") as archive:
            refs = []
            for index, (ref, data, digest) in enumerate(images):
                if digest != request.digests[index]:
                    raise BriefChanged()
                ext = _inspect_image(data, preview=False)
                name = f"references/{index+1:02d}{ext}"
                archive.writestr(name, data)
                refs.append({"file": name, "role": ref.role})
            metadata = {
                "format": "sparkarc.art.v1", "assetType": brief.assetType, "size": brief.size,
                "formats": brief.formats, "maxBytes": brief.maxBytes,
                "promptFile": "prompt.txt", "references": refs,
            }
            archive.writestr("brief.json", json.dumps(metadata, ensure_ascii=False, indent=2))
            archive.writestr("prompt.txt", brief.prompt)
        output.seek(0)
        return output
    except BaseException:
        output.close()
        raise
