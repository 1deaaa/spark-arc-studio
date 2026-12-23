from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from core.auth import get_current_user
from core.text_revision import read_text_snapshot
from core.utils import ensure_project_stories_directory
from story.arc_replay import Recording, replay
from story.routes_files import files_router


SOURCE = (Path(__file__).resolve().parents[3] / "client/src/examples/fog-harbor/story.arc").read_text(encoding="utf8")
RULE = {"character": "南星", "fact": "口令"}
NOTES = [
    {**RULE, "address": [0, 3, 0, 0], "kind": "learns"},
    {**RULE, "address": [0, 3, 1, 0], "kind": "denied", "basis": "在栈桥，未通过其他渠道知晓"},
    {**RULE, "address": [0, 3, 1, 1, 0, 0], "kind": "learns"},
    {**RULE, "address": [0, 3, 2, 0], "kind": "denied", "basis": "信未拆封且无人告知"},
    {**RULE, "address": [1, 0], "kind": "requires"},
]
A = [None] * 3 + [0, None, None, None]
B = [None] * 3 + [1, None, 1, None, None]
C = [None] * 3 + [2, None, None, None]


def record(steps, notes=NOTES):
    return Recording.model_validate({"format": "sparkarc.route.v1", "revision": "v1", "steps": steps, "notes": notes})


@pytest.mark.parametrize("steps,result,evidence", [
    (A, "valid", 4), (B, "conflict", 4), (C, "conflict", 4),
    (B[:5] + [0, None, None], "valid", 6),
])
def test_diagnose_reached_lines(steps, result, evidence):
    report = replay(SOURCE, "v1", record(steps), len(steps), 1)
    item = report.stops[0].observations[0]
    assert item.result == result and item.evidence_step == evidence
    assert report.conflicts == int(result == "conflict")


def test_exception_scope_and_missing_basis():
    exception = {**RULE, "address": [1, 0], "kind": "exception", "prefix": B, "basis": "猜测"}
    notes = NOTES + [exception]
    route = record(B + [None, 0, None], notes)
    report = replay(SOURCE, "v1", route, 0, 50)
    assert report.stops[8].observations[0].exception == "猜测"
    assert report.stops[11].observations[0].result == "conflict"
    assert report.conflicts == 1
    assert replay(SOURCE, "v2", route, 0, 50).state == "stale"
    assert replay(SOURCE, "v1", record(C, notes), 0, 50).conflicts == 1
    missing = [{**note, "basis": ""} for note in NOTES]
    assert replay(SOURCE, "v1", record(B, missing), 0, 50).unknowns == 1
    with pytest.raises(ValidationError):
        record(A, NOTES + [NOTES[0]])
    with pytest.raises(ValidationError):
        record(A, [{**exception, "basis": ""}])


def test_compare_merge_deletion_and_scoped_override_are_independent():
    scoped = {**RULE, "address": [1, 0], "kind": "learns", "prefix": A, "basis": "仅在拆信后"}
    notes = NOTES + [scoped]
    current = record(B, notes)
    current.baseline = record(A, notes)
    report = replay(SOURCE, "v1", current, 100, 1)
    impact, = report.impacts
    assert not report.stops and impact.group == "conflict"
    assert (impact.baseline_step, impact.current_step) == (len(A), len(B))
    assert impact.baseline.first_step == 4 and impact.baseline.evidence_step == len(A)
    assert impact.current.known is False and impact.current.first_step is None
    assert replay(SOURCE, "v1", record(A, notes), 0, 1).conflicts == 0

    deleted = record(A, NOTES[1:])
    deleted.baseline = record(A)
    impact, = replay(SOURCE, "v1", deleted, 0, 1).impacts
    assert impact.group == "unknown" and impact.current_step == len(A)
    assert impact.affected_count == 1 and impact.affected_steps == [len(A)]
    assert impact.baseline.first_step == 4 and impact.current.evidence_step is None
    deleted.baseline.revision = "older"
    result = replay(SOURCE, "v1", deleted, 0, 1)
    assert result.state == "stale" and result.impacts is None


def test_source_removed_lists_each_dependent_visit_until_new_evidence():
    steps = B + [None, 0, None]
    candidate = record(steps, [NOTES[-1]])
    candidate.baseline = record(steps)
    item, = replay(SOURCE, "v1", candidate, 0, 1).impacts
    assert item.affected_steps == [8, 11] and item.removed_uses == 0
    candidate.notes = []
    item, = replay(SOURCE, "v1", candidate, 0, 1).impacts
    assert item.affected_steps == [] and item.removed_uses == 2


def test_separate_perspectives_and_common_canon_require_shared_evidence():
    notes = [{**RULE, "kind": "learns", "perspective": p, "address": [0, 0], "basis": p}
             for p in ("canon", "player", "narrator", "hypothesis")]
    notes += [NOTES[-1], {**NOTES[-1], "perspective": "player"}]
    current = record(B, notes)
    current.baseline = record(A, notes)
    report = replay(SOURCE, "v1", current, 0, 20)
    cards = {item.perspective: item for item in report.impacts}
    assert [key for key, card in cards.items() if card.shared] == ["canon"]
    assert cards["player"].group == "unchanged"
    assert all(cards[p].group == "unknown" for p in ("belief", "narrator", "hypothesis"))
    assert [o.result for o in report.stops[-1].observations] == ["unknown", "valid"]
    current.baseline.steps = [99]
    assert replay(SOURCE, "v1", current, 0, 20).error == "baseline_incomplete"


def test_prewrite_only_returns_scoped_evidence_and_excludes_future_changes():
    notes = [
        {**RULE, "perspective": "canon", "address": [0, 0], "kind": "learns", "basis": "开场"},
        {**NOTES[0], "basis": "信件独有"},
        {**NOTES[0], "perspective": "hypothesis", "basis": "猜测"},
    ]
    current = record(A, notes)
    current.writing_scope = "common"
    empty = replay(SOURCE, "v1", current, 0, 1).writing
    assert empty.needs_route and not empty.current and not empty.shared
    current.baseline = record(B, notes)
    common = replay(SOURCE, "v1", current, 0, 1).writing
    assert common.through_step == 3 and common.needs_route
    assert [item.basis for item in common.shared] == ["开场"]
    assert "信件独有" not in common.model_dump_json()
    current.writing_scope = "current"
    pack = replay(SOURCE, "v1", current, 0, 1).writing
    assert [item.basis for item in pack.current] == ["信件独有"]
    assert [item.basis for item in pack.uncertain] == ["猜测"]
    current.steps = A[:3]
    assert "信件独有" not in replay(SOURCE, "v1", current, 0, 1).writing.model_dump_json()


def test_author_session_uses_same_analysis_without_editing(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    folder = Path(ensure_project_stories_directory("7", "demo"))
    file = folder / "示例.arc"
    file.write_text(SOURCE, encoding="utf8")
    saved = read_text_snapshot(file)
    data = record(B).model_dump()
    data["revision"] = saved.revision
    app = FastAPI()
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    with TestClient(app) as api:
        url = "/api/story-replay/demo/示例"
        report = api.post(url, json=data).json()
        assert report["conflicts"] == 1 and report["stops"][8]["observations"][0]["evidence_step"] == 4
        assert api.post(url, json=data, params={"limit": 201}).status_code == 422
        app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
        assert api.post(url, json=data).status_code == 404
    assert read_text_snapshot(file) == saved
