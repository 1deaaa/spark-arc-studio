"""确定性回放的可选沙盒。每次从作者提供的初值重算，不连接引擎和存档。"""
import operator
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationError

Name = Annotated[StrictStr, Field(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")]
Number = Annotated[StrictInt, Field(ge=-2147483648, le=2147483647)]
Scalar = StrictBool | Number | Annotated[StrictStr, Field(max_length=256)]
Variables = Annotated[dict[Name, Scalar], Field(max_length=32)]
_COMPARE = {"==": operator.eq, "!=": operator.ne, ">": operator.gt, ">=": operator.ge,
            "<": operator.lt, "<=": operator.le}


class SandboxInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variables: Variables = Field(default_factory=dict)
    events: list[Name] = Field(default_factory=list, max_length=128, description="按场景进入次序依次消耗的外部事件")


class Frame(BaseModel):
    before: Variables
    after: Variables
    status: Literal["ready", "missing", "blocked", "event", "unsupported"] = "ready"
    key: str = ""
    consumed: int = 0


class Expression(BaseModel):
    model_config = ConfigDict(extra="forbid")
    var: Name
    op: Literal["==", "!=", ">", ">=", "<", "<="] = "=="
    value: Scalar


class Effect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Name
    op: Literal["set", "add", "unset", "mark_played", "unlock"] = "set"
    value: Scalar | None = None


def _apply(values: dict, effect: Effect):
    key = effect.key
    if effect.op == "unset":
        values.pop(key, None)
    elif effect.op in {"mark_played", "unlock"}:
        values[key] = True
    elif effect.op == "add":
        base = values.get(key, 0)
        if type(base) is not int or type(effect.value) is not int:
            raise ValueError
        values[key] = base + effect.value
    elif effect.value is not None:
        values[key] = effect.value
    else:
        raise ValueError


class Sandbox:
    def __init__(self, inputs: SandboxInput):
        self.inputs = inputs
        self.values = inputs.variables.copy()
        self.consumed = 0

    def enter(self, scene: dict, entering: bool) -> Frame:
        frame = Frame(before=self.values, after=self.values, consumed=self.consumed)
        if not entering:
            return frame
        if scene.get("conditions"):
            try:
                check = Expression.model_validate(scene["conditions"])
            except ValidationError:
                frame.status = "unsupported"
                return frame
            actual = self.values.get(check.var)
            frame.key = check.var
            if actual is None:
                frame.status = "missing"
            elif type(actual) is not type(check.value) or (
                check.op not in {"==", "!="} and type(actual) is not int
            ):
                frame.status = "unsupported"
            elif not _COMPARE[check.op](actual, check.value):
                frame.status = "blocked"
            if frame.status != "ready":
                return frame
            frame.key = ""
        event = scene.get("trigger_event")
        if event:
            if self.inputs.events[self.consumed:self.consumed + 1] != [event]:
                frame.status = "event"
                frame.key = event[:128]
            else:
                self.consumed += 1
                frame.consumed = self.consumed
        return frame

    def leave(self, scene: dict, frame: Frame):
        # 整组效果都受支持才提交到本次回放。失败时保留进入前的值。
        effects = scene.get("effects", [])
        if isinstance(effects, dict):
            effects = [effects]
        candidate = self.values.copy()
        try:
            if len(effects) > 64:
                raise ValueError
            for item in effects:
                _apply(candidate, Effect.model_validate(item))
            self.values = SandboxInput(variables=candidate).variables
        except ValueError:
            frame.status = "unsupported"
            return
        frame.after = self.values
