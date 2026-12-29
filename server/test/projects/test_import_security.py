import asyncio
import errno
import io
import json
import os
import stat
import zipfile

import pytest
from fastapi import UploadFile

from core import utils
from story import routes_project


def test_project_copy_keeps_verified_sources_after_name_collision(monkeypatch, tmp_path):
    from pathlib import Path
    from story.manuscript import Layout, import_manuscript
    from story.work_inventory import inventory, inspect_manuscript
    from story.passage import locate_passage, text_digest
    from core.project_private import rename_project_directory

    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr("core.project_settings.get_workspace_mode", lambda *_: "novel")
    monkeypatch.setattr("story.importer.import_project_stories_to_db", lambda *_args, **_kwargs: {})
    monkeypatch.setattr(routes_project, "_build_project_style_snapshot", lambda *_: None)
    root = Path(utils.ensure_project_directory("1", "原作"))
    args = ("1", "原作", "潮汐".encode(), ".txt", Layout(starts=[1]))
    import_manuscript(*args, approval=import_manuscript(*args).approval)
    (root / "stories" / "剧本.arc").write_text("# 夜\n[旁白]\n潮汐", encoding="utf8")
    original = inventory("1", "原作", offset=0, limit=10)
    rename_project_directory("1", "原作", "原作新版")
    payload = asyncio.run(routes_project.export_project("原作新版", {"user_id": "1"})).body
    rename = os.rename
    def collide_once(source, target):
        if str(target).endswith("新作"):
            os.mkdir(target)
            raise FileExistsError(errno.EEXIST, "项目已存在")
        rename(source, target)

    monkeypatch.setattr(routes_project.os, "rename", collide_once)
    upload = UploadFile(filename="新作.spark", file=io.BytesIO(payload))
    result = asyncio.run(routes_project.import_project(upload, {"user_id": "2"}))
    assert isinstance(result, dict), result.body
    assert result["projectName"] == "新作_1"
    copied = inventory("2", "新作_1", offset=0, limit=10)
    assert copied.project_instance != original.project_instance
    assert len(copied.items) == 2
    for old, new in zip(original.items, copied.items, strict=True):
        assert new.unit_id != old.unit_id
        info = inspect_manuscript("2", "新作_1", path=new.path, offset=0, limit=1)
        assert info.restored_from.previous_unit == old.unit_id
        if new.format == "novel":
            assert info.origin.start == 1 and not info.origin.edited
            hit = locate_passage("2", "新作_1", unit_id=old.unit_id, archive=info.restored_from.archive,
                                 body_digest=text_digest("潮汐"), offset=0, length=2)
            assert hit.status == "verified" and hit.unit_id == new.unit_id


def test_project_copy_rejects_mismatched_unit_before_publish(monkeypatch, tmp_path):
    from story.project_transfer import TRANSFER
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    name = "stories/章.md"
    index = {"version": 1, "files": {name: {"unit": "0" * 64, "digest": "1" * 64}}}
    upload = _upload("新作.spark", {name: "内容变动", TRANSFER: json.dumps(index)})
    result = asyncio.run(routes_project.import_project(upload, {"user_id": "2"}))
    assert result.status_code == 400
    assert not os.listdir(utils.get_user_projects_root("2"))


def _upload(filename, members=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, value in (members or {"世界观.txt": "旧格式正文"}).items():
            archive.writestr(name, value)
    key = b"x" * routes_project._SPARK_XOR_KEY_LEN
    return UploadFile(filename=filename, file=io.BytesIO(key + routes_project._xor_transform(buffer.getvalue(), key)))


@pytest.mark.parametrize("filename", ["../escape.spark", "..\\escape.spark", "C:\\escape.spark", "C:escape.spark", "/escape.spark", ".._20261015_123000.spark"])
def test_import_rejects_project_path_before_extracting(monkeypatch, tmp_path, filename):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    calls = []
    monkeypatch.setattr(routes_project, "_safe_extract_project_zip", lambda *_: calls.append("extract"))
    monkeypatch.setattr(routes_project.shutil, "move", lambda *_: calls.append("move"))
    monkeypatch.setattr(routes_project.os, "rename", lambda *_: calls.append("rename"))
    response = asyncio.run(routes_project.import_project(_upload(filename), {"user_id": "1"}))
    assert response.status_code == 400
    assert calls == []
    assert list(tmp_path.iterdir()) == []


def test_import_preserves_old_format_name_and_collision_suffix(monkeypatch, tmp_path):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr("story.importer.import_project_stories_to_db", lambda *_args, **_kwargs: {"status": "fake"})
    first = asyncio.run(routes_project.import_project(_upload("中文项目_20261015_123000.spark"), {"user_id": "1"}))
    second = asyncio.run(routes_project.import_project(_upload("中文项目.spark"), {"user_id": "1"}))
    assert first["projectName"] == "中文项目"
    assert second["projectName"] == "中文项目_1"
    root = tmp_path / "uid_1" / "projects"
    assert sorted(p.name for p in root.iterdir()) == ["中文项目", "中文项目_1"]
    assert (root / "中文项目" / "世界观.txt").read_text(encoding="utf-8") == "旧格式正文"


@pytest.mark.parametrize("member", ["../outside.txt", "..\\outside.txt", "/outside.txt", "C:outside.txt"])
def test_zip_members_cannot_escape_import_directory(tmp_path, member):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(member, "越界")
    with zipfile.ZipFile(buffer) as archive:
        with pytest.raises(ValueError):
            routes_project._safe_extract_project_zip(archive, str(tmp_path))


def test_import_handles_destination_created_concurrently(monkeypatch, tmp_path):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr("story.importer.import_project_stories_to_db", lambda *_args, **_kwargs: {})
    rename = os.rename
    calls = []

    def collide_once(source, target):
        if not calls:
            os.mkdir(target)
            calls.append(target)
            raise FileExistsError(errno.EEXIST, "并发目标已存在")
        rename(source, target)

    monkeypatch.setattr(routes_project.os, "rename", collide_once)
    result = asyncio.run(routes_project.import_project(_upload("项目.spark"), {"user_id": "1"}))
    assert result["projectName"] == "项目_1"
    root = tmp_path / "uid_1" / "projects"
    assert list((root / "项目").iterdir()) == []
    assert (root / "项目_1" / "世界观.txt").is_file()
    assert not list(root.glob(".spark-import-*"))


def test_import_cleans_staging_directory_on_bad_zip(monkeypatch, tmp_path):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    upload = UploadFile(filename="项目.spark", file=io.BytesIO(b"x" * (routes_project._SPARK_XOR_KEY_LEN + 5)))
    response = asyncio.run(routes_project.import_project(upload, {"user_id": "1"}))
    assert response.status_code == 400
    assert list((tmp_path / "uid_1" / "projects").iterdir()) == []


def test_zip_rejects_symbolic_link_member(tmp_path):
    buffer = io.BytesIO()
    link = zipfile.ZipInfo("link")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(link, "../outside")
    with zipfile.ZipFile(buffer) as archive:
        with pytest.raises(ValueError):
            routes_project._safe_extract_project_zip(archive, str(tmp_path))


def test_import_ignores_graph_cache_but_preserves_attachments(monkeypatch, tmp_path):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr("story.importer.import_project_stories_to_db", lambda *_args, **_kwargs: {})
    upload = _upload("项目.spark", {"世界观.txt": "正文", ".graphrag/graph.pkl": "不可信缓存", ".graphrag/character/graph.json": "{}", ".attachments/0123456789abcdef/full.txt": "附件正文"})
    result = asyncio.run(routes_project.import_project(upload, {"user_id": "1"}))
    root = tmp_path / "uid_1" / "projects" / result["projectName"]
    assert not (root / ".graphrag").exists()
    assert (root / ".attachments" / "0123456789abcdef" / "full.txt").read_text(encoding="utf-8") == "附件正文"


def test_failed_rehearsal_cleans_staging_and_never_publishes(monkeypatch, tmp_path):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    user = {"user_id": "8"}
    upload = _upload("试读.spark", {"stories/一.md": "旧稿"})
    preview = asyncio.run(routes_project.import_project(upload, user, preview=True))
    upload.file.seek(0)
    def fail(self, user_id, name):
        assert (self.stage / "stories/一.md").read_text(encoding="utf8") == "旧稿"
        raise ValueError("内部路径")
    monkeypatch.setattr(routes_project.ProjectCopy, "prepare", fail)
    result = asyncio.run(routes_project.import_project(
        upload, user, preview=True, rehearse=True, digest=preview["digest"], expected_name=preview["name"]))
    assert result.status_code == 400 and "内部路径" not in result.body.decode()
    assert not os.listdir(utils.get_user_projects_root("8"))


def test_author_preview_is_read_only_and_rechecks_name_and_bytes(monkeypatch, tmp_path):
    from pathlib import Path
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr(routes_project, "_build_project_style_snapshot", lambda *_: None)
    monkeypatch.setattr("story.importer.import_project_stories_to_db", lambda *_args, **_kwargs: {})
    root = Path(utils.ensure_project_directory("1", "原著"))
    (root / "stories").mkdir(exist_ok=True)
    (root / "stories/一.md").write_text("夜航", encoding="utf8")
    (root / "一张图.webp").write_bytes(b"image")
    (root / "备注.mytype").write_bytes(b"note")
    raw = asyncio.run(routes_project.export_project("原著", {"user_id": "1"})).body
    user = {"user_id": "2"}

    def submit(**kwargs):
        upload = UploadFile(filename="副本.spark", file=io.BytesIO(raw))
        return asyncio.run(routes_project.import_project(upload, user, **kwargs))

    info = submit(preview=True)
    assert info["indexed"] and info["name"] == "副本" and not info["conflict"]
    assert info["counts"]["chapters"] == info["counts"]["media"] == 1
    assert info["unknown"] == [".mytype"]
    assert not (tmp_path / "uid_2").exists()
    assert submit(rehearse=True).status_code == 400
    assert submit(rehearse=True, preview=True, digest="0" * 64, expected_name="副本").status_code == 409
    rehearsal = submit(rehearse=True, preview=True, digest=info["digest"], expected_name=info["name"])
    assert rehearsal["rehearsal"] == {"files": sum(info["counts"].values()), "bytes": info["bytes"],
                                       "identities": 1, "indexed": True}
    assert not os.listdir(utils.get_user_projects_root("2"))
    assert submit(digest="0" * 64, expected_name="副本").status_code == 409
    other = Path(utils.ensure_project_directory("2", "副本"))
    assert submit(rehearse=True, preview=True, digest=info["digest"], expected_name="副本").status_code == 409
    assert submit(digest=info["digest"], expected_name="副本").status_code == 409
    assert list(other.parent.iterdir()) == [other]
    updated = submit(preview=True)
    assert updated["conflict"] and updated["name"] == "副本_1"
    assert submit(digest=updated["digest"], expected_name=updated["name"])["projectName"] == "副本_1"
    assert (other.parent / "副本_1/一张图.webp").read_bytes() == b"image"


def test_author_preview_rejects_ambiguous_or_incomplete_archives(monkeypatch, tmp_path):
    from story import project_transfer
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))

    def preview(files):
        return asyncio.run(routes_project.import_project(_upload("副本.spark", files), {"user_id": "1"}, preview=True))

    assert not preview({"故事.md": "旧版"})["indexed"]
    assert preview({"A.txt": "甲", "a.txt": "乙"}).status_code == 400
    assert preview({"场": "甲", "场/一": "乙"}).status_code == 400
    for version in ("sparkarc.author.v1", "sparkarc.author.v2"):
        index = {"format": version, "files": {"插图.png": "0" * 64}}
        assert preview({project_transfer.PACKAGE: json.dumps(index), "插图.png": "替换"}).status_code == 400
    monkeypatch.setattr(project_transfer, "MAX_EXPANDED", 3)
    assert preview({"很大.md": "超过限制"}).status_code == 400
    assert not list(tmp_path.iterdir())
