import pytest

from story.arc_replay import Recording, replay


BRANCH = """# 码头
[旁白]
往哪走？
<choice>
<opt text="东">
[甲]
天亮了
</opt>
<opt text="西">
[乙]
船来了
</opt>
</choice>"""


def run(source=BRANCH, **config):
    recording = Recording(format="sparkarc.route.v1", revision="a", steps=[],
                          sandbox={"variables": {"present.丙": True}},
                          checks=[{"kind": "excludes", "key": "泄密"}, {"kind": "present", "key": "丙"}],
                          explore=config)
    report = replay(source, "a", recording, 0, 1)
    assert report.survey, report.error
    return report.survey


@pytest.mark.parametrize("mode", ["search", "sample", "unseen"])
def test_reproducible_branches_and_mutations(mode):
    clean = run(mode=mode, seed=42)
    assert clean == run(mode=mode, seed=42)
    assert clean.coverage == {"scenes": (1, 1), "options": (2, 2), "endings": (2, 2), "checks": (2, 2)}
    assert all(t.reason == "end" and not t.failed for t in clean.trials)
    for index, text in enumerate(["天亮了", "船来了"]):
        changed = run(BRANCH.replace(text, "泄密"), mode=mode, seed=42)
        assert [(t.steps, t.focus) for t in changed.trials if t.failed] == [
            (t.steps, 1) for t in clean.trials if t.steps[0] == index
        ]


def test_bounded_search_and_unvisited_label():
    partial = run(mode="search", routes=1)
    assert partial.limited and partial.unvisited == ["码头 · 西"]
    assert partial.coverage["endings"] == (1, 2)
    assert run(depth=1).coverage["checks"] == (0, 2)


@pytest.mark.parametrize("metadata, action, reason", [
    ("", "@next 码头", "loop"),
    ("", "@act random:coin", "external"),
    ('@meta effects:{"key":"n","op":"add","value":1}', "@next 码头", "depth"),
    ('@meta effects:{"key":"n","op":"add","value":2147483647}', "@next 码头", "numeric"),
    ("@meta trigger_event:bell", "", "event"),
])
def test_reports_truncation_instead_of_passing(metadata, action, reason):
    result = run(f"# 码头\n{metadata}\n[甲]\n潮声\n{action}", depth=6)
    assert result.trials[0].reason == reason
    assert result.coverage["checks"] == (0, 2)


def test_item_witness_matches_shortest_replay_and_respects_departure_effects():
    # 两条路都在离开本场之后才拿到钥匙，不能用最终背包证明开门合理。
    source = (BRANCH.replace("# 码头", '# 码头\n@meta effects:{"key":"钥匙","op":"set","value":1}')
              .replace("天亮了", "他向前走。\n门开了").replace("船来了", "门开了"))
    rule = {"kind": "requires_item", "key": "门开了", "value": "钥匙"}

    def play(*steps, quantity=0, **exploration):
        recording = Recording(format="sparkarc.route.v1", revision="a", steps=list(steps),
                              sandbox={"variables": {"钥匙": quantity}}, checks=[rule],
                              explore=exploration or None)
        return replay(source, "a", recording, 0, 8)

    traces = [play(0, None, None), play(1, None)]
    assert all(not trace.verdicts[0].passed for trace in traces)
    complete = play(mode="search").survey
    assert complete.evidence.complete
    hit, = complete.evidence.witnesses
    assert hit.step == min(trace.verdicts[0].step for trace in traces) == 1
    assert hit.excerpt == "门开了" and hit.quantity == 0
    assert not play(*complete.trials[hit.trial].steps[:hit.step + 1]).verdicts[0].passed
    assert play(mode="search", quantity=1).survey.evidence.witnesses == []
    assert play(mode="search", quantity=True).survey.evidence.witnesses[0].quantity is None
    bounded = play(mode="search", routes=1).survey.evidence
    assert not bounded.complete and bounded.witnesses[0].step == 2


def test_partial_route_keeps_observed_spoiler_and_does_not_prove_absence():
    source = "# 海边\n[甲]\n泄密\n再等一会\n@next 海边"
    survey = run(source, mode="search", depth=1)
    assert not survey.evidence.complete
    assert survey.trials[0].reason == "depth"
    hit, = survey.evidence.witnesses
    assert (hit.check, hit.step, hit.scene, hit.excerpt) == (0, 0, "海边", "泄密")
    assert not run(mode="sample").evidence.complete


@pytest.mark.parametrize("item", [None, True, "", " 票", "券" * 129])
def test_item_check_requires_a_valid_inventory_name(item):
    with pytest.raises(ValueError):
        Recording(format="sparkarc.route.v1", revision="a", steps=[],
                  checks=[{"kind": "requires_item", "key": "上车", "value": item}])
