"""在作者明确关联的原稿与衍生单元间做三方比较，不推断绑定或执行写入。"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Key = Annotated[str, Field(min_length=1, max_length=128, pattern=r"\S")]
Value = Annotated[str, Field(min_length=1, max_length=65536)]
Kind = Literal["dialogue", "camera", "visual", "voice", "translation", "lip_sync", "action"]


class Binding(StrictModel):
    target: Key
    kind: Kind
    base: Value
    current: Value | None
    proposed: Value | None = None
    locked: bool = False
    detached: bool = False
    depends_on: list[Key] = Field(default_factory=list, max_length=64)


class AdaptationUnit(StrictModel):
    source_id: Key
    source_base: Value
    source: Value | None
    ambiguous: bool = False
    targets: list[Binding] = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def validate_links(self):
        keys = {row.target for row in self.targets}
        if len(keys) != len(self.targets):
            raise ValueError("重复的衍生单元")
        for row in self.targets:
            if row.target in row.depends_on or not set(row.depends_on) <= keys:
                raise ValueError("依赖须指向同组的其他单元")
        return self


class AdaptationInput(StrictModel):
    units: list[AdaptationUnit] = Field(min_length=1, max_length=1024)

    @model_validator(mode="after")
    def unique_targets(self):
        targets = [target.target for unit in self.units for target in unit.targets]
        if len(set(targets)) != len(targets) or len({unit.source_id for unit in self.units}) != len(self.units):
            raise ValueError("重复的来源或目标，请先由作者核对映射")
        return self


Action = Literal["unchanged", "detached", "preserve", "preview", "converged", "conflict",
                 "locked", "orphan", "missing", "ambiguous", "needs_candidate"]


class Decision(StrictModel):
    source_id: str
    target: str
    kind: Kind
    action: Action
    locked: bool
    review_after: list[str] = Field(default_factory=list)


class AdaptationReport(StrictModel):
    decisions: list[Decision]
    needs_review: bool


def _action(unit: AdaptationUnit, row: Binding) -> Action:
    if row.detached:
        return "detached"
    if unit.ambiguous:
        return "ambiguous"
    if unit.source is None:
        return "orphan"
    if row.current is None:
        return "missing"
    if unit.source == unit.source_base:
        return "unchanged" if row.base == row.current else "preserve"
    if row.proposed is None:
        return "needs_candidate" if row.kind == "dialogue" else "preserve"
    if row.current == row.proposed:
        return "converged"
    if row.proposed == row.base:
        return "preserve"
    if row.locked:
        return "locked"
    return "conflict" if row.current != row.base else "preview"


def compare_adaptation(request: AdaptationInput) -> AdaptationReport:
    decisions = []
    needs_review = False
    for unit in request.units:
        actions = {row.target: _action(unit, row) for row in unit.targets}
        # 即使对白已手工改成候选值，沿用旧稿的音频和译文仍需复核。
        changed = {row.target for row in unit.targets if not row.detached and (
            row.current != row.base or actions[row.target] in {"preview", "conflict", "locked", "needs_candidate"}
        )}
        for row in unit.targets:
            action = actions[row.target]
            review = [] if row.detached else [key for key in row.depends_on if key in changed]
            if review or action in {"locked", "missing", "conflict", "ambiguous", "orphan", "needs_candidate"}:
                needs_review = True
            decisions.append(Decision(source_id=unit.source_id, target=row.target, kind=row.kind,
                                      action=action, locked=row.locked, review_after=review))
    return AdaptationReport(decisions=decisions, needs_review=needs_review)
