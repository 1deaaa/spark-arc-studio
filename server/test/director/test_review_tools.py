"""原生导演提交提案，审批、版本和写入由改稿服务处理。"""
import json
from pathlib import Path

import pytest

from agents.agent_tools import find_review_text, submit_manuscript_review, get_tools_for_agent
from agents.task_delivery import TaskDelivery
from agents.tools.registry import CONTENT_WRITE_TOOL_NAMES, MCP_EXPOSED_QUERY_TOOL_NAMES
from agents.tools.stream_events import build_tool_stream_event, is_tool_result_failure
from core.request_context import current_agent_id, current_project_name, current_user_id
from core.utils import ensure_project_directory
from story.change_contract import Decision
from story.changes import ChangeBook, ChangeConflict


@pytest.fixture
def author(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    agent = current_agent_id.set("agent_director")
    user = current_user_id.set("7")
    project = current_project_name.set("海")
    try:
        folder = Path(ensure_project_directory("7", "海")) / "stories"
        folder.mkdir()
        yield folder
    finally:
        current_project_name.reset(project)
        current_user_id.reset(user)
        current_agent_id.reset(agent)


def test_director_outline_review_filters_metadata(author):
    from agents.structure_artifacts import read_outline, save_project_outline

    raw = "## 夜渡\n### 渡船\n> 地点：北岸\n他站在北岸。"
    save_project_outline("7", "海", raw)
    target = "setting:outline"
    found = json.loads(find_review_text.invoke({"path": target, "search": "北岸"}))
    hit, = found["hits"]
    assert hit["line"] == 4 and "渡船" in hit["outline_scene"]
    result = submit_manuscript_review.invoke({"path": target, "base": found["base"],
        "edits": [{"search": "北岸", "replacement": "南岸", "offset": hit["offset"]}]})
    assert json.loads(result)["status"] == "pending"
    assert read_outline("7", "海") == raw


def test_director_world_review_uses_author_approval(author):
    from agents.project_content import write_worldview, load_worldview

    write_worldview("7", "海", "# 城市\n山里有港口。")
    target = "setting:worldview"
    found = json.loads(find_review_text.invoke({"path": target, "search": "山里"}))
    result = submit_manuscript_review.invoke({"path": target, "base": found["base"],
        "edits": [{"search": "山里", "replacement": "海边", "offset": found["hits"][0]["offset"]}]})
    assert json.loads(result)["status"] == "pending"
    assert load_worldview("7", "海") == "# 城市\n山里有港口。"


def test_director_profile_review_does_not_save_without_author(author):
    from core.character_store import upsert_character, read_profile_snapshot

    upsert_character("7", "海", 7, name="林", content="来自山里")
    query = {"path": "character:7", "search": "山里"}
    page = json.loads(find_review_text.invoke(query))
    result = submit_manuscript_review.invoke({"path": query["path"], "base": page["base"],
        "edits": [{"search": "山里", "replacement": "海边", "offset": page["hits"][0]["offset"]}]})
    assert not is_tool_result_failure(submit_manuscript_review.name, result)
    item, = ChangeBook("7", "海").inbox()["items"]
    assert item["status"] == "pending" and item["impact"]["kind"] == "character"
    assert read_profile_snapshot("7", "海", "7")[1].content == "来自山里"


def test_director_proposal_and_receipt(author):
    tools = {tool.name for tool in get_tools_for_agent("agent_director")}
    assert {"find_review_text", "submit_manuscript_review"} <= tools
    assert "submit_manuscript_review" not in CONTENT_WRITE_TOOL_NAMES | MCP_EXPOSED_QUERY_TOOL_NAMES
    assert "submit_manuscript_review" not in {tool.name for tool in get_tools_for_agent("agent_critic")}
    path = author / "夜.arc"
    original = "# 夜\n<conception>秘密等我</conception>\n[旁白]\n🌧等我\n[旁白]\n执行失败，等我\n@act light:main"
    path.write_text(original, encoding="utf8")
    query = {"path": path.name, "search": "等我"}
    result = find_review_text.invoke(query)
    assert not is_tool_result_failure(find_review_text.name, result)
    page = json.loads(result)
    assert "秘密" not in result and len(page["hits"]) == 2
    pos = page["hits"][1]["offset"]
    assert pos == original.rindex("等我")
    request = {"path": path.name, "base": page["base"],
               "edits": [{"search": "等我", "replacement": "再等一天", "offset": pos}]}
    agent = current_agent_id.set("agent_critic")
    try:
        assert is_tool_result_failure(find_review_text.name, find_review_text.invoke(query))
        assert is_tool_result_failure(submit_manuscript_review.name, submit_manuscript_review.invoke(request))
        assert ChangeBook("7", "海").inbox()["total"] == 0
    finally:
        current_agent_id.reset(agent)
    response = submit_manuscript_review.invoke(request)
    assert submit_manuscript_review.invoke(request) == response
    book = ChangeBook("7", "海")
    item, = book.inbox()["items"]
    assert item["source"] == "native" and item["status"] == "pending"
    assert path.read_text(encoding="utf8") == original
    event = build_tool_stream_event("tool_exec_finished", submit_manuscript_review.name,
                                    tool_input=request, tool_result=response, proposal_id="spoof")
    delivery = TaskDelivery()
    delivery.observe(event, 2)
    delivery.observe(event, 3)
    receipt = delivery.report("completed", answered=True)
    assert receipt["kind"] == "review_pending" and not delivery.has_writes
    assert receipt["proposals"] == [{"request_id": item["request_id"], "seq": 2}]
    assert "再等一天" not in str(receipt)
    assert delivery.report("cancelled", answered=False)["kind"] == "partial"
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8") == original.replace("执行失败，等我", "执行失败，再等一天")
    request["edits"][0]["replacement"] = "另一条"
    assert is_tool_result_failure(submit_manuscript_review.name, submit_manuscript_review.invoke(request))


@pytest.mark.parametrize("winner", ["native", "cli", "mcp"])
def test_author_decision_protects_against_other_channels(author, winner):
    path = author / "灯.arc"
    path.write_text("# 灯\n[旁白]\n还亮着。", encoding="utf8")
    book = ChangeBook("7", "海")
    target = json.loads(find_review_text.invoke({"path": path.name, "search": "还亮着"}))
    variants = {"native": "将熄未熄", "cli": "忽明忽暗", "mcp": "只亮了一瞬"}
    for channel, text in variants.items():
        proposal = {"path": path.name, "base": target["base"], "edits": [
            {"search": "还亮着", "replacement": text, "offset": target["hits"][0]["offset"]}]}
        if channel == "native":
            assert json.loads(submit_manuscript_review.invoke(proposal))["status"] == "pending"
        else:
            book.authorize(True, channel)
            book.external("propose", channel=channel, input=proposal, request_id=channel, dry_run=False)
    decisions = {item["source"]: Decision(request_id=item["request_id"], digest=item["digest"],
                                          action="apply", selected=[0]) for item in book.inbox()["items"]}
    assert decisions.keys() == variants.keys()
    assert book.decide(decisions.pop(winner))["status"] == "committed"
    for other in decisions.values():
        assert book.compare(other.request_id, other.digest)["stale"]
        with pytest.raises(ChangeConflict):
            book.decide(other)
    assert path.read_text(encoding="utf8").endswith(variants[winner] + "。")


def test_novel_paging_and_non_owner(author):
    path = author / "海.md"
    path.write_text("等" * 11, encoding="utf8")
    args = {"path": path.name, "search": "等"}
    page = json.loads(find_review_text.invoke(args))
    last = json.loads(find_review_text.invoke(dict(args, start=page["next"])))
    assert len(page["hits"]) == 10 and last["hits"][0]["offset"] == 10
    user = current_user_id.set("8")
    try:
        assert is_tool_result_failure(find_review_text.name, find_review_text.invoke(args))
    finally:
        current_user_id.reset(user)
