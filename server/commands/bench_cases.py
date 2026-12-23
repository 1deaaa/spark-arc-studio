"""固定虚构输入的离线业务探针，不使用真实账号、提示词或模型。"""
import hashlib
import json
from pathlib import Path

from core.prompt_text import build_chat_prompt_layout
from core.text_patch import plan_patch
from llm.external_session import ExternalSession, Grant
from story.adaptation import AdaptationInput, compare_adaptation
from story.arc_replay import Recording, replay
from story.game_check import GameRoutes, Manifest, Save, inspect_package
from story.game_package import GamePackage, PackageError, compile_package
from story.manuscript import Layout, plan
from story.route_check import Exercise
from story.route_knowledge import Knowledge, Note


def _long_novel() -> bool:
    phrase = "那封信还没到。"
    paragraph = "搪瓷杯搁在桌角。窗外的车灯绕过雨棚。\r\n" * 180
    chapters = [f"第{n}章 旧城\r\n{paragraph}{phrase}\r\n" for n in range(1, 81)]
    text = "".join(chapters)
    raw = text.encode("utf-16")
    preview, parts = plan(raw, ".txt", Layout())
    if len(preview.chapters) != len(chapters) or parts != chapters:
        return False
    target = sum(map(len, parts[:63])) + parts[63].index(phrase)
    replacement = "信其实早就到了。"
    result = plan_patch(text, [(phrase, replacement)], offsets=[target])
    expected = chapters.copy()
    expected[63] = expected[63].replace(phrase, replacement)
    undo = plan_patch(result.content, [(replacement, phrase)], offsets=result.result_starts)
    return result.content == "".join(expected) and undo.content.encode("utf-16") == raw


def _revelation() -> bool:
    # 同名人物有独立身份，别名由样例作者绑定。倒叙仍按读者实际遇到的顺序检查。
    names = {"小乔": "乔-南", "南站的乔": "乔-南", "北站的乔": "乔-北"}
    def note(index, name, kind, basis=""):
        return Note(address=[index, 0], character=names[name], fact="投信者", kind=kind, basis=basis)
    knowledge = Knowledge([
        note(0, "小乔", "denied", "未见寄件人"), note(1, "北站的乔", "learns"),
        note(2, "南站的乔", "requires"), note(2, "小乔", "learns"), note(3, "小乔", "requires"),
    ])
    values = [item for i in range(4) for item in knowledge.visit((i, 0), i, [None] * i)]
    return [(v.result, v.evidence_step) for v in values] == [("conflict", 0), ("valid", 2)]


def _revisit(source: str) -> bool:
    steps = [None] * 3 + [1, None, 1, None, None, None, 0, None]
    recording = Recording(format="sparkarc.route.v1", revision="v1", steps=steps)
    report = replay(source, "v1", recording, 0, 50)
    visits = [s.visit for s in report.stops if s.address == (1, 0)]
    return report.state == "line" and visits == [1, 2] and replay(source, "v2", recording, 0, 50).state == "stale"


def _game_save() -> bool:
    source = "# 站台\n[乔]\n进站。\n@act gate:2\n@next 站外\n# 站外\n[旁白]\n雨停了。"
    package, receipt = compile_package(source)
    copy = GamePackage.model_validate_json(package.model_dump_json())
    actions = [{"act_name": "gate", "parameters": [{"type": "int"}]}]
    manifest = Manifest.model_validate({"schema": "sparkarc.game.actions@1", "actions": actions})
    save = Save(revision=receipt.revision, at=copy.entry, marks=[])
    routes = GameRoutes.model_validate([dict(id="station", choices=[], ending="雨停了。",
                                            actions=[dict(name="gate", args=["2"])], marks=[])])
    report = inspect_package(copy, manifest, save, routes)
    stale = inspect_package(copy, manifest, save.model_copy(update={"revision": "previous"}))
    return (report.calls == 1 and report.save_checked and not report.issues and report.routes[0].completed
            and [item.code for item in stale.issues] == ["stale_save"])


def _unknown_arc() -> bool:
    try:
        compile_package("# 站台\n[乔]\n进站。\n@unrecognized 雨")
    except PackageError:
        return True
    return False


def _session(fault: str) -> bool:
    # 仅驱动外部执行器的协议状态机，型号为本地协议占位符。
    grant = Grant("actor", "fiction", frozenset({"work.search"}), True)
    session = ExternalSession(grant, signed_in=True, quota="available", models=frozenset({"fixture"}))
    session.begin("actor", "fiction", "fixture", "turn")
    session.accept("turn", "tool", tool="work.search", call_id="first")
    session.accept("turn", "result", call_id="first")
    if fault == "authorization_changed":
        session.revoke()
    elif fault == "quota_unavailable":
        session.quota = "exhausted"
    elif fault == "invalid_tool_history":
        session.accept("turn", "result", call_id="first")
    else:
        session.accept("turn", fault)
    session.accept("turn", "completed")
    session.accept("turn", "delta", text="迟到的正文")
    return session.state == fault and session.finished == {"first"} and not session.pending and not session.parts


def _context_tail() -> bool:
    previous = None
    for version in ("旧稿", "新稿"):
        context, request, tail = (version + label for label in ("现场", "请求", "状态"))
        layout = build_chat_prompt_layout(
            system_instruction="保留对白顺序", user_message=request,
            active_context=context, runtime_tail=tail,
        )
        text = layout.user_message
        if (layout.system_instruction != "保留对白顺序" or layout.active_context != context
                or not text.endswith(tail) or not 0 <= text.find(context) < text.find(request) < text.find(tail)
                or any(text.count(part) != 1 for part in (context, request, tail))
                or (previous and previous in text)):
            return False
        previous = version
    return True


def _adaptation(source: str, novel: str, exercise: Exercise) -> bool:
    edits = [(exercise.original, exercise.replacement)]
    prose = plan_patch(novel, edits).content
    script = plan_patch(source, edits).content
    original, _ = compile_package(source)
    updated, _ = compile_package(script)
    targets = [line for line in original.lines if (line.scene, line.speaker, line.text)
               == (exercise.scene, exercise.speaker, exercise.original)]
    if len(targets) != 1:
        return False
    targets[0].text = exercise.replacement
    # 整包对照，避免对白同步意外改动了动作、选项或跳转。
    return (prose.count(exercise.replacement) == 1 and exercise.original not in prose
            and updated.lines == original.lines and updated.entry == original.entry
            and updated.revision != original.revision)


def _parallel_edit(mode: str) -> bool:
    targets = [
        dict(target="line", kind="dialogue", base="请进", current="请稍等" if mode == "parallel" else "请进",
             proposed="进来吧"),
        dict(target="frame", kind="camera", base="中景", current="近景"),
        dict(target="audio", kind="voice", base="旧录音", current="旧录音", locked=True,
             proposed="新录音", depends_on=["line"]),
    ]
    unit = dict(source_id="段落", source_base="她请人进门。", source=None if mode == "deleted" else "她推开了门。", targets=targets)
    plan = compare_adaptation(AdaptationInput.model_validate({"units": [unit]}))
    line, camera, voice = plan.decisions
    if mode == "deleted":
        return plan.needs_review and all(row.action == "orphan" for row in plan.decisions)
    return (plan.needs_review and line.action == ("conflict" if mode == "parallel" else "preview")
            and camera.action == "preserve" and voice.action == "locked" and voice.review_after == ["line"])


def extra_cases(source: str, novel: str, exercise: Exercise):
    yield "context.tail", "observation", _context_tail
    yield "fog.adaptation", "runtime", lambda: _adaptation(source, novel, exercise)
    for mode in ("parallel", "locked_voice", "deleted"):
        yield "adapt." + mode, "tool", lambda value=mode: _parallel_edit(value)
    yield "novel.long_edit", "tool", _long_novel
    yield "novel.revelation", "observation", _revelation
    yield "arc.revisit", "runtime", lambda: _revisit(source)
    yield "arc.unknown", "runtime", _unknown_arc
    yield "game.save", "persistence", _game_save
    for fault in ("authorization_changed", "quota_unavailable", "disconnected", "invalid_tool_history", "failed", "cancelled"):
        yield "session." + fault, "model", lambda mode=fault: _session(mode)


def implementation_revision() -> str:
    """以实际参与检查的源码标识本地实现，换行格式与安装目录不影响摘要。"""
    root = Path(__file__).resolve().parents[1]
    modules = (
        "commands/bench", "commands/bench_cases", "core/prompt_text", "core/text_revision", "core/text_patch",
        "story/adaptation", "story/route_check", "story/route_knowledge", "story/route_sandbox", "story/arc_parser", "story/arc_replay",
        "story/route_walker", "story/route_assertions", "story/route_exploration",
        "story/arc_references", "story/conception", "story/arc_compatibility", "story/manuscript", "story/game_package", "story/game_check",
        "llm/external_session",
    )
    files = [(root / (name + ".py")).read_text(encoding="utf8") for name in modules]
    return hashlib.sha256(json.dumps(files).encode()).hexdigest()
