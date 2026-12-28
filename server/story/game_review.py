"""核对改编说明使用的资料快照与试玩位置。原始资料不进入游戏包。"""
from typing import Literal

from pydantic import Field, model_validator

from core.text_patch import plan_patch
from story.context_pack import CharacterId, ContextPack, Document
from story.game_check import GameRoute, GameRoutes
from story.game_package import GamePackage, PackageError, PackageReceipt, PackageRecord
from story.game_runtime import STEP_LIMIT, replay_path
from story.passage import line_column, text_digest


class ReaderFocus(PackageRecord):
    route: str = Field(min_length=1, max_length=128)
    scene: str = Field(min_length=1, max_length=256)
    step: int = Field(ge=0, lt=STEP_LIMIT)
    line: int = Field(ge=1)
    choices: int = Field(ge=0, le=STEP_LIMIT)
    events: int = Field(ge=0, le=128)


def verify_reader_focus(package: GamePackage, receipt: PackageReceipt, routes: GameRoutes, raw: object) -> None:
    """回信只指定要核对的位置，开局和输入均取自交付路线。"""
    try:
        point = ReaderFocus.model_validate(raw)
    except ValueError as exc:
        raise PackageError("试读复测位置格式不正确") from exc
    matches = [route for route in routes.root if route.id == point.route]
    if len(matches) != 1:
        raise PackageError("试读复测位置未指向唯一的交付路线")
    replay = replay_path(package, receipt, matches[0].trial_path())
    if point.step >= len(replay.visits):
        raise PackageError("交付路线没有走到试读复测位置")
    visit = replay.visits[point.step]
    if (visit.choices != point.choices or visit.events != point.events
            or package.lines[visit.at].scene != point.scene
            or package.source_map.locations[visit.at].line != point.line):
        raise PackageError("试读复测位置与当前剧本或路线不符，请作者重新定位")


class Citation(PackageRecord):
    kind: Document | Literal["character", "relation", "novel"]
    character_id: CharacterId | None = None
    quote: str = Field(min_length=1, max_length=320, pattern=r"\S")
    offset: int | None = Field(default=None, ge=0, description="同句重复时提供归一换行后的码点偏移，从零开始")

    @model_validator(mode="after")
    def check_identity(self):
        if (self.kind in ("character", "relation")) != (self.character_id is not None):
            raise ValueError("角色或关系须按角色 ID 核对")
        return self


class AdaptationNote(PackageRecord):
    scene: str = Field(min_length=1, max_length=256)
    route: str = Field(min_length=1, max_length=128)
    line: int | None = Field(default=None, ge=1, description="可选，指定 ARC 台词行，缺省定位到此路线首句匹配的场景")
    reason: str = Field(min_length=1, max_length=512, pattern=r"\S")
    question: str = Field(default="", max_length=256)
    references: list[Citation] = Field(max_length=8, description="明确填写空数组表示创作提议，无原稿依据")


class ReviewPlan(PackageRecord):
    notes: list[AdaptationNote] = Field(min_length=1, max_length=64)


class Answer(PackageRecord):
    index: int = Field(ge=0, lt=64)
    route: str = Field(min_length=1, max_length=128)
    scene: str = Field(min_length=1, max_length=256)
    line: int = Field(ge=1)
    verdict: Literal["keep", "revise", "comment"]
    text: str = Field(max_length=512)


class AuthorFeedback(PackageRecord):
    format: Literal["sparkarc.feedback.v1"]
    baseline: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    answers: list[Answer] = Field(min_length=1, max_length=64)


class FeedbackReport(PackageRecord):
    answers: list[Answer]
    unanswered: list[int]


def check_feedback(feedback: AuthorFeedback, baseline: str, review: dict) -> FeedbackReport:
    if feedback.baseline != baseline or feedback.review_id != review["id"]:
        raise PackageError("意见对应的剧本、路线、设计说明、引文设置或资料已改变，请核对原交接单")
    pending = set(range(len(review["notes"])))
    for answer in feedback.answers:
        if answer.index not in pending or (answer.verdict == "comment" and not answer.text.strip()):
            raise PackageError("意见编号重复、越界或缺少评论")
        pending.remove(answer.index)
        note = review["notes"][answer.index]
        if (answer.scene, answer.route, answer.line) != (note["scene"], note["route"], note["line"]):
            raise PackageError("意见与原稿位置不符")
    return FeedbackReport(answers=feedback.answers, unanswered=sorted(pending))


def _locate(ref: Citation, context: ContextPack, novel: str, include_quotes: bool):
    result = {"kind": ref.kind}
    if ref.character_id is not None:
        matches = [card for card in context.characters if card.id == ref.character_id]
        if len(matches) != 1 or ref.character_id in context.missing_characters:
            raise ValueError("角色缺失或重复")
        card = matches[0]
        result["character_id"] = card.id
        body = card.content if ref.kind == "character" else "\n".join(card.relations)
    elif ref.kind == "novel":
        body = novel
    else:
        body = context.documents.get(ref.kind, "")
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    quote = ref.quote.replace("\r\n", "\n").replace("\r", "\n")
    offset = plan_patch(body, [(quote, quote)], offsets=[ref.offset]).starts[0]
    line, column = line_column(body, offset)
    result.update(line=line, column=column, length=len(quote), digest=text_digest(body))
    if include_quotes:
        result["quote"] = quote
    return result


def build_review(plan: ReviewPlan, context: ContextPack, novel: str, include_quotes: bool,
                 package: GamePackage, receipt: PackageReceipt, routes: GameRoutes) -> list[dict]:
    by_id = {route.id: route for route in routes.root}
    notes = []
    # 同一条路线只推演一次，不保留整条路线的库存快照。
    paths = {}
    for i, note in enumerate(plan.notes, 1):
        route = by_id.get(note.route)
        if route is None:
            raise PackageError(f"第 {i} 条改编说明的路线不存在")
        if route.id not in paths:
            paths[route.id] = [v.at for v in replay_path(package, receipt, route.trial_path()).visits]
        target = next(((step, package.source_map.locations[at].line)
                       for step, at in enumerate(paths[route.id])
                       if package.lines[at].scene == note.scene and
                       (note.line is None or package.source_map.locations[at].line == note.line)), None)
        if target is None:
            raise PackageError(f"第 {i} 条改编说明的路线未进入指定场景或台词")
        references = []
        for j, ref in enumerate(note.references, 1):
            try:
                references.append(_locate(ref, context, novel, include_quotes))
            except ValueError as exc:
                raise PackageError(f"第 {i} 条改编说明的第 {j} 处引用不匹配，请核对资料、角色 ID 和偏移") from exc
        notes.append(dict(scene=note.scene, route=route.id, step=target[0], line=target[1],
                          reason=note.reason, question=note.question, references=references))
    return notes


class ReplayPoint(PackageRecord):
    route: int = Field(ge=0, lt=128)
    step: int = Field(ge=0, le=STEP_LIMIT)
    line: int = Field(ge=0, description="新版 ARC 台词行，0 表示最终结算或等待状态")
    kind: Literal["line", "choice", "action", "state", "event", "stop"]


def _moments(package: GamePackage, receipt: PackageReceipt, route: GameRoute):
    """对照试演能看到的内容。节点下标、源码行号及未进入的分支不参与比较。"""
    run = replay_path(package, receipt, route.trial_path())
    counters = {}
    mark = ""
    events = 0
    for visit in run.visits:
        line = package.lines[visit.at]
        if visit.counters is not None:
            counters = visit.counters
        yield package.source_map.locations[visit.at].line, {
            "stop": None,
            "line": (line.scene, line.speaker, line.text),
            "choice": ([edge.label for edge in line.choices], route.choices[visit.choices] if line.choices else None),
            "action": line.actions,
            "state": (counters, mark),
            "event": route.events[events:visit.events],
        }
        mark, events = visit.mark, visit.events
    scene = package.lines[run.pending].scene if run.pending is not None else None
    tests = [test for rule in package.rules or [] if rule.entry == run.pending
             for test in rule.tests if test.key == run.key and run.status in ("missing", "blocked")]
    yield 0, {"stop": (run.status, scene, run.key, tests), "state": (run.counters, mark)}


def first_changes(previous: GamePackage, previous_receipt: PackageReceipt, before: GameRoutes,
                  current: GamePackage, receipt: PackageReceipt, after: GameRoutes) -> list[ReplayPoint]:
    """两份输入都须先通过路线验收。只返回新稿定位，不泄露旧稿。"""
    old = {item.id: item for item in before.root}
    points = []
    for index, route in enumerate(after.root):
        prior = old.get(route.id)
        if not prior:
            continue
        if previous.revision == current.revision and prior == route:
            continue
        # 两条路径都带独立终态，长短不同时首次差异必在较短一侧的终态之前或当步。
        pairs = zip(_moments(previous, previous_receipt, prior), _moments(current, receipt, route))
        for step, ((old_line, left), (line, right)) in enumerate(pairs):
            kind = "stop" if bool(old_line) != bool(line) else next((key for key in right if right[key] != left[key]), None)
            if kind:
                points.append(ReplayPoint(route=index, step=step, line=line, kind=kind))
                break
    return points
