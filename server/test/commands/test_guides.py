import asyncio
import json
from typing import get_args

import pytest
from fastmcp import Client

from commands.__main__ import main
from commands.guides import QualityTopic, Topic, read_guide


def test_only_expert_references_supply_native_defaults():
    from agents.prompt_preferences import get_quality_default_preference, iter_prompt_agents_with_quality_profiles

    assert set(iter_prompt_agents_with_quality_profiles()) == {"agent_" + name for name in get_args(QualityTopic)}
    for name in get_args(QualityTopic):
        assert get_quality_default_preference("agent_" + name) == read_guide(name).strip()
    assert get_quality_default_preference("workflow") == ""


@pytest.mark.parametrize("topic", get_args(Topic))
def test_mcp_and_offline_share_public_content(topic, monkeypatch, capsys):
    from mcp_server.unified import mcp

    monkeypatch.delenv("SPARKARC_MCP_KEY", raising=False)
    assert main(["skill", "read", "--topic", topic, "--json"]) == 0
    content = json.loads(capsys.readouterr().out)["data"]

    async def read():
        async with Client(mcp) as client:
            return await client.call_tool("control_read_creation_guide", {"topic": topic})

    assert content == asyncio.run(read()).content[0].text == read_guide(topic)


def test_native_import_is_opt_in_and_isolated(tmp_path, monkeypatch):
    from agents import skill_packs
    from agents.routes.skill_packs import enable_creation_guide

    monkeypatch.setattr(skill_packs, "USERDATA_ROOT", str(tmp_path))
    assert not skill_packs.list_effective_skills("1")
    info = enable_creation_guide({"user_id": "1"})["skills"][0]
    assert info["name"] == "sparkarc"
    assert enable_creation_guide({"user_id": "1"})["skills"][0]["duplicate_of"] == info["skill_id"]
    assert not skill_packs.list_effective_skills("2")
    for topic in ("novel", "interactive", "unity", "art"):
        text = skill_packs.read_skill_reference("1", info["skill_id"], f"references/{topic}.md")
        assert read_guide(topic).splitlines()[2][:10] in text


@pytest.mark.parametrize("host,folder", [
    ("opencode", ".agents"), ("antigravity", ".agents"), ("workbuddy", ".codebuddy"), ("codebuddy", ".codebuddy"),
])
def test_host_receives_same_art_guide(tmp_path, host, folder):
    from commands.skill_install import install_skills

    assert install_skills(str(tmp_path), host, True).ready
    path = tmp_path / folder / "skills/sparkarc/references/art.md"
    assert path.read_text(encoding="utf8") == read_guide("art")


def test_guide_path_is_not_an_input(capsys):
    with pytest.raises(ValueError):
        read_guide("../private")
    assert main(["skill", "read", "--topic", "../private", "--json"]) == 2
    assert "private" not in capsys.readouterr().out
