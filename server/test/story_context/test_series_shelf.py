"""个人设定版本不随项目分享。"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user
from core.project_private import series_shelf_path
from story.routes_series import router

ROOT = "/api/series-shelf"
WORLD = {"format": "sparkarc.world.v1", "series": "雾港", "edition": "春",
         "entries": [{"title": "钟楼", "body": "旧钟慢两分钟。"}]}


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    app = FastAPI()
    app.include_router(router)
    owner = {"user_id": "7"}
    app.dependency_overrides[get_current_user] = lambda: owner
    with TestClient(app) as client:
        yield client, owner


def test_private_versions_and_withdrawal(shelf):
    client, owner = shelf
    assert client.get(ROOT).json() == []
    response = client.post(ROOT, json=WORLD)
    assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
    versions = response.json()
    assert len(versions) == 1 and "旧钟" not in response.text
    assert client.post(ROOT, json=WORLD).json() == versions
    changed = dict(WORLD, entries=[dict(title="钟楼", body="新钟")])
    assert client.post(ROOT, json=changed).status_code == 409
    url = ROOT + "/" + versions[0]["id"]
    owner["user_id"] = "8"
    assert client.get(ROOT).json() == []
    assert client.get(url).status_code == client.delete(url).status_code == 404
    owner["user_id"] = "7"
    assert client.get(url).json() == WORLD
    second = client.post(ROOT, json=dict(changed, edition="冬")).json()
    assert second[1:] == versions
    assert client.delete(url).json() == second[:1]
    assert client.get(url).status_code == 404
    assert client.post(ROOT, json=WORLD).json()[0]["id"] != versions[0]["id"]


def test_shelf_rejects_extra_content_and_preserves_corruption(shelf):
    client, _ = shelf
    for bad in (dict(WORLD, project="demo"), dict(WORLD, entries=WORLD["entries"] * 2),
                dict(WORLD, entries=[dict(title="甲", body="隐含\n## 乙\n其他资料")])):
        assert client.post(ROOT, json=bad).status_code == 422
    assert client.post(ROOT, json=WORLD).status_code == 200
    path = series_shelf_path("7")
    path.write_bytes(b"{")
    assert client.post(ROOT, json=WORLD).status_code == 503
    assert path.read_bytes() == b"{"


def test_series_reference_is_per_project_and_does_not_follow_recreated_project(shelf, tmp_path):
    client, owner = shelf
    root = tmp_path / "uid_7" / "projects"
    for name in ("one", "two"):
        (root / name).mkdir(parents=True)
    url = ROOT + "/books/one"
    old = client.post(ROOT, json=WORLD).json()[0]["id"]
    first = client.get(url).json()
    pin = dict(scope=first["scope"], pinned=None, target=old)
    assert client.put(url, json=pin).json()["pinned"] == old
    assert client.put(url, json=pin).status_code == 412
    assert client.get(ROOT + "/books/two").json()["pinned"] is None
    new = client.post(ROOT, json=dict(WORLD, edition="冬")).json()[0]["id"]
    client.post(ROOT, json=dict(WORLD, series="另一部"))
    status = client.get(url).json()
    assert status["updates"] == [new] and status["pinned"] == old
    assert client.put(url, json=dict(pin, pinned=old, target=None)).json()["pinned"] is None
    assert client.put(url, json=pin).json()["pinned"] == old
    owner["user_id"] = "8"
    assert client.get(url).status_code == 404
    owner["user_id"] = "7"
    (root / "one").rename(root / "archived")
    (root / "one").mkdir()
    assert client.get(url).json()["pinned"] is None
    assert client.put(url, json=pin).status_code == 412
    fresh = client.get(url).json()["scope"]
    assert client.put(url, json=dict(pin, scope=fresh)).json()["updates"] == [new]
    assert client.delete(ROOT + "/" + old).status_code == 200
    assert client.get(url).json()["pinned"] is None
    assert client.put(url, json=dict(pin, scope=fresh)).status_code == 404
