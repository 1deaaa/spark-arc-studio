"""项目原有动作、脚本引用与选中项必须对应同一份清单。"""
import json
from pathlib import Path

import pytest

from core import utils
from story.action_import import ChangedBindings, ImportRequest, import_actions


def test_preview_preserves_legacy_rows_and_never_chooses_between_duplicates(tmp_path, monkeypatch):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    user, project = "author", "book"
    root = Path(utils.ensure_project_directory(user, project))
    stories = Path(utils.ensure_project_stories_directory(user, project))
    (stories / "001_夜航.arc").write_text("# 码头\n[旁白]\n灯亮了。\n@act light:main", encoding="utf8")
    path = root / "action_bindings.json"
    old = [{"act_name": "light", "id": "old", "func_name": "Switch", "act_args": {"lamp": "main"}},
           {"act_name": "bell", "id": "keep", "func_name": "Ring", "extension": "原样保留"}]
    path.write_text(json.dumps(old), encoding="utf8")
    actions = [{"act_name": "light", "func_name": "Illuminate", "parameters": [{"name": "lamp", "type": "string"}]},
               {"act_name": "sound", "func_name": "S1"}, {"act_name": "sound", "func_name": "S2"},
               {"act_name": "wave", "func_name": "ShowWave"}]
    manifest = {"schema": "sparkarc.unity.actions@1", "actions": actions}
    review = import_actions(user, project, ImportRequest(manifest=manifest))
    assert review["references"]["light"][0]["scene"] == "码头"
    assert review["references"]["light"][0]["line"] == 4
    assert {r["name"] for r in review["rows"] if r["selectable"]} == {"light", "wave"}

    def apply(names):
        return import_actions(user, project, ImportRequest(manifest=manifest, revision=review["revision"], selected=names))

    with pytest.raises(ValueError):
        apply(["wave", "sound"])
    assert json.loads(path.read_bytes()) == old
    assert apply(["light"])["applied"] == 1
    saved = json.loads(path.read_bytes())
    assert saved[1:] == old[1:] and saved[0]["id"] == "old"
    assert saved[0]["func_name"] == "Illuminate" and saved[0]["parameters"][0]["name"] == "lamp"
    with pytest.raises(ChangedBindings):
        apply(["wave"])
    assert json.loads(path.read_bytes()) == saved
