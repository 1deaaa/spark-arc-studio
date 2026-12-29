"""只列出已经审定的命令。模型授权仍由工具注册表负责。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal

from story.adaptation import AdaptationInput, AdaptationReport
from story.arc_references import LinkPreview, ReferenceInput, ReferencePage
from story.arc_objects import ObjectPage
from story.presentation_audit import ImageReferenceInput, ImageReferencePage
from story.arc_recut import ArcCutPlan, CutReport
from story.passage import PassageQuery, PassageLocation, PassageReference, PassageImpact, ImpactBatch, ImpactPage
from story.work_search import SearchInput, SearchPage
from story.work_inventory import Inventory, ManuscriptSummary, PublicationCheck, OutlinePlan, WritingReceipts
from story.workspace_check import WorkspaceCheck
from story.sample import SamplePreview
from story.arc_replay import Recording, ReplayReport
from story.route_check import Report
from story.novel_archive import ArchiveReport
from story.manuscript import Preview, RecutPlan, RecutReport
from story.change_contract import REQUEST, ChangeReceipt, ExternalProposal, ReviewScope, ReviewSnapshot
from story.game_check import CheckReport, Issue
from story.game_bindings import EventCoverage, HostSample
from story.game_package import CursorChange, PackageReceipt
from story.trial_bookmark import BookmarkReport, TrialBookmark, TrialCase, TrialPair
from story.game_review import FeedbackReport, ReaderFocus, ReplayPoint, ReviewPlan
from story.thread_revision import ThreadBrief
from story.idea_contract import IdeaFile, IdeaSequence
from story.game_voice import GameCaptions, CaptionCheck, CaptionReview, VoiceMap, VoiceRequest, VoiceCheck
from story.dialogue_cues import TranslationCheck, TranslationSheet
from story.recording_guide import GuideQuery, RecordingSheet, VoiceGuide
from story.context_pack import ContextQuery, ContextPack
from story.art_package import ArtReceipt
from story.visual_brief import ArtRequest, ArtBrief
from .bench import BenchReport
from .guides import Topic
from .skill_install import Host, InstallReport

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BenchInput(Arguments):
    baseline: str | None = Field(default=None, min_length=1, description="离线对照的同版 bench run 报告路径，最大 2 MiB")


class WorkspaceCheckInput(Arguments):
    revision: str = Field(min_length=1, max_length=80, description="客户端预期的示例版本，例如 fog-1")


class InventoryInput(Arguments):
    offset: int = Field(default=0, ge=0, description="从零开始的清单位置")
    limit: int = Field(default=50, ge=1, le=200, description="每页稿件数，最多 200")


class ManuscriptListInput(InventoryInput):
    unit_id: str | None = Field(default=None, pattern="^[0-9a-f]{64}$", description="按稿件身份查找当前路径")


class WritingReceiptInput(InventoryInput):
    attention_only: bool = Field(default=False, description="只列需要核对的回执，包括未核实和缺失项")


class OutlinePlanInput(InventoryInput):
    format: Literal["novel", "arc"] = Field(description="底稿格式，novel 为小说 Markdown，arc 为剧本")


class ReadChapterSceneInput(Arguments):
    chapter_index: int = Field(ge=0, description="逻辑大纲故事分组索引（从 0 开始），不是物理文件夹名、chapter 字段或文件名排序")
    scene_index: int | None = Field(default=None, ge=0, description="逻辑大纲故事单元索引（从 0 开始）。不提供则读取整个逻辑分组对应的正文文件；剧本模式对应场景文件，小说模式对应章节文件")


class ReadChapterOutlineRawInput(Arguments):
    chapter_index: int = Field(ge=0, description="逻辑大纲故事分组索引（从 0 开始），对应大纲.txt 中 ## Chapter 的顺序；不是物理文件夹名或文件名排序")


class CharacterInput(Arguments):
    character_name: str = Field(min_length=1, max_length=256, description="完整角色名")
    character_id: str | None = Field(default=None, pattern=r"^-?[0-9]{1,20}$", description="同名时传入已核对的角色编号，须与姓名匹配")


class ArtInput(Arguments):
    input: ArtRequest = Field(description="画面需求 JSON 文件或 -，包含 assetType、prompt 及可选参考图和场景上下文")


class ContextInput(Arguments):
    input: ContextQuery = Field(description="资料请求 JSON 文件或 -，按需选择 documents、cast、characters、assets、missing_sprites、question")


class InstallInput(Arguments):
    host: Host = Field(description="项目技能宿主名称，按 schema 中的 host 选择")
    directory: str = Field(min_length=1, description="已有的本地工程根目录")
    apply: bool = Field(default=False, description="确认添加缺失文件，默认只预览")


ProbeHost = Literal["codebuddy", "opencode", "opencode-desktop"]


class AgentLinkInput(Arguments):
    purpose: Literal["line", "thread"] = Field(default="line", description="仅允许单句 line 或伏笔试改 thread")
    origin: str = Field(description="本机工作台来源，包含明确端口",
                        pattern=r"^http://(?:localhost|127\.0\.0\.1):[1-9][0-9]{0,4}$")


class LinkReport(Arguments):
    status: Literal["closed", "expired", "cancelled", "unavailable"]
    attempts: int = 0


class PublicLine(Arguments):
    speaker: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=2048)


class LineBrief(Arguments):
    format: Literal["sparkarc.rehearsal.line.v1"]
    tone: Literal["restrained", "urgent", "wry"]
    heard: list[PublicLine] = Field(max_length=8)
    line: PublicLine


class LineInput(Arguments):
    input: LineBrief = Field(description="排练导出的单句委托 JSON 或 -")
    run: bool = Field(default=False, description="允许使用本机 CodeBuddy 登录状态和额度执行一次，否则只预览")


class ThreadInput(Arguments):
    input: ThreadBrief = Field(description="作者选中的伏笔及兑现原句，不含项目路径或私人批注")
    run: bool = Field(default=False, description="明确使用本机 CodeBuddy 账号和额度试改一次，默认预览")


class WritingReport(Arguments):
    status: Literal["preview", "completed", "cancelled", "timeout", "denied", "invalid", "failed", "missing", "auth_required"]
    candidate: str | None = None
    cancellation: Literal["none", "unconfirmed", "acknowledged"] = "none"


class LineReport(WritingReport):
    request: LineBrief


class ThreadReport(WritingReport):
    request: ThreadBrief


class AgentProbeInput(Arguments):
    host: ProbeHost = Field(description="本机已安装的可信助手")


class AgentProbeReport(Arguments):
    host: ProbeHost
    status: Literal["ready", "missing", "timeout", "incompatible", "failed"]
    image_input: bool | None = None
    load_session: bool | None = None


class GuideInput(Arguments):
    topic: Topic = Field(default="start", description="入门 start、跨稿协作 workflow、小说 novel、互动 interactive、游戏 unity、接入 access 或单个专家主题")


class InspectInput(Arguments):
    path: str = Field(min_length=1, max_length=512, description="正文相对路径")


class LinkInput(InspectInput, InventoryInput):
    limit: int = Field(default=50, ge=1, le=200, description="每页标题与跳转声明数，最多 200")


class SummaryInput(ManuscriptListInput):
    path: str | None = Field(default=None, min_length=1, max_length=512, description="正文相对路径，可改传 unit_id")
    limit: int = Field(default=50, ge=1, le=200, description="每页场景数，最多 200")


class ObjectInput(SummaryInput):
    limit: int = Field(default=50, ge=1, le=200, description="每页稿内对象数")
    ref_id: str | None = Field(default=None, pattern="^[0-9a-f]{32}$", description="仅查找指定对象")


class ReplayInput(InspectInput, InventoryInput):
    input: Recording = Field(description="工作台复制的路线 JSON 文件，- 表示标准输入")
    limit: int = Field(default=50, ge=1, le=200, description="每页回放位置数，最多 200")


class ReviewInspectInput(InspectInput):
    review_scope: ReviewScope = None


class RequestIdInput(Arguments):
    request_id: str = Field(pattern=REQUEST, description="项目内唯一请求编号")


class StatusInput(RequestIdInput):
    review_scope: ReviewScope = None


class ProposeInput(RequestIdInput):
    input: ExternalProposal = Field(description="包含 path、base、review_scope 和 edits 的对象，CLI 传 JSON 文件路径或 - 从标准输入读取")
    dry_run: bool = Field(default=False, description="预览且不保存提案")


class SeriesCompareInput(Arguments):
    previous: str = Field(min_length=1, description="当初参考的系列设定文件")
    book: str = Field(min_length=1, description="本书选定模块的设定快照")
    incoming: str = Field(min_length=1, description="希望核对的来稿")


class SeriesEntry(BaseModel):
    n: int
    state: Literal["same", "unknown", "diverged", "upstream", "localOnly"]
    in_book: bool
    in_previous: bool
    whole: bool
    lines: list[int]


class SeriesReport(BaseModel):
    entries: list[SeriesEntry]


class AdaptationArgs(Arguments):
    input: AdaptationInput = Field(description="本机改编对照 JSON 文件或 -，含关联来源、目标基线、当前值和候选")


class GameBatchInput(Arguments):
    input: list[str] = Field(min_length=1, max_length=128, description="JSON 路径数组文件或 -，每项为相对工作目录或绝对路径的剧情目录")
    plan: bool = Field(default=False, description="只显示清单中的范围，不打开剧情目录")
    only: str | None = Field(default=None, min_length=1, max_length=512, description="按清单序号选择，例如 1,3-5，从 1 开始")
    previous: str | None = Field(default=None, min_length=1, description="上次本机 game batch JSON 报告，仅跳过内容未变且上次通过的目录")
    stop_on_error: bool = Field(default=False, description="遇到首个失败或无效项后不再读取后续目录")

    @model_validator(mode="after")
    def validate_selection(self):
        self.selected()
        return self

    def selected(self) -> set[int]:
        if self.only is None:
            return set(range(1, len(self.input) + 1))
        import re
        result = set()
        for part in self.only.split(","):
            match = re.fullmatch(r"([1-9][0-9]{0,2})(?:-([1-9][0-9]{0,2}))?", part.strip())
            if not match:
                raise ValueError("请按清单序号选择")
            first, last = int(match[1]), int(match[2] or match[1])
            if not first <= last <= len(self.input):
                raise ValueError("序号超出清单范围")
            result.update(range(first, last + 1))
        return result


class BatchDetails(BaseModel):
    source: str
    revision: str | None = None
    routes: int = 0
    issues: int = 0
    first_issue: Issue | None = None
    error: str | None = None


class GameBatchItem(BatchDetails):
    status: Literal["passed", "failed", "invalid"]


class GameBatchRow(BatchDetails):
    index: int = Field(ge=1, le=128)
    status: Literal["passed", "failed", "invalid", "planned", "unchanged", "excluded", "stopped"]
    fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class GameBatchReport(BaseModel):
    items: list[GameBatchRow] = Field(max_length=128)
    failed: int
    checked: int
    full: bool
    retry: list[int]


class HandoffBinding(Arguments):
    manifest: str | None = Field(default=None, min_length=1, description="用宿主自己的 actions.json 核对交接单，默认用样例清单")


class GameReportInput(HandoffBinding):
    handoff: str = Field(min_length=1, description="原始工作台交接单")
    previous: str | None = Field(default=None, min_length=1, description="上一版交接单，比较预期和各条路线首处试演差异")
    unity_log: str | None = Field(default=None, min_length=1, description="本次 Unity 路线验证日志")
    godot_log: str | None = Field(default=None, min_length=1, description="本次 Godot 路线验证日志")
    unity_host_log: str | None = Field(default=None, min_length=1, description="Unity 实际游戏宿主验证日志，配合同版 unity_log")
    godot_host_log: str | None = Field(default=None, min_length=1, description="Godot 实际游戏宿主验证日志，配合同版 godot_log")
    unity_save_log: str | None = Field(default=None, min_length=1, description="Unity 重开前写入试演存档的独立日志，配合 unity_log 读档日志")
    godot_save_log: str | None = Field(default=None, min_length=1, description="Godot 重开前写入试演存档的独立日志，配合 godot_log 读档日志")
    output: str = Field(min_length=1, description="新建的作者回执 JSON 文件")
    note: str = Field(default="", max_length=2048, description="给作者的说明，列出玩家可感知的变化和未实现项")


class ReplayChanges(BaseModel):
    saves: CursorChange | None = Field(default=None, exclude_if=lambda value: value is None)
    script: bool
    intent: bool
    updated: list[int]
    added: list[int]
    removed: int
    first: list[ReplayPoint] = Field(default_factory=list, exclude_if=lambda value: not value)


class HostObservation(BaseModel):
    samples: list[HostSample] | None = Field(default=None, max_length=3, exclude_if=lambda value: value is None)
    line: int = Field(ge=1)
    kind: Literal["action", "state", "rejected"]
    count: int = Field(ge=0)


class GameReport(BaseModel):
    lost_ack: list[Literal["Unity", "Godot"]] = Field(default_factory=list, exclude_if=lambda value: not value)
    host: dict[Literal["Unity", "Godot"], list[HostObservation]] = Field(
        default_factory=dict, exclude_if=lambda value: not value)
    format: Literal["sparkarc.replay.v1"] = "sparkarc.replay.v1"
    baseline: str
    engines: list[Literal["Unity", "Godot"]]
    recovery: dict[Literal["Unity", "Godot"], Literal["memory", "restart"]] = Field(
        default_factory=dict, exclude_if=lambda value: not value)
    routes: int
    event_coverage: EventCoverage | None = Field(default=None, exclude_if=lambda value: value is None)
    note: str
    changes: ReplayChanges | None = Field(default=None, exclude_if=lambda value: value is None)


class ReadingCard(Arguments):
    format: str
    questions: list[str] = Field(min_length=1)


class ReadingCardInput(Arguments):
    input: ReadingCard = Field(description="审稿笺 JSON 文件或 -，只允许格式和问题编号，最多 2 KiB")
    language: Literal["zh-CN", "en-US", "ja-JP", "ko-KR"] = Field(default="zh-CN", description="阅读语言")


class ReadingQuestions(BaseModel):
    questions: dict[str, str]
    evidence: str


class CaptionInput(Arguments):
    input: GameCaptions = Field(description="作者授权的 captions.json 或 -")
    package: str = Field(min_length=1, description="目标游戏包 story.json")


class CaptionCarryInput(CaptionInput):
    previous_package: str = Field(min_length=1, description="与字幕对应的旧版 story.json")
    output: str | None = Field(default=None, min_length=1, description="另存可沿用的字幕。不指定时只核对")


class VoiceCheckInput(Arguments):
    input: VoiceMap | Annotated[list[VoiceMap], Field(min_length=1, max_length=2)] = Field(
        description="单个配音位置表或同一选段的两条路线位置表数组，JSON 文件或 -")
    package: str = Field(min_length=1, description="同版游戏包 story.json")
    clips: str = Field(min_length=1, description="授权检查的单一语言录音目录，只核对顶层文件")


class VoiceStageInput(VoiceCheckInput):
    output: str = Field(min_length=1, description="新的离线输出目录，包含两端通用的 voices 目录")


class StagedVoices(BaseModel):
    revision: str
    language: str
    count: int
    output: str


class VoiceBindInput(Arguments):
    input: VoiceRequest = Field(description="选段 ARC、路线与录制位置 JSON 文件或 -")


class TranslationCheckInput(Arguments):
    input: TranslationSheet = Field(description="助手返回的译文 JSON 或 -，最多 4 MiB")
    template: str = Field(min_length=1, description="原始译文模板文件，最多 4 MiB")


class RecordingGuideInput(GuideQuery, Arguments):
    input: RecordingSheet | list[RecordingSheet] = Field(description="录制单 JSON 文件或录制单数组，也可传 -，合计最多 4 MiB")


class IdeaBuildInput(Arguments):
    input: IdeaFile | IdeaSequence = Field(
        discriminator="format", description="单幕作品或连演稿 JSON 文件或 -，不含项目身份与版本，总计最多 256 KiB",
    )
    output: str = Field(min_length=1, description="生成新的交接单 JSON，不附带灵感和独立小说原文")


class ReviewSource(Arguments):
    context: str | None = Field(default=None, min_length=1, description="本地 story context 的 JSON 输出或 data 快照")
    novel: str | None = Field(default=None, min_length=1, description="核对选段用的单份本地小说原稿")
    include_quotes: bool = Field(default=False, description="已获授权时，附带核对通过的短引文")
    source: str = Field(min_length=1, description="已准备好 story.arc、routes.json 和 actions.json 的剧情目录")
    intent: str = Field(default="", max_length=2048, description="交给作者核对的设计说明")


class RevisionSource(ReviewSource):
    parent: str | None = Field(default=None, min_length=1, description="实际起稿时使用的原交接单，仅携带来源摘要")


class BundleUnit(RevisionSource):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$", description="可移植的固定单元标识")
    title: str = Field(min_length=1, max_length=128, pattern=r"\S", description="作者看到的作品名")
    review: str | None = Field(default=None, min_length=1, description="可选，改编手记计划文件")
    include_quotes: bool = Field(default=False, strict=True, description="仅在获准分享时显式设为 true")


class BundleInput(Arguments):
    input: list[BundleUnit] = Field(min_length=1, max_length=128, description="本地可信清单 JSON 数组或 -")
    output: str = Field(min_length=1, description="新建整批交付目录，任何一项失败都不发布")

    @model_validator(mode="after")
    def unique_ids(self):
        if len(set(unit.id for unit in self.input)) != len(self.input):
            raise ValueError("交付单元 ID 重复")
        return self


class BundleItem(GameBatchItem):
    id: str


class BundleReport(BaseModel):
    output: str | None
    items: list[BundleItem]
    failed: int


class FeedbackInput(ReviewSource):
    input: ReviewPlan = Field(description="交付时的改编说明 JSON")
    feedback: str = Field(min_length=1, description="作者下载的 SparkArc.feedback.json")


class HandoffSource(RevisionSource):
    input: ReviewPlan | None = Field(default=None, description="可选，改编说明 JSON，按路线核对场景及引用")


class HandoffInput(HandoffSource):
    output: str = Field(min_length=1, description="新建供 Web 打开和试玩的交接单 JSON")


class GameInitInput(HandoffBinding):
    handoff: str | None = Field(default=None, min_length=1, description="工作台创作交接单，不能同时指定 source")
    output: str = Field(min_length=1, description="新建本地交付目录，禁止覆盖")
    source: str | None = Field(default=None, min_length=1, description="含 story.arc、actions.json 和 routes.json 的目录，默认使用雾港样例")


class GameInitReceipt(BaseModel):
    output: str | None
    package: PackageReceipt
    check: CheckReport
    files: list[str]


class YarnBuildInput(Arguments):
    source: str = Field(min_length=1, description="本地单份 .yarn 原稿，首节点作为入口")
    output: str = Field(min_length=1, description="新建交接单，不改原稿")


class YarnIssue(BaseModel):
    line: int
    reason: str


class YarnReport(BaseModel):
    notes: list[YarnIssue]
    delivery: GameInitReceipt | None


class GameSyncInput(Arguments):
    directory: str = Field(min_length=1, description="game init 创建的交付根目录")
    source: str | None = Field(default=None, min_length=1, description="新版剧情目录，默认读取交付目录内的 source")
    handoff: str | None = Field(default=None, min_length=1, description="新版创作交接单，与 source 互斥")
    resolve: Literal["incoming"] | None = Field(default=None, description="仅当明确选择整份来稿时使用 incoming，必须带同一选项重新预览")
    apply: bool = Field(default=False, description="按预览结果更新现有剧情文件，须同时提交 plan")
    plan: str | None = Field(default=None, pattern="^[a-f0-9]{64}$", description="预览返回的计划摘要")


HandoffPart = Literal["script", "routes", "intent"]


class HandoffComparison(BaseModel):
    state: Literal["same", "matched", "unbased", "diverged"]
    different: list[HandoffPart]
    local_edits: list[HandoffPart] | None = None
    incoming_edits: list[HandoffPart] | None = None


class GameSyncReceipt(BaseModel):
    status: Literal["invalid", "conflict", "preview", "current", "stale", "applied", "rolled_back", "incomplete"]
    package: PackageReceipt
    check: CheckReport
    plan: str | None = None
    changed: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    comparison: HandoffComparison | None = Field(default=None, exclude_if=lambda value: value is None)
    previous_revision: str | None = None
    intent_changed: bool = False
    routes_added: list[str] = Field(default_factory=list)
    routes_changed: list[str] = Field(default_factory=list)
    routes_removed: list[str] = Field(default_factory=list)
    actions_added: list[str] = Field(default_factory=list)
    actions_removed: list[str] = Field(default_factory=list)


class ReproduceInput(Arguments):
    input: TrialCase | TrialPair = Field(discriminator="format", description="作者提供的含稿复测包或事件对照包，最多 256 KiB")
    after: str | None = Field(default=None, min_length=1, description="配合单份等待记录，指定同稿收到事件后的含稿复测包")
    output: str = Field(min_length=1, description="写入新交接单，保留复测时的停留状态")


class ProposalInput(Arguments):
    handoff: str = Field(min_length=1, description="原始工作台交接单")
    proposal: str = Field(min_length=1, description="待交回的分支改稿文件")


class ProposalReport(BaseModel):
    baseline: str
    changes: int
    full_consequences: int
    scope: Literal["version_choices_fields"] = "version_choices_fields"
    needs_author_preview: Literal[True] = True


class ArrivalInput(Arguments):
    baseline: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$", description="作者定位单中的交接版本")
    handoff: str = Field(min_length=1, description="作者提供的同版交接单文件")
    line: int = Field(ge=1, description="试演台显示的 ARC 对白原稿行号，从 1 开始")


class ArrivalReport(BaseModel):
    baseline: str
    source_revision: str
    routes_checked: int
    points: list[ReaderFocus]
    invalid_routes: list[str]


class BookmarkInput(Arguments):
    file: str | None = Field(default=None, min_length=1, description="普通书签须提供同版 ARC，含稿复测包省略")
    input: TrialBookmark | TrialCase = Field(discriminator="format", description="试玩书签或含稿复测包 JSON 文件或 -，最多 256 KiB")

    @model_validator(mode="after")
    def check_source(self):
        if isinstance(self.input, TrialBookmark) != (self.file is not None):
            raise ValueError("普通书签须指定同版 ARC，含稿复测包不能再指定另一份剧本")
        return self


class GameInput(Arguments):
    file: str = Field(min_length=1, description="本机 ARC 稿件")
    output: str = Field(min_length=1, description="新建 JSON 数据包，拒绝覆盖已有文件")


class GameCheckInput(Arguments):
    previous_package: str | None = Field(default=None, min_length=1, description="上一版剧情包，配合旧存档只读核对续玩风险")
    bindings: bool = Field(default=False, description="列出本稿动作调用位置、场景规则和复测路线")
    previous_manifest: str | None = Field(default=None, min_length=1, description="按当前剧情比对上版宿主清单，只列接入变化")
    origins: str | None = Field(default=None, min_length=1, description="重编稿的 sources.json，配合 --source 回查原场次")
    source: str | None = Field(default=None, min_length=1, description="可选的 ARC 原稿，重新编译核对版本与行号")
    routes: str | None = Field(default=None, min_length=1, description="可选的跨引擎验收路线 JSON")
    package: str = Field(min_length=1, description="由 game build 生成的本机 JSON")
    manifest: str = Field(min_length=1, description="游戏动作清单")
    save: str | None = Field(default=None, min_length=1, description="可选的游戏存档")


class ManuscriptInput(Arguments):
    file: str = Field(min_length=1, description="本机 TXT 或 Markdown 原稿")
    encoding: str = Field(default="auto", description="原文编码，默认自动检测")
    starts: str | None = Field(default=None, description="按升序填写章节起始行，逗号分隔，从 1 开始")
    order: str | None = Field(default=None, description="重排后的章节起始行，逗号分隔")


class ArcCutInput(Arguments):
    input: ArcCutPlan = Field(description="重编方案 JSON 文件或 -，scenes 按新稿顺序列出 unit_id、revision、scene_index")


class RecutInput(Arguments):
    input: RecutPlan = Field(description="重编方案 JSON 文件或 -，包含有序稿件身份 units 和可选 starts、order")


class SpriteCheckInput(Arguments):
    files: str | None = Field(default=None, min_length=1, max_length=640,
                              description="复制委托的候选文件名，用半角逗号分隔，支持代号。与 --roles、--package 互斥")
    package: str | None = Field(default=None, min_length=1, description="按立绘补画包逐张核对，不能同时指定角色列表")
    directory: str = Field(min_length=1, description="本机候选目录，只检查第一层的 sprite- 开头文件，最多 16 张")
    roles: str | None = Field(default=None, max_length=335, pattern=r"^[0-9]{1,20}(,[0-9]{1,20}){0,15}$",
                              description="预期角色编号，用半角逗号分隔")


class SpriteCheckRow(BaseModel):
    file: str
    character: str | None = None
    width: int | None = None
    height: int | None = None
    error: str | None = None


class SpriteCheckReport(BaseModel):
    missing_files: list[str] | None = Field(default=None, exclude_if=lambda value: value is None)
    candidates: list[SpriteCheckRow]
    missing: list[str]
    ready: bool


class ReceiveArtInput(Arguments):
    file: str = Field(min_length=1, description="作者交付的 *.art.zip 绘图包")
    output: str | None = Field(default=None, min_length=1, description="可选的本机新目录，省略时仅核对，不落盘")


class VerifyArchiveInput(Arguments):
    file: str = Field(min_length=1, description="本机的小说作者存档 ZIP 文件")


class CheckRouteInput(Arguments):
    bundle: str = Field(min_length=1, description="本机样例目录")
    route: str = Field(min_length=1, description="路线编号")
    revision: str = Field(min_length=1, description="期望的作品版本")
    variant: Literal["source", "broken", "fixed"] = Field(default="source", description="原稿 source、错误版 broken 或修复版 fixed")


class Capability(BaseModel):
    name: str
    description: str
    effect: str
    mcp_name: str | None


class Discovery(BaseModel):
    channel: Literal["cli", "mcp"]
    project: str
    commands: list[Capability]


@dataclass(frozen=True)
class Command:
    name: str
    description: str
    arguments: type[Arguments]
    project: bool
    result_type: type
    local: bool = False
    effect: str = "read"
    mcp_name: str | None = None
    example_args: tuple[str, ...] = ()
    input_limit: int = 2 * 1024 * 1024

    def example(self) -> list[str]:
        target = ["--project", "示例"] if self.project else []
        return [*self.name.split("."), *target, *self.example_args, "--json"]

    def describe(self) -> dict:
        from pydantic import TypeAdapter

        return {
            "command": self.name, "description": self.description,
            "project_required": self.project, "local": self.local, "effect": self.effect, "mcp_name": self.mcp_name,
            "example_argv": self.example(),
            "input": self.arguments.model_json_schema(),
            "output": TypeAdapter(self.result_type).json_schema(),
        }


ARC_CUT = Command("script.recut", "按场景重编独立剧本，预览来源行段和跳转冲突", ArcCutInput, True, CutReport,
                  mcp_name="preview_arc_recut", example_args=("--input", "剧本重编.json"))
RECUT = Command("novel.recut", "只读预览小说拆章合章的来源范围", RecutInput, True, RecutReport,
                mcp_name="preview_chapter_recut", example_args=("--input", "重编.json"))
DISCOVER = Command("workspace.capabilities", "查看当前凭证在指定项目已获授权的命令", Arguments,
                   True, Discovery, mcp_name="workspace_capabilities")
DOCTOR = Command("workspace.check", "检查工作区目录、样例和可选模型配置", WorkspaceCheckInput, True, WorkspaceCheck,
                 example_args=("--revision", "fog-1"))
SAMPLE = Command("sample.preview", "检查当前工作区示例版本、重名和目录权限", Arguments, True, SamplePreview)
REPLAY = Command("work.replay", "按稿件版本复现 Web 选择与结构跳转，不触发动作", ReplayInput, True, ReplayReport, mcp_name="replay_manuscript",
                 example_args=("--path", "正文.arc", "--input", "路线.json"))
PREFLIGHT = Command("work.preflight", "检查整部 ARC 剧本的发布条件和跨稿跳转", Arguments, True,
                    PublicationCheck, mcp_name="check_publication")
PASSAGE = Command("work.passage", "按稿件身份和可见正文摘要找回小说选段，不返回正文", PassageQuery, True,
                  PassageLocation, mcp_name="locate_novel_passage",
                  example_args=("--unit-id", "a" * 64, "--body-digest", "b" * 64, "--offset", "0", "--length", "4"))
PASSAGE_IMPACT = Command("work.impact", "核对小说选段关联的已存改编和规则名称，不返回原文", PassageReference, True,
                         PassageImpact, mcp_name="inspect_novel_impact", example_args=PASSAGE.example_args)
IMPACTS = Command("work.impacts", "按输入顺序批量核对小说选段的已存改编与规则引用", ImpactBatch, True,
                  ImpactPage, mcp_name="inspect_novel_impacts", example_args=("--input", "选段引用.json"))
OBJECTS = Command("work.objects", "定位剧本场景、选项、动作和演出，预览待补标识", ObjectInput, True,
                  ObjectPage, mcp_name="list_arc_objects", example_args=("--path", "正文.arc"))
LINKS = Command("work.links", "只读预览单稿场景引用的候选行、同名歧义和丢失跳转", LinkInput, True,
                LinkPreview, mcp_name="preview_scene_links", example_args=("--path", "正文.arc"))
IMAGES = Command("work.images", "按素材身份查剧本中的指定画面、默认立绘、沿用画面和分支遮挡", ImageReferenceInput, True,
                 ImageReferencePage, mcp_name="list_image_references", example_args=("--asset", "night"))
REFERENCES = Command("work.references", "查找项目内同名场景和跳转声明", ReferenceInput, True,
                     ReferencePage, mcp_name="list_scene_references", example_args=("--scene", "塔门"))
SEARCH = Command("work.search", "分页检索小说与剧本可见正文，返回定位与版本", SearchInput, True, SearchPage, mcp_name="search_manuscripts",
                 example_args=("--query", "灯塔"))
SUMMARY = Command("work.inspect", "按清单路径检查单份稿件的结构与演出引用", SummaryInput, True, ManuscriptSummary, mcp_name="inspect_manuscript",
                  example_args=("--path", "正文.arc"))
MANUSCRIPTS = Command("work.list", "列出作品中的小说和剧本稿件", ManuscriptListInput, True, Inventory, mcp_name="list_manuscripts")
PROJECTS = Command("project.list", "列出当前身份可访问的项目", Arguments, False, list[str], mcp_name="list_projects")
WORLDVIEW = Command("worldview.read", "读取世界观全文", Arguments, True, str, mcp_name="read_worldview")
SYNOPSIS = Command("synopsis.read", "读取故事梗概", Arguments, True, str, mcp_name="read_synopsis")
BEATS = Command("beats.read", "读取故事节拍表", Arguments, True, str, mcp_name="read_beat_sheet")
CHARACTER = Command("character.read", "按姓名读取角色档案和作者确认关系", CharacterInput, True, str,
                    mcp_name="read_character", example_args=("--character-name", "阿澄"))
CHECK_SPRITES = Command("art.sprites", "离线核对候选立绘的命名、缺角、格式、透明度和尺寸，不上传",
                        SpriteCheckInput, False, SpriteCheckReport, local=True,
                        example_args=("--directory", "candidates", "--roles", "7,9"))
RECEIVE_ART = Command("art.receive", "离线核对单张绘图包，按需取出原图与提示词，不生图、不上传",
                      ReceiveArtInput, False, ArtReceipt, local=True, effect="create_local_file",
                      example_args=("--file", "SparkArc.art.zip", "--output", "art-input"))
ART = Command("work.art", "按项目画风、角色和参考图职责准备画面要求，不生图、不写入", ArtInput, True,
              ArtBrief, mcp_name="prepare_art_brief", example_args=("--input", "画面.json"))
CONTEXT = Command("story.context", "批量核对设定、角色、作者关系、故事记忆与演出素材", ContextInput, True,
                  ContextPack, mcp_name="read_story_context", example_args=("--input", "资料.json"))
CHAPTERS = Command("chapter.list", "读取逻辑大纲结构", Arguments, True, str, mcp_name="list_chapters")
SCENE = Command("scene.read", "按逻辑索引读取正文，省略场景时读取整章", ReadChapterSceneInput, True, str, mcp_name="read_chapter_scene",
                example_args=("--chapter-index", "0", "--scene-index", "0"))
OUTLINE = Command("outline.read", "读取指定逻辑分组的大纲原文", ReadChapterOutlineRawInput, True, str, mcp_name="read_chapter_outline_raw",
                  example_args=("--chapter-index", "0"))
RECEIPTS = Command("work.receipts", "核对本轮自动写作的保存回执和稿件版本，不返回正文",
                   WritingReceiptInput, True, WritingReceipts, mcp_name="check_writing_receipts",
                   example_args=("--attention-only",))
OUTLINE_PLAN = Command("outline.plan", "分页核对大纲拟生成的底稿及同名正文，不创建文件",
                       OutlinePlanInput, True, OutlinePlan, mcp_name="plan_outline_files",
                       example_args=("--format", "novel"))

CHECK_ROUTE = Command("check.route", "离线回放并核对角色知情证据", CheckRouteInput, False, Report, local=True,
                      example_args=("--bundle", "client/src/examples/fog-harbor", "--route", "B2", "--revision", "fog-1", "--variant", "fixed"))

VERIFY_ARCHIVE = Command("novel.verify", "本地校验小说作者存档和导入记录", VerifyArchiveInput,
                         False, ArchiveReport, local=True,
                         example_args=("--file", "小说存档.zip"))

MANUSCRIPT = Command("novel.preview", "离线预览原稿的章节边界", ManuscriptInput, False, Preview, local=True,
                     example_args=("--file", "client/src/examples/fog-harbor/novel.md"))

BENCH = Command("bench.run", "在临时目录与仓库虚构样例上运行确定性对照", BenchInput, False, BenchReport, local=True)

AGENT_LINK = Command("agent.connect", "为指定本机工作台临时开放单句或伏笔试改，需按用途配对确认",
                     AgentLinkInput, False, LinkReport, local=True, effect="launch",
                     example_args=("--origin", "http://127.0.0.1:12346"))
AGENT_THREAD = Command("agent.thread", "预览伏笔试改委托，加 --run 交给本机 CodeBuddy，仅返回候选",
                       ThreadInput, False, ThreadReport, local=True, effect="launch", input_limit=65536,
                       example_args=("--input", "thread.json"))
AGENT_LINE = Command("agent.line", "预览单句委托，加 --run 交给本机 CodeBuddy 试写，不写入作品",
                     LineInput, False, LineReport, local=True, effect="launch", input_limit=65536,
                     example_args=("--input", "line.json"))
AGENT_PROBE = Command("agent.probe", "在临时目录启动本机助手，仅核对 ACP 握手，不发送作品或任务",
                      AgentProbeInput, False, AgentProbeReport, local=True, effect="launch",
                      example_args=("--host", "codebuddy"))
GUIDE = Command("skill.read", "阅读内置创作指南，不访问账户或项目", GuideInput, False, str, local=True)
INSTALL = Command("skill.install", "预览或添加项目级创作和游戏技能，保留已有修改", InstallInput, False,
                  InstallReport, local=True, effect="local_write", example_args=("--host", "codex", "--directory", "."))

SERIES_COMPARE = Command("series.compare", "离线核对同系列三份设定，返回来稿条目和字段行号，需要 Node.js 24",
                         SeriesCompareInput, False, SeriesReport, local=True, input_limit=1024 * 1024,
                         example_args=("--previous", "old.json", "--book", "book.json", "--incoming", "new.json"))
ADAPTATION = Command("adapt.compare", "离线核对原稿、手改演出和改编候选", AdaptationArgs, False,
                     AdaptationReport, local=True, example_args=("--input", "client/src/examples/fog-harbor/adaptation.json"))

GAME_REPORT = Command("game.report", "按引擎回放记录生成作者回执", GameReportInput, False, GameReport,
                      local=True, effect="create_local_file",
                      example_args=("--handoff", "SparkArc.handoff.json", "--unity-log", "unity.log",
                                    "--output", "SparkArc.replay.json"))
GAME_BATCH = Command("game.batch", "只读编译并检查一批剧情目录", GameBatchInput, False, GameBatchReport,
                     local=True, example_args=("--input", "目录清单.json"))
GAME_BUNDLE = Command("game.bundle", "批量新建作者交接单和双引擎工作区", BundleInput, False, BundleReport,
                      local=True, effect="create_local_file", example_args=("--input", "作品清单.json", "--output", "release"))
GAME_HANDOFF = Command("game.handoff", "核对多场剧本并生成供作者试玩的交接单", HandoffInput, False, GameInitReceipt,
                       local=True, effect="create_local_file", example_args=("--source", "demo/source", "--output", "SparkArc.handoff.json"))
GAME_FEEDBACK = Command("game.feedback", "只读核对作者意见与当前改编资料、路线和剧本版本", FeedbackInput, False, FeedbackReport,
                        local=True, example_args=("--source", "demo/source", "--input", "review.json", "--feedback", "SparkArc.feedback.json"))
YARN_BUILD = Command("yarn.build", "从单文件 Yarn 对白、选择和跳转生成交接单，需要 Node.js 24", YarnBuildInput,
                     False, YarnReport, local=True, effect="create_local_file",
                     example_args=("--source", "story.yarn", "--output", "SparkArc.handoff.json"))
REVIEW_CARD = Command("review.card", "按工作台的语言展开审稿笺，不读作品、不调用模型", ReadingCardInput,
                      False, ReadingQuestions, local=True, input_limit=2048,
                      example_args=("--input", "SparkArc.reading-card.json", "--language", "zh-CN"))
VOICE_STAGE = Command("recording.stage", "只将完整匹配的 PCM WAV 复制为引擎样例的版本化配音目录",
                      VoiceStageInput, False, StagedVoices, local=True, effect="create_local_file",
                      example_args=("--input", "route.voice-map.json", "--package", "story.json", "--clips", "voices",
                                    "--output", "voice-kit"))
CAPTION_CARRY = Command("recording.carry", "对照两版游戏包，按需另存可沿用的字幕",
                        CaptionCarryInput, False, CaptionReview, local=True, effect="create_local_file",
                        input_limit=16 * 1024 * 1024,
                        example_args=("--input", "captions.json", "--previous-package", "old.json", "--package", "story.json"))
CAPTIONS = Command("recording.captions", "检查游戏字幕版本和台词位置，统计仍显示原文的位置",
                   CaptionInput, False, CaptionCheck, local=True, input_limit=16 * 1024 * 1024,
                   example_args=("--input", "captions.json", "--package", "story.json"))
VOICE_CHECK = Command("recording.check", "核对配音位置表、游戏版本及本地录音文件是否唯一对应",
                      VoiceCheckInput, False, VoiceCheck, local=True,
                      example_args=("--input", "route.voice-map.json", "--package", "story.json", "--clips", "voices"))
VOICE_BIND = Command("recording.bind", "把选段录制编号核对到游戏包实际访问的位置，不读取音频",
                     VoiceBindInput, False, VoiceMap, local=True, input_limit=4 * 1024 * 1024,
                     example_args=("--input", "route.voice-request.json"))
TRANSLATIONS = Command("recording.translations", "对照原模板检查译文交付，只报告行号",
                       TranslationCheckInput, False, TranslationCheck, local=True, input_limit=4 * 1024 * 1024,
                       example_args=("--template", "SparkArc.translations.json", "--input", "returned.json"))
RECORDING_GUIDE = Command("recording.guide", "从给定录制单查同一语言的演员、读音与语气，跳过待复核行",
                          RecordingGuideInput, False, VoiceGuide, local=True, input_limit=4 * 1024 * 1024,
                          example_args=("--input", "part.recording.json", "--language", "zh-CN", "--term", "重楼"))
IDEA_BUILD = Command("idea.build", "用工作台试演编译器生成交接单并核对路线，需要 Node.js 24", IdeaBuildInput,
                     False, GameInitReceipt, local=True, effect="create_local_file", input_limit=256 * 1024,
                     example_args=("--input", "SparkArc.idea.json", "--output", "SparkArc.handoff.json"))
GAME_INIT = Command("game.init", "校验并生成 Unity 与 Godot 接入样例", GameInitInput, False, GameInitReceipt,
                    local=True, effect="create_local_directory", example_args=("--output", "story-demo"))
GAME_SYNC = Command("game.sync", "预览并按版本更新交付目录中的剧情和路线，保留宿主代码", GameSyncInput, False,
                    GameSyncReceipt, local=True, effect="update_local_files", example_args=("--directory", "story-demo"))
GAME_REPRODUCE = Command("game.reproduce", "把试玩结算、停留或事件前后两条记录转成引擎复测路线",
                         ReproduceInput, False, GameInitReceipt, local=True, effect="create_local_file",
                         input_limit=256 * 1024, example_args=("--input", "SparkArc.trial.json", "--output", "replay.handoff.json"))
GAME_PROPOSAL = Command("game.proposal", "只读预检分支改稿版本、选项范围和字段，仍需作者试读",
                        ProposalInput, False, ProposalReport, local=True,
                        example_args=("--handoff", "SparkArc.handoff.json", "--proposal", "SparkArc.proposal.json"))
GAME_ARRIVALS = Command("game.arrivals", "从同版交接单查找实际到达指定对白行的路线与首次访问位置",
                        ArrivalInput, False, ArrivalReport, local=True,
                        example_args=("--handoff", "story.handoff.json", "--line", "8"))
GAME_BOOKMARK = Command("game.bookmark", "离线核对作者试玩书签，定位到当次访问和门槛，不运行引擎动作",
                        BookmarkInput, False, BookmarkReport, local=True, input_limit=256 * 1024,
                        example_args=("--file", "story.arc", "--input", "SparkArc.bookmark.json"))
GAME_BUILD = Command("game.build", "编译跨引擎剧情包", GameInput, False, PackageReceipt,
                     local=True, effect="create_local_file",
                     example_args=("--file", "client/src/examples/fog-harbor/story.arc", "--output", "fog.json"))

GAME_CHECK = Command("game.check", "核对剧情包、游戏动作清单、存档和跨引擎路线", GameCheckInput, False, CheckReport,
                     local=True,
                     example_args=("--package", "fog.json", "--manifest", "presenter/Portable/actions.json",
                                   "--routes", "client/src/examples/fog-harbor/routes.json"))

INSPECT = Command("change.inspect", "读取授权的稿件、大纲 setting:outline、世界观 setting:worldview 或角色设定 character:数字编号 与基线版本", ReviewInspectInput, True, ReviewSnapshot, mcp_name="inspect_change_base",
                  example_args=("--path", "正文.arc"))
PROPOSE = Command("change.propose", "提交精确替换提案，等待作者审阅", ProposeInput, True,
                  ChangeReceipt, effect="proposal", mcp_name="propose_change",
                  example_args=("--request-id", "draft-01", "--input", "提案.json", "--dry-run"))
STATUS = Command("change.status", "查询当前项目改稿状态", StatusInput, True, ChangeReceipt, mcp_name="get_change_status",
                 example_args=("--request-id", "draft-01"))

COMMANDS = {cmd.name: cmd for cmd in (
    PROJECTS, WORLDVIEW, SYNOPSIS, BEATS, CHARACTER, CONTEXT, ART, RECEIVE_ART, CHECK_SPRITES, CHAPTERS, SCENE, OUTLINE, OUTLINE_PLAN, RECEIPTS, CHECK_ROUTE, MANUSCRIPT, VERIFY_ARCHIVE, BENCH, GUIDE, AGENT_PROBE, AGENT_LINE, AGENT_THREAD, AGENT_LINK, ADAPTATION, SERIES_COMPARE,
    INSTALL, REVIEW_CARD, TRANSLATIONS, CAPTIONS, CAPTION_CARRY, RECORDING_GUIDE, VOICE_BIND, VOICE_CHECK, VOICE_STAGE, IDEA_BUILD, YARN_BUILD, GAME_HANDOFF, GAME_FEEDBACK, GAME_REPORT, GAME_BATCH, GAME_BUNDLE, GAME_INIT, GAME_SYNC, GAME_BUILD, GAME_BOOKMARK, GAME_PROPOSAL, GAME_ARRIVALS, GAME_REPRODUCE, GAME_CHECK,
    INSPECT, PROPOSE, STATUS, MANUSCRIPTS, RECUT, ARC_CUT, PREFLIGHT, LINKS, OBJECTS, PASSAGE, PASSAGE_IMPACT, IMPACTS, REFERENCES, IMAGES, SEARCH, SUMMARY, REPLAY, SAMPLE, DOCTOR, DISCOVER,
)}
