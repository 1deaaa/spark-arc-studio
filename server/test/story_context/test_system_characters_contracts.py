from __future__ import annotations

import os
import asyncio
from pathlib import Path

from fastapi.responses import JSONResponse


def test_project_character_directory_initializes_system_characters(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from core.utils import ensure_project_characters_directory

    chr_dir = ensure_project_characters_directory("7", "demo")
    from core.character_store import read_character_records

    records = read_character_records("7", "demo")
    assert records["-1"]["name"] == "旁白"
    assert records["-2"]["name"] == "?"
    assert os.listdir(chr_dir) == ["characters.json"]


def test_character_api_hides_and_protects_system_characters(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    async def run_case() -> None:
        from agents.routes.characters import (
            create_character,
            delete_character,
            get_characters,
            rename_character,
            save_character,
        )
        from agents.routes.schemas import (
            CharacterSettingsCreate,
            CharacterSettingsRename,
            CharacterSettingsSave,
        )

        user = {"user_id": 7}
        await create_character(CharacterSettingsCreate(projectName="demo", name="沈棠"), user=user)

        visible = await get_characters(projectName="demo", includeContent=False, includeSystem=False, user=user)
        assert [item["id"] for item in visible] == [0]

        with_system = await get_characters(projectName="demo", includeContent=False, includeSystem=True, user=user)
        assert {item["id"]: item["name"] for item in with_system} == {-1: "旁白", -2: "?", 0: "沈棠"}

        save_result = await save_character(
            CharacterSettingsSave(projectName="demo", id=-2, content="不能改"),
            user=user,
        )
        assert isinstance(save_result, JSONResponse)
        assert save_result.status_code == 403

        rename_result = await rename_character(
            CharacterSettingsRename(projectName="demo", id=-2, newName="神秘人"),
            user=user,
        )
        assert isinstance(rename_result, JSONResponse)
        assert rename_result.status_code == 403

        delete_result = await delete_character(id=-2, projectName="demo", user=user)
        assert isinstance(delete_result, JSONResponse)
        assert delete_result.status_code == 403

    asyncio.run(run_case())


def test_duplicate_speaker_keeps_name_and_skips_bulk_rename(monkeypatch, tmp_path):
    from agents.routes.characters import save_character, rename_character
    from agents.routes.schemas import CharacterSettingsSave, CharacterSettingsRename
    from core.character_store import write_character_records, read_character_records
    from core.utils import get_project_stories_path
    from story.arc_parser import parse_speaker_marker

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    names = dict.fromkeys(("0", "1", "2"), "阿澄")
    assert parse_speaker_marker("[阿澄]", names) == ("阿澄", "阿澄")
    assert parse_speaker_marker("[0]", names) == (0, "阿澄")
    write_character_records("7", "demo", {key: {"name": name, "content": key} for key, name in names.items()})
    path = Path(get_project_stories_path("7", "demo")) / "序.arc"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# 序\n[阿澄]\n等我。", encoding="utf8")
    before = path.read_bytes()
    user = {"user_id": 7}
    edit = CharacterSettingsSave(projectName="demo", id=0, expected={"name": "阿澄", "content": "0"},
                                 newName="小澄", content="信使")
    assert asyncio.run(save_character(edit, user=user))["speakerSyncSkipped"]
    rename = CharacterSettingsRename(projectName="demo", id=1, newName="大澄")
    assert asyncio.run(rename_character(rename, user=user))["speakerSyncSkipped"]
    assert path.read_bytes() == before
    records = read_character_records("7", "demo")
    assert [records[key]["name"] for key in names] == ["小澄", "大澄", "阿澄"]
    rename = CharacterSettingsRename(projectName="demo", id=2, newName="灯")
    assert asyncio.run(rename_character(rename, user=user))["updatedFiles"] == 1
    assert "[灯]" in path.read_text(encoding="utf8")


def test_profile_save_checks_name_and_text_before_rename(monkeypatch, tmp_path):
    import json
    from agents.routes.characters import create_character, save_character
    from agents.routes.schemas import CharacterSettingsCreate, CharacterSettingsSave
    from core.character_store import read_profile_snapshot, commit_profile_text

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    user = {"user_id": 7}
    for name in ("灯", "青"):
        asyncio.run(create_character(CharacterSettingsCreate(projectName="demo", name=name, content="旧"), user=user))
    _, before, _ = read_profile_snapshot("7", "demo", "0")
    commit_profile_text("7", "demo", "0", "已采纳", before.revision)

    def save(base, name):
        data = CharacterSettingsSave(projectName="demo", id=0, expected=base, newName=name, content="合稿")
        return asyncio.run(save_character(data, user=user))

    conflict = save({"name": "灯", "content": "旧"}, "小灯")
    assert conflict.status_code == 409
    current = json.loads(conflict.body)["current"]
    assert current == {"name": "灯", "content": "已采纳"}
    assert save(current, "青").status_code == 409
    assert save(current, "小灯")["success"]
    _, after, name = read_profile_snapshot("7", "demo", "0")
    assert (name, after.content) == ("小灯", "合稿")
    assert save({"name": "灯", "content": "合稿"}, "灯").status_code == 409


def test_character_name_map_understands_unknown_system_character(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from core.utils import ensure_project_characters_directory
    from story.project_files import load_character_id_name_map

    ensure_project_characters_directory("7", "demo")

    assert load_character_id_name_map("7", "demo")["-2"] == "?"
    assert "-2" not in load_character_id_name_map("7", "demo", include_system=False)


def test_character_crud_keeps_a_single_physical_file(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from core.character_store import (
        delete_character_record,
        read_character_records,
        upsert_character,
    )
    from core.utils import ensure_project_characters_directory

    chr_dir = ensure_project_characters_directory("8", "demo")
    upsert_character("8", "demo", 0, name="沈棠", content="# 沈棠\n\n档案管理员")
    upsert_character("8", "demo", 1, name="林烬", content="# 林烬\n\n调查员")
    delete_character_record("8", "demo", 0)

    records = read_character_records("8", "demo")
    assert records["1"]["name"] == "林烬"
    assert "0" not in records
    assert os.listdir(chr_dir) == ["characters.json"]


def test_character_batch_upsert_keeps_previous_batches_and_updates_by_name(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from core.character_store import (
        read_character_records,
        replace_regular_characters,
        upsert_regular_characters,
    )

    replace_regular_characters("8", "batch-demo", [("沈棠", "旧档案"), ("林烬", "调查员")])
    created, updated = upsert_regular_characters(
        "8",
        "batch-demo",
        [("沈棠", "新档案"), ("周遥", "记者")],
    )

    records = read_character_records("8", "batch-demo")
    regular = {record["name"]: record["content"] for cid, record in records.items() if int(cid) >= 0}
    assert (created, updated) == (1, 1)
    assert regular == {"沈棠": "新档案", "林烬": "调查员", "周遥": "记者"}


def test_semantic_collection_expands_character_records(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from core.character_store import write_character_records
    from story.project_files import collect_project_files
    from story.semantic_chunker import SemanticChunker

    write_character_records(
        "9",
        "demo",
        {
            "0": {"name": "沈棠", "content": "职业：档案管理员"},
            "1": {"name": "林烬", "content": "别名：阿烬\n职业：调查员"},
        },
    )

    project_files = collect_project_files("9", "demo")
    character_files = [item for item in project_files if item.format_key == "character"]
    assert [item.metadata["character_name"] for item in character_files] == ["沈棠", "林烬"]
    assert len({item.abs_path for item in character_files}) == 1
    assert all("characters.json#character=" in item.rel_path for item in character_files)

    chunker = SemanticChunker()
    chunks = [chunker.chunk_file(item, {"nodes": []})[0] for item in character_files]
    assert [chunk.metadata["character_id"] for chunk in chunks] == ["0", "1"]
    assert [chunk.metadata["character_name"] for chunk in chunks] == ["沈棠", "林烬"]
