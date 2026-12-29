from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.models import BindChr, Registry, Story
from story.player_snapshot import playtest_snapshot, script_snapshot


def test_script_snapshot_revision_tracks_nested_choices():
    engine = create_engine("sqlite://")
    for model in (Story, Registry, BindChr):
        model.__table__.create(engine)
    with Session(engine) as session:
        final = Story(chapter=2, scene_name="塔门", guide="", dlg_json=[{"txt": "再见"}])
        start = Story(chapter=1, scene_name="雾港", guide="", dlg_json=[
            {"opt": [{"optn": "读信", "dia": [{"txt": "信纸湿了"}]}]},
        ])
        session.add_all([final, start])
        session.commit()
        snapshot = script_snapshot(session)
        assert [s["scene_name"] for s in snapshot["stories"]] == ["雾港", "塔门"]
        assert snapshot == script_snapshot(session)
        assert snapshot["registry"] == snapshot["characters"] == {}
        ticket = playtest_snapshot(session, source="version:1", owner=False)["playtest"]
        assert ticket["owner"] is False
        assert ticket["snapshot"] == playtest_snapshot(session, source="version:1", owner=True)["playtest"]["snapshot"]
        assert ticket["snapshot"] != playtest_snapshot(session, source="share:1", owner=False)["playtest"]["snapshot"]
        start.dlg_json = [{"opt": [{"optn": "读信", "dia": [{"txt": "信纸干了"}]}]}]
        session.commit()
        assert ticket["snapshot"] != playtest_snapshot(session, source="version:1", owner=False)["playtest"]["snapshot"]
        assert snapshot["script_revision"] != script_snapshot(session)["script_revision"]
    engine.dispose()


def test_public_story_keeps_choice_positions_without_editor_fields():
    engine = create_engine("sqlite://")
    for model in (Story, Registry, BindChr):
        model.__table__.create(engine)
    with Session(engine) as session:
        session.add(Story(chapter=1, scene_name="码头", guide="秘密", dlg_json=[
            {"thought": "秘密", "opt": [{"optn": "离开", "dia": [
                {"txt": "走吧", "thought": "秘密", "presentation": {"sprite": "s1", "img": "秘密"},
                 "act": {"shake": "light", "private": "秘密"}}
            ]}]}
        ]))
        session.add(Registry(name="伏笔", value="秘密"))
        session.commit()
        public = playtest_snapshot(session, source="share:1", owner=False)
        author = playtest_snapshot(session, source="share:1", owner=True)
        assert "秘密" not in str(public) and "秘密" in str(author)
        assert public["playtest"]["snapshot"] == author["playtest"]["snapshot"]
        assert public["stories"][0]["dlg"][0]["opt"][0]["dia"] == [
            {"txt": "走吧", "presentation": {"sprite": "s1"}, "act": {"shake": "light"}}
        ]
    engine.dispose()


def test_feedback_metadata_follows_snapshot_access(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from story import routes_share

    path = tmp_path / "play.db"
    engine = create_engine(f"sqlite:///{path}")
    for model in (Story, Registry, BindChr):
        model.__table__.create(engine)
    engine.dispose()
    record = SimpleNamespace(id="fixture", is_shared=True, user_id=7, snapshot_path=str(path), description="")
    session = MagicMock()
    session.query.return_value.filter_by.return_value.first.return_value = record
    session.query.return_value.filter.return_value.first.return_value = record
    monkeypatch.setattr(routes_share, "UserInfoSession", lambda: session)
    monkeypatch.setattr(routes_share, "get_disable_public_share", lambda: False)
    user = {}
    monkeypatch.setattr(routes_share, "_get_optional_current_user", lambda request: user)
    app = FastAPI()
    app.include_router(routes_share.share_router)
    credit_reads = []
    def read_credits(snapshot):
        credit_reads.append(snapshot)
        return "夜航 · 画师"
    monkeypatch.setattr(routes_share, "public_credits", read_credits)
    with TestClient(app) as client:
        for url in ("/api/play/fixture/data", "/api/play/v/fixture/data"):
            user.clear()
            record.is_shared = True
            public = client.get(url)
            assert public.headers["cache-control"] == "private, no-store"
            if "/v/" in url:
                assert public.json()["credits"] == "夜航 · 画师"
            else:
                assert "credits" not in public.json()
            feedback = public.json()["playtest"]
            assert feedback["owner"] is False
            record.is_shared = False
            reads = len(credit_reads)
            assert client.get(url).status_code == 404
            assert len(credit_reads) == reads
            user["user_id"] = "7"
            assert client.get(url).json()["playtest"] == {**feedback, "owner": True}
