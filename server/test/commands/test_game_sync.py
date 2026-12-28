"""在临时交付目录验证增量更新、手改冲突、过期预览和失败恢复。"""
import json
from pathlib import Path

import pytest

from commands import game_sync
from commands.catalog import GameInitInput, GameSyncInput
from commands.game_delivery import BASELINE, HandoffOrigin, digest, init_game
from story.game_package import PackageError


@pytest.fixture
def delivery(tmp_path):
    root = tmp_path / "kit"
    init_game(GameInitInput(output=str(root)))
    handoff = tmp_path / "next.json"
    origin = HandoffOrigin.from_content(
        (root / "source/story.arc").read_bytes().decode(),
        json.loads((root / "source/routes.json").read_bytes()), digest(""))
    handoff.write_text(json.dumps({
        "origin": origin.model_dump(),
        "format": "sparkarc.handoff.v1", "intent": "保留信上的潮痕",
        "files": {"story.arc": "# 渡口\n[旁白]\n信上留着潮痕。",
                  "routes.json": [{"id": "shore", "choices": [], "ending": "潮痕", "actions": [], "marks": []}]},
    }, ensure_ascii=False), encoding="utf8")
    return root, handoff


def sync(root, handoff=None, plan=None, resolve=None):
    return game_sync.sync_game(GameSyncInput(directory=str(root), handoff=str(handoff) if handoff else None,
                                            apply=bool(plan), plan=plan, resolve=resolve))


def snapshot(root):
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*")
            if path.is_file() and path.suffix != ".lock"}


def test_preview_and_apply_keep_host_files_and_reject_changed_input(delivery):
    root, handoff = delivery
    binding = root / "Godot/main.gd"
    binding.write_text("自定义脚本", encoding="utf8")
    original = snapshot(root)
    preview = sync(root, handoff)
    assert preview.status == "preview" and preview.routes_added == ["shore"] and preview.intent_changed
    assert preview.actions_removed == ["light"] and preview.routes_removed
    assert preview.check.save_review.change == "structure"
    handoff.write_text(handoff.read_text(encoding="utf8").replace("留着", "仍有"), encoding="utf8")
    assert sync(root, handoff, preview.plan).status == "stale"
    assert snapshot(root) == original
    new = sync(root, handoff)
    assert sync(root, handoff, new.plan).status == "applied"
    assert sync(root, handoff).status == sync(root).status == "current"
    assert binding.read_text(encoding="utf8") == "自定义脚本"
    assert (root / "Godot/story.json").read_bytes() == (root / "Unity/Assets/story.json").read_bytes()
    assert "仍有潮痕" in (root / "source/story.arc").read_text(encoding="utf8")
    assert "保留信上的潮痕" not in (root / BASELINE).read_text(encoding="utf8")


@pytest.mark.parametrize("name", ["source/story.arc", "Unity/Assets/routes.json", "Godot/story.json"])
def test_existing_edits_block_whole_update(delivery, name):
    root, handoff = delivery
    preview = sync(root, handoff)
    (root / name).write_text("手工修改", encoding="utf8")
    original = snapshot(root)
    assert sync(root, handoff, preview.plan).conflicts == [name]
    assert sync(root, handoff, resolve="incoming").conflicts == [name]
    assert snapshot(root) == original


def test_sibling_drafts_and_legacy_require_explicit_choice(delivery):
    root, handoff = delivery
    brief = json.loads(handoff.read_bytes())
    assert sync(root, handoff).comparison.state == "matched"
    assert sync(root, handoff, sync(root, handoff).plan).status == "applied"
    original = snapshot(root)
    brief["intent"] = "请换成旧邮戳"
    handoff.write_text(json.dumps(brief), encoding="utf8")
    conflict = sync(root, handoff)
    assert conflict.conflicts == ["handoff.diverged"] and not conflict.plan
    assert conflict.comparison.different == ["intent"]
    del brief["origin"]
    handoff.write_text(json.dumps(brief), encoding="utf8")
    assert sync(root, handoff).conflicts == ["handoff.unbased"]
    preview = sync(root, handoff, resolve="incoming")
    assert preview.status == "preview" and preview.comparison.state == "unbased"
    assert sync(root, handoff, preview.plan).status == "conflict"
    assert snapshot(root) == original
    assert sync(root, handoff, preview.plan, "incoming").status == "applied"
    assert sync(root, handoff).status == "current"


@pytest.mark.parametrize("bad", [{"origin": {}}, {"baseline": "0" * 64}])
def test_invalid_revision_cannot_be_forced(delivery, bad):
    root, handoff = delivery
    handoff.write_text(json.dumps({**json.loads(handoff.read_bytes()), **bad}), encoding="utf8")
    with pytest.raises(PackageError):
        sync(root, handoff, resolve="incoming")


def test_legacy_baseline_requires_matching_resources(delivery):
    root, handoff = delivery
    (root / BASELINE).unlink()
    with pytest.raises(PackageError):
        sync(root, handoff)
    assert sync(root, plan=sync(root).plan).status == "applied"
    (root / BASELINE).unlink()
    (root / "Godot/story.json").unlink()
    assert sync(root).status == "conflict"


@pytest.mark.parametrize("concurrent", [False, True])
def test_second_engine_failure_rolls_back_only_our_own_changes(delivery, monkeypatch, concurrent):
    root, handoff = delivery
    original = snapshot(root)
    commit = game_sync.commit_text
    first = root / "Unity/Assets/story.json"

    def fail(path, text, *, expected):
        if Path(path) == root / "Godot/story.json":
            if concurrent:
                first.write_text("并行修改", encoding="utf8")
            raise OSError("模拟写入失败")
        return commit(path, text, expected=expected)

    monkeypatch.setattr(game_sync, "commit_text", fail)
    result = sync(root, handoff, sync(root, handoff).plan)
    assert result.status == ("incomplete" if concurrent else "rolled_back")
    if concurrent:
        original[first.relative_to(root)] = "并行修改".encode()
    assert snapshot(root) == original


def test_reader_retest_does_not_replace_full_route_set(delivery):
    root, handoff = delivery
    brief = json.loads(handoff.read_text(encoding="utf8"))
    brief["reader_review"] = {"routes": ["shore"]}
    handoff.write_text(json.dumps(brief), encoding="utf8")
    original = snapshot(root)
    with pytest.raises(PackageError, match="独立目录"):
        sync(root, handoff)
    assert snapshot(root) == original


def test_review_distinguishes_changed_handler_and_reached_branches(delivery, tmp_path):
    import shutil
    from commands.catalog import GameCheckInput
    from commands.game_delivery import check_game

    root, handoff = delivery
    source = tmp_path / "next-source"
    shutil.copytree(root / "source", source)
    current = source / "actions.json"
    manifest = json.loads(current.read_bytes())
    light = manifest["actions"][0]
    light.update(func_name="SwitchLight", handler_type="Game.Lamp")
    light["parameters"][0]["name"] = "lamp"
    current.write_text(json.dumps(manifest))
    review = game_sync.sync_game(GameSyncInput(directory=str(root), source=str(source)))
    assert review.status == "preview"
    delta = review.check.bindings
    assert delta.basis == "delivery" and delta.retest == ["A", "B1"]
    change, = delta.actions
    assert change.reasons == ["parameters", "method"]
    assert change.after.scenes == ["雾港邮局"] and len(change.after.lines) == 2
    assert not delta.gates
    args = GameCheckInput(package=str(root / "Godot/story.json"), manifest=str(current),
                          previous_manifest=str(root / "source/actions.json"), routes=str(source / "routes.json"))
    assert check_game(args).bindings.actions == delta.actions

    light["parameters"][0]["type"] = "int"
    current.write_text(json.dumps(manifest))
    invalid = game_sync.sync_game(GameSyncInput(directory=str(root), source=str(source)))
    assert invalid.status == "invalid" and not invalid.plan
    assert invalid.check.bindings.retest == ["A", "B1"]
    assert invalid.check.issues[0].code == "argument_type"
    manifest["actions"].append(light)
    current.write_text(json.dumps(manifest))
    duplicate = check_game(args)
    assert duplicate.issues[0].code == "duplicate_action"
    assert duplicate.bindings.actions[0].reasons == ["duplicate"]
    removed = sync(root, handoff).check.bindings
    assert removed.actions[0].reasons == ["calls", "coverage"]
    assert "A" in removed.retired_routes and not removed.retest
