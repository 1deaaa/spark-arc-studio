"""只列出已经审定的命令。模型授权仍由工具注册表负责。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from story.adaptation import AdaptationInput, AdaptationReport
from story.arc_references import LinkPreview, ReferenceInput, ReferencePage
from story.arc_objects import ObjectPage
from story.arc_recut import ArcCutPlan, CutReport
from story.passage import PassageReference, PassageLocation
from story.work_search import SearchInput, SearchPage
from story.work_inventory import Inventory, ManuscriptSummary, PublicationCheck
from story.workspace_check import WorkspaceCheck
from story.sample import SamplePreview
from story.arc_replay import Recording, ReplayReport
from story.route_check import Report
from story.novel_archive import ArchiveReport
from story.manuscript import Preview, RecutPlan, RecutReport
from story.change_contract import REQUEST, ChangeReceipt, Proposal
from core.text_revision import TextSnapshot
from story.game_check import CheckReport
from story.game_package import PackageReceipt
from .bench import BenchReport
from .guides import Topic

from pydantic import BaseModel, ConfigDict, Field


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


class ReadChapterSceneInput(Arguments):
    chapter_index: int = Field(ge=0, description="逻辑大纲故事分组索引（从 0 开始），不是物理文件夹名、chapter 字段或文件名排序")
    scene_index: int | None = Field(default=None, ge=0, description="逻辑大纲故事单元索引（从 0 开始）。不提供则读取整个逻辑分组对应的正文文件；剧本模式对应场景文件，小说模式对应章节文件")


class ReadChapterOutlineRawInput(Arguments):
    chapter_index: int = Field(ge=0, description="逻辑大纲故事分组索引（从 0 开始），对应大纲.txt 中 ## Chapter 的顺序；不是物理文件夹名或文件名排序")


class GuideInput(Arguments):
    topic: Topic = Field(default="start", description="入门 start、小说 novel、互动 interactive、游戏 unity、接入 access")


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


class StatusInput(Arguments):
    request_id: str = Field(pattern=REQUEST, description="项目内唯一请求编号")


class ProposeInput(StatusInput):
    input: Proposal = Field(description="包含 path、base 和 edits 的对象，CLI 传 JSON 文件路径或 - 从标准输入读取")
    dry_run: bool = Field(default=False, description="预览且不保存提案")


class AdaptationArgs(Arguments):
    input: AdaptationInput = Field(description="本机改编对照 JSON 文件或 -，含关联来源、目标基线、当前值和候选")


class GameInput(Arguments):
    file: str = Field(min_length=1, description="本机 ARC 稿件")
    output: str = Field(min_length=1, description="新建 JSON 数据包，拒绝覆盖已有文件")


class GameCheckInput(Arguments):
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
PASSAGE = Command("work.passage", "按稿件身份和可见正文摘要找回小说选段，不返回正文", PassageReference, True,
                  PassageLocation, mcp_name="locate_novel_passage",
                  example_args=("--unit-id", "a" * 64, "--body-digest", "b" * 64, "--offset", "0", "--length", "4"))
OBJECTS = Command("work.objects", "定位剧本场景、选项、动作和演出，预览待补标识", ObjectInput, True,
                  ObjectPage, mcp_name="list_arc_objects", example_args=("--path", "正文.arc"))
LINKS = Command("work.links", "只读预览单稿场景引用的候选行、同名歧义和丢失跳转", LinkInput, True,
                LinkPreview, mcp_name="preview_scene_links", example_args=("--path", "正文.arc"))
REFERENCES = Command("work.references", "查找项目内同名场景和跳转声明", ReferenceInput, True,
                     ReferencePage, mcp_name="list_scene_references", example_args=("--scene", "塔门"))
SEARCH = Command("work.search", "分页检索小说与剧本可见正文，返回定位与版本", SearchInput, True, SearchPage, mcp_name="search_manuscripts",
                 example_args=("--query", "灯塔"))
SUMMARY = Command("work.inspect", "按清单路径检查单份稿件的结构与演出引用", SummaryInput, True, ManuscriptSummary, mcp_name="inspect_manuscript",
                  example_args=("--path", "正文.arc"))
MANUSCRIPTS = Command("work.list", "列出作品中的小说和剧本稿件", ManuscriptListInput, True, Inventory, mcp_name="list_manuscripts")
PROJECTS = Command("project.list", "列出当前身份可访问的项目", Arguments, False, list[str], mcp_name="list_projects")
CHAPTERS = Command("chapter.list", "读取逻辑大纲结构", Arguments, True, str, mcp_name="list_chapters")
SCENE = Command("scene.read", "按逻辑索引读取正文，省略场景时读取整章", ReadChapterSceneInput, True, str, mcp_name="read_chapter_scene",
                example_args=("--chapter-index", "0", "--scene-index", "0"))
OUTLINE = Command("outline.read", "读取指定逻辑分组的大纲原文", ReadChapterOutlineRawInput, True, str, mcp_name="read_chapter_outline_raw",
                  example_args=("--chapter-index", "0"))

CHECK_ROUTE = Command("check.route", "离线回放并核对角色知情证据", CheckRouteInput, False, Report, local=True,
                      example_args=("--bundle", "client/src/examples/fog-harbor", "--route", "B2", "--revision", "fog-1", "--variant", "fixed"))

VERIFY_ARCHIVE = Command("novel.verify", "本地校验小说作者存档和导入记录", VerifyArchiveInput,
                         False, ArchiveReport, local=True,
                         example_args=("--file", "小说存档.zip"))

MANUSCRIPT = Command("novel.preview", "离线预览原稿的章节边界", ManuscriptInput, False, Preview, local=True,
                     example_args=("--file", "client/src/examples/fog-harbor/novel.md"))

BENCH = Command("bench.run", "在临时目录与仓库虚构样例上运行确定性对照", BenchInput, False, BenchReport, local=True)

GUIDE = Command("skill.read", "阅读内置创作指南，不访问账户或项目", GuideInput, False, str, local=True)

ADAPTATION = Command("adapt.compare", "离线核对原稿、手改演出和改编候选", AdaptationArgs, False,
                     AdaptationReport, local=True, example_args=("--input", "client/src/examples/fog-harbor/adaptation.json"))

GAME_BUILD = Command("game.build", "编译跨引擎剧情包", GameInput, False, PackageReceipt,
                     local=True, effect="create_local_file",
                     example_args=("--file", "client/src/examples/fog-harbor/story.arc", "--output", "fog.json"))

GAME_CHECK = Command("game.check", "核对剧情包、游戏动作清单、存档和跨引擎路线", GameCheckInput, False, CheckReport,
                     local=True,
                     example_args=("--package", "fog.json", "--manifest", "presenter/Portable/actions.json",
                                   "--routes", "client/src/examples/fog-harbor/routes.json"))

INSPECT = Command("change.inspect", "读取有改稿授权的正文与基线版本", InspectInput, True, TextSnapshot, mcp_name="inspect_change_base",
                  example_args=("--path", "正文.arc"))
PROPOSE = Command("change.propose", "提交精确替换提案，等待作者审阅", ProposeInput, True,
                  ChangeReceipt, effect="proposal", mcp_name="propose_change",
                  example_args=("--request-id", "draft-01", "--input", "提案.json", "--dry-run"))
STATUS = Command("change.status", "查询当前项目改稿状态", StatusInput, True, ChangeReceipt, mcp_name="get_change_status",
                 example_args=("--request-id", "draft-01"))

COMMANDS = {cmd.name: cmd for cmd in (
    PROJECTS, CHAPTERS, SCENE, OUTLINE, CHECK_ROUTE, MANUSCRIPT, VERIFY_ARCHIVE, BENCH, GUIDE, ADAPTATION, GAME_BUILD, GAME_CHECK,
    INSPECT, PROPOSE, STATUS, MANUSCRIPTS, RECUT, ARC_CUT, PREFLIGHT, LINKS, OBJECTS, PASSAGE, REFERENCES, SEARCH, SUMMARY, REPLAY, SAMPLE, DOCTOR, DISCOVER,
)}
