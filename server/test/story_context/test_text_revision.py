import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from agents.tools.common import _apply_patch
from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from story.routes_files import StoryData, get_file_content, save_story


def test_only_one_simultaneous_writer_can_commit(tmp_path):
    path = str(tmp_path / "正文.md")
    base = commit_text(path, "旧", expected="")

    def save(content):
        try:
            return commit_text(path, content, expected=base.revision)
        except RevisionConflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(save, ["甲", "乙"]))
    assert results.count(None) == 1
    assert read_text_snapshot(path) in results


def test_patch_rechecks_after_validation(tmp_path):
    path = str(tmp_path / "正文.arc")
    base = commit_text(path, "原文", expected="")

    def intervene(*_):
        commit_text(path, "人工修改", expected=base.revision)

    assert _apply_patch(path, "原文", "提案", validate_content=intervene).startswith("局部修改失败")
    assert read_text_snapshot(path).content == "人工修改"


def test_create_preserves_concurrent_file(tmp_path, monkeypatch):
    import os
    path = tmp_path / "原稿.md"
    publish = os.rename if os.name == "nt" else os.link

    def compete(source, destination):
        path.write_text("先到", encoding="utf-8")
        publish(source, destination)

    monkeypatch.setattr(os, "rename" if os.name == "nt" else "link", compete)
    with pytest.raises(RevisionConflict):
        commit_text(str(path), "迟到", expected="")
    assert path.read_text(encoding="utf-8") == "先到"
    assert not list(tmp_path.glob("*.tmp"))


def test_failed_replace_preserves_original(tmp_path, monkeypatch):
    path = str(tmp_path / "正文.md")
    base = commit_text(path, "旧", expected="")

    def fail(*_):
        raise OSError("模拟写入失败")

    monkeypatch.setattr("core.text_revision.os.replace", fail)
    with pytest.raises(OSError):
        commit_text(path, "新", expected=base.revision)
    assert read_text_snapshot(path) == base
    assert not list(tmp_path.glob("*.tmp"))


def test_interrupted_manuscript_replacement_keeps_unit_and_revision(tmp_path, monkeypatch):
    import os
    from pathlib import Path
    from core.utils import ensure_project_stories_directory
    from story.work_inventory import inventory

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    path = Path(ensure_project_stories_directory("1", "demo")) / "正文.md"
    old = commit_text(str(path), "旧", expected="")

    def unit():
        return inventory("1", "demo", offset=0, limit=1).items[0].unit_id

    key = unit()
    publish = os.replace

    def interrupt(source, target):
        if Path(target) == path:
            raise OSError("模拟正文替换失败")
        publish(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupt)
        with pytest.raises(OSError, match="模拟正文替换失败"):
            commit_text(str(path), "未发布", expected=old.revision)
    assert read_text_snapshot(str(path)) == old and unit() == key
    commit_text(str(path), "重试", expected=old.revision)
    assert unit() == key
    path.parent.parent.rename(path.parent.parent.with_name("旧项目"))
    commit_text(str(path), "重试", expected="")
    assert unit() != key


def test_replaced_while_recording_identity_does_not_overwrite_new_occupant(tmp_path, monkeypatch):
    from pathlib import Path
    from core import manuscript_identity
    from core.utils import ensure_project_stories_directory
    from story.work_inventory import inventory

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    path = Path(ensure_project_stories_directory("1", "demo")) / "正文.md"
    original = commit_text(str(path), "原稿", expected="")
    unit = inventory("1", "demo", offset=0, limit=1).items[0].unit_id
    publish = manuscript_identity.save_json_file_atomic

    def move_after_registration(index, data):
        publish(index, data)
        path.rename(path.with_name("移走.md"))
        path.write_text("另一篇", encoding="utf-8")

    monkeypatch.setattr(manuscript_identity, "save_json_file_atomic", move_after_registration)
    with pytest.raises(RevisionConflict) as conflict:
        commit_text(str(path), "旧稿续写", expected=original.revision)
    assert conflict.value.current.content == path.read_text(encoding="utf-8") == "另一篇"
    assert inventory("1", "demo", offset=0, limit=1, unit_id=unit).items[0].path == "移走.md"


def test_editor_conflicts_and_scope(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    user = {"user_id": "1"}

    def save(content, revision, filename="开场.md"):
        data = StoryData(projectName="demo", filename=filename, data=content, expectedRevision=revision)
        return asyncio.run(save_story(data, user=user))

    initial = save("初稿", "")
    snapshot = asyncio.run(get_file_content("demo", "开场.md", user=user))
    assert snapshot["revision"] == initial["revision"]
    receipt = save("改稿", initial["revision"])
    stale = save("旧提案", initial["revision"])
    assert stale.status_code == 409
    assert json.loads(stale.body)["current"] == {"content": "改稿", "revision": receipt["revision"]}
    assert save("越界", "", "../开场.md").status_code == 400
    assert asyncio.run(get_file_content("demo", "../开场.md", user=user)).status_code == 400
    root = tmp_path / "uid_1" / "projects" / "demo"
    root.rename(root.with_name("原项目"))
    assert save("旧提案", receipt["revision"]).status_code == 409
    assert not root.exists()
    save("改稿", "")
    assert save("旧提案", receipt["revision"]).status_code == 409


@pytest.mark.parametrize("filename,header", [("旧稿.md", ""), ("旧稿.arc", "# 开头\n[旁白]\n")])
def test_unversioned_client_can_create_or_replay_but_not_replace(tmp_path, monkeypatch, filename, header):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    def save(body, **version):
        data = StoryData(projectName="demo", filename=filename, data=header + body, **version)
        return asyncio.run(save_story(data, user={"user_id": "1"}))

    initial = save("旧稿")
    replayed = save("旧稿")
    assert replayed["revision"] == initial["revision"]
    updated = save("新稿", expectedRevision=initial["revision"])
    stale = save("旧稿")
    assert stale.status_code == 409
    assert json.loads(stale.body)["current"] == {
        "revision": updated["revision"], "content": header + "新稿",
    }
    assert save("新稿")["revision"] == updated["revision"]
    assert save("新稿", expectedRevision="").status_code == 409
