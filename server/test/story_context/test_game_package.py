import json
from pathlib import Path

import pytest

from commands.__main__ import main
from story.game_package import compile_package, PackageError

ROOT = Path(__file__).resolve().parents[3] / "client/src/examples/fog-harbor"
ROUTES = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("route", ROUTES, ids=lambda r: r["id"])
def test_engine_neutral_edges_match_author_choices(route):
    source = (ROOT / "story.arc").read_text(encoding="utf-8")
    package, receipt = compile_package(source)
    assert receipt.actions == ["light"] and receipt.omitted_visuals == 1
    assert receipt.revision == compile_package(source.replace("\n", "\r\n"))[1].revision
    index = package.entry
    choices = iter(route["choices"])
    marks, lights, text = [], [], []
    for _ in range(100):
        node = package.lines[index]
        text.append(node.text)
        lights.extend(action.args for action in node.actions if action.name == "light")
        edge = node.advance
        if node.choices:
            label = next(choices)
            edge = next(e for e in node.choices if e.label == label)
        if edge.mark:
            marks.append(edge.mark)
        index = edge.to
        if index == -1:
            break
    assert index == -1 and not list(choices)
    assert route["ending"] in "".join(text)
    assert marks == ["fog_final"]
    assert lights == [["main"]] * route["lights"]


def test_parent_continuation_and_private_notes():
    source = """# 开始
<conception>未公开笔记</conception>
[旁白]
选吧
<choice>
  <opt text="继续">
    [旁白]
    分支
  </opt>
</choice>
[旁白]
返回"""
    package, _ = compile_package(source)
    assert "未公开笔记" not in package.model_dump_json()
    branch = package.lines[package.lines[package.entry].choices[0].to]
    assert package.lines[branch.advance.to].text == "返回"


@pytest.mark.parametrize("source", [
    "# A\n[旁白]\n开始\n@next B",
    "# A\n[旁白]\n开始\n# A\n[旁白]\n重复",
    "# A\n@meta conditions:{}\n[旁白]\n有门槛",
    "# A\n@meta unknown:1\n[旁白]\n忽略条件会改变剧情",
])
def test_reject_incompatible_graph(source):
    with pytest.raises(PackageError):
        compile_package(source)


def test_cli_export_no_overwrite(tmp_path, capsys):
    output = tmp_path / "story.json"
    args = ["game", "build", "--file", str(ROOT / "story.arc"), "--output", str(output), "--json"]
    assert main(args) == 0
    receipt = json.loads(capsys.readouterr().out)["data"]
    assert receipt["revision"] == json.loads(output.read_text(encoding="utf-8"))["revision"]
    output.write_text("保留", encoding="utf-8")
    assert main(args) == 2
    assert output.read_text(encoding="utf-8") == "保留"
