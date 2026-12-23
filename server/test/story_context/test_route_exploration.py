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
