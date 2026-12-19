"""用与创作工作台相同的原稿验证服务端解析、导出与嵌套选择。"""

import json
from pathlib import Path

import pytest

from story.arc_parser import parse_arc, serialize_to_arc


ROOT = Path(__file__).resolve().parents[3] / "client/src/examples/fog-harbor"
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
ROUTES = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))


def test_fog_harbor_roundtrip():
    source = (ROOT / MANIFEST["story"]).read_text(encoding="utf-8")
    cast = MANIFEST["characters"]
    scenes = parse_arc(source, cast)
    assert scenes[0]["scene"] == MANIFEST["entry"]
    assert scenes[-1]["once_key"] == "fog_final"
    background = scenes[0]["dia"][0]["show"]["bg"]
    assert (ROOT / MANIFEST["backgrounds"][background]).is_file()
    assert parse_arc(serialize_to_arc(scenes, cast), cast) == scenes


@pytest.mark.parametrize("route", ROUTES, ids=lambda r: r["id"])
def test_fog_harbor_choice_contract(route):
    scenes = parse_arc((ROOT / MANIFEST["story"]).read_text(encoding="utf-8"))
    sequence = scenes[0]["dia"]
    facts = {}
    for choice in route["choices"]:
        options = sequence[-1]["opt"]
        matches = [item for item in options if item["optn"] == choice]
        assert len(matches) == 1
        sequence = matches[0]["dia"]
        facts.update(MANIFEST["facts"].get(choice, {}))
        if "next" in sequence[-1]:
            sequence = next(s["dia"] for s in scenes if s["scene"] == sequence[-1]["next"])
    assert facts == route["expected"]
    assert sequence == scenes[-1]["dia"]
