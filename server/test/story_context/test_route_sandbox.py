import pytest
from pydantic import ValidationError

from story.arc_replay import Recording, replay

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
    assert result.pause.after == result.pause.before == {"score": 2}


def test_terminal_scene_applies_only_when_leaving():
    source = '# 终点\n@meta effects:{"key":"done","op":"unlock"}\n[旁白]\n完'
    assert run({}, [], source=source).stops[0].sandbox.after == {}
    result = run({}, [None], source=source)
    assert result.state == "end" and result.stops[0].sandbox.after == {"done": True}
    with pytest.raises(ValidationError):
        run({"variables": {"x": ["invalid"]}})
