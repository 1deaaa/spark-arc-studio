import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from agents import structure_artifacts as store
from story.passage import text_digest


@pytest.fixture
def project(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = tmp_path / "uid_7" / "projects" / "demo"
    (root / "history").mkdir(parents=True)
    return root / "history" / "outline_history.json"


def test_legacy_collisions_cannot_delete_or_restore_another_entry(project):
    rows = [{"id": 21, "markup": value} for value in ("甲", "乙", "丙")]
    rows.append({"id": 5, "outline": {"title": "旧稿", "nodes": [{"type": "chapter", "title": "港口"}]}})
    raw = json.dumps(rows)
    project.write_text(raw, encoding="utf-8")
    history = store.outline_history("7", "demo")
    assert history == store.outline_history("7", "demo")
    assert project.read_text(encoding="utf-8") == raw
    assert len({row["id"] for row in history}) == 4
    assert not store.delete_outline_entry("7", "demo", 21)
    assert store.restore_outline_entry("7", "demo", 21, None) is None
    assert store.delete_outline_entry("7", "demo", history[1]["id"])
    assert [row["markup"] for row in store.outline_history("7", "demo")[:2]] == ["甲", "丙"]
    assert "港口" in store.restore_outline_entry("7", "demo", 5, text_digest(""))
    assert store.outline_history("8", "demo") == []


def test_restore_keeps_displaced_text_and_selected_oldest_record(project):
    for i in range(24):
        store.save_outline_to_history("7", "demo", f"## Chapter 1: 第{i}版")
    rows = store.outline_history("7", "demo")
    assert len(rows) == len({row["id"] for row in rows}) == 20
    assert all(0 < row["id"] < 2**53 for row in rows)
    target = rows[-1]
    store.save_project_outline("7", "demo", "甲")
    with pytest.raises(store.OutlineConflict):
        store.restore_outline_entry("7", "demo", target["id"], text_digest("乙"))
    assert store.read_outline("7", "demo") == "甲"
    assert store.restore_outline_entry("7", "demo", target["id"], text_digest("甲")) == target["markup"]
    updated = store.outline_history("7", "demo")
    assert updated[0]["markup"] == "甲" and target in updated and len(updated) == 20
    assert store.read_outline("7", "demo") == target["markup"]


def test_concurrent_archive_and_failed_backup_preserve_original(project, monkeypatch):
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda n: store.save_outline_to_history("7", "demo", str(n)), range(6)))
    rows = store.outline_history("7", "demo")
    assert {row["markup"] for row in rows} == set("012345")
    store.save_project_outline("7", "demo", "未存档的当前稿")

    def fail(*args):
        raise OSError("写入失败")

    monkeypatch.setattr(store, "save_json_file_atomic", fail)
    with pytest.raises(OSError):
        store.restore_outline_entry("7", "demo", rows[0]["id"], None)
    assert store.read_outline("7", "demo") == "未存档的当前稿"
    assert store.outline_history("7", "demo") == rows


def test_parallel_edits_same_base_only_one_wins(project):
    store.save_project_outline("7", "demo", "初稿")
    base = text_digest("初稿")

    def submit(text):
        try:
            store.save_project_outline("7", "demo", text, base=base, archive=True)
            return text
        except store.OutlineConflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = [text for text in pool.map(submit, ("另一台", "本机")) if text]
    assert winners == [store.read_outline("7", "demo")]
    assert winners == [row["markup"] for row in store.outline_history("7", "demo")]
    store.save_project_outline("7", "demo", winners[0], base=base)
