"""在不含服务源码的工作目录运行发布包。"""
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

from commands.catalog import COMMANDS

BUILD = Path(__file__).resolve().parents[3] / "scripts/build_cli.py"


def test_portable_distribution(tmp_path):
    target = tmp_path / "portable.zip"
    second = tmp_path / "again.zip"
    for path in (target, second):
        subprocess.run([sys.executable, "-I", str(BUILD), str(path)], check=True, cwd=tmp_path, timeout=30)
    assert target.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(target) as package:
        assert not any(part in name for name in package.namelist()
                       for part in ("_userdata", "/agents/", "routes_files", ".env", "__pycache__", "credentials"))
        package.extractall(tmp_path)
    root = tmp_path / "sparkarc-cli"
    hashes = json.loads((root / "SHA256.json").read_bytes())
    assert all(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    sample = root / "client/src/examples/fog-harbor"
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "PATH", "TEMP", "TMP", "WINDIR"}}

    def invoke(*args, code=0):
        result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(root), *args],
                                capture_output=True, cwd=tmp_path, env=env, timeout=30)
        assert result.returncode == code, result.stderr.decode("utf8", "replace")
        return json.loads(result.stdout)

    assert invoke("capabilities") == [cmd.describe() for cmd in COMMANDS.values()]
    fixture = Path(__file__).resolve().parents[3] / "client/src/services/__tests__/trialBookmark.json"
    crossing = json.loads(fixture.read_bytes())
    draft = tmp_path / "crossing.arc"
    draft.write_bytes(crossing["source"].encode("utf8"))
    mark = tmp_path / "crossing.json"
    mark.write_bytes(json.dumps(crossing["mark"]).encode("utf8"))
    replay = ("game", "bookmark", "--file", draft.name, "--input", mark.name, "--json")
    result = invoke(*replay)["data"]
    assert result["status"] == "verified" and result["stage"] == "event"
    assert result["line"] == 7 and result["pending_line"] == 15 and result["choices"] == 1
    assert "点灯" not in json.dumps(result, ensure_ascii=False)
    mark.write_bytes(json.dumps(dict(crossing["mark"], checkpoint="0" * 64)).encode("utf8"))
    assert invoke(*replay, code=5)["data"]["status"] == "path_changed"
    draft.write_bytes(draft.read_bytes() + b"\n")
    assert invoke(*replay, code=5)["data"]["status"] == "source_changed"
    voices = tmp_path / "voice.json"
    line = dict(key="10101010-1010-4010-9010-101010101010", source="重楼下的灯。", speaker="阿晚", actor="青",
                pronunciation="chóng lóu", translation="私人译文", duration_ms=None, review=False)
    sheet = dict(format="sparkarc.recording.v1", excerpt="23232323-2323-4323-8323-232323232323",
                 language="zh-cn", lines=[line])
    voices.write_text(json.dumps(sheet), encoding="utf8")
    lookup = ("recording", "guide", "--input", "voice.json", "--language", "zh-CN", "--term", "重楼", "--json")
    guide = invoke(*lookup)["data"]
    assert guide["matched"] == 1 and {row["value"] for row in guide["references"]} == {"青", "chóng lóu"}
    assert "私人译文" not in json.dumps(guide, ensure_ascii=False)
    voices.write_text(json.dumps([sheet, sheet]), encoding="utf8")
    assert invoke(*lookup, code=2)["status"] == "error"
    original = dict(key=line["key"], source=line["source"], speaker="阿晚", translation="私人译文",
                    language="en", track="main")
    form = dict(format="sparkarc.retake-translations.v1", excerpt=sheet["excerpt"], version=3,
                lines=[original, dict(original, language="ja")])
    (tmp_path / "form.json").write_text(json.dumps(form), encoding="utf8")
    check = ("recording", "translations", "--template", "form.json", "--input", "reply.json", "--json")

    def review(code, **changes):
        (tmp_path / "reply.json").write_text(json.dumps(dict(form, **changes)), encoding="utf8")
        result = invoke(*check, code=code)
        assert "私人译文" not in json.dumps(result, ensure_ascii=False)
        return result.get("data", result)

    assert review(0, lines=[original]) == dict(valid=True, wrong_version=False, missing_rows=[2],
                                              unchanged_rows=[1], invalid_rows=[])
    assert review(5, version=2)["wrong_version"]
    assert review(5, lines=[original, original, dict(original, language="ja", speaker="乙")])["invalid_rows"] == [2, 3]
    assert review(2, lines=[dict(original, actor="乙")])["status"] == "error"
    card = tmp_path / "reading.json"
    card.write_text(json.dumps({"format": "sparkarc.reading-card.v1", "questions": ["cost", "voice"]}), encoding="utf8")
    result = invoke("review", "card", "--input", "reading.json", "--language", "ja-JP", "--json")["data"]
    assert list(result["questions"]) == ["voice", "cost"] and "原文" in result["evidence"]
    assert invoke("schema", "work.search") == COMMANDS["work.search"].describe()
    assert invoke("schema", "work.art") == COMMANDS["work.art"].describe()
    with zipfile.ZipFile(tmp_path / "drawing.zip", "w") as archive:
        archive.writestr("brief.json", json.dumps({
            "format": "sparkarc.art.v1", "assetType": "background", "size": "1536x1024",
            "formats": ["image/png", "image/jpeg", "image/webp"], "maxBytes": 25 * 1024 * 1024,
            "promptFile": "prompt.txt", "references": [],
        }))
        archive.writestr("prompt.txt", "风雪")
    assert invoke("art", "receive", "--file", "drawing.zip", "--output", "art-input", "--json")["data"]["extracted"]
    assert (tmp_path / "art-input/prompt.txt").read_text(encoding="utf8") == "风雪"
    from PIL import Image
    candidates = tmp_path / "candidates"
    candidates.mkdir()
    image = Image.new("RGBA", (2, 3))
    image.putpixel((0, 0), (0, 0, 255, 255))
    with zipfile.ZipFile(tmp_path / "patch.zip", "w") as archive:
        archive.writestr("brief.json", json.dumps({
            "format": "sparkarc.art.v2", "assetType": "character_sprite", "size": "1024x1536",
            "formats": ["image/png", "image/jpeg", "image/webp"], "maxBytes": 25 * 1024 * 1024,
            "promptFile": "prompt.txt", "references": [], "outputFiles": ["sprite-7-02.png", "sprite-7-04.png"],
        }))
        archive.writestr("prompt.txt", "披肩")
    patch = ("art", "sprites", "--directory", str(candidates), "--package", "patch.zip", "--json")
    image.save(candidates / "sprite-7-02.png")
    partial = invoke(*patch, code=5)["data"]
    assert partial["missing"] == [] and partial["missing_files"] == ["sprite-7-04.png"]
    image.save(candidates / "sprite-7-04.png")
    assert invoke(*patch)["data"]["ready"]
    image.save(candidates / "sprite-7-01.png")
    assert invoke(*patch, code=5)["data"]["candidates"][0]["error"]
    (candidates / "sprite-7-02.png").unlink()
    (candidates / "sprite-7-04.png").unlink()
    check = ("art", "sprites", "--directory", str(candidates), "--roles", "7,9", "--json")
    Image.new("RGB", (5, 3)).save(candidates / "sprite-9-02.png")
    result = invoke(*check, code=5)["data"]
    assert result["missing"] == ["9"] and result["candidates"][1]["error"]
    assert result["candidates"][0]["height"] == 3
    image.save(candidates / "sprite-9-02.png")
    assert invoke(*check)["data"]["ready"]
    assert invoke("project", "list", "--json", code=3)["error"]["code"] == "auth_required"
    assert invoke("skill", "read", "--topic", "novel", "--json")["data"]
    def world(name, material, memo, series="雾港"):
        data = dict(format="sparkarc.world.v1", series=series, edition=name,
                    entries=[dict(title="私人桥名", body=f"{memo}\n- 材质：{material}")])
        (tmp_path / name).write_text(json.dumps(data), encoding="utf8")

    compare = ("series", "compare", "--previous", "old.json", "--book", "book.json", "--incoming", "new.json", "--json")
    world("old.json", "木", "正文")
    world("book.json", "木", "隐藏备注")
    world("new.json", "石", "正文")
    report = invoke(*compare)["data"]
    assert report == {"entries": [dict(n=1, state="diverged", in_book=True, in_previous=True, whole=False, lines=[2])]}
    world("new.json", "石", "正文", "另一系列")
    assert invoke(*compare, code=2)["status"] == "error"
    idea = root / "presenter/Portable/examples/ferry/SparkArc.idea.json"
    serial = root / "client/src/examples/linked-scenes/zh-CN.sequence.json"
    result = invoke("idea", "build", "--input", str(serial), "--output", "duet.json", "--json")["data"]
    assert len(result["check"]["routes"]) == 5 and not result["check"]["issues"]
    create = ("idea", "build", "--input", str(idea), "--output", "ferry.json", "--json")
    trial = invoke(*create)["data"]
    # 渡船事件既要验证靠岸，也要验证未靠岸时不执行后续动作。
    routes = {row["id"]: row for row in trial["check"]["routes"]}
    assert set(routes) == {"1", "2", "1-waiting"} and not trial["check"]["issues"]
    assert routes["1"]["actions"] == 1 and routes["1-waiting"]["actions"] == 0
    handoff = json.loads((tmp_path / "ferry.json").read_bytes())
    assert set(handoff["files"]) == {"story.arc", "routes.json"}
    assert json.loads(idea.read_bytes())["novel"] not in json.dumps(handoff, ensure_ascii=False)
    assert handoff["files"]["routes.json"][0]["events"] == ["渡船靠岸"]
    assert invoke(*create, code=2)["status"] == "error"
    built = invoke("game", "init", "--handoff", "ferry.json", "--output", "ferry", "--json")["data"]
    assert built["package"] == trial["package"]
    from story.game_package import compile_package
    package, _ = compile_package(handoff["files"]["story.arc"])
    first = package.source_map.locations[package.entry].line
    arrivals = invoke("game", "arrivals", "--handoff", "ferry.json", "--line", str(first), "--json")["data"]
    assert {point["route"] for point in arrivals["points"]} == set(routes)
    assert arrivals["source_revision"] == package.source_map.source_revision
    draft_change = {"choice": handoff["files"]["routes.json"][0]["choices"][0],
                    "label": "登船", "reason": "不提前交付", "outcome": "她想起口袋里的船票。", "consequence": {"text": "潮水来了。"}}
    proposal = {"format": "sparkarc.proposal.v1", "baseline": handoff["baseline"], "changes": [draft_change]}
    check = ("game", "proposal", "--handoff", "ferry.json", "--proposal", "edit.json", "--json")
    edit = tmp_path / "edit.json"
    edit.write_text(json.dumps(proposal), encoding="utf8")
    checked = invoke(*check)["data"]
    assert checked["changes"] == 1 and not checked["full_consequences"] and checked["needs_author_preview"]
    assert draft_change["outcome"] not in str(checked)
    for invalid in (dict(proposal, baseline="0"*64), dict(proposal, changes=[dict(draft_change, choice="别的选项")]),
                    dict(proposal, changes=[dict(draft_change, actions=[])]), dict(proposal, changes=[draft_change]*2)):
        edit.write_text(json.dumps(invalid), encoding="utf8")
        assert invoke(*check, code=2)["status"] == "error"
    assert json.loads((tmp_path / "ferry.json").read_bytes()) == handoff
    example = idea.parent
    review = ("game", "handoff", "--source", str(example), "--input", str(example / "review.json"),
              "--context", str(example / "context.json"), "--novel", str(example / "novel.md"), "--json")
    invoke(*review, "--output", "sources.json")
    redacted = json.loads((tmp_path / "sources.json").read_bytes())
    refs = redacted["review"]["notes"][0]["references"]
    assert all("quote" not in ref for ref in refs) and refs[1]["character_id"] == "7"
    assert not any(key in redacted["files"] for key in ("context.json", "novel.md"))
    invoke(*review, "--include-quotes", "--output", "quoted.json")
    quoted = json.loads((tmp_path / "quoted.json").read_bytes())
    assert quoted["review"]["notes"][1]["references"][0]["line"] == 2
    assert quoted["review"]["notes"][0]["references"][0]["quote"].startswith("黎音把船票")
    assert quoted["baseline"] == redacted["baseline"] and quoted["review"]["id"] != redacted["review"]["id"]
    answer = {"format": "sparkarc.feedback.v1", "baseline": quoted["baseline"], "review_id": quoted["review"]["id"],
              "answers": [{"index": 0, "scene": "检票口", "route": "sister", "verdict": "keep", "text": "",
                           "line": quoted["review"]["notes"][0]["line"]}]}
    (tmp_path / "answer.json").write_text(json.dumps(answer), encoding="utf8")
    verify = ("game", "feedback", *review[2:], "--feedback", "answer.json", "--include-quotes")
    assert invoke(*verify)["data"]["unanswered"] == [1, 2]
    # 引文还在同一行，但其他设定已变动时须重新核对。
    changed = json.loads((example / "context.json").read_bytes())
    changed["documents"]["worldview"] += "暴雨天停航。"
    (tmp_path / "changed.json").write_text(json.dumps(changed), encoding="utf8")
    stale = ["changed.json" if part == str(example / "context.json") else part for part in verify]
    assert "已改变" in invoke(*stale, code=2)["error"]["message"]
    invoke("game", "init", "--handoff", "quoted.json", "--output", "from-review", "--json")
    assert "黎音把船票" not in (tmp_path / "from-review/Godot/story.json").read_text(encoding="utf8")
    (tmp_path / "new.md").write_text("渡轮停航。", encoding="utf8")
    rejected = invoke(*review[:-2], "new.md", "--json", "--output", "invalid.json", code=2)
    assert "第 1 处引用" in rejected["error"]["message"] and not (tmp_path / "invalid.json").exists()
    install = ("skill", "install", "--directory", ".", "--host", "codex", "--json")
    preview = invoke(*install)["data"]
    target = tmp_path / ".agents/skills"
    assert not preview["ready"] and not target.parent.exists()
    assert invoke(*install, "--apply")["data"]["ready"]
    assert (target / "sparkarc-game/SKILL.md").is_file()
    assert (target / "sparkarc/references/muse.md").read_bytes() == (
        root / "server/skills/sparkarc/references/muse.md").read_bytes()
    assert all(item["state"] == "same" for item in invoke(*install, "--apply")["data"]["files"])
    custom = target / "sparkarc/SKILL.md"
    custom.write_text("保留手改", encoding="utf8")
    missing = target / "sparkarc/references/workflow.md"
    missing.unlink()
    result = invoke(*install, "--apply", code=5)["data"]
    assert not result["ready"] and not missing.exists() and custom.read_text(encoding="utf8") == "保留手改"
    assert invoke("skill", "install", "--directory", ".", "--host", "claude", "--apply", "--json")["data"]["ready"]
    assert (tmp_path / ".claude/skills/sparkarc-game/SKILL.md").is_file()
    demo = tmp_path / "demo"
    init = ("game", "init", "--output", "demo", "--json")
    report = invoke(*init)["data"]
    assert report["check"]["source_check"] == "verified"
    assert len(report["check"]["routes"]) == 4
    assert (demo / "Godot/story.json").read_bytes() == (demo / "Unity/Assets/story.json").read_bytes()
    assert (demo / "skills/sparkarc-game/SKILL.md").is_file()
    assert (demo / "skills/sparkarc-game/references/art.md").read_text(encoding="utf8") == (
        target / "sparkarc/references/art.md").read_text(encoding="utf8")
    assert (demo / "Unity/Assets/SparkArcPortable/SparkSession.cs").is_file()
    assert (demo / "Unity/Assets/SparkArcPortable/SampleBookmarks.cs").is_file()
    assert (demo / "Unity/Assets/SparkArcPortable/SampleReader.cs").is_file()
    assert (demo / "Unity/Assets/SparkArcPortable/Editor/SampleScene.cs").is_file()
    assert not (demo / "Unity/Assets/SparkArcPreview.unity").exists()
    assert (demo / "Godot/spark_session.gd").is_file()
    for name in ("GuildHost.cs", "guild_host.gd"):
        assert (root / "presenter/Portable/examples/clocktown" / name).is_file()
    town = invoke("game", "init", "--source", str(root / "presenter/Portable/examples/clocktown"),
                  "--output", "town", "--json")["data"]["check"]
    assert len(town["routes"]) == 11
    original_routes = (root / "presenter/Portable/examples/clocktown/routes.json").read_bytes()
    assert (tmp_path / "town/source/routes.json").read_bytes() == original_routes
    assert (tmp_path / "town/Godot/routes.json").read_text(encoding="utf8") == json.dumps(
        json.loads(original_routes), ensure_ascii=False, indent=2)
    for dest in ("Unity/Assets/Editor/GuildHost.cs", "Godot/guild_host.gd"):
        script = root / "presenter/Portable/examples/clocktown" / Path(dest).name
        assert (tmp_path / "town" / dest).read_text(encoding="utf8") == script.read_text(encoding="utf8")
        assert not (demo / dest).exists()
        (tmp_path / "town/source" / script.name).write_text("外部脚本不得进入工程", encoding="utf8")
    copied = invoke("game", "init", "--source", "town/source", "--output", "copied-town", "--json")["data"]
    assert not any(name.endswith(("GuildHost.cs", "guild_host.gd")) for name in copied["files"])
    local = tmp_path / "town/source/actions.json"
    manifest = json.loads(local.read_bytes())
    manifest["review_labels"]["counters"]["future"] = "未公开章节"
    local.write_text(json.dumps(manifest), encoding="utf8")
    share = invoke("game", "handoff", "--source", "town/source", "--output", "town.json", "--json")["data"]
    brief = json.loads((tmp_path / "town.json").read_bytes())
    assert set(brief["files"]) == {"story.arc", "routes.json"}
    assert brief["review_labels"]["counters"]["letter"] == "待寄的信"
    assert "future" not in brief["review_labels"]["counters"]
    assert brief["review_labels"]["marks"]["letter_paid"] == "公会已付报酬"
    from_author = ("game", "init", "--handoff", "town.json", "--output", "reviewed", "--json")
    assert invoke(*from_author, code=5)["data"]["check"]["issues"][0]["code"] == "missing_action"
    assert invoke(*from_author, "--manifest", "town/source/actions.json")["data"]["package"] == share["package"]
    assert {r.get("stopped") for r in town["routes"]} == {None, "played", "missing", "blocked", "event"}
    assert invoke(*init, code=2)["status"] == "error"
    routes = demo / "source/routes.json"
    broken = json.loads(routes.read_bytes())
    broken[0]["ending"] = "绝不出现的结局"
    routes.write_text(json.dumps(broken), encoding="utf8")
    failed = invoke("game", "init", "--source", "demo/source", "--output", "broken", "--json", code=5)
    assert failed["data"]["check"]["issues"] and not (tmp_path / "broken").exists()
    brief = {"format": "sparkarc.handoff.v1", "files": {
        "story.arc": (demo / "source/story.arc").read_text(encoding="utf8"),
        "routes.json": json.loads((demo / "Godot/routes.json").read_bytes()),
        "novel.md": "不随游戏交付", "../outside.txt": "不可信的路径",
    }}
    (tmp_path / "brief.json").write_text(json.dumps(brief), encoding="utf8")
    invoke("game", "init", "--handoff", "brief.json", "--output", "other", "--json")
    assert not (tmp_path / "other/source/novel.md").exists()
    assert not (tmp_path / "other/outside.txt").exists()
    # 用独立包的实际产物形成回放摘要。只接受同一引擎、同一对文件的一次完整回放。
    runtime = tmp_path / "other/Godot"
    story_hash = hashlib.sha256((runtime / "story.json").read_bytes()).hexdigest()
    routes_hash = hashlib.sha256((runtime / "routes.json").read_bytes()).hexdigest()
    marker = f"SparkArc.Replay.v1 Godot {story_hash} {routes_hash}\n"
    log = tmp_path / "replay.log"
    report_args = ("game", "report", "--handoff", "brief.json", "--godot-log", "replay.log",
                   "--output", "report.json", "--json")
    for invalid in (marker + marker, marker.replace("Godot", "Unity"), marker.replace(routes_hash, "0" * 64)):
        log.write_text(invalid, encoding="utf8")
        assert invoke(*report_args, code=2)["status"] == "error"
        assert not (tmp_path / "report.json").exists()
    log.write_text(marker, encoding="utf8")
    replay = invoke(*report_args)["data"]
    assert replay["engines"] == ["Godot"] and replay["routes"] == 4
    assert json.loads((tmp_path / "report.json").read_bytes()) == replay
    assert "recovery" not in replay and "host" not in replay
    host_args = (*report_args[:-3], "--godot-host-log", "game.log", "--output", "host.json", "--json")
    host_log = tmp_path / "game.log"
    story_data = json.loads((runtime / "story.json").read_bytes())
    entry = story_data["entry"]
    host_marker = f"SparkArc.Host.v1 Godot {story_hash} rejected:{entry}:0"
    check = f"\nSparkArc.LostAck.v1 Godot {story_hash}"
    for bad in (host_marker + check * 2, host_marker + check.replace("Godot", "Unity"),
                host_marker + check.replace(story_hash, routes_hash), host_marker.replace(story_hash, routes_hash), host_marker + "\n" + host_marker,
                host_marker + " action:0:99999", host_marker + " rejected:0:1"):
        host_log.write_text(bad, encoding="utf8")
        assert invoke(*host_args, code=2)["status"] == "error"
        assert not (tmp_path / "host.json").exists()
    host_log.write_text("本地玩家信息\n" + host_marker + check, encoding="utf8")
    source_line = story_data["source_map"]["locations"][entry]["line"]
    samples = [dict(route=i, step=0, choices=0, events=0) for i in range(3)]
    assert invoke(*host_args)["data"] == {
        **replay, "lost_ack": ["Godot"], "host": {"Godot": [{"line": source_line, "kind": "rejected", "count": 0, "samples": samples}]}}

    memory = marker + marker.replace("Replay", "Memory")
    log.write_text(memory, encoding="utf8")
    assert invoke(*report_args[:-3], "--output", "memory.json", "--json")["data"]["recovery"] == {"Godot": "memory"}
    pair = (*report_args[:-3], "--godot-save-log", "write.log", "--output", "restart.json", "--json")
    prefix = memory + f"SparkArc.Restart.v1 Godot {story_hash} {routes_hash} "
    (tmp_path / "write.log").write_text(prefix + f"save {story_hash} 31 31", encoding="utf8")
    for invalid in (memory, prefix + f"restore {story_hash} 31 31", prefix + f"restore {routes_hash} 31 44",
                    prefix + f"restore {story_hash} 32 44"):
        log.write_text(invalid, encoding="utf8")
        assert invoke(*pair, code=2)["status"] == "error"
        assert not (tmp_path / "restart.json").exists()
    log.write_text(prefix + f"restore {story_hash} 31 44", encoding="utf8")
    assert invoke(*pair)["data"] == {**replay, "recovery": {"Godot": "restart"}}
    log.write_text(marker, encoding="utf8")
    previous = json.loads((tmp_path / "brief.json").read_bytes())
    previous["intent"] = "旧版说明"
    previous["files"]["routes.json"][0]["id"] = "previous"
    previous["files"]["routes.json"][1]["ending"] = previous["files"]["routes.json"][1]["ending"][:1]
    (tmp_path / "previous.json").write_text(json.dumps(previous), encoding="utf8")
    comparison = invoke(*report_args[:-3], "--output", "compared.json", "--previous", "previous.json", "--json")["data"]
    assert comparison["changes"] == {"saves": "same", "script": False, "intent": True, "updated": [1], "added": [0], "removed": 1}
    assert "旧版说明" not in json.dumps(comparison, ensure_ascii=False)
    sync = ("game", "sync", "--directory", "other", "--source", "town/source", "--json")
    plan = invoke(*sync)["data"]
    assert plan["status"] == "preview" and len(plan["routes_added"]) == 11
    assert invoke(*sync, "--apply", "--plan", plan["plan"])["data"]["status"] == "applied"
    assert invoke(*sync)["data"]["status"] == "current"
    (tmp_path / "batch.json").write_text('["demo/source","missing","other/source"]', encoding="utf8")
    batch = invoke("game", "batch", "--input", "batch.json", "--json", code=5)["data"]
    assert batch["failed"] == 2
    assert [entry["status"] for entry in batch["items"]] == ["failed", "invalid", "passed"]
    assert batch["items"][0]["first_issue"]["code"] == "route_ending_missing"
    assert plan["previous_revision"] == report["package"]["revision"]
    assert batch["items"][2]["revision"] == town["revision"] == plan["package"]["revision"]
    units = [
        {"id": "ferry", "title": "渡口", "source": str(example), "review": str(example / "review.json"),
         "context": str(example / "context.json"), "novel": str(example / "novel.md")},
        {"id": "town", "title": "钟城", "source": "town/source"},
    ]
    listing = tmp_path / "units.json"
    publish = ("game", "bundle", "--input", "units.json", "--output", "collection", "--json")
    folder = tmp_path / "collection"
    listing.write_text(json.dumps([units[0], {"id": "bad", "title": "坏稿", "source": "demo/source"},
                                   units[1]]), encoding="utf8")
    failed = invoke(*publish, code=5)["data"]
    assert failed["output"] is None and not folder.exists()
    assert [row["status"] for row in failed["items"]] == ["passed", "failed", "passed"]
    assert failed["items"][1]["id"] == "bad" and failed["items"][1]["first_issue"]["code"] == "route_ending_missing"
    listing.write_text(json.dumps(units), encoding="utf8")
    delivered = invoke(*publish)["data"]
    assert delivered["failed"] == 0 and Path(delivered["output"]) == folder
    index = json.loads((folder / "bundle.json").read_bytes())
    assert str(example) not in json.dumps(index, ensure_ascii=False)
    for unit in index["units"]:
        entry = json.loads((folder / unit["handoff"]).read_bytes())
        assert entry["unit"] == unit["id"] and entry["title"] == unit["title"]
        assert entry["baseline"] == unit["baseline"]
        assert (folder / unit["project"] / "Godot/story.json").is_file()
    assert (folder / "games/unit-ferry/Unity/Assets/routes.json").read_bytes() == (tmp_path / "from-review/Godot/routes.json").read_bytes()
    assert invoke(*publish, code=2)["status"] == "error"
    assert invoke("bench", "run", "--json")["data"]["cases"]
    rows = invoke("adapt", "compare", "--input", str(sample / "adaptation.json"), "--json", code=5)["data"]["decisions"]
    assert [row["action"] for row in rows] == ["preview", "preserve", "preserve"]
    assert rows[-1]["locked"] and rows[-1]["review_after"] == [rows[0]["target"]]
    assert invoke("novel", "preview", "--file", str(sample / "novel.md"), "--json")["data"]["chapters"]
    args = ("check", "route", "--bundle", str(sample), "--route", "B2", "--revision", "fog-1", "--json")
    assert invoke(*args, "--variant", "broken", code=5)["data"]["findings"]
    assert invoke(*args, "--variant", "fixed")["data"]["findings"]
    assert invoke("game", "build", "--file", str(sample / "story.arc"), "--output", "bundle.json", "--json")["data"]
    assert (tmp_path / "bundle.json").is_file()
    checked = invoke("game", "check", "--package", "bundle.json", "--manifest",
                     str(root / "presenter/Portable/actions.json"), "--routes", str(sample / "routes.json"), "--json")["data"]
    assert checked["issues"] == []
    assert [row["id"] for row in checked["routes"] if row["completed"]] == ["A", "B1", "B2", "C"]

def test_reference_examples_parse_and_match_catalog(capsys):
    from commands.__main__ import build_parser, main
    from commands.catalog import PROPOSE

    parser = build_parser()
    assert main(["reference"]) == 0
    reference = capsys.readouterr().out
    for command in COMMANDS.values():
        args = command.describe()["example_argv"]
        parsed = parser.parse_args(args)
        assert parsed.name == command.name and parsed.json
        assert " ".join(args) in reference
        if command.mcp_name:
            assert f"control_{command.mcp_name}" in reference
        if command == PROPOSE:
            assert parsed.dry_run
        if "input" not in command.arguments.model_fields:
            command.arguments.model_validate({
                k: vars(parsed)[k] for k in command.arguments.model_fields if k in vars(parsed)
            })


def test_game_ci(tmp_path):
    target = tmp_path / "portable.zip"
    subprocess.run([sys.executable, "-I", str(BUILD), str(target)], check=True, cwd=tmp_path, timeout=30)
    with zipfile.ZipFile(target) as package:
        package.extractall(tmp_path)
    root = tmp_path / "sparkarc-cli"
    town = root / "presenter/Portable/examples/clocktown"

    def run(host, output, code):
        result = subprocess.run([sys.executable, "-I", str(root / "scripts/verify_game.py"),
                                 "--source", town, "--host", host, "--output", output],
                                cwd=tmp_path, timeout=45)
        assert result.returncode == code
        report = json.loads((tmp_path / output / "report.json").read_bytes())
        assert report["exit"] == code and report["identical"]
        assert (tmp_path / output / "summary.md").stat().st_size
        return report["host"]["data"]

    ok = run(town / "example-host.json", "ok", 0)
    assert len(ok["routes"]) == 11 and ok["bindings"]["retest"]
    problem = run(root / "presenter/Portable/actions.json", "missing", 5)
    assert any(i["code"] == "missing_action" and i["source_line"] for i in problem["issues"])
