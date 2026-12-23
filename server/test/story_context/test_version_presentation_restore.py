from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing

import pytest
from core import utils
from core.character_store import write_character_records
from story import importer, version_restore as vr
from pathlib import Path
from types import SimpleNamespace

from story import presentation_manifest as pm
from story import routes_version


PNG_BYTES = b"\x89PNG\r\n\x1a\npresentation-version-test"


def test_restore_version_restores_database_and_presentation_sidecar(
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    project_root = Path(utils.ensure_project_directory("1", "demo"))
    original = Path(utils.ensure_project_stories_directory("1", "demo")) / "001_测试.arc"
    write_character_records("1", "demo", {"1": {"name": "信使", "content": "# 信使"}})

    snapshot_asset = pm.upload_background_asset(
        user_id="1",
        project_name="demo",
        data=PNG_BYTES,
        filename="snapshot.png",
        title="快照背景",
    )
    original.write_text(
        f"# 港口\n[旁白]\n见面\n@act progress:main\n@show bg:{snapshot_asset['id']}", encoding="utf8",
    )
    (project_root / "action_bindings.json").write_text(
        json.dumps([{"act_name": "progress", "func_name": "RecordArrival"}]), encoding="utf8",
    )
    importer.import_project_stories_to_db("1", "demo")
    snapshot_path = tmp_path / "version.db"
    shutil.copy2(project_root / "stories.db", snapshot_path)
    pm.copy_presentation_snapshot("1", "demo", str(snapshot_path))

    current_asset = pm.upload_background_asset(
        user_id="1",
        project_name="demo",
        data=PNG_BYTES + b"-current",
        filename="current.png",
        title="当前背景",
    )
    (project_root / "stories.db").write_bytes(b"current-db")

    version = SimpleNamespace(
        description="[[format:script]]\n版本测试",
        project_name="demo",
        snapshot_path=str(snapshot_path),
        version_name="测试版本",
    )

    class FakeQuery:
        def filter_by(self, **kwargs):
            return self

        def first(self):
            return version

    class FakeSession:
        def query(self, model):
            return FakeQuery()

        def close(self):
            return None

    monkeypatch.setattr(routes_version, "UserInfoSession", FakeSession)

    original.write_text("# 后续新稿", encoding="utf-8")
    user = {"user_id": "1"}
    plan = routes_version.preview_restore("version-id", user)
    data = routes_version.RestoreRequest(token=plan["token"])
    result = routes_version.restore_version("version-id", data, user)
    replay = routes_version.restore_version("version-id", data, user)
    assert replay["replayed"] and replay["id"] == result["id"]

    assert result["success"] is True
    assert (project_root / "stories.db").read_bytes() == snapshot_path.read_bytes()
    restored_manifest = pm.load_project_manifest("1", "demo")
    assert set(restored_manifest["assets"]) == {snapshot_asset["id"]}
    assert current_asset["id"] not in restored_manifest["assets"]
    assert Path(pm.get_project_asset_path("1", "demo", snapshot_asset["path"])).is_file()
    assert not Path(pm.get_project_asset_path("1", "demo", current_asset["path"])).exists()

    with closing(sqlite3.connect(project_root / "stories.db")) as db:
        scene, dialogue = db.execute("SELECT scene_name, dlg_json FROM stories").fetchone()
        line = json.loads(dialogue)[0]
        assert scene == "港口" and line["txt"] == "见面"
        assert line["act"] == {"progress": "main"}
        assert db.execute("SELECT act_name, func_name FROM binding_act").fetchall() == [("progress", "RecordArrival")]
        asset_id = line.get("show", line.get("presentation"))["bg"]
        assert asset_id == snapshot_asset["id"]
        asset = restored_manifest["assets"][asset_id]
        assert Path(pm.get_project_asset_path("1", "demo", asset["path"])).read_bytes() == PNG_BYTES
    assert original.read_text(encoding="utf-8") == "# 后续新稿"
    point = routes_version.restore_point("demo", user)
    assert point["id"] == result["id"]
    assert routes_version.undo_restore("demo", point["id"], user)["success"]
    assert routes_version.undo_restore("demo", point["id"], user)["success"]
    assert (project_root / "stories.db").read_bytes() == b"current-db"
    assert current_asset["id"] in pm.load_project_manifest("1", "demo")["assets"]
    assert Path(pm.get_project_asset_path("1", "demo", current_asset["path"])).read_bytes() == PNG_BYTES + b"-current"


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    root = Path(utils.ensure_project_directory("1", "demo"))
    story = Path(utils.ensure_project_stories_directory("1", "demo")) / "001_测试.arc"
    story.write_text("# 门口\n[旁白]\n出门", encoding="utf-8")
    write_character_records("1", "demo", {"1": {"name": "信使", "content": "# 信使"}})
    importer.import_project_stories_to_db("1", "demo")
    snapshot = tmp_path / "snapshot.db"
    shutil.copy2(root / "stories.db", snapshot)
    pm.upload_background_asset(user_id="1", project_name="demo", data=PNG_BYTES, filename="a.png")
    pm.copy_presentation_snapshot("1", "demo", str(snapshot))
    pm.upload_background_asset(user_id="1", project_name="demo", data=PNG_BYTES, filename="b.png")
    (root / "stories.db").write_bytes(b"previous")
    return root, snapshot, vr.RuntimeRestore("1", "demo")


@pytest.mark.parametrize("interrupted", [False, True])
def test_install_failure_or_restart_preserves_previous_assets(bundle, monkeypatch, interrupted):
    root, snapshot, service = bundle
    before = pm.load_project_manifest("1", "demo")
    plan = service.preview(snapshot, "one")
    move = vr._move

    def fail(source, destination):
        if destination == root / "stories.db" and source.parent.name.startswith("tmp"):
            if interrupted:
                raise SystemExit
            raise OSError
        move(source, destination)

    monkeypatch.setattr(vr, "_move", fail)
    with pytest.raises(SystemExit if interrupted else OSError):
        service.apply(snapshot, "one", plan["token"])
    monkeypatch.setattr(vr, "_move", move)
    recovered = vr.RuntimeRestore("1", "demo")
    if interrupted:
        point = recovered.point()
        assert point["state"] == "installing"
        recovered.undo(point["id"])
    assert recovered.point() is None
    assert (root / "stories.db").read_bytes() == b"previous"
    assert pm.load_project_manifest("1", "demo") == before


def test_undo_protects_later_edits_and_recreated_project(bundle):
    root, snapshot, service = bundle
    token = service.preview(snapshot, "one")["token"]
    db = root / "stories.db"
    db.write_bytes(b"changed")
    with pytest.raises(vr.RestoreConflict):
        service.apply(snapshot, "one", token)
    token = service.preview(snapshot, "one")["token"]
    receipt = service.apply(snapshot, "one", token)
    db.write_bytes(b"later")
    with pytest.raises(vr.RestoreConflict):
        service.undo(receipt["id"])
    assert db.read_bytes() == b"later"
    root.rename(root.with_name("old-demo"))
    root.mkdir()
    with pytest.raises(vr.RestoreConflict):
        service.undo(receipt["id"])
    assert vr.RuntimeRestore("1", "demo").point() is None


def test_missing_asset_and_corrupt_database_refuse_preview(bundle):
    root, snapshot, service = bundle
    sidecar = Path(pm.snapshot_sidecar_dir(str(snapshot)))
    (sidecar / pm.ASSET_ROOT).rename(sidecar / "missing")
    with pytest.raises(vr.RestoreConflict):
        service.preview(snapshot, "one")
    snapshot.write_bytes(b"bad")
    with pytest.raises(vr.RestoreConflict):
        service.preview(snapshot, "one")
    assert (root / "stories.db").read_bytes() == b"previous"


def test_legacy_restore_keeps_assets_and_old_confirmation_expires_after_undo(bundle):
    root, snapshot, service = bundle
    sidecar = Path(pm.snapshot_sidecar_dir(str(snapshot)))
    sidecar.rename(sidecar.with_name("archived"))
    manifest = pm.load_project_manifest("1", "demo")
    plan = service.preview(snapshot, "one")
    assert not plan["presentation"]
    installed = service.apply(snapshot, "one", plan["token"])
    assert pm.load_project_manifest("1", "demo") == manifest
    service.undo(installed["id"])
    with pytest.raises(vr.RestoreConflict):
        service.apply(snapshot, "one", plan["token"])
    assert (root / "stories.db").read_bytes() == b"previous"


def test_other_user_and_missing_approval_cannot_restore(bundle, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.auth import get_current_user

    root, snapshot, service = bundle
    app = FastAPI()
    app.include_router(routes_version.version_router)
    owner = {"user_id": "2"}
    app.dependency_overrides[get_current_user] = lambda: owner

    class Session:
        def query(self, model):
            return self

        def filter_by(self, **kwargs):
            self.selector = kwargs
            return self

        def first(self):
            if self.selector == {"id": "one", "user_id": 1}:
                return SimpleNamespace(project_name="demo", description="", snapshot_path=str(snapshot))

        def close(self):
            pass

    monkeypatch.setattr(routes_version, "UserInfoSession", Session)
    with TestClient(app) as client:
        url = "/api/versions/one/restore"
        assert client.get(url + "-plan").status_code == 404
        assert client.post(url, json={"token": "old"}).status_code == 404
        owner["user_id"] = "1"
        plan = client.get(url + "-plan").json()
        assert client.post(url).status_code == 422
        assert client.post(url, json={"token": "old"}).status_code == 409
        assert (root / "stories.db").read_bytes() == b"previous"
        installed = client.post(url, json={"token": plan["token"]}).json()
        owner["user_id"] = "2"
        utils.ensure_project_directory("2", "demo")
        assert client.get("/api/versions/demo/restore-point").json() is None
        assert client.post("/api/versions/demo/restore-point/" + installed["id"] + "/undo").status_code == 409
        assert (root / "stories.db").read_bytes() == snapshot.read_bytes()
