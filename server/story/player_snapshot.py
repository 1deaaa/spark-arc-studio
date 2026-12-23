"""公开分享与版本预览共用同一份剧本内容和断点版本。"""
import hashlib
import json

from core.models import BindChr, Registry, Story


def script_snapshot(session) -> dict:
    rows = session.query(Story).order_by(Story.chapter, Story.progress, Story.id)
    stories = [
        {
            "id": row.id,
            "chapter": row.chapter,
            "scene_name": row.scene_name,
            "guide": row.guide,
            "intro": row.intro,
            "dlg": row.dlg_json,
            "button_text": row.button_text,
            "hidden": row.hiden,
        }
        for row in rows.all()
    ]
    # 位置由场景与对白树决定。演出文件地址、角色头像等展示变化不重置读者进度。
    payload = json.dumps(stories, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {
        "stories": stories,
        "script_revision": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "characters": {c.chr_id: c.chr_name for c in session.query(BindChr).all()},
        "registry": {r.name: r.value for r in session.query(Registry).all()},
    }


def playtest_snapshot(session, *, source: str, owner: bool) -> dict:
    """反馈只携带快照指纹，分享链接和版本私有标识不随反馈流转。"""
    data = script_snapshot(session)
    key = f"{source}:{data['script_revision']}"
    return {**data, "playtest": {"snapshot": hashlib.sha256(key.encode()).hexdigest(), "owner": owner}}
