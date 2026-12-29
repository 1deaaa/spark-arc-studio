"""作者主动下载的单张绘图委托。只读取重新核对过的项目资料。"""
import base64
import hashlib
import stat
from io import BytesIO
from pathlib import Path
from tempfile import SpooledTemporaryFile, TemporaryDirectory
from typing import Annotated, Literal
from zipfile import BadZipFile, ZipFile, ZIP_STORED

from pydantic import BaseModel, ConfigDict, Field, model_validator

from story.presentation_manifest import (
    MAX_IMAGE_BYTES, SUPPORTED_IMAGE_TYPES, detect_image_type, get_project_asset_path, load_manifest_from_root,
)
from story.visual_brief import (
    LANDSCAPE_SIZE, SPRITE_SIZE, ArtBrief, ArtRequest, AssetType, ReferenceRole, prepare_art_brief,
)


class PackedReference(BaseModel, extra="forbid", strict=True):
    file: str = Field(max_length=40)
    role: ReferenceRole


SpriteFiles = Annotated[
    list[Annotated[str, Field(pattern=r"^sprite-[0-9]{1,20}-0[1-4]\.png$")]],
    Field(min_length=1, max_length=4),
]


class ArtManifest(BaseModel, extra="forbid", strict=True):
    format: Literal["sparkarc.art.v1", "sparkarc.art.v2"]
    outputFiles: SpriteFiles | None = Field(default=None, exclude_if=lambda value: value is None)
    assetType: AssetType
    size: str
    formats: list[str]
    maxBytes: int
    promptFile: Literal["prompt.txt"]
    references: list[PackedReference] = Field(max_length=10)

    @model_validator(mode="after")
    def check_outputs(self):
        if (self.format == "sparkarc.art.v2") != bool(self.outputFiles):
            raise ValueError("立绘交付清单与绘图包版本不符")
        if self.outputFiles:
            ids = {file.split("-")[1] for file in self.outputFiles}
            if (self.assetType != "character_sprite" or len(ids) != 1
                    or len(set(self.outputFiles)) != len(self.outputFiles)):
                raise ValueError("只能指定同一角色的不重复立绘候选")
        return self


class ArtReceipt(BaseModel):
    brief: ArtManifest
    extracted: bool


class ArtPackageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job: ArtRequest
    expected: ArtBrief
    outputFiles: SpriteFiles | None = None
    digests: list[str] = Field(default_factory=list, max_length=10)


class BriefChanged(ValueError):
    """作者核对后，项目资料发生了变化。"""


def _reference_files(user_id, project, brief):
    from core.utils import get_project_path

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
    from PIL import Image, ImageOps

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
    if request.outputFiles and (brief.assetType != "character_sprite" or any(
            file.split("-")[1] != request.job.characterIds[0] for file in request.outputFiles)):
        raise ValueError("候选立绘与委托角色不符")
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
            metadata = ArtManifest.model_validate({
                "format": "sparkarc.art.v2" if request.outputFiles else "sparkarc.art.v1",
                "outputFiles": request.outputFiles, "assetType": brief.assetType, "size": brief.size,
                "formats": brief.formats, "maxBytes": brief.maxBytes,
                "promptFile": "prompt.txt", "references": refs,
            })
            archive.writestr("brief.json", metadata.model_dump_json(indent=2))
            archive.writestr("prompt.txt", brief.prompt)
        output.seek(0)
        return output
    except BaseException:
        output.close()
        raise


def _read_art_files(archive: ZipFile, folder: Path | None) -> ArtManifest:
    entries = archive.infolist()
    names = {entry.filename for entry in entries}
    if len(entries) != len(names) or len(entries) > 12:
        raise ValueError("绘图包条目异常")
    for entry in entries:
        limit = {"brief.json": 16_384, "prompt.txt": 2_097_152}.get(entry.filename, MAX_IMAGE_BYTES)
        if (entry.orig_filename != entry.filename or entry.compress_type != ZIP_STORED
                or entry.compress_size != entry.file_size or not 0 < entry.file_size <= limit
                or entry.flag_bits & 1 or stat.S_ISLNK(entry.external_attr >> 16)):
            raise ValueError("绘图包文件无效")

    brief = ArtManifest.model_validate_json(archive.read("brief.json"))
    size = SPRITE_SIZE if brief.assetType == "character_sprite" else LANDSCAPE_SIZE
    if brief.size != size or brief.formats != list(SUPPORTED_IMAGE_TYPES) or brief.maxBytes != MAX_IMAGE_BYTES:
        raise ValueError("绘图规格不匹配")
    if names != {"brief.json", "prompt.txt", *(ref.file for ref in brief.references)}:
        raise ValueError("请核对绘图包清单")
    prompt = archive.read("prompt.txt").decode("utf8")
    if not prompt.strip() or "\0" in prompt:
        raise ValueError("提示词无效")
    if folder:
        (folder / "brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf8", newline="")
        (folder / "prompt.txt").write_text(prompt, encoding="utf8", newline="")
        if brief.references:
            (folder / "references").mkdir()
    for number, ref in enumerate(brief.references, 1):
        data = archive.read(ref.file)
        _, ext = detect_image_type(data, None)
        filename = f"{number:02d}{ext}"
        if ref.file != "references/" + filename:
            raise ValueError("参考图顺序或格式不匹配")
        if folder:
            # 所有落盘名由序号和文件头生成，不接受压缩包提供的路径。
            (folder / "references" / filename).write_bytes(data)
    return brief


def receive_art_package(file: str, output: str | None) -> ArtReceipt:
    """只检查结构、CRC 与文件头，图片能否解码由实际绘图工具确认。"""
    path = Path(file)
    if not path.is_file() or path.stat().st_size > 10 * MAX_IMAGE_BYTES + 3 * 1024 * 1024:
        raise ValueError("绘图包不存在或过大")
    try:
        with ZipFile(path) as archive:
            if not output:
                return ArtReceipt(brief=_read_art_files(archive, None), extracted=False)
            target = Path(output).absolute()
            if target.is_symlink() or target.exists():
                raise ValueError("请选择未使用的新目录")
            with TemporaryDirectory(dir=target.parent) as staging:
                folder = Path(staging) / "art"
                folder.mkdir(mode=0o700)
                brief = _read_art_files(archive, folder)
                folder.rename(target)
            return ArtReceipt(brief=brief, extracted=True)
    except (BadZipFile, KeyError, NotImplementedError) as exc:
        raise ValueError("绘图包缺失文件或格式无效") from exc
