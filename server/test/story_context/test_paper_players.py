"""同一开局下的可见信息、决策和断点。"""
import pytest

from story.route_exploration import Exploration, explore
from story.route_sandbox import SandboxInput


def test_paper_players_only_use_visible_cues():
    routes = [
        {"optn": "绕远路", "dia": [{"txt": "山后"}]},
        {"optn": "付渡资", "dia": [{"txt": "海边"}]},
        {"optn": "抢渡", "dia": [{"txt": "停住", "act": {"light": "main"}}]},
    ]
    scenes = [{"scene": "渡口", "dia": [{"txt": "上船吗？", "opt": routes}]}]
    blank = explore(scenes, Exploration(mode="players"), SandboxInput(), [])
    assert all(t.steps == [0, None] and t.decisions[0].tied for t in blank.trials)
    point, = blank.junctions
    assert point.prompt == "上船吗？" and point.options == ["绕远路", "付渡资", "抢渡"]
    config = Exploration(mode="players", signals=[
        {"address": point.address, "option": i, "traits": tags}
        for i, tags in enumerate([["side"], ["cost"], ["side", "risk"]])
    ])
    result = explore(scenes, config, SandboxInput(), [])
    assert [(t.profile, t.steps, t.reason) for t in result.trials] == [
        ("careful", [0, None], "end"), ("curious", [2], "external"),
        ("direct", [1, None], "end"), ("frugal", [0, None], "end"),
    ]
    assert result.trials[1].last_text == "停住"
    del routes[2]["dia"][0]["act"]
    assert explore(scenes, config, SandboxInput(), []).trials[1].steps == [2, None]
    routes.pop()
    with pytest.raises(ValueError):
        explore(scenes, config, SandboxInput(), [])
