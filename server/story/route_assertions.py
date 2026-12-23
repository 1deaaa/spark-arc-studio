"""对录制路线的实际访问做断言，分页只限制返回的台词。"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from story.route_sandbox import Frame, Name, SandboxInput, Scalar


class Expectation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["contains", "excludes", "speaker", "present", "ending", "variable", "events", "delta"]
    key: Name
    value: Scalar = None

    @model_validator(mode="after")
    def validate_target(self):
        if self.kind == "present" and len("present." + self.key) > 128:
            raise ValueError("角色在场标记名称过长")
        if self.kind in ("events", "delta"):
            if type(self.value) is not int or (self.kind == "events" and self.value < 0):
                raise ValueError("事件次数需为非负整数，增减量需为整数")
        elif (self.kind == "variable" and "value" not in self.model_fields_set) or (
                self.kind != "variable" and self.value is not None):
            raise ValueError("仅状态、事件次数或增减量检查需要提供期望值")
        return self


class Verdict(BaseModel):
    passed: bool
    step: int | None
    actual: str | int | bool | None


class RouteAssertions:
    def __init__(self, checks: list[Expectation], initial: SandboxInput):
        self.checks = checks
        self.initial = initial
        self.matches = {}
        self.last = None

    def observe(self, step: int, scene: str, node: dict, frame: Frame):
        self.last = (step, scene, frame)
        for index, check in enumerate(self.checks):
            if index in self.matches:
                continue
            if check.kind == "present" and frame.before.get("present." + check.key) is True:
                self.matches[index] = step
            if check.kind == "speaker" and node.get("speaker") == check.key:
                self.matches[index] = step
            if check.kind in ("contains", "excludes") and check.key in node.get("txt", ""):
                self.matches[index] = step

    def results(self, ended: bool) -> list[Verdict]:
        last, title, frame = self.last or (None, None, None)
        values = frame.after if frame else self.initial.variables
        events = self.initial.events[:frame.consumed] if frame else []
        output = []
        for index, check in enumerate(self.checks):
            key = check.key
            step = last
            if check.kind == "ending":
                passed = ended and title == key
                actual = title[:256] if ended and title else None
            elif check.kind == "events":
                actual = events.count(key)
                passed = actual == check.value
            elif check.kind == "delta":
                before, after = self.initial.variables.get(key, 0), values.get(key)
                actual = after - before if type(before) is int and type(after) is int else None
                passed = actual == check.value
            elif check.kind == "variable":
                actual = values.get(key)
                passed = key in values and type(actual) is type(check.value) and actual == check.value
            else:
                actual = index in self.matches
                step = self.matches.get(index, last)
                passed = actual != (check.kind == "excludes")
            output.append(Verdict(passed=passed, step=step, actual=actual))
        return output
