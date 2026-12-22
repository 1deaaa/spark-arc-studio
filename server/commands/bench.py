"""只对仓库虚构样例执行离线检查。报告字段采用白名单，不采集正文和调用者环境。"""
import hashlib
import json
import platform
import tempfile
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from story.manuscript import Layout, plan
from story.route_check import Scenario, Route, check_route

ROOT = Path(__file__).resolve().parents[2] / "client/src/examples/fog-harbor"


class Check(BaseModel):
    case: str
    stage: Literal["model", "tool", "persistence", "observation", "runtime"]
    passed: bool
    reason: str
    elapsed_ms: float


class BenchReport(BaseModel):
    suite: str
    runtime: str
    work_revision: str
    corpus: str
    model: str | None = None
    prompt: str | None = None
    tools: list[str]
    usage: dict[str, int] | None = None
    cases: list[Check]
    true_positive: int
    false_positive: int
    false_negative: int
    precision: float | None
    recall: float | None


def _revision_probe():
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "测试.md")
        original = commit_text(path, "原稿", expected="")
        saved = commit_text(path, "作者修订", expected=original.revision)
        try:
            commit_text(path, "过期提案", expected=original.revision)
        except RevisionConflict:
            return saved == read_text_snapshot(path)
        return False


def _novel_probe():
    raw = "序言\r\n\r\n　船票。  \r\n第一章 潮声\r\n第一章 潮声\r\n番外".encode("utf-8-sig")
    report, parts = plan(raw, ".txt", Layout())
    return len(report.chapters) == 4 and "".join(parts).encode("utf-8-sig") == raw


def run_bench(args) -> BenchReport:
    files = [(ROOT / filename).read_text(encoding="utf-8")
             for filename in ("manifest.json", "routes.json", "story.arc")]
    scenario = Scenario.model_validate_json(files[0])
    routes = {}
    for item in json.loads(files[1]):
        route = Route.model_validate(item)
        if route.id in routes or scenario.exercise.requires not in route.expected:
            raise ValueError("路线编号重复或缺少知情预期")
        routes[route.id] = route
    source = files[2]
    cases = []
    tp = fp = fn = 0

    def record(case, stage, probe):
        start = time.perf_counter()
        reason = "mismatch"
        try:
            passed = bool(probe())
        except Exception:
            passed = False
            reason = "execution_error"
        cases.append(Check(case=case, stage=stage, passed=passed,
                           reason="ok" if passed else reason,
                           elapsed_ms=round((time.perf_counter() - start) * 1000, 3)))

    def evaluate(route_id, variant):
        nonlocal tp, fp, fn
        expected = variant == "broken" and not routes[route_id].expected[scenario.exercise.requires]
        report = check_route(source, scenario, routes[route_id], revision=scenario.revision, variant=variant)
        actual = any(item.result == "conflict" for item in report.findings)
        tp += int(actual and expected)
        fp += int(actual and not expected)
        fn += int(not actual and expected)
        return (not report.errors and len(report.findings) == routes[route_id].visits
                and all(item.result == ("conflict" if expected else "valid") for item in report.findings))

    for variant in ("source", "broken", "fixed"):
        for route_id in routes:
            record(f"fog.{route_id}.{variant}", "runtime",
                   lambda key=route_id, mode=variant: evaluate(key, mode))
    record("novel.lossless", "tool", _novel_probe)
    record("save.stale", "persistence", _revision_probe)
    record("fog.broken_link", "runtime", lambda: check_route(
        source.replace("@next 塔门", "@next 已删除"), scenario, routes["A"],
        revision=scenario.revision, variant="source").errors == ["missing_target:已删除"])
    record("fog.no_evidence", "observation", lambda: check_route(
        source, scenario.model_copy(update={"evidence": {}}), routes["C"],
        revision=scenario.revision, variant="broken").findings[0].result == "unknown")
    return BenchReport(
        suite="offline-1", runtime="Python " + platform.python_version(),
        work_revision=scenario.revision, corpus=hashlib.sha256(json.dumps(files).encode()).hexdigest(),
        tools=["check.route", "novel.preview", "core.text_revision"], cases=cases,
        true_positive=tp, false_positive=fp, false_negative=fn,
        precision=tp / (tp + fp) if tp + fp else None, recall=tp / (tp + fn) if tp + fn else None,
    )
