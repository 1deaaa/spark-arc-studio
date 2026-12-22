from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user, get_optional_user
from story.routes_files import files_router
from core.project_settings import initialize_project_workspace_mode
from core.utils import ensure_project_directory
from story.routes_manuscript import router
from story.sample import ROOT
from story.work_inventory import inventory


@pytest.fixture
def sample_api(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    app = FastAPI()
    app.include_router(router)
    app.include_router(files_router)
    app.dependency_overrides[get_optional_user] = lambda: {"user_id": "7"}
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("mode,name,display", [
    ("script", "story.arc", "雾港来信"), ("novel", "novel.md", "雾港来信.md"),
])
def test_copy_once_into_workspace(sample_api, mode, name, display):
    root = Path(ensure_project_directory("7", "demo"))
    initialize_project_workspace_mode("7", "demo", mode)
    url = "/api/sample/demo"
    preview = sample_api.get(url).json()
    assert not (root / "stories").exists()
    assert preview["display_path"] == display and not preview["duplicate"]
    assert sample_api.post(url, json={"approval": "expired"}).status_code == 409
    assert sample_api.post(url, json={"approval": preview["approval"], "path": "other"}).status_code == 422
    result = sample_api.post(url, json={"approval": preview["approval"]})
    assert result.is_success
    listing = inventory("7", "demo", offset=0, limit=10)
    assert len(listing.items) == 1 and listing.workspace_mode == mode
    target = root / "stories" / listing.items[0].path
    assert target.read_text(encoding="utf-8") == (ROOT / name).read_text(encoding="utf-8")
    tree = sample_api.get("/api/story-files/demo").json()
    assert tree[0]["path"] == display
    opened = sample_api.get("/api/file-content/demo/" + display).json()
    assert opened["content"] == target.read_text(encoding="utf-8")
    change = {"projectName": "demo", "filename": display, "expectedRevision": opened["revision"], "data": "我的修改"}
    assert sample_api.post("/api/save-story", json=change).is_success
    assert sample_api.get("/api/file-content/demo/" + display).json()["content"] == "我的修改"
    assert sample_api.post("/api/save-story", json=change).status_code == 409
    assert sample_api.get(url).json()["duplicate"]
    assert sample_api.post(url, json={"approval": preview["approval"]}).status_code == 409
    assert target.read_text(encoding="utf-8") == "我的修改"


def test_approval_bound_to_project_and_owner(sample_api):
    url = "/api/sample/demo"
    ensure_project_directory("8", "demo")
    assert sample_api.get(url).status_code == 404
    ensure_project_directory("7", "demo")
    approval = sample_api.get(url).json()["approval"]
    sample_api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
    assert sample_api.post(url, json={"approval": approval}).status_code == 409


def test_existing_display_title_remains_intact(sample_api):
    root = Path(ensure_project_directory("7", "demo"))
    (root / "stories").mkdir()
    target = root / "stories/雾港来信.__spark__order=000007.arc"
    target.write_text("原稿", encoding="utf-8")
    preview = sample_api.get("/api/sample/demo").json()
    assert preview["duplicate"]
    assert sample_api.post("/api/sample/demo", json={"approval": preview["approval"]}).status_code == 409
    assert list(target.parent.iterdir()) == [target]


def test_workspace_check_redacts_data_and_tolerates_missing_model(sample_api, monkeypatch, tmp_path):
    from story.sample import read_sample
    from types import SimpleNamespace

    root = Path(ensure_project_directory("7", "private-story"))
    revision, _ = read_sample("script")
    url = "/api/workspace-check/private-story"
    models = [{"api_key_set": True, "output_modalities": ["image"], "base_url": "not-for-feedback"}]
    fake = SimpleNamespace(get_platform_models=lambda user: models)
    monkeypatch.setattr("llm.agen_matchbox.matchbox", lambda **_: fake)

    def check(version=revision):
        return sample_api.get(url, params={"revision": version}).json()

    assert check() == {"storage": "new", "model": "missing", "sample": "ready"}
    assert not (root / "stories").exists()
    models.append({"api_key_set": True, "output_modalities": ["text"], "model_name": "private"})
    assert check("old") == {"storage": "new", "model": "configured", "sample": "mismatch"}
    monkeypatch.setattr("story.sample.ROOT", tmp_path)
    monkeypatch.setattr("llm.agen_matchbox.matchbox", lambda **_: None)
    (root / "stories").write_text("不可覆盖", encoding="utf-8")
    assert check() == {"storage": "invalid", "model": "unknown", "sample": "missing"}
    (tmp_path / "manifest.json").write_text("{")
    assert check()["sample"] == "invalid"
    assert (root / "stories").read_text(encoding="utf-8") == "不可覆盖"
