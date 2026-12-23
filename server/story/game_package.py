"""把 ARC 嵌套选择和跳转提前解析为跨引擎的确定性游标。"""
import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from story.arc_compatibility import inspect_arc
from story.passage import PassageReference


class PackageError(ValueError):
    """仅包含可在终端显示的诊断，不包含正文或本机路径。"""


class PackageRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Action(PackageRecord):
    name: str
    args: list[str]


class Edge(PackageRecord):
    label: str = ""
    to: int
    mark: str = ""


class Line(PackageRecord):
    scene: str
    speaker: str
    text: str
    actions: list[Action] = Field(default_factory=list)
    choices: list[Edge] = Field(default_factory=list)
    advance: Edge | None = None


class ObjectRefs(PackageRecord):
    scene: str | None
    choices: list[str | None]
    actions: dict[str, str]
    shows: dict[str, str]


class SourceLocation(PackageRecord):
    refs: ObjectRefs | None = Field(default=None, exclude_if=lambda value: value is None)
    line: int = Field(ge=1)
    choices: list[int]
    actions: list[int]


class SourceMap(PackageRecord):
    passages: dict[str, PassageReference] | None = Field(default=None, exclude_if=lambda value: value is None)
    source_revision: str = Field(pattern=r"^[0-9a-f]{64}$")
    locations: list[SourceLocation]
    checksum: str = ""

    def fingerprint(self, revision: str) -> str:
        payload = self.model_dump_json(exclude={"checksum"})
        return hashlib.sha256((revision + payload).encode()).hexdigest()


class GamePackage(PackageRecord):
    format: str = "sparkarc.game.v1"
    revision: str = ""
    entry: int
    lines: list[Line]
    source_map: SourceMap | None = Field(default=None, exclude_if=lambda value: value is None)

    def content_revision(self) -> str:
        # 原稿行号随排版和构思变化，不应让同一套游戏游标的存档失效。
        canonical = json.dumps(self.model_dump(exclude={"revision", "source_map"}), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class PackageReceipt(BaseModel):
    format: str
    revision: str
    lines: int
    actions: list[str]
    omitted_visuals: int
    source_revision: str


def compile_package(source: str) -> tuple[GamePackage, PackageReceipt]:
    result = inspect_arc(source, allowed_metadata=frozenset({"once_key", "passage"}), require_local_targets=True,
                         track_lines=True)
    if result.issue:
        raise PackageError(f"第 {result.issue.line} 行{result.reason}")
    scenes = result.scenes
    if not scenes:
        raise PackageError("没有可导出的场景")
    entries = {}
    lines = []
    locations = []
    jumps = []
    omitted = 0

    def lower(nodes: list, scene: dict, resume: Edge) -> Edge:
        nonlocal omitted
        # 倒序编译，子分支的自然出口直接指向父级下一句。
        for node in reversed(nodes):
            line = Line(scene=scene["scene"], speaker=node.get("speaker") or str(node.get("chr", "")),
                        text=node.get("txt", ""))
            omitted += int(bool(node.get("show") or node.get("presentation")))
            for name, raw_args in node.get("act", {}).items():
                args = raw_args if isinstance(raw_args, list) else [raw_args]
                if not name.strip() or any(not isinstance(arg, str) for arg in args):
                    raise PackageError("动作必须使用命名事件和文本参数")
                line.actions.append(Action(name=name, args=args))
            if node.get("opt"):
                if node.get("next"):
                    raise PackageError("同一句同时声明了选择和跳转")
                for option in node["opt"]:
                    target = lower(option["dia"], scene, resume)
                    edge = target.model_copy(update={"label": option["optn"]})
                    line.choices.append(edge)
            elif node.get("next"):
                line.advance = Edge(to=-1, mark=scene.get("once_key", ""))
                jumps.append((line.advance, node["next"]))
            else:
                line.advance = resume
            resume = Edge(to=len(lines))
            lines.append(line)
            refs = ObjectRefs(scene=scene.get("ref_id"), choices=[item.get("ref_id") for item in node.get("opt", [])],
                              actions=node.get("action_refs", {}), shows=node.get("show_refs", {}))
            locations.append(SourceLocation(
                refs=refs if refs.scene or any(refs.choices) or refs.actions or refs.shows else None,
                line=node["source_line"],
                choices=[option["source_line"] for option in node.get("opt", [])],
                actions=[node["action_lines"][action.name] for action in line.actions],
            ))
        return resume

    for index, scene in enumerate(scenes, 1):
        if not scene["dia"] or scene["scene"] in entries:
            raise PackageError(f"第 {index} 个场景为空或重名")
        end = Edge(to=-1, mark=scene.get("once_key", ""))
        entries[scene["scene"]] = lower(scene["dia"], scene, end).to
    for edge, name in jumps:
        if name not in entries:
            raise PackageError("显式跳转目标不存在")
        edge.to = entries[name]
    package = GamePackage(entry=entries[scenes[0]["scene"]], lines=lines)
    package.revision = package.content_revision()
    source_revision = hashlib.sha256(source.encode("utf-8")).hexdigest()
    passages = {scene["scene"]: scene["passage"] for scene in scenes if "passage" in scene}
    package.source_map = SourceMap(source_revision=source_revision, locations=locations, passages=passages or None)
    package.source_map.checksum = package.source_map.fingerprint(package.revision)
    receipt = PackageReceipt(format=package.format, revision=package.revision, lines=len(lines),
                             actions=sorted({act.name for line in lines for act in line.actions}),
                             omitted_visuals=omitted, source_revision=source_revision)
    return package, receipt
