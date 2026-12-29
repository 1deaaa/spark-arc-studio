from __future__ import annotations

from pathlib import Path


def _regular_characters(user_id: str, project_name: str) -> dict[str, str]:
    from core.character_store import read_character_records

    return {
        record["name"]: record["content"]
        for character_id, record in read_character_records(user_id, project_name).items()
        if int(character_id) >= 0
    }


def test_same_name_requires_identity_for_profiles_and_relations(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    from agents.agent_lorebook import WorldviewAgent
    from agents.tools.lorebook import create_character_relation, update_character
    from agents.tools.stream_events import get_tool_result_failure_message, is_tool_result_failure
    from core.character_relations import read_character_relations
    from core.character_store import existing_character_records, write_character_records
    from core.request_context import current_project_name, current_user_id

    user = current_user_id.set("18")
    project = current_project_name.set("demo")
    try:
        write_character_records("18", "demo", {
            "0": {"name": "阿澄", "content": "守灯人"},
            "1": {"name": "阿澄", "content": "收信人"},
        })
        original = existing_character_records("18", "demo")
        edit = {"character_name": "阿澄", "overwrite_content": "送信人"}
        relation = {"source_character": "阿澄", "target_character": "阿澄", "relation": "笔友"}
        for args in [edit, {**edit, "character_id": "9"}, {**edit, "character_id": "0", "character_name": "阿白"}]:
            result = update_character.invoke(args)
            assert is_tool_result_failure("update_character", result)
            assert get_tool_result_failure_message("update_character", result) == result
        assert is_tool_result_failure("create_character_relation", create_character_relation.invoke(relation))
        assert not read_character_relations("18", "demo")
        agent = WorldviewAgent.__new__(WorldviewAgent)
        for name in ("阿澄", "阿白"):
            batch = agent._write_characters_overwrite("18", "demo", f"阿白\n\n新增\n---\n{name}\n\n改写")
            assert is_tool_result_failure("rewrite_all_characters", batch)
        assert existing_character_records("18", "demo") == original
        update_character.invoke({**edit, "character_id": "0"})
        original["0"]["content"] = "送信人"
        assert existing_character_records("18", "demo") == original
        create_character_relation.invoke({**relation, "source_id": "1", "target_id": "0"})
        saved, = read_character_relations("18", "demo")
        assert (saved["source"], saved["target"]) == ("1", "0")
    finally:
        current_project_name.reset(project)
        current_user_id.reset(user)


def test_character_agent_defaults_to_incremental_write(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from agents.agent_lorebook import WorldviewAgent
    from core.character_store import replace_regular_characters

    replace_regular_characters("18", "demo", [("沈棠", "旧档案"), ("林烬", "调查员")])
    agent = WorldviewAgent.__new__(WorldviewAgent)

    result = agent._write_characters_overwrite(
        "18",
        "demo",
        "<character><name>周遥</name><content>记者</content></character>",
    )

    assert "增量写入" in result
    assert _regular_characters("18", "demo") == {
        "沈棠": "旧档案",
        "林烬": "调查员",
        "周遥": "记者",
    }


def test_character_agent_replaces_all_only_when_explicit(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    from agents.agent_lorebook import WorldviewAgent
    from core.character_store import replace_regular_characters

    replace_regular_characters("18", "demo", [("沈棠", "旧档案"), ("林烬", "调查员")])
    agent = WorldviewAgent.__new__(WorldviewAgent)

    result = agent._write_characters_overwrite(
        "18",
        "demo",
        "<character><name>周遥</name><content>记者</content></character>",
        append=False,
    )

    assert "覆盖角色设定" in result
    assert _regular_characters("18", "demo") == {"周遥": "记者"}
