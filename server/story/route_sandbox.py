"""确定性回放的可选沙盒。每次从作者提供的初值重算，不连接引擎和存档。"""
import operator
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, TypeAdapter, ValidationError

Name = Annotated[StrictStr, Field(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")]
Number = Annotated[StrictInt, Field(ge=-2147483648, le=2147483647)]
Scalar = StrictBool | Number | Annotated[StrictStr, Field(max_length=256)] | None
Variables = Annotated[dict[Name, Scalar], Field(max_length=32)]
_NUMBER = TypeAdapter(Number)
_NAME = TypeAdapter(Name)
_COMPARE = {"==": operator.eq, "!=": operator.ne, ">": operator.gt, ">=": operator.ge,
            "<": operator.lt, "<=": operator.le}


class SandboxInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variables: Variables = Field(default_factory=dict)
    played: list[Name] = Field(default_factory=list, max_length=128)
    events: list[Name] = Field(default_factory=list, max_length=128, description="按场景进入次序依次消耗的外部事件")


class Frame(BaseModel):
    before: Variables
    after: Variables
    status: Literal["ready", "missing", "blocked", "event", "unsupported", "played"] = "ready"
    field: str = ""
    marked: str = ""
    key: str = ""
    consumed: int = 0
    numeric_limit: bool = False


class Expression(BaseModel):
    model_config = ConfigDict(extra="forbid")
    var: Name
    op: Literal["==", "!=", ">", ">=", "<", "<="] = "=="
    value: Scalar


class Effect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Name
    op: Literal["set", "add", "unset", "mark_played", "unlock"] = "set"
    value: Scalar = None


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
        values[key] = _NUMBER.validate_python(base + effect.value)
    elif "value" in effect.model_fields_set:
        values[key] = effect.value
    else:
        raise ValueError


def _condition(rule, values, path="conditions", depth=0):
    """先校验整组结构。缺值不当作假，结果已确定时无需补充无关变量。"""
    if depth > 8:
        return "unsupported", "", path
    if isinstance(rule, dict) and len(rule) == 1 and next(iter(rule)) in {"all", "any", "not"}:
        mode, children = next(iter(rule.items()))
        group = f"{path}.{mode}"
        if not isinstance(children, list) or len(children) > 64:
            return "unsupported", "", group
        if not children:
            return None
        issues = [_condition(child, values, f"{group}[{i}]", depth + 1) for i, child in enumerate(children)]
        invalid = next((item for item in issues if item and item[0] == "unsupported"), None)
        if invalid:
            return invalid
        missing = next((item for item in issues if item and item[0] == "missing"), None)
        if mode == "all":
            return next((item for item in issues if item and item[0] == "blocked"), missing)
        if mode == "not":
            return ("blocked", "", f"{group}[{issues.index(None)}]") if None in issues else missing
        return None if None in issues else missing or issues[0]

    try:
        check = Expression.model_validate(rule)
    except ValidationError as exc:
        return "unsupported", "", _error_path(path, exc)
    if check.var not in values:
        return "missing", check.var, path + ".var"
    actual = values[check.var]
    if check.op not in {"==", "!="} and (type(actual) is not int or type(check.value) is not int):
        return "unsupported", check.var, path + (".op" if type(actual) is type(check.value) else ".value")
    if actual is not None and check.value is not None and type(actual) is not type(check.value):
        return "unsupported", check.var, path + ".value"
    if not _COMPARE[check.op](actual, check.value):
        return "blocked", check.var, path + ".value"
    return None


class Sandbox:
    def __init__(self, inputs: SandboxInput):
        self.inputs = inputs
        self.values = inputs.variables.copy()
        self.played = set(inputs.played)
        self.consumed = 0

    def enter(self, scene: dict, entering: bool) -> Frame:
        frame = Frame(before=self.values, after=self.values, consumed=self.consumed)
        if not entering:
            return frame
        if once := scene.get("once_key"):
            frame.field = "once_key"
            try:
                _NAME.validate_python(once)
            except ValidationError:
                frame.status = "unsupported"
                return frame
            if once in self.played:
                frame.status = "played"
                frame.key = once
                return frame
            frame.field = ""
        if "conditions" in scene:
            issue = _condition(scene["conditions"], self.values)
            if issue:
                frame.status, frame.key, frame.field = issue
                return frame
        event = scene.get("trigger_event")
        if event:
            if self.inputs.events[self.consumed:self.consumed + 1] != [event]:
                frame.status = "event"
                frame.field = "trigger_event"
                frame.key = event[:128]
            else:
                self.consumed += 1
                frame.consumed = self.consumed
        return frame

    def leave(self, scene: dict, frame: Frame):
        # 整组效果都受支持才提交到本次回放。失败时保留进入前的值。
        effects = scene.get("effects", [])
        single = isinstance(effects, dict)
        if single:
            effects = [effects]
        candidate = self.values.copy()
        field = "effects"
        try:
            if len(effects) > 64:
                raise ValueError
            for index, item in enumerate(effects):
                field = "effects" if single else f"effects[{index}]"
                effect = Effect.model_validate(item)
                field += ".value"
                _apply(candidate, effect)
            field = "effects"
            self.values = SandboxInput(variables=candidate).variables
        except ValueError as exc:
            frame.status = "unsupported"
            frame.numeric_limit = isinstance(exc, ValidationError) and any(
                issue["type"] in {"less_than_equal", "greater_than_equal", "finite_number"}
                for issue in exc.errors(include_input=False))
            frame.field = _error_path(field, exc)
            return
        frame.after = self.values
        if once := scene.get("once_key"):
            self.played.add(once)
            frame.marked = once


def _error_path(field: str, exc: ValueError) -> str:
    if isinstance(exc, ValidationError):
        location = exc.errors(include_input=False)[0]["loc"]
        if location and location[0] in {"var", "op", "value", "key"}:
            return f"{field}.{location[0]}"
    return field
