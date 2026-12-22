"""本地对照命令只报告创作单元与处理建议，不回显私人稿件。"""
import json

import pytest

from commands.__main__ import main


def compare(tmp_path, capsys, target, source="改后原稿", **kwargs):
    path = tmp_path / "adapt.json"
    unit = dict(source_id="p1", source_base="原稿", source=source, targets=[target], **kwargs)
    path.write_text(json.dumps({"units": [unit]}), encoding="utf8")
    before = path.read_bytes()
    code = main(["adapt", "compare", "--input", str(path), "--json"])
    assert path.read_bytes() == before
    output = capsys.readouterr().out
    assert "原稿" not in output and "私人" not in output and str(tmp_path) not in output
    return code, json.loads(output)


@pytest.mark.parametrize("source,current,candidate,flags,action,code", [
    ("原稿", "私人", None, {}, "unchanged", 0),
    ("原稿", "手改", None, {}, "preserve", 0),
    ("新版", "私人", "改后", {}, "preview", 0),
    ("新版", "手改", "改后", {}, "conflict", 5),
    ("新版", "手改", "私人", {}, "preserve", 0),
    ("新版", "改后", "改后", {}, "converged", 0),
    ("新版", "私人", None, {}, "needs_candidate", 5),
    ("新版", "私人", "改后", {"locked": True}, "locked", 5),
    ("新版", None, "改后", {}, "missing", 5),
    (None, "私人", None, {}, "orphan", 5),
    (None, "私人", None, {"detached": True}, "detached", 0),
])
def test_three_way_plan(tmp_path, capsys, source, current, candidate, flags, action, code):
    item = dict(target="line", kind="dialogue", base="私人", current=current, proposed=candidate, **flags)
    result, payload = compare(tmp_path, capsys, item, source)
    assert result == code
    assert payload["data"]["decisions"][0]["action"] == action


def test_ambiguous_links_and_invalid_dependencies(tmp_path, capsys):
    item = dict(target="line", kind="dialogue", base="私人", current="改后")
    code, payload = compare(tmp_path, capsys, item, ambiguous=True)
    assert code == 5 and payload["data"]["decisions"][0]["action"] == "ambiguous"
    for dep in ("line", "missing"):
        assert compare(tmp_path, capsys, dict(item, depends_on=[dep]))[0] == 2
