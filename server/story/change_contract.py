"""作者审阅与外部改稿命令共享的值对象。"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Channel = Literal["cli", "mcp"]
REQUEST = r"^[A-Za-z0-9_-]{1,64}$"


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    offset: int | None = Field(default=None, ge=0, strict=True, description="基线正文从 0 起的 Unicode 码点偏移；省略时原文须唯一")
    search: str = Field(min_length=1, max_length=4096)
    replacement: str = Field(min_length=1, max_length=4096)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    edits: list[Edit] = Field(min_length=1, max_length=32)
    group: str | None = Field(default=None, min_length=1, max_length=80, description="作者可见的改稿组名")
    requires: list[Annotated[str, Field(pattern=REQUEST)]] | None = Field(
        default=None, min_length=1, max_length=9, description="须先完整采纳且正文版本仍一致的先行提案编号"
    )


ReviewScope = Annotated[str | None, Field(
    pattern=r"^[a-f0-9]{64}$", exclude_if=lambda value: value is None,
    description="从 change.inspect 原样带回 review_scope，防止同名同文的稿件送错项目。不能代替授权。",
)]


class ReviewSnapshot(BaseModel):
    content: str
    revision: str
    review_scope: ReviewScope = None


class ExternalProposal(Proposal):
    review_scope: ReviewScope = None


class ProfileDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    character_id: int = Field(ge=0, le=999999999999999999)
    name: str = Field(min_length=1, max_length=256)
    original: str = Field(min_length=1, max_length=2097152)
    content: str = Field(min_length=1, max_length=2097152)
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")


class ImageDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str = Field(min_length=1, max_length=512)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    before: str = Field(max_length=512, pattern=r"^[\w-]+$")
    after: str = Field(max_length=512, pattern=r"^[\w-]+$")
    lines: list[Annotated[int, Field(ge=1)]] = Field(min_length=1, max_length=32)
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")


class SettingDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    original: str = Field(min_length=1, max_length=2097152)
    content: str = Field(min_length=1, max_length=2097152)
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")


class WorldDraft(SettingDraft):
    offset: int = Field(ge=0)


class OutlineDraft(SettingDraft):
    group: int = Field(ge=1)
    unit: int = Field(ge=1)


class DialogueSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_index: int = Field(ge=0)
    scene: str = Field(min_length=1, max_length=512)
    ordinal: int = Field(ge=0)
    choices: list[Annotated[str, Field(max_length=4096)]] = Field(max_length=128)
    search: str = Field(min_length=1, max_length=4096)
    replacement: str = Field(min_length=1, max_length=4096)


class ProfileDialogueEdit(DialogueSelection):
    speaker: str = Field(min_length=1, max_length=256)
    offset: int = Field(ge=0, description="相对所选对白开头的 Unicode 码点偏移")


class ProfileDialogueProposal(Proposal):
    edits: list[ProfileDialogueEdit] = Field(min_length=1, max_length=32)


class SpeakerEdits(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=REQUEST)
    path: str = Field(min_length=1, max_length=512)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    speaker: str = Field(min_length=1, max_length=256)
    unit_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    lines: list[DialogueSelection] = Field(min_length=1, max_length=32)


class ReplayEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=REQUEST)
    path: str = Field(min_length=1, max_length=512)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    steps: list[Annotated[int, Field(ge=0)] | None] = Field(max_length=4096)
    address: list[Annotated[int, Field(ge=0)]] = Field(min_length=2, max_length=256)
    search: str = Field(min_length=1, max_length=4096)
    replacement: str = Field(min_length=1, max_length=4096)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=REQUEST)
    digest: str
    action: Literal["apply", "reject", "reverse"]
    selected: list[int] = Field(default_factory=list, max_length=32)


class RelocatedEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    index: int = Field(ge=0, lt=32)
    offset: int = Field(ge=0)


class Relocation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=REQUEST)
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    revision: str = Field(pattern="^[a-f0-9]{64}$")
    targets: list[RelocatedEdit] = Field(min_length=1, max_length=32)


class BatchDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    items: list[Decision] = Field(min_length=2, max_length=10)


class EditLocation(BaseModel):
    line: int = Field(ge=1)
    column: int = Field(ge=1)


class DialogueChange(BaseModel):
    line: int
    scene: str
    choices: list[str]


class ReviewImage(BaseModel):
    id: str
    type: str
    path: str
    title: str


class ReviewShot(BaseModel):
    line: int
    scene: str
    speaker: str
    quote: str
    choices: list[str]
    sources: list[int]
    conditional: bool


class ImageComparison(BaseModel):
    # 只在作者对照时生成，避免把台词复制到提案、命令回执或收件箱。
    sources: dict[int, list[str]] = Field(default_factory=dict)
    shots: list[ReviewShot] = Field(default_factory=list)


class ImageSwap(BaseModel):
    before: ReviewImage
    after: ReviewImage
    fingerprint: str
    affected_lines: list[int]
    affected_count: int


class ChangeImpact(BaseModel):
    image_swap: ImageSwap | None = None
    kind: Literal["arc", "novel", "character", "worldview", "outline"]
    outline_scene: str | None = None
    character_name: str | None = None
    lines: int
    dialogues: list[DialogueChange] = Field(default_factory=list)
    options: int = 0
    jumps: int = 0
    actions: int = 0
    visuals: int = 0


class ChangeReceipt(BaseModel):
    request_id: str
    digest: str
    proposal: Proposal
    impact: ChangeImpact | None = None
    locations: list[EditLocation] = Field(default_factory=list)
    source: Literal["cli", "mcp", "reverse", "author", "native"]
    status: Literal["preview", "pending", "applying", "verify", "committed", "rejected", "conflict"]
    selected: list[int] = Field(default_factory=list)
    revision: str | None = None
