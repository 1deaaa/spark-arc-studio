"""原生导演提出正文改稿建议，沿用作者审阅与外部提案的版本和权限边界。"""
import json

from langchain.tools import tool
from pydantic import BaseModel, ConfigDict, Field

from agents.tools.common import ToolExecutionContext
from story.change_contract import Edit, Proposal
from story.change_impact import find_change_targets
from story.changes import ChangeBook, ChangeConflict


def _review_context() -> tuple[str, str]:
    # 通讯层按工具名分派，执行时仍须核对本次调用者。
    if ToolExecutionContext.get_agent_id() != "agent_director":
        raise PermissionError("改稿审阅需要导演上下文")
    return ToolExecutionContext.get_context()


class FindTargets(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512, description="当前项目正文相对路径（.arc 或 .md）、大纲场景描述 setting:outline、世界观 setting:worldview 或普通角色设定 character:数字编号")
    search: str = Field(min_length=1, max_length=4096, description="不跨行的原文字面片段")
    start: int = Field(default=0, ge=0, description="下一页使用上次返回的 next")


@tool(args_schema=FindTargets)
def find_review_text(path: str, search: str, start: int = 0) -> str:
    """查找准备送审的原句，返回版本 base、附近文字和精确 offset。重复句按上下文区分。"""
    try:
        user, project = _review_context()
        return json.dumps(find_change_targets(user, project, path, search, start), ensure_ascii=False)
    except (ValueError, LookupError, OSError):
        return "执行失败：请核对稿件路径、原句和文件状态。"


@tool(args_schema=Proposal)
def submit_manuscript_review(path: str, base: str, edits: list[Edit], group: str | None = None,
                             requires: list[str] | None = None) -> str:
    """提交小说、对白、单场大纲描述、世界观、角色设定或显式换图供作者审阅，不改原稿。换图仅接受同类项目素材，整行 @show 只换编号。使用 find_review_text 的 path、base 和各处 search、offset，填写单行 replacement。"""
    try:
        user, project = _review_context()
        proposal = Proposal(path=path, base=base, edits=edits, group=group, requires=requires)
        item = ChangeBook(user, project).propose_native(proposal)
    except ChangeConflict:
        return "执行失败：版本或先行提案已变化，请重新核对，禁止直接改写。"
    except (ValueError, LookupError, OSError):
        return "执行失败：请核对原文位置、文件和分支保护要求。不要改写构思或其他演出指令。"
    return json.dumps({"request_id": item["request_id"], "status": item["status"],
                       "lines": item["impact"]["lines"]}, ensure_ascii=False)
