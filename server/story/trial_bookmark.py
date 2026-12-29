"""用作者明确提供的剧本和试玩书签重演到指定位置，不接触引擎或真实存档。"""
import hashlib
import json
from typing import Literal

from pydantic import Field

from story.game_package import PackageError, PackageRecord, compile_package
from story.game_runtime import STEP_LIMIT, GameTrial, TrialPath, replay_path


class BookmarkPath(TrialPath):
    choices: list[int] = Field(max_length=STEP_LIMIT)


class TrialBookmark(PackageRecord):
    format: Literal["sparkarc.trial.bookmark.v1"]
    source: str = Field(pattern="^[a-f0-9]{64}$")
    position: int = Field(ge=0, le=STEP_LIMIT)
    path: BookmarkPath
    checkpoint: str = Field(pattern="^[a-f0-9]{64}$")


class TrialCase(PackageRecord):
    """作者明确交付的同一版 ARC 和私用书签，不携带本机路径。"""
    format: Literal["sparkarc.trial.case.v1"]
    source: str = Field(min_length=1, max_length=65536)
    mark: TrialBookmark


class TrialPair(PackageRecord):
    """作者主动把同一次信号前后的两个独立落点合在一起，剧本只随包保存一份。"""
    format: Literal["sparkarc.trial.pair.v1"]
    source: str = Field(min_length=1, max_length=65536)
    mark: TrialBookmark
    after: TrialBookmark


class BookmarkReport(PackageRecord):
    status: Literal["verified", "source_changed", "path_changed"]
    stage: str | None = None
    visits: int = 0
    line: int | None = None
    occurrence: int | None = None
    pending_line: int | None = None
    choices: int = 0
    events: int = 0
    actions: int = 0
    last_action_line: int | None = None


def _browser_keys(values: dict[str, int]) -> dict[str, int]:
    # JSON.stringify 会把规范的数组索引排到其他属性前，即使数字是作者给物品起的名字。
    indices = sorted(int(key) for key in values if key.isascii() and key.isdecimal() and len(key) <= 10
                     and str(int(key)) == key and int(key) < 4294967295)
    return {str(i): values[str(i)] for i in indices} | values


def _matches(run: GameTrial, mark: TrialBookmark) -> bool:
    position = mark.position
    if position > len(run.visits) or position == len(run.visits) and run.status == "choice":
        return False
    path = mark.path
    reached = run.visits[:position + 1]
    if position < len(run.visits):
        here = run.visits[position]
        if here.choices != len(path.choices) or here.events != len(path.events):
            return False
        counters = next((v.counters for v in reversed(reached) if v.counters is not None), {})
        terminal = None
    else:
        counters = run.counters
        terminal = [run.status, run.pending, run.key]
    parts = [mark.format, run.receipt.revision, position, _browser_keys(path.initial), path.choices, path.events,
             [v.at for v in reached], terminal, _browser_keys(counters)]
    payload = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    return hashlib.sha256(payload).hexdigest() == mark.checkpoint


def _replay_bookmark(source: str, mark: TrialBookmark) -> GameTrial | BookmarkReport:
    if hashlib.sha256(source.encode("utf8")).hexdigest() != mark.source:
        return BookmarkReport(status="source_changed")
    package, receipt = compile_package(source)
    try:
        run = replay_path(package, receipt, mark.path)
    except ValueError:
        return BookmarkReport(status="path_changed")
    if not _matches(run, mark):
        return BookmarkReport(status="path_changed")

    return run


def _terminal_run(source: str, mark: TrialBookmark) -> GameTrial:
    run = _replay_bookmark(source, mark)
    if isinstance(run, BookmarkReport):
        raise PackageError("复测包与剧本或路线不一致，请重新导出")
    ended = run.status == "end"
    # 在最后一句存书签时可能还没走完最后的出口，只有确认走至终态才记录出口效果。
    if mark.position != len(run.visits) or not (ended or run.status in {"played", "blocked", "missing", "event"}):
        raise PackageError("请在试玩结算或条件停留处导出复测包，不自动补走后文")
    return run


def _observed_route(mark: TrialBookmark, run: GameTrial):
    from story.game_check import GameRoute

    choices = []
    actions = []
    for visit in run.visits:
        line = run.package.lines[visit.at]
        actions.extend(line.actions)
        if line.choices:
            edge = line.choices[mark.path.choices[visit.choices]]
            if sum(other.label == edge.label for other in line.choices) != 1:
                raise PackageError("同一处有重名选项，无法转换成按选项名验收的路线")
            choices.append(edge.label)
    return GameRoute(
        id="replay-" + mark.checkpoint[:12],
        choices=choices, events=mark.path.events,
        initial=[{"key": key, "value": value} for key, value in mark.path.initial.items()],
        counters=[{"key": key, "value": value} for key, value in run.counters.items()],
        marks=list(dict.fromkeys(v.mark for v in run.visits if v.mark)), actions=actions,
        ending=run.package.lines[run.visits[-1].at].text if run.visits else "",
        stop=None if run.status == "end" else run.status,
        stop_scene=run.package.lines[run.pending].scene if run.pending is not None else "",
    )


def reproduce_case(case: TrialCase | TrialPair) -> dict:
    """只使用真实到达的终态，第二条路线必须从第一条的等待点接收一次信号。"""
    run = _terminal_run(case.source, case.mark)
    route = _observed_route(case.mark, run)
    routes = [route]
    if isinstance(case, TrialPair):
        before, after = case.mark.path, case.after.path
        if run.status != "event" or run.pending is None:
            raise PackageError("第一份记录须停在等待事件处")
        if before.initial != after.initial or before.choices != after.choices:
            raise PackageError("两次试玩的初始条件或选择不同，请分别复测")
        if after.events != [*before.events, run.key]:
            raise PackageError("第二次试玩必须只增加当前等待的那个事件")
        received = _terminal_run(case.source, case.after)
        step = len(run.visits)
        # 同名事件可能出现在多处，必须实际进入原来等待的场景。
        if (len(received.visits) <= step or received.visits[:step] != run.visits
                or received.visits[step].at != run.pending or received.visits[step].events != len(after.events)):
            raise PackageError("收到事件后未从原等待处继续，不能合并复测")
        routes.append(_observed_route(case.after, received))
    review = {"routes": [item.id for item in routes], "evidence": []}
    if run.visits:
        last = run.visits[-1]
        review["focus"] = {
            "route": route.id, "scene": run.package.lines[last.at].scene,
            "line": run.package.source_map.locations[last.at].line,
            "step": len(run.visits) - 1, "choices": last.choices, "events": last.events,
        }
    return {
        "format": "sparkarc.handoff.v1",
        "reader_review": review,
        "intent": "仅复现试玩观察到的结果。请与作者另行确认设计预期，勿据此覆盖正式关卡。",
        "files": {"story.arc": case.source, "routes.json": [item.model_dump(exclude_none=True) for item in routes]},
    }


def check_bookmark(source: str, mark: TrialBookmark) -> BookmarkReport:
    run = _replay_bookmark(source, mark)
    if isinstance(run, BookmarkReport):
        return run
    package = run.package
    # 只投影走过的部分。命令输出不泄露未读剧情、动作参数、背包键值或玩家台词。
    reached = run.visits[:mark.position + 1]
    terminal = mark.position == len(run.visits)
    locations = package.source_map.locations
    last = reached[-1].at if reached else None
    actions = [line for visit in reached for line in locations[visit.at].actions]
    return BookmarkReport(
        status="verified", stage=run.status if terminal else "line", visits=len(reached),
        line=locations[last].line if last is not None else None,
        occurrence=sum(v.at == last for v in reached) if last is not None else None,
        pending_line=locations[run.pending].line if terminal and run.pending is not None else None,
        choices=len(mark.path.choices), events=len(mark.path.events), actions=len(actions),
        last_action_line=actions[-1] if actions else None,
    )
