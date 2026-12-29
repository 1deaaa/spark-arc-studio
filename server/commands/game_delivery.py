"""本地剧情交付。编译、批检与作者回执共用同一套原稿和路线校验。"""
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from story.game_bindings import BindingTrace, EventCoverage
from story.game_package import PackageError, cursor_change
from .catalog import (
    CaptionCarryInput, VoiceStageInput, StagedVoices, VoiceCheckInput, BundleInput, BundleItem, BundleReport, BundleUnit, HandoffSource,
    ArrivalInput, ArrivalReport, ProposalInput, ProposalReport, BookmarkInput, ReproduceInput, GameBatchInput, GameBatchItem, GameBatchRow, GameBatchReport, GameInitInput, GameInitReceipt, GameInput, GameCheckInput,
    HostObservation, GameReport, GameReportInput, ReplayChanges, IdeaBuildInput, YarnBuildInput, YarnReport, HandoffInput, FeedbackInput,
)
from .guides import GAME_GUIDE, read_guide


BASELINE = ".sparkarc-delivery.json"
ENGINE_FOLDERS = ("Unity/Assets", "Godot")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf8")).hexdigest()


class DeliveryBaseline(BaseModel):
    """只存验收依据的摘要和标识。绝不从清单推导允许写入的路径。"""
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["sparkarc.delivery.v1"] = "sparkarc.delivery.v1"
    revision: str
    files: dict[str, str]
    routes: dict[str, str]
    actions: list[str]
    intent: str


def _route_digests(answers: str) -> dict[str, str]:
    return {row["id"]: digest(json.dumps(row, sort_keys=True, ensure_ascii=False)) for row in json.loads(answers)}


def delivery_files(package, receipt, sources: dict[str, str], intent_digest: str):
    files = dict(sources)
    story = package.model_dump_json(indent=2)
    # 保留作者源文件的排版，仅统一引擎输入，确保同稿从目录或交接单生成的日志可互认。
    answers = route_text(json.loads(files["source/routes.json"]))
    for folder in ENGINE_FOLDERS:
        files[f"{folder}/story.json"] = story
        files[f"{folder}/routes.json"] = answers
    baseline = DeliveryBaseline(
        revision=receipt.revision, files={name: digest(text) for name, text in files.items()},
        actions=receipt.actions, intent=intent_digest, routes=_route_digests(answers),
    )
    files[BASELINE] = baseline.model_dump_json(indent=2) + "\n"
    return files, baseline


def _read_game_source(path: Path) -> str:
    if not path.is_file() or path.suffix.lower() != ".arc":
        raise PackageError("输入应为 ARC 稿件")
    with path.open("rb") as handle:
        raw = handle.read(4_194_305)
    if len(raw) > 4_194_304:
        raise PackageError("单个剧情包的输入上限为 4 MiB")
    return raw.decode("utf-8-sig")


def verify_bookmark(args: BookmarkInput):
    from story.trial_bookmark import TrialCase, check_bookmark

    if isinstance(args.input, TrialCase):
        return check_bookmark(args.input.source, args.input.mark)
    if not args.file:
        raise PackageError("请同时提供普通书签对应的 ARC 稿件")
    return check_bookmark(_read_game_source(Path(args.file)), args.input)


def build_game(args: GameInput):
    from story.game_package import compile_package

    package, receipt = compile_package(_read_game_source(Path(args.file)))
    _write_json(Path(args.output), package)
    return receipt


def _write_json(output, model):
    from core.text_revision import commit_text, RevisionConflict

    if output.suffix.lower() != ".json":
        raise PackageError("输出应为 JSON")
    if output.exists() or output.is_symlink():
        raise PackageError("输出已存在，请指定新文件")
    try:
        content = json.dumps(model, ensure_ascii=False, indent=2) if isinstance(model, dict) else model.model_dump_json(indent=2)
        commit_text(str(output), content + "\n", expected="")
    except RevisionConflict as exc:
        raise PackageError("输出已存在，请指定新文件") from exc


def _delivery_text(name):
    path = Path(name)
    if not path.is_file():
        raise PackageError("未找到交付文件")
    with path.open("rb") as handle:
        raw = handle.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise PackageError("单个交付文件上限为 64 MiB")
    return raw.decode("utf-8-sig")


def _parse_delivery(text, model):
    from story.game_package import GamePackage

    try:
        data = json.loads(text)
        item = model.model_validate(data)
        if model is GamePackage and item.model_dump() != data:
            raise PackageError("剧情包缺少运行时字段")
        return item
    except ValueError as exc:
        raise PackageError(f"{model.__name__} 文件格式错误或字段缺失") from exc


def route_text(routes) -> str:
    # 引擎日志校验原始字节，批量工程和从同版交接单重建的工程必须采用同一编码。
    return json.dumps(routes, ensure_ascii=False, indent=2)


Fingerprint = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class HandoffOrigin(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    script: Fingerprint
    routes: Fingerprint
    intent: Fingerprint

    @classmethod
    def from_content(cls, arc: str, routes: list, intent_digest: str):
        return cls(script=digest(arc), routes=digest(json.dumps(routes, ensure_ascii=False, separators=(",", ":"))),
                   intent=intent_digest)


def read_handoff(path: str) -> dict:
    brief = json.loads(_delivery_text(path))
    if not isinstance(brief, dict) or brief.get("format") != "sparkarc.handoff.v1":
        raise PackageError("无法识别创作交接单版本")
    return brief


def _handoff_content(brief: dict):
    if brief.get("format") != "sparkarc.handoff.v1":
        raise PackageError("无法识别创作交接单版本")
    intent = brief.get("intent", "")
    if not isinstance(intent, str) or len(intent) > 2048:
        raise PackageError("交接说明无效")
    content = brief.get("files")
    if not isinstance(content, dict) or not isinstance(content.get("story.arc"), str):
        raise PackageError("交接单缺少剧本")
    arc = content["story.arc"]
    if len(arc.encode("utf8")) > 4_194_304:
        raise PackageError("单个剧情包的输入上限为 4 MiB")
    return arc, content.get("routes.json"), intent


def check_proposal(args: ProposalInput) -> ProposalReport:
    """复用工作台解析器，只转交允许的选项和改稿，不把读者来信或原作交给子进程。"""
    from story.game_check import GameRoutes

    brief = read_handoff(args.handoff)
    arc, rows, intent = _handoff_content(brief)
    validate_handoff_baseline(brief, arc, rows, intent.strip())
    baseline = brief.get("baseline")
    if not baseline:
        raise PackageError("请作者重新导出带版本的交接单")
    routes = _parse_delivery(route_text(rows), GameRoutes).root
    choices = list(dict.fromkeys(route.choices[0] for route in routes if route.choices))
    if not choices:
        raise PackageError("交接单没有可改写的选项，请提供文字建议")
    path = Path(args.proposal)
    if not path.is_file():
        raise PackageError("未找到分支改稿文件")
    with path.open("rb") as handle:
        raw = handle.read(32769)
    if len(raw) > 32768:
        raise PackageError("分支改稿超过 32 KiB")
    try:
        proposal = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError) as exc:
        raise PackageError("请提交 UTF-8 JSON 改稿文件") from exc
    if not isinstance(proposal, dict) or proposal.get("baseline") != baseline:
        raise PackageError("改稿与交接版本不符，请从本次交接单重新改写")
    payload = json.dumps({"choices": choices, "proposal": proposal}).encode()
    return ProposalReport(baseline=baseline, **_compile_studio(payload, mode="proposal"))


def locate_arrivals(args: ArrivalInput) -> ArrivalReport:
    """仅返回复测位置，不导出原句、回信或角色资料。"""
    from story.game_check import GameRoutes
    from story.game_package import compile_package
    from story.game_review import ReaderFocus
    from story.game_runtime import first_arrivals

    brief = read_handoff(args.handoff)
    arc, rows, intent = _handoff_content(brief)
    validate_handoff_baseline(brief, arc, rows, intent.strip())
    baseline = _content_digest(arc, rows, intent.strip())
    if args.baseline is not None and args.baseline != baseline:
        raise PackageError("定位单与当前交接版本不符，请重新选择对白")
    routes = _parse_delivery(route_text(rows), GameRoutes).root
    if len({route.id for route in routes}) != len(routes):
        raise PackageError("交接路线编号重复，无法可靠定位")
    package, receipt = compile_package(arc)
    matches = [i for i, location in enumerate(package.source_map.locations) if location.line == args.line]
    if len(matches) != 1:
        raise PackageError("请使用同一版试演台上唯一的对白行号")
    at = matches[0]
    result = first_arrivals(package, receipt, [route.trial_path() for route in routes], at)
    return ArrivalReport(
        baseline=baseline, source_revision=package.source_map.source_revision,
        routes_checked=len(routes),
        points=[ReaderFocus(route=routes[point.route].id, scene=package.lines[at].scene,
                            **point.model_dump(exclude={"route"})) for point in result.arrivals],
        invalid_routes=[routes[index].id for index in result.invalid],
    )


def _compile_sources(source: Path, actions_path: Path, handoff: str | dict | None = None, *,
                     trace: BindingTrace | None = None):
    intent = ""
    review = None
    if handoff is not None:
        # 交接单只提供剧本和验收预期，不执行任务文字，不把原著、设计说明或任意路径带进工程。
        brief = handoff if isinstance(handoff, dict) else read_handoff(handoff)
        arc, routes, intent = _handoff_content(brief)
        review = brief.get("reader_review")
        answers = route_text(routes)
    else:
        arc = _read_game_source(source / "story.arc")
        answers = _delivery_text(source / "routes.json")
    return _compile_text(arc, answers, _delivery_text(actions_path), intent, trace=trace, reader_review=review)


def _compile_text(arc: str, answers: str, actions: str, intent: str, *,
                  trace: BindingTrace | None = None, reader_review: object = None):
    from story.game_check import GameRoutes, Manifest, inspect_package
    from story.game_package import compile_package

    manifest = _parse_delivery(actions, Manifest)
    routes = _parse_delivery(answers, GameRoutes)
    package, receipt = compile_package(arc)
    report = inspect_package(package, manifest, None, routes, source=arc, trace=trace)
    if not report.issues and isinstance(reader_review, dict) and "focus" in reader_review:
        from story.game_review import verify_reader_focus

        verify_reader_focus(package, receipt, routes, reader_review["focus"])
    files = {"source/story.arc": arc, "source/actions.json": actions, "source/routes.json": answers}
    return package, receipt, report, files, intent


def _compile_studio(payload: bytes, *, mode: str = "idea") -> dict:
    """终端和 Web 复用同一转换器，仅将正文作为标准输入。"""
    import os
    import subprocess

    root = Path(__file__).resolve().parents[2]
    script = root / "client/scripts/compile-idea.mjs"
    # 只在显式配置的绝对 PATH 目录查找，避免 Windows 默认优先运行作品目录下的同名文件。
    executable = "node.exe" if os.name == "nt" else "node"
    candidates = (Path(folder) / executable for folder in os.get_exec_path() if Path(folder).is_absolute())
    node = next((p for p in candidates if p.is_file() and os.access(p, os.X_OK)), None)
    if not node or not script.is_file() or script.resolve() != script:
        raise PackageError("请检查 Node.js 24 和随包发布的试演编译器")
    try:
        result = subprocess.run(
            [node, str(script), mode], cwd=script.parent, input=payload,
            env={k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "LANG"}},
            capture_output=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PackageError("试演编译器启动失败或超时，请检查 Node.js 24") from exc
    if mode == "proposal" and result.returncode == 4:
        raise PackageError("选项重复或超出范围，请逐字复制本次路线的 choices 首项，每项仅提交一次")
    if result.returncode == 3:
        raise PackageError("有幕次无法到达或所有路线都停在结局前，请核对连演的开局和入口")
    if result.returncode == 2:
        if mode == "proposal":
            raise PackageError("请检查改稿字段，每个 choice 必须是本次路线的首个选项且只能出现一次")
        raise PackageError("作品无法试演，请核对场景名、台词、选项和后续内容")
    if result.returncode:
        raise PackageError("试演编译器不可用，请核对 Node.js 24 和终端发行包")
    return json.loads(result.stdout)


def _deliver_studio(output: str, brief: dict) -> GameInitReceipt:
    kit = Path(__file__).resolve().parents[2] / "presenter/Portable"
    compiled = _compile_sources(kit, kit / "actions.json", brief)
    return _write_handoff(output, compiled, reader_review=brief.get("reader_review"))


def reproduce_trial(args: ReproduceInput) -> GameInitReceipt:
    from story.trial_bookmark import TrialCase, TrialPair, reproduce_case
    from .catalog import GAME_REPRODUCE

    case = args.input
    if args.after:
        if not isinstance(case, TrialCase):
            raise PackageError("事件对照包已含两次记录，不能再指定 --after")
        path = Path(args.after)
        if not path.is_file():
            raise PackageError("未找到收到事件后的复测包")
        with path.open("rb") as handle:
            raw = handle.read(GAME_REPRODUCE.input_limit + 1)
        if len(raw) > GAME_REPRODUCE.input_limit:
            raise PackageError("收到事件后的复测包超过大小上限")
        after = _parse_delivery(raw.decode("utf-8-sig"), TrialCase)
        if after.source != case.source:
            raise PackageError("两次试玩的剧本不一致，请分别复测")
        case = TrialPair(format="sparkarc.trial.pair.v1", source=case.source, mark=case.mark, after=after.mark)
    return _deliver_studio(args.output, reproduce_case(case))


def build_idea(args: IdeaBuildInput) -> GameInitReceipt:
    return _deliver_studio(args.output, _compile_studio(args.input.model_dump_json().encode("utf8")))


def build_yarn(args: YarnBuildInput) -> YarnReport:
    path = Path(args.source)
    if path.suffix.lower() != ".yarn" or not path.is_file():
        raise PackageError("请选择单份 Yarn 原稿")
    with path.open("rb") as handle:
        data = handle.read(256 * 1024 + 1)
    if len(data) > 256 * 1024:
        raise PackageError("Yarn 文件超过 256 KiB")
    result = _compile_studio(data.decode("utf-8-sig").encode(), mode="yarn")
    receipt = _deliver_studio(args.output, result["brief"]) if result["brief"] else None
    return YarnReport(notes=result["notes"], delivery=receipt)


def handoff_game(args: HandoffInput) -> GameInitReceipt:
    source = Path(args.source)
    return _write_handoff(args.output, _compile_sources(source, source / "actions.json"), args)


def review_feedback(args: FeedbackInput):
    from story.game_review import AuthorFeedback, check_feedback

    feedback = _parse_delivery(_delivery_text(args.feedback), AuthorFeedback)
    source = Path(args.source)
    package, receipt, check, files, _ = _compile_sources(source, source / "actions.json")
    if check.issues:
        raise PackageError("请先修复当前剧本的路线或动作错误")
    baseline = _baseline(files, args.intent.strip())
    review = _author_notes(args, package, receipt, json.loads(files["source/routes.json"]), baseline)
    return check_feedback(feedback, baseline, review)


def _author_notes(args: HandoffSource | FeedbackInput, package, receipt, routes, baseline):
    from story.context_pack import ContextPack
    from story.game_check import GameRoutes
    from story.game_review import build_review
    from story.novel_parser import parse_novel_document

    context = ContextPack()
    if args.context:
        snapshot = json.loads(_delivery_text(args.context))
        if isinstance(snapshot, dict) and "command" in snapshot:
            if snapshot["command"] != "story.context" or snapshot.get("status") != "completed":
                raise PackageError("请提供成功的 story context 快照")
            snapshot = snapshot.get("data")
        context = ContextPack.model_validate(snapshot)
    novel = parse_novel_document(_delivery_text(args.novel))["body"] if args.novel else ""
    notes = build_review(args.input, context, novel, args.include_quotes, package, receipt, GameRoutes.model_validate(routes))
    review_id = digest(json.dumps([baseline, notes], ensure_ascii=False, separators=(",", ":")))
    return {"id": review_id, "notes": notes}


def _write_handoff(output, compiled, args: HandoffInput | None = None, *, reader_review: dict | None = None):
    _, receipt, check, _, _ = compiled
    if check.issues:
        return GameInitReceipt(output=None, package=receipt, check=check, files=[])
    handoff = make_handoff(compiled, args)
    if reader_review is not None:
        # 保留复测标记，使工作台与 game sync 都能识别单路线交接单。
        handoff["reader_review"] = reader_review
    _write_json(Path(output), handoff)
    return GameInitReceipt(output=output, package=receipt, check=check, files=[output])


def make_handoff(compiled, args: HandoffSource | None, *, unit: BundleUnit | None = None):
    from story.game_check import Manifest

    package, receipt, _, files, intent = compiled
    if args:
        if not args.input and (args.context or args.novel or args.include_quotes):
            raise PackageError("请指定需要核对的改编说明")
        intent = args.intent.strip()
    arc = files["source/story.arc"]
    if len(arc) > 65536:
        raise PackageError("单次 Web 试演最多 65536 字符，请按独立剧情单元交付")
    brief = {"format": "sparkarc.handoff.v1", "intent": intent, "baseline": _baseline(files, intent),
             "files": {"story.arc": arc, "routes.json": json.loads(files["source/routes.json"])}}
    labels = _parse_delivery(files["source/actions.json"], Manifest).review_labels.for_story(package)
    if labels:
        brief["review_labels"] = labels
    if args and args.input:
        brief["review"] = _author_notes(args, package, receipt, brief["files"]["routes.json"], brief["baseline"])
    if args and args.parent:
        from story.game_check import GameRoutes

        original = read_handoff(args.parent)
        old_arc, old_routes, old_intent = _handoff_content(original)
        GameRoutes.model_validate(old_routes)
        validate_handoff_baseline(original, old_arc, old_routes, old_intent)
        brief["origin"] = HandoffOrigin.from_content(old_arc, old_routes, digest(old_intent)).model_dump()
    if unit:
        brief.update(title=unit.title.strip(), unit=unit.id)
    if len(json.dumps(brief, ensure_ascii=False, indent=2).encode("utf8")) >= 2 * 1024 * 1024:
        raise PackageError("交接单超过 Web 试演的 2 MiB 上限")
    return brief


def _baseline(files, intent):
    # 与浏览器的 JSON.stringify 保持相同字段顺序。原著和灵感不参与游戏判定。
    return _content_digest(files["source/story.arc"], json.loads(files["source/routes.json"]), intent)


def _content_digest(arc, routes, intent):
    return digest(json.dumps([arc, routes, intent], ensure_ascii=False, separators=(",", ":")))


def validate_handoff_baseline(brief, arc, routes, intent):
    if "baseline" in brief and brief["baseline"] != _content_digest(arc, routes, intent):
        raise PackageError("交接单内容与自身版本不一致，请从原工作副本重新导出")


def _replay_evidence(path: str, engine: str, fingerprints: str, phase: str | None):
    """旧日志只证明路线通过。重开结论要求同一输入、同一份试演档、不同的引擎进程。"""
    lines = [line.strip() for line in _delivery_text(path).splitlines()]
    expected = f"{engine} {fingerprints}"

    def records(prefix: str):
        return [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]

    if records("SparkArc.Replay.v1 ") != [expected]:
        raise PackageError(f"{engine} 回放记录缺失、重复或版本不匹配，请使用单次运行的新日志")
    memory = records("SparkArc.Memory.v1 ")
    restart = records("SparkArc.Restart.v1 ")
    if memory and memory != [expected]:
        raise PackageError(f"{engine} 内存恢复记录重复或版本不符")
    if not phase and not restart:
        return "memory" if memory else None
    if not phase or len(restart) != 1 or not memory:
        raise PackageError(f"{engine} 请同时提供写档日志和另一次启动的读档日志")
    match = re.fullmatch(
        re.escape(f"{expected} {phase} ") + r"([0-9a-f]{64}) ([1-9][0-9]{0,9}) ([1-9][0-9]{0,9})", restart[0])
    if not match or (match[2] == match[3]) != (phase == "save"):
        raise PackageError(f"{engine} 写档或读档阶段、版本或进程不符")
    return match[1], match[2]


def _host_evidence(path: str, engine: str, story_digest: str, package, trace: BindingTrace) -> tuple[list[HostObservation], bool]:
    """只接收位置和计数。宿主的原始日志、玩家状态与回调参数留在开发端。"""
    prefix = "SparkArc.Host.v1 "
    lines = [line.strip() for line in _delivery_text(path).splitlines()]
    checks = [line for line in lines if line.startswith("SparkArc.LostAck.")]
    if checks and checks != [f"SparkArc.LostAck.v1 {engine} {story_digest}"]:
        raise PackageError(f"{engine} 丢失回执演练重复或与当前剧情不符")
    records = [line[len(prefix):] for line in lines if line.startswith(prefix)]
    if len(records) != 1 or not package.source_map:
        raise PackageError(f"{engine} 缺少单次宿主记录或原稿位置")
    fields = records[0].split()
    if fields[:2] != [engine, story_digest] or not 1 <= len(fields[2:]) <= 32:
        raise PackageError(f"{engine} 宿主引擎、剧情版本或记录数量不符")
    changes = {rule.scene: len({item.key for item in rule.changes}) for rule in package.rules or []}
    result = []
    for field in fields[2:]:
        match = re.fullmatch(r"(action|state|rejected):([0-9]{1,8}):([0-9]{1,5})", field)
        if not match or int(match[2]) >= len(package.lines):
            raise PackageError(f"{engine} 宿主记录或台词位置无效")
        kind, index, count = match[1], int(match[2]), int(match[3])
        node = package.lines[index]
        line = package.source_map.locations[index].line
        if ((kind == "rejected" and count != 0)
                or (kind == "action" and not 0 < count <= len(node.actions))
                or (kind == "state" and not 0 < count <= changes.get(node.scene, 0))):
            raise PackageError(f"{engine} 原稿第 {line} 行与宿主报告的动作或状态数量不符")
        samples = trace.samples.get(index, []) if trace.samples is not None else None
        result.append(HostObservation(line=line, kind=kind, count=count, samples=samples))
    return result, bool(checks)


def report_game(args: GameReportInput):
    """只汇总两端验收脚本在全部路线通过后产生的摘要，不携带原稿和日志。"""
    kit = Path(__file__).resolve().parents[2] / "presenter/Portable"
    manifest = Path(args.manifest) if args.manifest else kit / "actions.json"
    trace = BindingTrace(collect_samples=bool(args.unity_host_log or args.godot_host_log))
    package, receipt, check, files, intent = _compile_sources(kit, manifest, args.handoff, trace=trace)
    if check.issues:
        raise PackageError("交接单未通过路线或动作检查")

    answers = files["source/routes.json"]
    story_digest = digest(package.model_dump_json(indent=2))
    fingerprints = f"{story_digest} {digest(answers)}"
    engines = []
    recovery = {}
    lost_ack = []
    host = {}
    for engine, path, saved, observed in (
        ("Unity", args.unity_log, args.unity_save_log, args.unity_host_log),
        ("Godot", args.godot_log, args.godot_save_log, args.godot_host_log),
    ):
        if not path:
            if observed:
                raise PackageError(f"{engine} 宿主记录需配合同一引擎的回放日志")
            if saved:
                raise PackageError(f"{engine} 缺少读档日志")
            continue
        if saved:
            written = _replay_evidence(saved, engine, fingerprints, "save")
            if written != _replay_evidence(path, engine, fingerprints, "restore"):
                raise PackageError(f"{engine} 读档记录与写档记录不配套")
            recovery[engine] = "restart"
        elif _replay_evidence(path, engine, fingerprints, None):
            recovery[engine] = "memory"
        if observed:
            host[engine], recovered = _host_evidence(observed, engine, story_digest, package, trace)
            if recovered:
                lost_ack.append(engine)
        engines.append(engine)
    if not engines:
        raise PackageError("请提供本次 Unity 或 Godot 的路线验证日志")
    result = GameReport(baseline=_baseline(files, intent), engines=engines, routes=len(check.routes),
                        event_coverage=EventCoverage.from_inputs(trace.event_inputs()),
                        recovery=recovery, lost_ack=lost_ack, host=host, note=args.note)
    if args.previous:
        from story.game_check import GameRoutes
        from story.game_review import first_changes

        previous, previous_receipt, old_check, old_files, old_intent = _compile_sources(kit, manifest, args.previous)
        if old_check.issues:
            raise PackageError("上一版交接单未通过检查，无法比较")
        old = _route_digests(old_files["source/routes.json"])
        current = _route_digests(answers)
        # 仅回传当前路线的位置，旧版对白、选项与设计说明均不进入回执。
        result.changes = ReplayChanges(
            saves=cursor_change(previous, package),
            script=files["source/story.arc"] != old_files["source/story.arc"], intent=intent != old_intent,
            updated=[i for i, key in enumerate(current) if key in old and current[key] != old[key]],
            added=[i for i, key in enumerate(current) if key not in old], removed=len(old.keys() - current.keys()),
            first=first_changes(previous, previous_receipt, GameRoutes.model_validate_json(old_files["source/routes.json"]),
                                package, receipt, GameRoutes.model_validate_json(answers)),
        )
    _write_json(Path(args.output), result)
    return result


def _source_check(name: str, *, batch: bool = False, previous: str | None = None):
    fingerprint = None
    try:
        if not name.strip():
            raise PackageError("剧情目录不能为空")
        source = Path(name)
        arc = _read_game_source(source / "story.arc")
        answers = _delivery_text(source / "routes.json")
        actions = _delivery_text(source / "actions.json")
        if batch:
            # 只复用已通过的同一组输入，版本号跟随检查契约。不将跳过项计作本轮验证。
            fingerprint = digest("game.batch.v1:" + digest(arc) + digest(answers) + digest(actions))
            if fingerprint == previous:
                return {"source": name, "status": "unchanged", "fingerprint": fingerprint}, None
        compiled = _compile_text(arc, answers, actions, "")
        _, receipt, report, _, _ = compiled
        data = dict(source=name, status="failed" if report.issues else "passed", revision=receipt.revision,
                    routes=len(report.routes), issues=len(report.issues),
                    first_issue=report.issues[0] if report.issues else None)
    except (OSError, ValueError, RecursionError) as exc:
        reason = str(exc) if isinstance(exc, PackageError) else "请检查剧情文件、编码和目录权限"
        data = dict(source=name, status="invalid", error=reason)
        compiled = None
    if batch:
        data["fingerprint"] = fingerprint
    return data, compiled


def checked_sources(sources: list[str]):
    for name in sources:
        data, compiled = _source_check(name)
        yield GameBatchItem(**data), compiled


def _previous_batch(filename: str) -> dict[str, str]:
    # 旧报告中的路径只参与匹配，不能为本次检查引入任何文件。
    raw = json.loads(_delivery_text(filename))
    if isinstance(raw, dict) and raw.get("command") == "game.batch":
        raw = raw.get("data")
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        raise PackageError("请选择上轮的 game batch 报告")
    if not raw["items"] or all(isinstance(row, dict) and "fingerprint" not in row for row in raw["items"]):
        return {}
    report = GameBatchReport.model_validate(raw)
    return {row.source: row.fingerprint for row in report.items
            if row.status in {"passed", "unchanged"} and row.fingerprint}


def check_batch(args: GameBatchInput):
    selected = args.selected()
    known = _previous_batch(args.previous) if args.previous and not args.plan else {}
    items = []
    stop = False
    for index, name in enumerate(args.input, 1):
        if index not in selected or args.plan or stop:
            status = "excluded" if index not in selected else "planned" if args.plan else "stopped"
            item = GameBatchRow(index=index, source=name, status=status)
        else:
            data, _ = _source_check(name, batch=True, previous=known.get(name))
            item = GameBatchRow(index=index, **data)
            stop = args.stop_on_error and item.status in {"failed", "invalid"}
        items.append(item)
    failed = sum(item.status in {"failed", "invalid"} for item in items)
    checked = sum(item.status in {"passed", "failed", "invalid"} for item in items)
    return GameBatchReport(items=items, failed=failed, checked=checked, full=checked == len(items),
                           retry=[item.index for item in items if item.status in {"failed", "invalid", "stopped"}])


def ensure_new_directory(target: Path):
    if target.exists() or target.is_symlink():
        raise PackageError("交付目录已存在，请使用新目录")


def bundle_game(args: BundleInput) -> BundleReport:
    """逐单元暂存同一编译快照的交接单与工程，任一单元失败则不发布整批。"""
    from story.game_review import ReviewPlan

    target = Path(args.output).absolute()
    ensure_new_directory(target)
    templates = project_templates(Path(__file__).resolve().parents[2] / "presenter/Portable")
    result = BundleReport(output=None, items=[], failed=0)
    index = []
    checked = checked_sources([unit.source for unit in args.input])
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as staging:
        folder = Path(staging) / "bundle"
        for unit, (check, compiled) in zip(args.input, checked, strict=True):
            item = BundleItem(id=unit.id, **check.model_dump())
            result.items.append(item)
            if item.status != "passed":
                continue
            # 目录只从受限标识产生，前缀也避开 Windows 设备名。
            handoff = f"play/unit-{unit.id}.handoff.json"
            project = f"games/unit-{unit.id}"
            try:
                plan = _parse_delivery(_delivery_text(unit.review), ReviewPlan) if unit.review else None
                request = HandoffSource(**unit.model_dump(exclude={"id", "title", "review"}), input=plan)
                brief = make_handoff(compiled, request, unit=unit)
            except (OSError, ValueError, RecursionError) as exc:
                item.status = "invalid"
                item.error = str(exc) if isinstance(exc, PackageError) else "请检查改编手记和引用资料"
                continue
            package, receipt, _, sources, _ = compiled
            sources = {**sources, "source/routes.json": route_text(brief["files"]["routes.json"])}
            files, _ = delivery_files(package, receipt, sources, digest(brief["intent"]))
            try:
                stage_files(folder / project, {**files, **templates})
                stage_files(folder, {handoff: json.dumps(brief, ensure_ascii=False, indent=2) + "\n"})
            except OSError as exc:
                item.status = "failed"
                item.error = f"单元暂存失败，请检查磁盘空间和写入权限（{exc.errno}）"
                continue
            index.append(dict(id=unit.id, title=brief["title"], handoff=handoff, project=project,
                              revision=receipt.revision, routes=item.routes, baseline=brief["baseline"]))
        result.failed = sum(item.status != "passed" for item in result.items)
        if result.failed:
            return result
        listing = {"format": "sparkarc.bundle.v1", "units": index}
        stage_files(folder, {"bundle.json": json.dumps(listing, ensure_ascii=False, indent=2) + "\n"})
        ensure_new_directory(target)
        folder.rename(target)
    result.output = str(target)
    return result


def init_game(args: GameInitInput):
    """先校验同一份内存快照，再交付到全新目录，不向现有游戏工程合并。"""

    root = Path(__file__).resolve().parents[2]
    kit = root / "presenter/Portable"
    target = Path(args.output).absolute()
    ensure_new_directory(target)
    if args.source and args.handoff:
        raise PackageError("请选择剧情目录或交接单中的一种")
    source = Path(args.source) if args.source else root / "client/src/examples/fog-harbor"
    if args.manifest and not args.handoff:
        raise PackageError("--manifest 仅用于核对交接单，剧情目录使用自身的动作清单")
    manifest = Path(args.manifest) if args.manifest else (source if args.source else kit) / "actions.json"
    package, receipt, report, sources, intent = _compile_sources(source, manifest, args.handoff)
    if report.issues:
        return GameInitReceipt(output=None, package=receipt, check=report, files=[])

    files, _ = delivery_files(package, receipt, sources, digest(intent))
    files.update(project_templates(kit))
    # 只为随包钟城示例加入可执行的宿主演练。绝不从用户剧情目录或交接单复制脚本。
    clocktown = kit / "examples/clocktown"
    if args.source and source.resolve() == clocktown:
        files["Unity/Assets/Editor/GuildHost.cs"] = (clocktown / "GuildHost.cs").read_text(encoding="utf8")
        files["Godot/guild_host.gd"] = (clocktown / "guild_host.gd").read_text(encoding="utf8")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as staging:
        folder = Path(staging) / "kit"
        stage_files(folder, files)
        ensure_new_directory(target)
        folder.rename(target)
    return GameInitReceipt(output=str(target), package=receipt, check=report, files=sorted(files))


def project_templates(kit: Path) -> dict[str, str]:
    files = {}
    files["README.md"] = read_guide("unity")
    files["skills/sparkarc-game/SKILL.md"] = GAME_GUIDE.read_text(encoding="utf8")
    files["skills/sparkarc-game/references/art.md"] = read_guide("art")
    for name, dest in json.loads((kit / "kit.json").read_text(encoding="utf8")).items():
        path = (kit / name).resolve()
        if not path.is_relative_to(kit) or Path(dest).anchor or ".." in Path(dest).parts:
            raise PackageError("无效的引擎模板路径")
        files[dest] = path.read_text(encoding="utf8")
    return files


def stage_files(folder: Path, files: dict[str, str]):
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8", newline="") as out:
            out.write(text)


def check_game(args: GameCheckInput):
    from story.arc_recut import CutReport
    from story.game_check import GameRoutes, Manifest, Save, inspect_package, review_save
    from story.game_package import GamePackage

    def _read_delivery(name, model):
        return _parse_delivery(_delivery_text(name), model)

    trace = BindingTrace() if args.bindings or args.previous_manifest else None
    package = _read_delivery(args.package, GamePackage)
    manifest = _read_delivery(args.manifest, Manifest)
    save = _read_delivery(args.save, Save) if args.save else None
    report = inspect_package(
        package, manifest, save,
        _read_delivery(args.routes, GameRoutes) if args.routes else None,
        source=_read_game_source(Path(args.source)) if args.source else None,
        origins=_read_delivery(args.origins, CutReport) if args.origins else None, trace=trace,
    )
    if args.previous_package:
        previous = _read_delivery(args.previous_package, GamePackage)
        report.save_review = review_save(previous, package, manifest, save, report)
    if trace:
        prior = _read_delivery(args.previous_manifest, Manifest) if args.previous_manifest else None
        report.bindings = trace.review(manifest=prior.actions if prior else None)
    return report


def read_story_package(name: str):
    from story.game_package import GamePackage

    return _parse_delivery(_delivery_text(name), GamePackage)


def carry_captions(args: CaptionCarryInput):
    from story.game_voice import plan_captions

    previous = read_story_package(args.previous_package)
    current = read_story_package(args.package)
    result, new_file = plan_captions(previous, current, args.input)
    if args.output and new_file:
        _write_json(Path(args.output), new_file)
        result.written = True
    return result


def check_voices(args: VoiceCheckInput):
    """只读取目录项与文件属性，不打开音频，不解码，不追踪链接。"""
    import stat
    from story.game_voice import VoiceCheck, VoiceFile, merged_voice_slots

    package = read_story_package(args.package)
    maps = args.input if isinstance(args.input, list) else [args.input]
    slots = merged_voice_slots(package, maps)
    folder = Path(args.clips)
    if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
        raise PackageError("请提供实际录音目录")
    candidates = {str(slot.key): [] for slot in slots if slot.status == "candidate"}
    for path in folder.iterdir():
        key = path.stem.lower()
        if key in candidates and path.suffix.lower() in {".wav", ".mp3", ".flac", ".m4a", ".ogg"}:
            candidates[key].append(path)

    files = []
    for slot in slots:
        name = None
        state = slot.status
        if state == "candidate":
            matches = candidates[str(slot.key)]
            if len(matches) != 1:
                state = "ambiguous" if matches else "absent"
            else:
                path = matches[0]
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or not info.st_size or info.st_nlink != 1 or path.is_junction():
                    state = "unusable"
                else:
                    state, name = "matched", path.name
        files.append(VoiceFile(at=slot.at, key=slot.key, state=state, filename=name))
    return VoiceCheck(revision=package.revision, language=maps[0].language,
                      complete=all(row.state == "matched" for row in files), files=files)


def stage_voices(args: VoiceStageInput) -> StagedVoices:
    """只打包已核对的路线。逐份解码 PCM 头并检查对齐，失败不发布半份目录。"""
    import os
    import stat
    import wave

    result = check_voices(args)
    if not result.complete:
        raise PackageError("配音未齐，请先用 recording check 核对")
    target = Path(args.output).absolute()
    ensure_new_directory(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    remaining = 512 * 1024 * 1024
    with TemporaryDirectory(dir=target.parent) as staging:
        folder = Path(staging) / "kit"
        out = folder / "voices" / result.revision
        out.mkdir(parents=True)
        for row in result.files:
            if not row.filename or not row.filename.lower().endswith(".wav"):
                raise PackageError("样例请提供 16 位 PCM WAV")
            path = Path(args.clips) / row.filename
            expected = path.lstat()
            if not stat.S_ISREG(expected.st_mode) or expected.st_nlink != 1:
                raise PackageError("录音文件已变化")
            try:
                with path.open("rb") as handle, wave.open(handle, "rb") as recording:
                    if not os.path.samestat(os.fstat(handle.fileno()), expected):
                        raise PackageError("录音文件已变化")
                    frames, rate = recording.getnframes(), recording.getframerate()
                    channels = recording.getnchannels()
                    size = frames * channels * 2
                    if (recording.getsampwidth() != 2 or channels not in (1, 2)
                            or not 8000 <= rate <= 96000 or not 0.3 <= frames / rate <= 120 or size > remaining):
                        raise PackageError("请核对 WAV 采样格式、时长和总量")
                    pcm = recording.readframes(frames)
                    if len(pcm) != size:
                        raise PackageError("录音内容不完整")
                    remaining -= size
                # 只保留声音数据，去除录制软件附加的个人信息和路径。
                with wave.open(str(out / f"{row.at}.wav"), "wb") as output:
                    output.setparams((channels, 2, rate, frames, "NONE", "not compressed"))
                    output.writeframes(pcm)
            except (EOFError, wave.Error) as exc:
                raise PackageError("无法读取 PCM WAV") from exc
        ensure_new_directory(target)
        folder.rename(target)
    return StagedVoices(output=args.output, revision=result.revision, language=result.language, count=len(result.files))
