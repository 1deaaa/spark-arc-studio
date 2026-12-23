import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from commands.__main__ import main
from core.auth import get_current_user
from core.utils import ensure_project_directory
from story.manuscript import Layout, import_manuscript
from story.novel_archive import ArchiveConflict, create_archive, verify_archive
from story.routes_manuscript import router

BOOK = "序言\r\n\r\n　旧港。  \r\n\r\n\r\n第一章 重逢\r\n甲\r\n第一章 重逢\r\n乙\r\n番外：*?\r\n潮汐"


@pytest.fixture
def book(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr("core.project_settings.get_workspace_mode", lambda *_: "novel")
    root = Path(ensure_project_directory("1", "demo"))
    raw = BOOK.encode("utf-16")
    args = ("1", "demo", raw, ".txt", Layout(order=[1, 8, 6, 10]))
    preview = import_manuscript(*args)
    import_manuscript(*args, approval=preview.approval)
    return root / "stories" / preview.folder


def test_export_roundtrip_is_scoped_and_verified(book, tmp_path, capsys):
    app = FastAPI()
    app.include_router(router)
    endpoint = "/api/manuscript/demo/archive"
    (book / ".草稿.md").write_text("不应包含", encoding="utf-8")
    (book / "extra.arc").write_text("不应包含", encoding="utf-8")
    edited = next(book.glob("0004*.md"))
    edited.write_bytes("番外：*?\n潮汐来临。\n".encode())
    with TestClient(app) as client:
        app.dependency_overrides[get_current_user] = lambda: {"user_id": "2"}
        assert client.get(endpoint).status_code == 404
        app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
        response = client.get(endpoint)
    assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.read("originals/00001.txt") == BOOK.encode("utf-16")
        report = json.loads(archive.read("manifest.json"))
        assert report["sources"][0]["order"] == [1, 8, 6, 10]
        chapters = [archive.read(f"chapters/{i:05d}.md") for i in range(1, 5)]
        assert chapters == [part.encode() for part in [
            "序言\r\n\r\n　旧港。  \r\n\r\n\r\n", "第一章 重逢\r\n乙\r\n",
            "第一章 重逢\r\n甲\r\n", "番外：*?\n潮汐来临。\n",
        ]]
        assert len(archive.namelist()) == 6
    path = tmp_path / "book.zip"
    path.write_bytes(response.content)
    assert main(["novel", "verify", "--file", str(path), "--json"]) == 0
    out = capsys.readouterr().out
    assert "潮汐" not in out and "导入-" not in out
    assert json.loads(out)["data"]["chapters"] == 4
    path.write_bytes(response.content.replace("旧港".encode(), "新港".encode()))
    assert main(["novel", "verify", "--file", str(path), "--json"]) == 2


def test_old_metadata_and_broken_source(book):
    meta = book / ".import.json"
    old = json.loads(meta.read_text(encoding="utf-8"))
    del old["suffix"]
    meta.write_text(json.dumps(old), encoding="utf-8")
    with create_archive("1", "demo") as stream:
        assert verify_archive(stream).originals == 1
        assert "originals/00001.bin" in zipfile.ZipFile(stream).namelist()
    (book / ".original.bin").write_bytes(b"bad")
    with pytest.raises(ValueError):
        create_archive("1", "demo")


def test_concurrent_edit_stops_export(book, monkeypatch):
    from story import novel_archive

    read = novel_archive._read
    def read_then_edit(path, limit):
        data = read(path, limit)
        if path.suffix == ".md":
            path.write_bytes(data + b"!")
        return data

    monkeypatch.setattr(novel_archive, "_read", read_then_edit)
    with pytest.raises(ArchiveConflict):
        create_archive("1", "demo")


def test_two_imported_volumes_keep_author_order_on_reopen_search_and_export(book):
    import asyncio

    from story.file_naming import parse_story_filename, set_story_order
    from story.routes_files import get_story_files
    from story.work_search import search_manuscripts

    raw = BOOK.replace("重逢", "重逢 · 次卷").encode("utf-8-sig")
    args = ("1", "demo", raw, ".md", Layout(starts=[1, 6, 8, 10]))
    preview = import_manuscript(*args)
    import_manuscript(*args, approval=preview.approval)
    root = book.parent
    order = str(root.parent / "stories_order.json")
    second = root / preview.folder
    folders = [second.name, book.name]
    set_story_order(str(root), order, "", folders)
    names = [parse_story_filename(item.name)["display_name"] for item in sorted(second.glob("*.md"))]
    names[1], names[2] = names[2], names[1]
    set_story_order(str(root), order, second.name, names)

    tree = asyncio.run(get_story_files("demo", "novel", {"user_id": "1"}))
    assert [item["name"] for item in tree] == folders
    assert [item["name"] for item in tree[0]["children"]] == names
    hits = search_manuscripts("1", "demo", query="重逢", scope="novel", cursor="0:0", limit=10)
    assert [hit.display_path for hit in hits.items] == [
        chapter["path"] for folder in tree for chapter in folder["children"] if "重逢" in chapter["name"]
    ]
    assert len(hits.items) == 4
    with create_archive("1", "demo") as stream, zipfile.ZipFile(stream) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert [entry["path"].split("/")[0] for entry in manifest["chapters"]] == [
            second.name, second.name, second.name, second.name, book.name, book.name, book.name, book.name,
        ]
        assert archive.read("chapters/00002.md") == "第一章 重逢 · 次卷\r\n乙\r\n".encode()
        assert archive.read("chapters/00003.md") == "第一章 重逢 · 次卷\r\n甲\r\n".encode()
        assert {archive.read(f"originals/{i:05d}." + entry["suffix"].lstrip("."))
                for i, entry in enumerate(manifest["sources"], 1)} == {raw, BOOK.encode("utf-16")}


def test_broken_volume_order_is_not_an_empty_book(book):
    import asyncio
    from story.routes_files import get_story_files

    (book.parent.parent / "stories_order.json").write_text('{"":{}}', encoding="utf-8")
    result = asyncio.run(get_story_files("demo", "novel", {"user_id": "1"}))
    assert result.status_code == 503
    assert json.loads(result.body)["error"] == "order_unavailable"
    with pytest.raises(ValueError):
        create_archive("1", "demo")


def test_restore_as_new_volume_preserves_edits_order_and_originals(book, monkeypatch):
    from core.text_revision import commit_text, read_text_snapshot
    from story.work_search import search_manuscripts
    from story.work_inventory import inventory, inspect_manuscript

    edited = next(book.glob("0004*.md"))
    commit_text(str(edited), "新稿\r\n", expected=read_text_snapshot(str(edited)).revision)
    original = inventory("1", "demo", offset=0, limit=10).items
    hit = search_manuscripts("1", "demo", query="新稿", scope="novel", cursor="0:0", limit=1).items[0]
    with create_archive("1", "demo") as stream:
        raw = stream.read()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    destination = Path(ensure_project_directory("1", "新书")) / "stories"
    with TestClient(app) as client:
        def restore(approval=None, project="新书"):
            return client.post(f"/api/manuscript/{project}/restore", files={"file": ("book.zip", raw)},
                               data={"approval": approval} if approval else {})

        preview = restore().json()
        assert preview["identified"] == preview["linked"] == 4 and not preview["committed"]
        assert not destination.exists()
        assert restore(preview["approval"], "demo").status_code == 409
        with monkeypatch.context() as patch:
            def fail(*args):
                raise OSError("模拟清单写入失败")
            patch.setattr("story.novel_restore.save_json_file_atomic", fail)
            assert restore(preview["approval"]).status_code == 500
            assert not list(destination.iterdir()) and not list(destination.parent.glob(".manuscript-*"))
        result = restore(preview["approval"])
        assert result.status_code == 200 and result.json()["committed"]
        volume = destination / preview["folder"]
        volume.rename(destination / "另存")
        assert restore().json()["duplicate"] and restore(preview["approval"]).status_code == 409
        reference = dict(unit_id=hit.unit_id, body_digest=hit.body_digest, offset=hit.offset, length=2)
        passage = "/api/manuscript/新书/passage"
        assert client.post(passage, json=reference).status_code == 404
        located = client.post(passage, json=dict(reference, archive=preview["archive"])).json()
        assert located["status"] == "verified" and located["unit_id"] != hit.unit_id
        assert client.post(passage, json=dict(reference, archive="0" * 64)).status_code == 404

    restored = inventory("1", "新书", offset=0, limit=10).items
    assert len(restored) == len(original) == 4
    for index, (old, new) in enumerate(zip(original, restored, strict=True)):
        assert old.unit_id != new.unit_id
        assert old.title == new.title
        assert (destination / new.path).read_bytes() == (book.parent / old.path).read_bytes()
        info = inspect_manuscript("1", "新书", path=None, unit_id=new.unit_id, offset=0, limit=10)
        assert info.restored_from.previous_unit == old.unit_id
        assert info.restored_from.archive == preview["archive"]
        assert info.origin.start == [1, 8, 6, 10][index] and info.origin.edited == (index == 3)
    with create_archive("1", "新书") as stream:
        assert verify_archive(stream).linked == 4
        with zipfile.ZipFile(stream) as archive:
            assert archive.read("originals/00001.txt") == BOOK.encode("utf-16")


def test_restoring_recut_retains_historical_references(book):
    from story.manuscript import RecutPlan
    from story.novel_recut import recut
    from story.novel_restore import restore_archive
    from story.work_inventory import inventory, inspect_manuscript

    units = [row.unit_id for row in inventory("1", "demo", offset=0, limit=2).items]
    selection = RecutPlan(units=units, starts=[1])
    preview = recut("1", "demo", selection)
    recut("1", "demo", selection, preview.approval)
    ensure_project_directory("2", "copy")
    with create_archive("1", "demo") as stream:
        report = restore_archive("2", "copy", stream)
        assert report.identified == report.linked == 5
        restore_archive("2", "copy", stream, report.approval)
    items = inventory("2", "copy", offset=0, limit=10).items
    origins = [inspect_manuscript("2", "copy", path=item.path, offset=0, limit=1).origin for item in items]
    assert [span for origin in origins for span in origin.sources] == preview.chapters[0].sources
    assert not set(units).intersection(item.unit_id for item in items)


def test_legacy_archive_never_uses_member_paths_or_binds_by_title(book):
    from story.novel_restore import restore_archive
    from story.work_inventory import inventory, inspect_manuscript

    legacy = io.BytesIO()
    with create_archive("1", "demo") as stream, zipfile.ZipFile(stream) as original, zipfile.ZipFile(legacy, "w") as output:
        manifest = json.loads(original.read("manifest.json"))
        manifest["format"] = "sparkarc.novel-archive.v1"
        for row in manifest["chapters"]:
            del row["unit_id"]
            row["path"] = "../../同名.md"
        del manifest["sources"][0]["links"]
        output.writestr("manifest.json", json.dumps(manifest))
        for member in original.namelist():
            if member != "manifest.json":
                output.writestr(member, original.read(member))
    destination = Path(ensure_project_directory("1", "旧稿"))
    preview = restore_archive("1", "旧稿", legacy)
    assert preview.identified == preview.linked == 0
    restore_archive("1", "旧稿", legacy, preview.approval)
    items = inventory("1", "旧稿", offset=0, limit=10).items
    assert len(items) == 4 and not (destination / "同名.md").exists()
    item = inspect_manuscript("1", "旧稿", path=items[0].path, offset=0, limit=1)
    assert item.restored_from.previous_unit is None and item.origin is None
