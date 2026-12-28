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


def _player_dialogue(nodes: list) -> list:
    """用公开播放器能呈现的字段重建台词树，保留选项顺序与位置。"""
    result = []
    for node in nodes or []:
        line = {k: node[k] for k in ("id", "chr", "speaker", "txt", "next") if k in node}
        for name in ("show", "presentation"):
            cue = node.get(name)
            if isinstance(cue, dict):
                line[name] = {k: cue[k] for k in ("bg", "sprite", "illustration") if k in cue}
        if isinstance(node.get("act"), dict):
            line["act"] = {k: v for k, v in node["act"].items() if k.lower() in ("shake", "sound")}
        if node.get("opt"):
            line["opt"] = [{"optn": choice.get("optn", ""), "dia": _player_dialogue(choice.get("dia"))}
                           for choice in node["opt"]]
        result.append(line)
    return result


def playtest_snapshot(session, *, source: str, owner: bool) -> dict:
    """反馈只携带快照指纹，分享链接和版本私有标识不随反馈流转。"""
    data = script_snapshot(session)
    if not owner:
        # 在计算原快照版本之后投影。旧读者进度与作者复现用的反馈编号仍然一致。
        for scene in data["stories"]:
            scene["dlg"] = _player_dialogue(scene["dlg"])
            scene["guide"] = ""
        data["registry"] = {}
    key = f"{source}:{data['script_revision']}"
    return {**data, "playtest": {"snapshot": hashlib.sha256(key.encode()).hexdigest(), "owner": owner}}
