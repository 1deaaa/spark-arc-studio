"""只有作者登录会话可以授权和审批，命令凭证不具备决策权限。"""
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from core.auth import get_current_user
from story.change_contract import BatchDecision, Channel, Decision, ReplayEdit
from story.changes import ChangeBook, ChangeConflict

router = APIRouter(prefix="/api/changes/{project}")


class Access(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    enabled: bool
    channel: Channel = "cli"


@contextmanager
def review(user: dict, project: str):
    try:
        yield ChangeBook(str(user["user_id"]), project)
    except LookupError:
        raise HTTPException(404, "项目、正文或提案不存在") from None
    except ChangeConflict:
        raise HTTPException(409, "基线或提案状态已变化，请重新核对") from None
    except ValueError:
        raise HTTPException(400, "修改无效，请检查所选原文和项目") from None
    except OSError:
        raise HTTPException(500, "存储异常，请刷新核对结果") from None


@router.get("")
def inbox(project: str, offset: int = Query(0, ge=0),
          pinned: list[str] | None = Query(default=None, max_length=10), user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.inbox(offset, pinned)


@router.post("/access")
def access(project: str, grant: Access, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        book.authorize(grant.enabled, grant.channel)
        return {"enabled": grant.enabled}


@router.post("/replay-edit")
def propose_replay_edit(project: str, data: ReplayEdit, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_replay_edit(data)


@router.post("/decision")
def decide(project: str, decision: Decision, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.decide(decision)


@router.post("/batch")
def apply_batch(project: str, batch: BatchDecision, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.apply_batch(batch)


@router.get("/original/{request_id}")
def original(project: str, request_id: str, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.original(request_id)


@router.get("/compare/{request_id}")
def compare(project: str, request_id: str, digest: str,
            selected: list[int] | None = Query(default=None, max_length=32), user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.compare(request_id, digest, selected)
