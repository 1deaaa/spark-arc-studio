"""按创作问题选择项目资料。独立终端仅加载契约，读取依赖留在已鉴权的服务端。"""
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from story.arc_replay import Recording

Document = Literal["worldview", "synopsis", "beats", "outline"]
CharacterId = Annotated[str, Field(pattern=r"^[0-9]{1,20}$")]


class RouteContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=1024)
    recording: Recording


class ContextQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documents: list[Document] = Field(default_factory=list, max_length=4)
    characters: list[CharacterId] = Field(default_factory=list, max_length=20)
    cast: bool = False
    assets: bool = False
    missing_sprites: bool = Field(default=False, description="只核对尚无立绘绑定的角色，独立分页")
    question: str | None = Field(default=None, min_length=1, max_length=1024)
    route: RouteContext | None = Field(default=None, description="单独核对录制路线的写前事实，不能夹带项目级资料")
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=200)

    @model_validator(mode="after")
    def validate_request(self):
        if self.question is not None and not self.question.strip():
            raise ValueError("请填写记忆查询问题")
        project_data = any((self.documents, self.characters, self.cast, self.assets, self.missing_sprites, self.question))
        if self.route and project_data:
            raise ValueError("路线事实与全项目资料需分开查询")
        if not self.route and not project_data:
            raise ValueError("未指定要核对的资料")
        if any(len(keys) != len(set(keys)) for keys in (self.characters, self.documents)):
            raise ValueError("请移除重复的资料请求")
        return self


class CastEntry(BaseModel):
    id: str
    name: str


class CharacterCard(CastEntry):
    content: str
    relations: list[str]


class WebAsset(BaseModel):
    id: str
    type: str
    title: str
    character_id: str | None = None
    expression: str | None = None


class ContextPack(BaseModel):
    documents: dict[Document, str] = Field(default_factory=dict)
    cast: list[CastEntry] = Field(default_factory=list)
    characters: list[CharacterCard] = Field(default_factory=list)
    missing_characters: list[str] = Field(default_factory=list)
    assets: list[WebAsset] = Field(default_factory=list)
    memory: str | None = None
    next_cast: int | None = None
    next_assets: int | None = None
    missing_sprites: list[CastEntry] | None = None
    next_missing_sprites: int | None = None


def read_context(user_id: str, project_name: str, input: dict) -> ContextPack:
    from agents import reading_service
    from core.character_store import existing_character_records
    from core.character_relations import format_relation_lines
    from core.utils import get_project_path
    from story.presentation_manifest import load_manifest_from_root, missing_sprite_roles

    query = ContextQuery.model_validate(input)
    pack = ContextPack()
    end = query.offset + query.limit
    readers = {
        "worldview": reading_service.read_worldview,
        "synopsis": reading_service.read_synopsis,
        "beats": reading_service.read_beat_sheet,
        "outline": reading_service.list_chapters,
    }
    for key in query.documents:
        pack.documents[key] = readers[key](user_id, project_name)
    assets = {}
    if query.assets or query.missing_sprites:
        assets = load_manifest_from_root(get_project_path(user_id, project_name), strict=True)["assets"]
    if query.cast or query.characters or query.missing_sprites:
        records = existing_character_records(user_id, project_name)
        ids = [cid for cid in records if int(cid) >= 0]
        if query.missing_sprites:
            gaps = missing_sprite_roles({cid: records[cid]["name"] for cid in ids}, assets)
            pack.missing_sprites = [CastEntry(**row) for row in gaps[query.offset:end]]
            if end < len(gaps):
                pack.next_missing_sprites = end
        if query.cast:
            pack.cast = [CastEntry(id=cid, name=records[cid]["name"]) for cid in ids[query.offset:end]]
            if end < len(ids):
                pack.next_cast = end
        if query.characters:
            relations = reading_service.confirmed_relations(user_id, project_name)
            for cid in query.characters:
                if cid not in records:
                    pack.missing_characters.append(cid)
                    continue
                pack.characters.append(CharacterCard(
                    id=cid, name=records[cid]["name"], content=records[cid]["content"],
                    relations=format_relation_lines(cid, records, relations),
                ))
    if query.assets:
        # 演出素材只交付绑定信息，排除原图路径、生图提示词和来源参数。
        for key in sorted(assets)[query.offset:end]:
            item = assets[key]
            if not isinstance(item, dict) or item.get("id", key) != key:
                raise ValueError("演出资源标识不一致")
            pack.assets.append(WebAsset(id=key, type=item.get("type"), title=item.get("title", ""),
                                        character_id=item.get("characterId"), expression=item.get("expression")))
        if end < len(assets):
            pack.next_assets = end
    if query.route or query.question:
        from agents.story_memory import StoryMemoryFacade

        memory = StoryMemoryFacade(user_id=user_id, project_name=project_name)
        if query.route:
            pack.memory = memory.compose_scene_task_pack(route=query.route.model_dump())["text"]
            return pack
        path = Path(memory.state_path)
        if path.resolve() != path.absolute():
            raise ValueError("项目记忆不可用")
        pack.memory = memory.query_text(query.question)
    return pack
