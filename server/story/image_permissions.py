"""作者私有的版本用图记录。只核对播放器能提供的文件，保留人工判断的边界。"""
import os
import uuid
from contextlib import nullcontext
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.utils import safe_join
from story import presentation_manifest as pm


class ReviewConflict(ValueError):
    pass


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    state: Literal["confirmed", "restricted", "unreviewed"]
    note: str = Field(max_length=500)
    credit: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def require_basis(self):
        if self.state != "confirmed" and self.credit:
            raise ValueError("仅已核实的图片能附带署名")
        if self.state != "unreviewed" and not self.note.strip():
            raise ValueError("请记录授权依据或限制")
        if self.state == "unreviewed" and self.note:
            raise ValueError("撤销时不能附带说明")
        return self


class Revision(BaseModel, extra="forbid", strict=True):
    revision: str = Field(pattern=r"^(?:initial|[a-f0-9]{32})$")


class CreditEdit(Revision):
    text: str = Field(max_length=16000)


class Edit(Decision, Revision):
    images: dict[str, str] = Field(min_length=1, max_length=128)


class Record(Decision):
    digest: str


class Ledger(BaseModel, extra="forbid"):
    revision: str = "initial"
    published: str = ""
    items: dict[str, Record] = Field(default_factory=dict)


class Image(BaseModel):
    key: str
    title: str
    kind: str
    source: Literal["upload", "ai", "unknown"]
    path: str
    digest: str | None
    status: Literal["unreviewed", "confirmed", "restricted", "changed", "missing"]
    note: str = ""
    credit: str = ""


class ReviewSummary(BaseModel):
    total: int
    restricted: int
    unreviewed: int
    invalid: int


class Inventory(BaseModel):
    revision: str
    images: list[Image]
    published: bool = False

    def credit_text(self) -> str:
        return _credits(self.images)

    def summary(self) -> ReviewSummary:
        return ReviewSummary(
            total=len(self.images),
            restricted=sum(item.status == "restricted" for item in self.images),
            unreviewed=sum(item.status == "unreviewed" for item in self.images),
            invalid=sum(item.status in ("missing", "changed") for item in self.images),
        )


def _read(path: Path) -> Ledger:
    if not path.exists():
        return Ledger()
    return Ledger.model_validate_json(path.read_bytes())


def _image(root: str, key: str, asset: dict, original: dict, sealed: dict, ledger: Ledger) -> Image:
    raw = asset["path"]
    image = Image(key=key, title=str(asset.get("title") or key), kind=asset["type"], path=raw,
                  source=pm.image_origin(original), digest=None, status="missing")
    try:
        path = safe_join(root, raw)
        if not os.path.isfile(path) or os.path.realpath(path) != os.path.abspath(path):
            return image
        digest = pm.image_digest(path)
    except (OSError, ValueError):
        return image
    if raw in sealed and sealed[raw] != digest:
        image.status = "changed"
        return image
    image.digest = digest
    prior = ledger.items.get(key)
    if prior is None:
        image.status = "unreviewed"
    elif prior.digest == digest:
        image.status, image.note, image.credit = prior.state, prior.note, prior.credit
    else:
        image.status = "changed"
    return image


def _credits(images: list[Image]) -> str:
    return "\n\n".join(dict.fromkeys(row.credit for row in images if row.status == "confirmed" and row.credit))


def public_credits(snapshot: str) -> str:
    """仅返回作者确认公开且仍与本版素材相符的完整文字。核对失败不影响作品阅读。"""
    try:
        root = pm.snapshot_sidecar_dir(snapshot)
        if os.path.realpath(root) != os.path.abspath(root):
            return ""
        ledger = _read(Path(safe_join(root, ".image-permissions.json")))
        if not ledger.published:
            return ""
        manifest = pm.load_manifest_from_root(root, strict=True)
        sealed = pm.snapshot_image_digests(snapshot, strict=True)
        images = [_image(root, key, asset, manifest["assets"][key], sealed, ledger)
                  for key, asset in pm.web_manifest(manifest)["assets"].items()
                  if key in ledger.items and ledger.items[key].credit]
        return ledger.published if ledger.published == _credits(images) else ""
    except (OSError, ValueError, RecursionError):
        return ""


def review_images(snapshot: str, edit: Edit | CreditEdit | None = None) -> Inventory:
    """整批验证后一次落盘。缺图、版本冲突、旧记录不可读时不部分保存。"""
    root = pm.snapshot_sidecar_dir(snapshot)
    if not os.path.isfile(snapshot) or os.path.realpath(root) != os.path.abspath(root):
        raise ValueError("版本快照不可读")
    with manuscript_lock(snapshot, "review") if edit else nullcontext():
        if not os.path.isfile(snapshot):
            raise ReviewConflict()
        path = Path(safe_join(root, ".image-permissions.json"))
        ledger = _read(path)
        if edit and edit.revision != ledger.revision:
            raise ReviewConflict()
        manifest = pm.load_manifest_from_root(root, strict=True)
        assets = pm.web_manifest(manifest)["assets"]
        sealed = pm.snapshot_image_digests(snapshot, strict=True)
        # 保存只读回所选文件。未选文件沿用上次盘点，由下一次主动查询刷新。
        keys = list(edit.images) if isinstance(edit, Edit) else list(assets)
        if edit and not set(keys).issubset(assets):
            raise ReviewConflict()
        images = [_image(root, key, assets[key], manifest["assets"][key], sealed, ledger) for key in keys]
        if isinstance(edit, CreditEdit):
            if edit.text and edit.text != _credits(images):
                raise ReviewConflict()
            ledger.published = edit.text
        if isinstance(edit, Edit):
            for image in images:
                previous_credit = ledger.items[image.key].credit if image.key in ledger.items else ""
                if not image.digest or edit.images[image.key] != image.digest:
                    raise ReviewConflict()
                if edit.state == "unreviewed":
                    ledger.items.pop(image.key, None)
                    image.credit = ""
                else:
                    # 未编辑署名时保留同图原值。换图、撤销和改为受限都不能沿用旧署名。
                    if "credit" in edit.model_fields_set or edit.state != "confirmed":
                        image.credit = edit.credit.strip()
                    ledger.items[image.key] = Record(state=edit.state, note=edit.note.strip(),
                                                     credit=image.credit, digest=image.digest)
                image.status, image.note = edit.state, edit.note.strip()
                if previous_credit != image.credit:
                    ledger.published = ""
        if edit:
            ledger.revision = uuid.uuid4().hex
            save_json_file_atomic(str(path), ledger.model_dump())
            if _read(path) != ledger:
                raise ValueError("无法读回版本记录")
        return Inventory(revision=ledger.revision, images=images, published=bool(ledger.published))
