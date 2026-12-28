"""限时试读只读回冻结后的选段。身份、审核、过期与撤销均在服务端执行。"""
from datetime import timedelta
from types import SimpleNamespace
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from story import routes_reading as api


def test_authorized_turns_and_conflicting_prefixes(links):
    client, _, _, body = links
    passage = body["snapshot"]["passage"]
    paths = passage["branches"] = [
        {"label": first + " → " + second, "lines": ["到了。", end], "changes": [],
         "turns": [{"label": first, "at": 0}, {"label": second, "at": 1}]}
        for first, second, end in [("拿票", "敲门", "开了。"), ("拿票", "回家", "天亮了。"), ("借伞", "回家", "雨停了。")]
    ]
    root = "/api/reading-links"
    key = client.post(root, json=body).json()["id"]
    assert client.get("/api/play/letters/" + key).json()["passage"] == passage
    paths[1]["lines"][0] = "相同选择，前文不同"
    assert client.post(root, json=body).status_code == 422
    paths[1]["lines"][0] = "到了。"
    paths[0]["turns"][1]["at"] = 0
    assert client.post(root, json=body).status_code == 422
    assert client.post(root + "/" + key + "/revoke").status_code == 200
    assert client.get("/api/play/letters/" + key).status_code == 404


@pytest.fixture
def links(tmp_path, monkeypatch):
    db = create_engine("sqlite:///" + (tmp_path/"links.db").as_posix())
    api.ReadingLink.__table__.create(db)
    actor = {"user_id": 7}
    state = SimpleNamespace(disabled=False, review=False, now=api._now())
    monkeypatch.setattr(api, "get_disable_public_share", lambda: state.disabled)
    monkeypatch.setattr(api, "is_force_public_share_review_effective", lambda: state.review)
    monkeypatch.setattr(api, "_now", lambda: state.now)
    monkeypatch.setattr(api, "UserInfoSession", sessionmaker(db))
    app = FastAPI()
    app.include_router(api.reading_router)
    app.dependency_overrides[api.get_current_user] = lambda: actor
    body = {"days": 1, "snapshot": {"title":"往事", "question":"你知道了什么？", "color":"#6677bb",
            "passage":{"speaker":"她","lines":["今天下雨。"], "lead":["伞是干的。"],"pause":1,
                       "branches":[{"label":"去","lines":["你来了。"],"changes":[]},
                                   {"label":"不去","lines":["他走了。"],"changes":[]}]}}}
    with TestClient(app) as client:
        yield client,actor,state,body
    db.dispose()


def test_link_snapshot_owner_and_expiry(links):
    client,actor,state,body = links
    root = "/api/reading-links"
    record = client.post(root,json=body).json()
    entry = root + "/" + record["id"]
    url = "/api/play/letters/" + record["id"]
    body["snapshot"]["title"] = "改稿"
    result = client.get(url)
    assert result.headers["cache-control"] == "private, no-store"
    assert result.json()["title"] == "往事" and "user_id" not in result.json()
    assert record["created"] == state.now.isoformat() + "Z"
    assert "passage" not in client.get(root).json()["links"][0]
    assert client.get(entry).json() == result.json()
    assert len(result.json()["version"]) == 64
    actor["user_id"] = 8
    assert client.get(entry).status_code == 404
    assert not client.get(root).json()["links"]
    assert client.post(entry + "/revoke").status_code == client.delete(entry).status_code == 404
    state.disabled = True
    assert client.get(url).status_code == 404 and client.post(root,json=body).status_code == 403
    actor["user_id"] = 7
    state.disabled = False
    state.review = True
    assert client.get(url).status_code == 404
    state.review = False
    state.now += timedelta(days=1)
    assert client.get(url).status_code == 404
    assert client.get(root).json()["links"][0]["expired"]
    assert client.get(entry).json() == result.json()
    assert client.delete(entry).is_success
    assert client.get(entry).status_code == 404
    assert not client.get(root).json()["links"]


def test_review_checks_whole_snapshot_and_revoke_is_permanent(links,monkeypatch):
    client,_,state,body = links
    state.review = True
    root = "/api/reading-links"
    seen = []
    def judge(owner,text,target):
        seen.append(json.loads(text))
        return SimpleNamespace(decision="REJECT" if len(seen) == 1 else "PASS")
    monkeypatch.setattr(api,"review_share_text",judge)
    assert client.post(root,json=body).status_code == 403
    assert not client.get(root).json()["links"]
    link = client.post(root,json=body).json()
    assert seen == [body["snapshot"]]*2
    path = "/api/play/letters/" + link["id"]
    assert client.get(path).is_success
    assert client.post(root + "/" + link["id"] + "/revoke").is_success
    assert client.get(path).status_code == 404
    body["snapshot"]["passage"]["path"] = "作者原稿"
    assert client.post(root,json=body).status_code == 422
    assert len(seen) == 2


def test_note_is_reviewed_and_part_of_the_frozen_reader_copy(links, monkeypatch):
    client, _, state, body = links
    state.review = True
    reviewed = []

    def inspect(owner, raw, label):
        reviewed.append(json.loads(raw)["passage"]["imprint"])
        return SimpleNamespace(decision="PASS")

    monkeypatch.setattr(api, "review_share_text", inspect)
    passage = body["snapshot"]["passage"]
    for invalid in (" ", "🌧" * 33):
        passage["imprint"] = invalid
        assert client.post("/api/reading-links", json=body).status_code == 422
    passage["imprint"] = "还有另一枚指印。"
    key = client.post("/api/reading-links", json=body).json()["id"]
    assert reviewed == [passage["imprint"]]
    assert client.get("/api/play/letters/" + key).json()["passage"] == passage


def test_selected_path_is_the_only_published_and_reviewed_content(links, monkeypatch):
    client, actor, state, body = links
    state.review = True
    checked = []

    def inspect(owner, raw, label):
        checked.append(json.loads(raw))
        return SimpleNamespace(decision="PASS")

    monkeypatch.setattr(api, "review_share_text", inspect)
    passage = body["snapshot"]["passage"]
    passage["branches"] = passage["branches"][1:]
    root = "/api/reading-links"
    key = client.post(root, json=body).json()["id"]
    published = client.get("/api/play/letters/" + key).json()
    assert checked == [body["snapshot"]]
    assert published["passage"] == passage
    assert "你来了。" not in json.dumps(published, ensure_ascii=False)
    assert client.post(root + "/" + key + "/revoke").status_code == 200
    assert client.get("/api/play/letters/" + key).status_code == 404
