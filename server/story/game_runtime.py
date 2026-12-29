"""剧情包的确定性推进规则。离线验收和作者试演共用，不执行宿主动作。"""
from typing import Annotated, Literal

from pydantic import Field, StrictInt

from core.text_patch import plan_patch
from story.arc_parser import OPTION_TAG_PATTERN
from story.game_package import Edge, GamePackage, PackageError, PackageRecord, PackageReceipt, compile_package
from story.route_sandbox import Name, Number, Sandbox, SandboxInput

STEP_LIMIT = 4096


class GameCursor:
    def __init__(self, package: GamePackage, inputs: SandboxInput):
        self.rules = {rule.entry: rule.sandbox_scene() for rule in package.rules or []}
        self.state = Sandbox(inputs)
        self.scene = None
        self.frame = None
        self.at = package.entry

    def enter(self):
        if self.at in self.rules:
            self.scene = self.rules[self.at]
            self.frame = self.state.enter(self.scene, True)
        return self.frame

    def advance(self, edge: Edge) -> bool:
        # 嵌套选项回到同场的父级台词时不结算，回到入口则重新判断一次性标记。
        if self.scene is not None and (edge.to == -1 or edge.to in self.rules):
            self.state.leave(self.scene, self.frame)
            if self.frame.status != "ready":
                return False
        self.at = edge.to
        return True


def match_choice(choices: list[Edge], choice: str | int) -> tuple[Edge | None, str]:
    if isinstance(choice, int):
        if 0 <= choice < len(choices):
            return choices[choice], ""
        return None, "route_choice_missing"
    matches = [edge for edge in choices if edge.label == choice]
    if len(matches) != 1:
        return None, "route_choice_ambiguous" if matches else "route_choice_missing"
    return matches[0], ""


class DialogueEdit(PackageRecord):
    at: int = Field(ge=0)
    original: str = Field(min_length=1, max_length=65536)
    text: str = Field(min_length=1, max_length=65536)


class TrialPath(PackageRecord):
    initial: dict[Name, Number] = Field(default_factory=dict, max_length=32)
    choices: list[StrictInt | Annotated[str, Field(max_length=1024)]] = Field(default_factory=list, max_length=STEP_LIMIT)
    events: list[Name] = Field(default_factory=list, max_length=128)


class ChoiceEdit(DialogueEdit):
    option: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=1024)
    routes: list[TrialPath] = Field(max_length=128)


class TrialInput(TrialPath):
    source: str = Field(min_length=1, max_length=65536)
    edit: ChoiceEdit | DialogueEdit | None = None


class TrialCases(PackageRecord):
    source: str = Field(min_length=1, max_length=65536)
    paths: list[TrialPath] = Field(min_length=1, max_length=12)


class LineQuery(TrialCases):
    at: int = Field(ge=0)


class LineArrival(PackageRecord):
    route: int
    step: int
    line: int
    choices: int
    events: int


class LineRoutes(PackageRecord):
    arrivals: list[LineArrival] = Field(default_factory=list)
    invalid: list[int] = Field(default_factory=list)


class Visit(PackageRecord):
    at: int
    choices: int
    events: int
    # 只在值变化时携带快照，长对白不重复传输整份背包。
    counters: dict[str, int] | None = Field(default=None, exclude_if=lambda value: value is None)
    mark: str = Field(default="", exclude_if=lambda value: not value)


class GameTrial(PackageRecord):
    package: GamePackage
    receipt: PackageReceipt
    visits: list[Visit] = Field(default_factory=list)
    status: Literal["choice", "end", "played", "blocked", "missing", "event", "unsupported", "limit"] = "limit"
    key: str = ""
    pending: int | None = None
    suggested_initial: int | None = Field(default=None, exclude_if=lambda value: value is None)
    counters: dict[str, int] = Field(default_factory=dict)
    edited_source: str | None = Field(default=None, exclude_if=lambda value: value is None)
    # 第一项为当前试演，其他各项与提交的预设路线一一对应。
    renamed: list[list[int]] | None = Field(default=None, exclude_if=lambda value: value is None)


def _edit_text(source: str, package: GamePackage, edit: DialogueEdit):
    """重新编译后核对所有节点，防止把输入误解析成动作或分支。"""
    text = edit.text.strip()
    if not text or "\n" in text or "\r" in text or edit.at >= len(package.lines):
        raise PackageError("请修改单行文本")
    location = package.source_map.locations[edit.at]
    line = package.lines[edit.at]
    expected = package.lines.copy()
    number = location.line
    if isinstance(edit, ChoiceEdit):
        if edit.option >= len(line.choices) or line.choices[edit.option].label != edit.original:
            raise PackageError("原选项不匹配")
        if any(i != edit.option and edge.label == text for i, edge in enumerate(line.choices)):
            raise PackageError("同一处分岔不能重名")
        number = location.choices[edit.option]
        choices = line.choices.copy()
        choices[edit.option] = choices[edit.option].model_copy(update={"label": text})
        expected[edit.at] = line.model_copy(update={"choices": choices})
    else:
        expected[edit.at] = line.model_copy(update={"text": text})
    rows = source.splitlines(keepends=True)
    if not 1 <= number <= len(rows):
        raise PackageError("原稿行号不可用")
    row = rows[number - 1]
    offset = sum(map(len, rows[:number - 1]))
    if isinstance(edit, ChoiceEdit):
        tag = OPTION_TAG_PATTERN.search(row)
        if not tag or tag[1] != edit.original:
            raise PackageError("无法定位原选项")
        offset += tag.start(1)
    else:
        if line.text != edit.original or row.strip() != edit.original:
            raise PackageError("原稿台词不匹配")
        offset += row.index(edit.original)
    updated = plan_patch(source, [(edit.original, text)], offsets=[offset]).content
    if len(updated) > 65536:
        raise PackageError("超出试演上限")
    rebuilt, receipt = compile_package(updated)
    if rebuilt.lines != expected or rebuilt.rules != package.rules or rebuilt.entry != package.entry:
        raise PackageError("修改影响了剧本结构")
    return updated, rebuilt, receipt


class TrialOutcome(PackageRecord):
    status: str
    key: str
    pending_scene: str | None
    text: str | None
    counters: dict[str, int]
    actions: int


def routes_to_line(request: LineQuery) -> LineRoutes:
    """只记各条样例路线首次进入的对白，条件未满足的等待位置不算到达。"""
    package, receipt = compile_package(request.source)
    return first_arrivals(package, receipt, request.paths, request.at)


def first_arrivals(package: GamePackage, receipt: PackageReceipt, paths: list[TrialPath], at: int) -> LineRoutes:
    if not 0 <= at < len(package.lines):
        raise PackageError("试演位置不在本稿中")
    results = LineRoutes()
    for index, path in enumerate(paths):
        try:
            run = replay_path(package, receipt, path)
        except PackageError:
            results.invalid.append(index)
            continue
        for step, visit in enumerate(run.visits):
            if visit.at == at:
                results.arrivals.append(LineArrival(
                    route=index, step=step, line=package.source_map.locations[visit.at].line,
                    choices=visit.choices, events=visit.events,
                ))
                break
    return results


def trial_cases(request: TrialCases) -> list[TrialOutcome]:
    """试演同一个选择的几种前提。只编译一次，逐例隔离状态，不执行游戏动作。"""
    package, receipt = compile_package(request.source)
    results = []
    for path in request.paths:
        run = replay_path(package, receipt, path)
        results.append(TrialOutcome(
            status=run.status, key=run.key, counters=run.counters,
            pending_scene=package.lines[run.pending].scene if run.pending is not None else None,
            text=package.lines[run.visits[-1].at].text if run.visits else None,
            actions=sum(len(package.lines[visit.at].actions) for visit in run.visits),
        ))
    return results


def trial_game(request: TrialInput) -> GameTrial:
    package, receipt = compile_package(request.source)
    result = replay_path(package, receipt, request)
    if result.status in ("missing", "blocked"):
        result.suggested_initial = _suggest_initial(request, result)
    edit = request.edit
    if not edit:
        return result
    updated, rebuilt, new_receipt = _edit_text(request.source, package, edit)
    if isinstance(edit, ChoiceEdit):
        # 改名不改变目标或判定。在旧图上识别每次实际经过的选项，含循环重访。
        def positions(path: TrialPath, run: GameTrial):
            return [v.choices for v in run.visits if v.at == edit.at and v.choices < len(path.choices)
                    and path.choices[v.choices] == edit.original]

        result.renamed = [positions(request, result)]
        for route in edit.routes:
            result.renamed.append(positions(route, replay_path(package, receipt, route)) if edit.original in route.choices else [])
    result.package, result.receipt, result.edited_source = rebuilt, new_receipt, updated
    return result


def _suggest_initial(path: TrialPath, run: GameTrial) -> int | None:
    """按途中消耗量反推一个开局值。替换或清空可能使反推失效，须重新走过原路径。"""
    rule = next(rule for rule in run.package.rules if rule.entry == run.pending)
    key = run.key
    tests = [test for test in rule.tests if test.key == key]
    low, high = -(2**31), 2**31 - 1
    excluded = set()
    for test in tests:
        if test.op in (">", ">=", "=="):
            low = max(low, test.value + (test.op == ">"))
        if test.op in ("<", "<=", "=="):
            high = min(high, test.value - (test.op == "<"))
        if test.op == "!=":
            excluded.add(test.value)
    current = run.counters.get(key, 0)
    target = max(low, min(high, current))
    # 优先选择距离当前库存最近的合法整数。
    for distance in range(len(excluded) + 1):
        for value in (target + distance, target - distance):
            if value in excluded or not low <= value <= high:
                continue
            initial = path.initial.get(key, 0) + value - current
            if not -(2**31) <= initial < 2**31 or initial == path.initial.get(key):
                continue
            try:
                candidate = replay_path(run.package, run.receipt, path.model_copy(update={"initial": {**path.initial, key: initial}}))
            except ValueError:
                return None
            # 多条件场景可能停在下一项，不能把同一个条件再次阻塞当成已解决。
            if len(candidate.visits) > len(run.visits) or (
                len(candidate.visits) == len(run.visits) and candidate.pending == run.pending and
                (candidate.status == "event" or candidate.status in ("missing", "blocked") and candidate.key != key)
            ):
                return initial
            return None
    return None


def replay_path(package: GamePackage, receipt: PackageReceipt, request: TrialPath) -> GameTrial:
    if request.initial and not package.rules:
        raise PackageError("无任务规则的剧本不接受初始库存")
    cursor = GameCursor(package, SandboxInput(variables=request.initial, events=request.events))
    result = GameTrial(package=package, receipt=receipt)
    previous = None
    count = 0
    for _ in range(STEP_LIMIT):
        frame = cursor.enter()
        if frame and frame.status != "ready":
            result.status, result.key, result.pending = frame.status, frame.key, cursor.at
            break
        line = package.lines[cursor.at]
        visit = Visit(at=cursor.at, choices=count, events=cursor.state.consumed)
        if cursor.state.values != previous:
            previous = cursor.state.values
            visit.counters = previous
        result.visits.append(visit)
        edge = line.advance
        if line.choices:
            if count == len(request.choices):
                result.status = "choice"
                break
            edge, error = match_choice(line.choices, request.choices[count])
            if error:
                raise PackageError("选项不存在或重名，请重新选择")
            count += 1
        if not cursor.advance(edge):
            result.status = "unsupported"
            break
        visit.mark = edge.mark
        if cursor.at == -1:
            result.status = "end"
            break
    if count != len(request.choices) or cursor.state.consumed != len(request.events):
        raise PackageError("存在未经过的选择或事件")
    result.counters = cursor.state.values
    return result
