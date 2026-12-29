"""只有作者登录会话可以授权和审批，命令凭证不具备决策权限。"""
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from core.auth import get_current_user
from story.change_contract import BatchDecision, Channel, Decision, ProfileDialogueProposal, ProfileDraft, ImageDraft, OutlineDraft, WorldDraft, Proposal, Relocation, ReplayEdit, SpeakerEdits
from story.changes import ChangeBook, ChangeConflict, GRANT_MINUTES

router = APIRouter(prefix="/api/changes/{project}")


class Access(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    enabled: bool
    channel: Channel = "cli"
    minutes: int = Field(default=GRANT_MINUTES, ge=1, le=GRANT_MINUTES)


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


@router.get("/activity")
def activity(project: str, include_grants: bool = False, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.activity(include_grants=include_grants)


@router.get("")
def inbox(project: str, offset: int = Query(0, ge=0), include_activity: bool = False,
          pinned: list[str] | None = Query(default=None, max_length=10), reference: str | None = None,
          user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.inbox(offset, pinned, include_activity=include_activity, reference=reference)


@router.post("/access")
def access(project: str, grant: Access, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        book.authorize(grant.enabled, grant.channel, minutes=grant.minutes)
        return {"enabled": grant.enabled}


@router.post("/revoke-access")
def revoke_access(project: str, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        book.revoke_access()
        return {"enabled": False, "mcp_enabled": False}


@router.post("/novel-edits")
def propose_novel_edits(project: str, data: Proposal, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_novel_edits(data)


@router.get("/image-options")
def image_options(project: str, asset: str = Query(min_length=1, max_length=512), user: dict = Depends(get_current_user)):
    from story.image_changes import image_options as options

    with review(user, project) as book:
        return options(book.user, book.project, asset)


@router.post("/image-draft")
def propose_image_draft(project: str, data: ImageDraft, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_image_draft(data)


@router.post("/outline-draft")
def propose_outline_draft(project: str, data: OutlineDraft, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_outline_draft(data)


@router.post("/world-draft")
def propose_world_draft(project: str, data: WorldDraft, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_world_draft(data)


@router.post("/profile-draft")
def propose_profile_draft(project: str, data: ProfileDraft, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_profile_draft(data)


@router.post("/profile-dialogues")
def propose_profile_dialogues(project: str, data: ProfileDialogueProposal, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_profile_dialogues(data)


@router.post("/speaker-edits")
def propose_speaker_edits(project: str, data: SpeakerEdits, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.propose_speaker_edits(data)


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
        return book.compare(request_id, digest, selected, include_revision=True)


@router.get("/targets/{request_id}")
def targets(project: str, request_id: str, digest: str, revision: str, index: int = Query(ge=0, lt=32),
            start: int = Query(0, ge=0), user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.relocation_targets(request_id, digest, revision, index, start)


@router.post("/relocate")
def relocate(project: str, data: Relocation, user: dict = Depends(get_current_user)):
    with review(user, project) as book:
        return book.relocate(data)
