"""仅用隔离目录和临时数据库核对站点盘点范围。"""
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from core.backup_inventory import check_database, inventory_volume


def test_only_admin_can_export_anonymous_inventory(tmp_path, monkeypatch):
    from core import models, utils, auth
    from core.routes_admin_config import admin_config_router
    from llm import agen_matchbox
    from llm.agen_matchbox import env_utils, paths
    from llm.agen_matchbox.models import LLMPlatform

    root = tmp_path / "private-name"
    root.mkdir()
    project = root / "uid_123" / "projects" / "私人作品"
    cache = project / ".graphrag"
    cache.mkdir(parents=True)
    (cache / "graph.db").write_bytes(b"123")
    (project / "private.md").write_bytes(b"hello")
    home = tmp_path / "component"
    home.mkdir()
    env = home / ".env"
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(root))
    monkeypatch.setattr(utils, "SHARES_DIR", str(tmp_path / "shares"))
    monkeypatch.setattr(models, "BASE_DIR", str(tmp_path))
    monkeypatch.setattr(paths, "get_mgr_home", lambda: home)
    monkeypatch.setattr(env_utils, "get_env_file_path", lambda: env)
    platform = create_engine("sqlite:///" + (tmp_path / "private-platform.db").as_posix())
    component = create_engine("sqlite:///" + (tmp_path / "private-component.db").as_posix())
    monkeypatch.setattr(models, "user_engine", platform)
    monkeypatch.setattr(agen_matchbox, "matchbox", lambda required: SimpleNamespace(engine=component))
    app = FastAPI()
    app.include_router(admin_config_router)
    app.dependency_overrides[auth.get_current_user] = lambda: {"user_id": "123"}
    monkeypatch.setattr(auth.user_db, "is_user_admin", lambda _: False)
    path = "/api/admin/config/backup-inventory"
    try:
        with TestClient(app) as client:
            assert client.get(path).status_code == 403
            monkeypatch.setattr(auth.user_db, "is_user_admin", lambda _: True)
            assert not check_database(None, LLMPlatform.id).status == "readable"
            assert client.get(path).json()["key"] == "not_found"
            assert not env.exists() and not list(tmp_path.glob("*.db"))
            models.User.__table__.create(platform)
            env.write_text("LLM_KEY=example-only", encoding="utf8")
            response = client.get(path)
            assert "no-store" in response.headers["cache-control"]
            report = response.json()
            assert report["key"] == "configured"
            assert report["platform"] == {"backend": "sqlite", "status": "readable"}
            assert report["matchbox"]["status"] == "unavailable"
            assert report["shares"]["status"] == "missing"
            assert report["works"] == {"status": "listed", "files": 2, "bytes": 8,
                                       "index_files": 1, "index_bytes": 3}
            assert all(value not in response.text for value in ("private-", "uid_123", "私人作品", "example-only", "hello"))
            LLMPlatform.__table__.create(component)
            assert client.get(path).json()["matchbox"]["status"] == "readable"
    finally:
        platform.dispose()
        component.dispose()


def test_metadata_scan_stops_at_limit_and_does_not_follow_links(tmp_path):
    (tmp_path / "one").write_bytes(b"1")
    (tmp_path / "two").write_bytes(b"2")
    assert inventory_volume(tmp_path, limit=1).status == "partial"
    try:
        (tmp_path / "loop").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        return
    result = inventory_volume(tmp_path)
    assert result.files == 2 and result.status == "partial"
