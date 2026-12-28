from __future__ import annotations

import json

from agents.auto_write_state import (
    AUTO_WRITE_STATE_FILENAME,
    repair_stale_auto_write_states,
)
from agents.routes import auto_write_state as legacy_auto_write_state


def _write_state(project_dir, status: str, marker: str) -> None:
    project_dir.mkdir(parents=True)
    (project_dir / AUTO_WRITE_STATE_FILENAME).write_text(
        json.dumps({"status": status, "marker": marker}, ensure_ascii=False),
        encoding="utf-8",
    )


def test_startup_repair_uses_configured_root_and_preserves_resume_fields(tmp_path) -> None:
    running_dir = tmp_path / "uid_1" / "projects" / "运行项目"
    paused_dir = tmp_path / "uid_2" / "projects" / "暂停项目"
    complete_dir = tmp_path / "uid_3" / "projects" / "完成项目"
    _write_state(running_dir, "running", "running-cursor")
    _write_state(paused_dir, "chapter_paused", "paused-cursor")
    _write_state(complete_dir, "complete", "complete-result")

    repaired = repair_stale_auto_write_states(str(tmp_path))

    assert repaired == 2
    running = json.loads((running_dir / AUTO_WRITE_STATE_FILENAME).read_text(encoding="utf-8"))
    paused = json.loads((paused_dir / AUTO_WRITE_STATE_FILENAME).read_text(encoding="utf-8"))
    complete = json.loads((complete_dir / AUTO_WRITE_STATE_FILENAME).read_text(encoding="utf-8"))
    assert running["status"] == "interrupted"
    assert paused["status"] == "interrupted"
    assert running["marker"] == "running-cursor"
    assert paused["marker"] == "paused-cursor"
    assert "可从已保存进度恢复" in running["lastError"]
    assert complete == {"status": "complete", "marker": "complete-result"}


def test_startup_repair_is_idempotent(tmp_path) -> None:
    project_dir = tmp_path / "uid_1" / "projects" / "项目"
    _write_state(project_dir, "running", "cursor")

    assert repair_stale_auto_write_states(str(tmp_path)) == 1
    first = (project_dir / AUTO_WRITE_STATE_FILENAME).read_text(encoding="utf-8")
    assert repair_stale_auto_write_states(str(tmp_path)) == 0
    assert (project_dir / AUTO_WRITE_STATE_FILENAME).read_text(encoding="utf-8") == first


def test_route_auto_write_state_is_only_a_compatibility_export() -> None:
    assert legacy_auto_write_state.repair_stale_auto_write_states is repair_stale_auto_write_states


def test_check_saved_versions_preserves_gaps_and_reads_only_on_demand(tmp_path, monkeypatch):
    from agents import auto_write_state as state
    from core.utils import get_project_stories_path

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    outline = {"nodes": [
        {"type": "chapter", "title": "冬天", "children": [{"title": str(i)} for i in range(6)]},
        {"type": "chapter", "title": "下一章", "children": [{"title": "春天"}]},
    ]}
    from pathlib import Path
    root = Path(get_project_stories_path("7", "sample"))
    root.mkdir(parents=True)
    first = root / "开头.__spark__chap=001.scene=001.arc"
    first.write_text("开场", encoding="utf8")
    (root / "重写.__spark__chap=001.scene=002.arc").write_text("修订", encoding="utf8")
    (root / "1-4 岸边.arc").write_text("早期稿", encoding="utf8")
    (root / "甲.__spark__chap=001.scene=005.arc").write_text("甲", encoding="utf8")
    (root / "乙.__spark__chap=001.scene=005.arc").write_text("乙", encoding="utf8")
    snapshot, unit_id = state.read_manuscript_snapshot("7", "sample", str(first))
    revision = snapshot.revision
    state.save_auto_write_state("7", "sample", {"status": "interrupted", "savedScenes": [
        {"chapterIndex": 0, "sceneIndex": i, "revision": revision} for i in range(3)
    ]})
    before = set(root.iterdir())
    verified = state.build_auto_write_state_payload("7", "sample", outline, verify_saved=True)
    assert [s["recovery"] for s in verified["sceneFiles"]] == [
        "verified", "changed", "missing", "existing", "ambiguous", "pending", "pending",
    ]
    assert [c["exists"] for c in verified["chapterFiles"]] == [True, False]
    assert verified["sceneFiles"][0]["openTarget"] == {"unitId": unit_id, "path": "开头", "revision": revision}
    assert not any("openTarget" in row for row in verified["sceneFiles"][1:])

    # 同一个文件改名仍能回看，同位置换了一份新稿则只显示版本变化。
    state.save_auto_write_state("7", "sample", {"status": "complete", "savedScenes": [
        {"chapterIndex": 0, "sceneIndex": 0, "revision": revision, "unitId": unit_id}
    ]})
    renamed = first.with_name("新标题.__spark__chap=001.scene=001.arc")
    first.rename(renamed)
    changed = state.build_auto_write_state_payload("7", "sample", outline, verify_saved=True)["sceneFiles"][0]
    assert changed["recovery"] == "changed" and changed["openTarget"]["path"] == "新标题"
    renamed.rename(first)
    first.write_text("同位置的另一篇", encoding="utf8")
    replaced = state.build_auto_write_state_payload("7", "sample", outline, verify_saved=True)["sceneFiles"][0]
    assert "openTarget" not in replaced

    def unexpected_read(*args):
        raise AssertionError("普通轮询不应读正文")
    monkeypatch.setattr(state, "read_manuscript_snapshot", unexpected_read)
    poll = state.build_auto_write_state_payload("7", "sample", outline)
    assert not any("recovery" in scene for scene in poll["sceneFiles"])
    assert set(root.iterdir()) == before
