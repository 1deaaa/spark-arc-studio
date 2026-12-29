"""用作者明确提供的剧本和试玩书签重演到指定位置，不接触引擎或真实存档。"""
import hashlib
import json
from typing import Literal

from pydantic import Field

from story.game_package import PackageRecord, compile_package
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


def check_bookmark(source: str, mark: TrialBookmark) -> BookmarkReport:
    if hashlib.sha256(source.encode("utf8")).hexdigest() != mark.source:
        return BookmarkReport(status="source_changed")
    package, receipt = compile_package(source)
    try:
        run = replay_path(package, receipt, mark.path)
    except ValueError:
        return BookmarkReport(status="path_changed")
    if not _matches(run, mark):
        return BookmarkReport(status="path_changed")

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
