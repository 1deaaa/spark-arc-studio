"""外部绘图委托只读取项目事实。独立 CLI 只需契约，不加载模型或账户。"""
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from story.context_pack import CharacterId

LANDSCAPE_SIZE = "1536x1024"
SPRITE_SIZE = "1024x1536"
AssetType = Literal["background", "character_sprite", "scene_illustration", "style_reference", "scene_reference"]


ReferenceRole = Literal["style", "scene", "character", "continuity"]


class ArtReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assetId: str = Field(min_length=1, max_length=512)
    role: ReferenceRole


class ArtRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    assetType: AssetType
    prompt: str = Field(min_length=1, max_length=4000)
    characterIds: list[CharacterId] = Field(default_factory=list, max_length=8)
    sceneName: str = Field(default="", max_length=200)
    sceneIntro: str = Field(default="", max_length=1600)
    sceneConception: str = Field(default="", max_length=1600)
    nodeText: str = Field(default="", max_length=1000)
    nearbyDialogue: list[Annotated[str, Field(max_length=500)]] = Field(default_factory=list, max_length=8)
    referenceAssets: list[ArtReference] = Field(default_factory=list, max_length=10)
    useReferences: bool = Field(default=True, description="只在能实际提供参考图时使用，关闭则只保留文字画风")

    @model_validator(mode="after")
    def validate_request(self):
        if not self.prompt.strip() or len(set(self.characterIds)) != len(self.characterIds):
            raise ValueError("需要画面要求，角色编号不能重复")
        if self.assetType == "character_sprite" and len(self.characterIds) != 1:
            raise ValueError("一张立绘只能指定一个角色")
        if len({ref.assetId for ref in self.referenceAssets}) != len(self.referenceAssets):
            raise ValueError("同一张参考图只能指定一次用途")
        if not self.useReferences and self.referenceAssets:
            raise ValueError("纯文字模式不可附加参考图")
        return self


class BriefCharacter(BaseModel):
    id: str
    name: str
    hasProfile: bool


class ReferenceRoleChange(BaseModel):
    assetId: str
    requested: ReferenceRole
    actual: ReferenceRole


class ArtBrief(BaseModel):
    characters: list[BriefCharacter]
    styleText: str
    assetType: AssetType
    size: str
    formats: list[str]
    maxBytes: int
    prompt: str
    references: list[ArtReference]
    omittedReferences: list[str]
    roleChanges: list[ReferenceRoleChange] = Field(default_factory=list, exclude_if=lambda rows: not rows)
    imagesAttached: Literal[False] = False
    status: Literal["brief_only"] = "brief_only"


def prepare_art_brief(user_id: str, project_name: str, input: dict) -> ArtBrief:
    from core.character_store import existing_character_records
    from core.project_settings import check_project_settings_source, get_visual_style_settings
    from core.utils import get_project_path, get_project_worldview_path
    from story.presentation_generation import build_visual_generation_prompt, resolve_visual_references, visual_style_text
    from story.presentation_manifest import MAX_IMAGE_BYTES, SUPPORTED_IMAGE_TYPES, load_manifest_from_root

    request = ArtRequest.model_validate(input)
    check_project_settings_source(user_id, project_name)
    world = Path(get_project_worldview_path(user_id, project_name))
    if world.resolve() != world.absolute():
        raise ValueError("世界观不可用")
    style = get_visual_style_settings(user_id, project_name)
    requested = list(dict.fromkeys([*style["reference_asset_ids"], *(r.assetId for r in request.referenceAssets)]))
    records = existing_character_records(user_id, project_name) if request.characterIds or requested else {}
    names = {cid: row["name"] for cid, row in records.items() if int(cid) >= 0}
    if any(cid not in names for cid in request.characterIds):
        raise LookupError("未找到指定角色")
    references = []
    if request.useReferences and requested:
        manifest = load_manifest_from_root(get_project_path(user_id, project_name), strict=True)
        references = resolve_visual_references(
            assets=manifest["assets"], style_settings=style, character_names=names,
            references=[ref.model_dump() for ref in request.referenceAssets],
        )
    prompt, snapshot = build_visual_generation_prompt(
        user_id=user_id, project_name=project_name, asset_type=request.assetType,
        creative_prompt=request.prompt, context=request.model_dump(), references=references,
    )
    used = [ArtReference(assetId=row["assetId"], role=row["role"]) for row in references]
    used_roles = {ref.assetId: ref.role for ref in used}
    return ArtBrief(
        characters=[BriefCharacter(id=row["id"], name=row["name"], hasProfile=bool(row["profile"]))
                    for row in snapshot["characters"]],
        styleText=visual_style_text(snapshot["styleSeedPrompt"]),
        assetType=request.assetType, size=SPRITE_SIZE if request.assetType == "character_sprite" else LANDSCAPE_SIZE,
        formats=list(SUPPORTED_IMAGE_TYPES), maxBytes=MAX_IMAGE_BYTES, prompt=prompt, references=used,
        omittedReferences=[key for key in requested if key not in used_roles],
        roleChanges=[
            ReferenceRoleChange(assetId=ref.assetId, requested=ref.role, actual=used_roles[ref.assetId])
            for ref in request.referenceAssets if ref.assetId in used_roles and ref.role != used_roles[ref.assetId]
        ],
    )
