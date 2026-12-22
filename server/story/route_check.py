"""对声明式样例执行纯回放，不运行脚本或调用游戏动作。"""
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, Field, StrictBool

from story.arc_replay import ReplayError, Walker
from story.arc_parser import parse_arc


class Exercise(BaseModel):
    scene: str
    speaker: str
    original: str
    replacement: str
    requires: str
    rule: str


class Scenario(BaseModel):
    revision: str
    entry: str
    exercise: Exercise
    facts: dict[str, dict[str, StrictBool]]
    evidence: dict[str, str] = Field(default_factory=dict)
    characters: dict[str, str] = Field(default_factory=dict)


class Route(BaseModel):
    id: str
    choices: list[str] = Field(max_length=4096)
    visits: int = Field(default=1, ge=1, le=4096, strict=True)
    expected: dict[str, StrictBool] = Field(default_factory=dict)


class Finding(BaseModel):
    id: str
    scene: str
    visit: int
    evidence: str
    basis: str
    result: Literal["conflict", "valid", "unknown"]


class Report(BaseModel):
    route: str
    revision: str
    scenes: list[str] = Field(default_factory=list)
    choices: list[str] = Field(default_factory=list)
    facts: dict[str, bool] = Field(default_factory=dict)
    findings: list[Finding] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


def check_route(source: str, scenario: Scenario, route: Route, *, revision: str,
                variant: Literal["source", "broken", "fixed"]) -> Report:
    report = Report(route=route.id, revision=scenario.revision)
    if revision != scenario.revision:
        report.errors.append("revision_mismatch")
        return report
    scenes = parse_arc(source, scenario.characters)
    rule = scenario.exercise
    evidence = ""
    visits = defaultdict(int)
    try:
        walker = Walker(scenes, scenario.entry)
    except ReplayError as exc:
        report.errors.append(str(exc))
        return report
    report.scenes = walker.entered
    for _ in range(16384):
        node = walker.node
        if node is None:
            break
        scene = scenes[walker.scene]
        if scene["scene"] == rule.scene and node.get("speaker") == rule.speaker:
            line = node.get("txt")
            if line in (rule.original, rule.replacement):
                visits[rule.rule] += 1
                if variant != "source":
                    line = rule.replacement if variant == "broken" else rule.original
                known = report.facts.get(rule.requires)
                basis = scenario.evidence.get(evidence, "").strip()
                result = ("valid" if line == rule.original or known is True else
                          "conflict" if known is False and basis else "unknown")
                report.findings.append(Finding(
                    id=f"{rule.rule}/{route.id}/{visits[rule.rule]}", scene=rule.scene,
                    visit=visits[rule.rule], evidence=evidence, basis=basis, result=result,
                ))
        selected = None
        if node.get("opt"):
            if len(report.choices) >= len(route.choices):
                report.errors.append("waiting_for_choice")
                return report
            choice = route.choices[len(report.choices)]
            options = [i for i, opt in enumerate(node["opt"]) if opt["optn"] == choice]
            if len(options) != 1:
                report.errors.append("ambiguous_choice" if options else "missing_choice")
                return report
            report.choices.append(choice)
            changes = scenario.facts.get(choice, {})
            if rule.requires in changes:
                evidence = choice
            report.facts.update(changes)
            selected = options[0]
        try:
            walker.advance(selected)
        except ReplayError as exc:
            report.errors.append(str(exc))
            return report
    else:
        report.errors.append("step_limit")
        return report
    if not report.findings:
        report.errors.append("rule_unreached")
    if report.choices != route.choices:
        report.errors.append("unused_choices")
    report.errors.extend("unexpected_fact:" + key for key, expected in route.expected.items()
                         if report.facts.get(key) != expected)
    return report
