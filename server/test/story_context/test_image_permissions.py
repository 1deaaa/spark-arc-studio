"""公开版本也仅允许作者查看或更新图片授权依据。"""
import asyncio
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import utils
from core.models import ProjectVersion, User
from story import presentation_manifest as pm, routes_version as versions
from story.routes_share import _serve_snapshot_asset


@pytest.fixture
def owner(tmp_path, monkeypatch):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path / "userdata"))
    monkeypatch.setattr(versions, "SHARES_DIR", str(tmp_path))
    engine = create_engine("sqlite:///" + (tmp_path / "platform.db").as_posix())
    User.__table__.create(engine)
    ProjectVersion.__table__.create(engine)
    session = sessionmaker(bind=engine)
    monkeypatch.setattr(versions, "UserInfoSession", session)
    snapshot = tmp_path / "ver_sample.db"
    snapshot.touch()
    with session() as db:
        db.add(ProjectVersion(id="sample", version_name="样本", project_name="海港",
                              user_id=7, snapshot_path=str(snapshot), is_shared=True))
        db.commit()
    root = Path(pm.snapshot_sidecar_dir(str(snapshot)))
    manifest = pm.empty_manifest()
    for key, kind, directory, target in [
        ("day", "background", "backgrounds", "web"),
        ("night", "scene_illustration", "illustrations", "web"),
        ("game", "background", "backgrounds", "unity"),
        ("guide", "style_reference", "references", "web"),
    ]:
        path = f"assets/presentation/{directory}/{key}.png"
        (root/path).parent.mkdir(parents=True, exist_ok=True)
        (root/path).write_bytes(key.encode())
        manifest["assets"][key] = dict(id=key, path=path, type=kind, targets=[target],
                                        source="ai", prompt="私人提示词")
    pm.save_manifest_to_root(str(root), manifest)
    app = FastAPI()
    app.include_router(versions.version_router)
    user = {"user_id": "7"}
    app.dependency_overrides[versions.get_current_user] = lambda: user
    try:
        with TestClient(app) as client:
            yield client, user, root, str(snapshot)
    finally:
        engine.dispose()


URL = "/api/versions/sample/images"


def test_owner_only_record_and_atomic_batch(owner):
    client, user, root, snapshot = owner
    initial = client.get(URL).json()
    assert {row["key"] for row in initial["images"]} == {"day", "night"}
    assert "私人提示词" not in str(initial)
    assert all(row["status"] == "unreviewed" for row in initial["images"])
    edit = dict(images={row["key"]:row["digest"] for row in initial["images"]},
                revision=initial["revision"], state="confirmed", note="授权记录甲")
    summary = URL + "/summary"
    assert client.get(summary).json() == dict(total=2, restricted=0, unreviewed=2, invalid=0)
    user["user_id"] = "8"
    assert client.get(summary).status_code == 404
    assert client.get(URL).status_code == client.put(URL, json=edit).status_code == 404
    user["user_id"] = "7"
    assert client.put(URL, json={**edit, "note":"   "}).status_code == 422
    assert client.put(URL, json=edit).status_code == 200
    assert client.put(URL, json=edit).status_code == 409
    current = client.get(URL).json()
    assert all(row["note"] == edit["note"] for row in current["images"])
    assert edit["note"] not in str(pm.player_manifest(snapshot, include_digests=True))
    assert _serve_snapshot_asset(snapshot, ".image-permissions.json").status_code == 404
    edit.update(revision=current["revision"], state="restricted")
    (root/"assets/presentation/illustrations/night.png").write_bytes(b"replacement")
    assert client.put(URL, json=edit).status_code == 409
    rows = {row["key"]:row for row in client.get(URL).json()["images"]}
    assert rows["day"]["status"] == "confirmed"
    assert rows["night"]["status"] == "changed" and not rows["night"]["note"]
    (root/"assets/presentation/backgrounds/day.png").unlink()
    assert client.get(summary).json() == dict(total=2, restricted=0, unreviewed=0, invalid=2)
    assert "missing" in {row["status"] for row in client.get(URL).json()["images"]}


def test_invalid_seal_or_private_record_is_not_overwritten(owner):
    client, user, root, snapshot = owner
    asset = "assets/presentation/backgrounds/day.png"
    (root/"web_image_digests.json").write_text(json.dumps({asset:"0"*64}),encoding="utf8")
    changed = next(row for row in client.get(URL).json()["images"] if row["key"]=="day")
    assert changed["status"] == "changed" and changed["digest"] is None
    current = client.get(URL).json()
    night = next(row for row in current["images"] if row["key"] == "night")
    assert client.put(URL, json=dict(images={"night": night["digest"]}, revision=current["revision"],
                                     state="restricted", note="限内部使用")).status_code == 200
    assert client.get(URL + "/summary").json() == dict(total=2, restricted=1, unreviewed=0, invalid=1)
    record = root/".image-permissions.json"
    record.write_text("invalid",encoding="utf8")
    assert client.get(URL).status_code == 422 and record.read_text() == "invalid"
    asyncio.run(versions.delete_version("sample", user))
    assert not root.exists()

def test_credits_are_explicit_private_and_bound_to_the_verified_image(owner):
    client, _, root, snapshot = owner
    inventory = client.get(URL).json()
    edit = dict(images={row["key"]:row["digest"] for row in inventory["images"]},
                revision=inventory["revision"], state="confirmed", note="私人合同", credit="岸边 · 许云")
    assert client.put(URL, json={**edit, "state":"restricted"}).status_code == 422
    assert client.put(URL, json=edit).status_code == 200
    assert edit["credit"] not in str(pm.player_manifest(snapshot, include_digests=True))
    current = client.get(URL).json()
    credit = edit.pop("credit")
    edit.update(revision=current["revision"], note="修订依据")
    assert all(row["credit"] == credit for row in client.put(URL, json=edit).json()["images"])
    (root/"assets/presentation/illustrations/night.png").write_bytes(b"new")
    current = client.get(URL).json()
    assert {row["key"]:row["credit"] for row in current["images"]} == {"night":"", "day":credit}
    edit["images"].pop("night")
    edit.update(revision=current["revision"], state="restricted")
    assert client.put(URL, json=edit).json()["images"][0]["credit"] == ""
    assert all(not row["credit"] for row in client.get(URL).json()["images"])

def test_public_credit_requires_author_preview_review_and_current_image(owner, monkeypatch):
    from types import SimpleNamespace
    from story.image_permissions import public_credits

    client, user, root, snapshot = owner
    monkeypatch.setattr(versions, "get_disable_public_share", lambda: False)
    monkeypatch.setattr(versions, "is_force_public_share_review_effective", lambda: True)
    seen = []
    def review(uid, text, target):
        seen.append((uid, text))
        return SimpleNamespace(decision="REJECT" if len(seen)==1 else "PASS")
    monkeypatch.setattr(versions, "review_share_text", review)
    day = next(row for row in client.get(URL).json()["images"] if row["key"]=="day")
    edit = dict(images={"day":day["digest"]}, revision="initial", state="confirmed", note="内部来源", credit="港口 · 阿青")
    record = client.put(URL, json=edit).json()
    assert not record["published"] and public_credits(snapshot) == ""
    path = URL + "/credits"
    request = dict(revision=record["revision"], text=edit["credit"])
    user["user_id"] = "8"
    assert client.put(path, json=request).status_code == 404
    user["user_id"] = "7"
    assert client.put(path, json=dict(request, text=edit["note"])).status_code == 409
    assert not seen
    assert client.put(path, json=request).status_code == 403
    assert public_credits(snapshot) == ""
    approved = client.put(path, json=request).json()
    assert approved["published"] and public_credits(snapshot) == edit["credit"]
    assert seen == [("7", edit["credit"])] * 2
    assert client.put(path, json=request).status_code == 409
    (root/"assets/presentation/backgrounds/day.png").write_bytes(b"replacement")
    assert public_credits(snapshot) == ""
    monkeypatch.setattr(versions, "get_disable_public_share", lambda: True)
    removed = client.put(path, json=dict(revision=approved["revision"], text="")).json()
    assert not removed["published"] and len(seen)==2
    (root/"assets/presentation/backgrounds/day.png").write_bytes(b"day")
    assert public_credits(snapshot) == ""
