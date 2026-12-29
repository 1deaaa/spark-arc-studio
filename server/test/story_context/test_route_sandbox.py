import pytest
from pydantic import ValidationError

from story.arc_replay import Recording, replay


def test_route_checks_ignore_pagination_and_detect_changed_dialogue():
    source = '# 归来\n@meta trigger_event:bell\n@meta effects:{"key":"key","op":"add","value":1}\n[阿蓝]\n门开了\n[旁白]\n天亮了'
    record = Recording(format="sparkarc.route.v1", revision="a", steps=[None, None],
                       sandbox={"events": ["bell"]}, checks=[
                           {"kind": "speaker", "key": "阿蓝"}, {"kind": "ending", "key": "归来"},
                           {"kind": "contains", "key": "天亮"}, {"kind": "excludes", "key": "秘密"},
                           {"kind": "events", "key": "bell", "value": 1},
                           {"kind": "delta", "key": "key", "value": 1},
                           {"kind": "variable", "key": "key", "value": 1},
                       ])
    good = replay(source, "a", record, 1, 1)
    assert good.verdicts and all(v.passed for v in good.verdicts)
    changed = replay(source.replace("门开了", "秘密").replace("天亮", "天黑"), "a", record, 1, 1)
    assert [v.step for v in changed.verdicts if not v.passed] == [1, 0]
    assert replay(source, "a", record.model_copy(update={"sandbox": None}), 0, 1).verdicts is None

SOURCE = """# 门口
@meta conditions:{"var":"score","op":">=","value":1}
@meta trigger_event:bell
@meta effects:[{"key":"score","op":"add","value":1},{"key":"seen","value":true}]
[旁白]
门开了
[旁白]
又回到了这里
@next 门口"""


def run(inputs, steps=(None, None, None, None), offset=0, source=SOURCE):
    record = Recording(format="sparkarc.route.v1", revision="a", steps=list(steps), sandbox=inputs)
    return replay(source, "a", record, offset, 10)


def test_outcomes_follow_visits_until_gate_and_keep_action_parameters_private():
    source = SOURCE.replace("门开了", "门开了\n@act light:private_value")
    record = Recording(format="sparkarc.route.v1", revision="a", steps=[None]*4, track_outcomes=True,
                       sandbox={"variables": {"score": 1}, "events": ["bell", "bell"]})
    log = replay(source, "a", record, 3, 1).outcomes
    assert not log.limited and "private_value" not in log.model_dump_json()
    assert [(row.step, row.kind, row.key) for row in log.entries] == [
        (0, "event", "bell"), (0, "action", "light"), (1, "variable", "score"),
        (1, "variable", "seen"), (2, "event", "bell"), (2, "action", "light"),
        (3, "variable", "score"), (4, "pause", "bell"),
    ]
    assert log.entries[2].before == "1" and log.entries[2].after == "2"
    assert log.entries[3].before is None and log.entries[3].after == "true"
    other = replay(source.replace("private_value", "other"), "a", record, 0, 1)
    assert log.entries[1].arguments_digest != other.outcomes.entries[1].arguments_digest
    assert replay(source, "a", record.model_copy(update={"track_outcomes": False}), 0, 1).outcomes is None


def test_trial_adjusts_starting_supply_only_if_replay_can_reach_the_same_gate():
    source = """# 码头
@meta effects:{"key":"票","op":"add","value":-1}
[旁白]
登船
# 船舱
@meta conditions:{"var":"票","op":">=","value":2}
@meta trigger_event:开门
[旁白]
验票"""
    record = Recording(format="sparkarc.route.v1", revision="a", steps=[None, None], track_outcomes=True,
                       sandbox={"variables": {"票": 1}, "events": ["晚钟"]})
    result = replay(source, "a", record, 0, 1)
    assert result.trial.count == 3 and result.paused_at == 1
    assert record.sandbox.variables == {"票": 1}
    assert replay(source.replace('"add"', '"set"'), "a", record, 0, 1).trial is None
    early = source.replace("# 码头", '# 码头\n@meta conditions:{"var":"票","op":"==","value":1}')
    assert replay(early, "a", record, 0, 1).trial is None
    record.sandbox.variables["票"] = result.trial.count
    event = replay(source, "a", record, 0, 1)
    assert event.trial.insert_at == 0 and event.trial.key == "开门"
    assert record.sandbox.events == ["晚钟"]
    record.sandbox.events.insert(event.trial.insert_at, event.trial.key)
    assert replay(source, "a", record, 0, 1).state == "end"


def test_outcomes_default_to_empty_inventory_and_bound_history():
    record = Recording(format="sparkarc.route.v1", revision="a", steps=[None]*140, track_outcomes=True)
    source = '# 夜\n@meta effects:{"key":"灯","op":"add","value":1}\n[旁白]\n亮了\n@next 夜'
    log = replay(source, "a", record, 0, 1).outcomes
    assert log.limited and len(log.entries) == 128 and log.entries[-1].after == "128"


def test_sandbox_revisit_is_deterministic_and_only_applies_on_exit():
    inputs = {"variables": {"score": 1}, "events": ["bell", "bell"]}
    result = run(inputs)
    assert result.paused_at == 4 and result.pause.status == "event"
    assert result.pause.consumed == 2
    assert [item.sandbox.after["score"] for item in result.stops] == [1, 2, 2, 3, 3]
    assert result.stops[1].sandbox.before == {"score": 1}
    assert result.stops[2].sandbox.before == {"score": 2, "seen": True}
    assert run(inputs, offset=2).stops == result.stops[2:]
    assert inputs == {"variables": {"score": 1}, "events": ["bell", "bell"]}
    assert run(None).stops[0].waiting and run(None).pause is None


@pytest.mark.parametrize("variables,status", [
    ({}, "missing"), ({"score": 0}, "blocked"), ({"score": True}, "unsupported"), ({"score": 2}, "event"),
])
def test_pause_is_visible_even_outside_page(variables, status):
    result = run({"variables": variables, "events": ["different"]}, offset=3)
    assert not result.stops and result.paused_at == 0
    assert result.pause.status == status and result.pause.consumed == 0


def test_unsupported_effect_never_commits_a_partial_scene():
    source = SOURCE.replace('"key":"seen"', '"key":"seen","op":"external"')
    result = run({"variables": {"score": 2}, "events": ["bell"]}, source=source)
    assert result.paused_at == 1 and result.pause.status == "unsupported"
    assert result.pause.field == "effects[1].op"
    assert result.pause.after == result.pause.before == {"score": 2}


def test_once_is_committed_on_exit_and_blocks_before_next_event():
    source = SOURCE.replace("# 门口", "# 门口\n@meta once_key:first")
    inputs = {"variables": {"score": 1}, "events": ["bell", "bell"]}
    report = run(inputs, source=source)
    assert [s.sandbox.marked for s in report.stops] == ["", "first", ""]
    assert report.paused_at == 2 and report.pause.status == "played"
    assert report.pause.key == "first" and report.pause.consumed == 1
    assert run({"played": ["first"]}, source=source).paused_at == 0
    overflow = run(dict(inputs, variables={"score": 2147483647}), source=source)
    assert overflow.pause.field == "effects[0].value" and not overflow.pause.marked
    assert overflow.pause.before == overflow.pause.after


def test_null_is_not_unset_and_subtract_is_strict():
    source = '''# 夜
@meta conditions:{"var":"a","value":null}
@meta effects:[{"key":"a","op":"unset"},{"key":"b","value":null},{"key":"n","op":"add","value":-2}]
[旁白]
门开了'''
    assert run({}, source=source).pause.field == "conditions.var"
    assert run({"variables": {"a": False}}, source=source).pause.status == "blocked"
    result = run({"variables": {"a": None}}, [None], source=source)
    assert result.stops[0].sandbox.after == {"b": None, "n": -2}
    for invalid in [True, None, -2147483648]:
        failed = run({"variables": {"a": None, "n": invalid}}, [None], source=source)
        assert failed.pause.field == "effects[2].value"
        assert failed.pause.before == failed.pause.after
    malformed = source.replace('"value":null}', '"op":"invalid"}', 1)
    assert run({}, source=malformed).pause.field == "conditions.op"


def test_visual_groups_report_the_failing_field_without_treating_missing_as_false():
    source = '''# 夜
@meta conditions:{"all":[{"var":"awake","value":true},{"any":[{"var":"a","value":1},{"var":"b","value":2}]}]}
[旁白]
再见'''
    assert run({"variables": {"awake": True, "b": 2}}, [], source=source).pause is None
    missing = run({"variables": {"awake": True, "b": 3}}, [], source=source).pause
    assert missing.status == "missing" and missing.field == "conditions.all[1].any[0].var"
    invalid = source.replace('"var":"a"', '"var":"a","op":"??"')
    assert run({"variables": {"awake": True, "b": 2}}, [], source=invalid).pause.field == "conditions.all[1].any[0].op"
    forbidden = source.replace('"any"', '"not"')
    assert run({"variables": {"awake": True, "b": 2}}, [], source=forbidden).pause.status == "blocked"


def test_terminal_scene_applies_only_when_leaving():
    source = '# 终点\n@meta effects:{"key":"done","op":"unlock"}\n[旁白]\n完'
    assert run({}, [], source=source).stops[0].sandbox.after == {}
    result = run({}, [None], source=source)
    assert result.state == "end" and result.stops[0].sandbox.after == {"done": True}
    with pytest.raises(ValidationError):
        run({"variables": {"x": ["invalid"]}})
