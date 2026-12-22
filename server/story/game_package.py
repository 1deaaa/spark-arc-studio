"""把 ARC 嵌套选择和跳转提前解析为跨引擎的确定性游标。"""
import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from story.arc_parser import SCENE_METADATA_PATTERN, parse_arc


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


class GamePackage(PackageRecord):
    format: str = "sparkarc.game.v1"
    revision: str = ""
    entry: int
    lines: list[Line]

    def content_revision(self) -> str:
        canonical = json.dumps(self.model_dump(exclude={"revision"}), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class PackageReceipt(BaseModel):
    format: str
    revision: str
    lines: int
    actions: list[str]
    omitted_visuals: int


def compile_package(source: str) -> tuple[GamePackage, PackageReceipt]:
    for number, raw in enumerate(source.splitlines(), 1):
        token = raw.strip()
        if token.startswith("@meta"):
            match = SCENE_METADATA_PATTERN.match(token)
            if not match or match[1] != "once_key" or not match[2].strip():
                raise PackageError(f"第 {number} 行含跨引擎 v1 不支持的场景元数据")
        elif token.startswith("@") and token.split()[0] not in {
            "@next", "@act", "@guide", "@intro", "@show", "@presentation"
        }:
            raise PackageError(f"第 {number} 行含未支持的指令")
    scenes = parse_arc(source)
    if not scenes:
        raise PackageError("没有可导出的场景")
    entries = {}
    lines = []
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
    receipt = PackageReceipt(format=package.format, revision=package.revision, lines=len(lines),
                             actions=sorted({act.name for line in lines for act in line.actions}),
                             omitted_visuals=omitted)
    return package, receipt
