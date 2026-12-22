from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.models import BindChr, Registry, Story
from story.player_snapshot import script_snapshot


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
        start.dlg_json = [{"opt": [{"optn": "读信", "dia": [{"txt": "信纸干了"}]}]}]
        session.commit()
        assert snapshot["script_revision"] != script_snapshot(session)["script_revision"]
    engine.dispose()
