"""只发布选定的文字试读稿。读者回信不上传，撤回后原链接不能复用。"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import defer

from core.auth import get_current_user
from core.compliance_features import is_force_public_share_review_effective
from core.models import ReadingLink, UserInfoSession
from core.system_settings import get_disable_public_share
from story.public_share_review import review_share_text

reading_router = APIRouter()
Paragraph = Annotated[str, Field(min_length=1, max_length=65536)]
Paragraphs = Annotated[list[Paragraph], Field(min_length=1, max_length=8192)]


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ItemChange(_Record):
    item: str = Field(min_length=1, max_length=128)
    delta: int = Field(ge=-2147483648, le=2147483647)


class ReadingTurn(_Record):
    label: str = Field(min_length=1, max_length=256)
    at: int = Field(ge=0)


class ReadingPath(_Record):
    label: str = Field(min_length=1, max_length=2048)
    lines: Paragraphs
    changes: list[ItemChange] = Field(max_length=64)
    turns: list[ReadingTurn] | None = Field(default=None, min_length=1, max_length=5)


class ReadingText(_Record):
    speaker: str = Field(max_length=256)
    lines: Paragraphs
    branches: list[ReadingPath] = Field(max_length=32)
    pause: int = Field(ge=1)
    lead: list[Paragraph] | None = Field(default=None, min_length=1, max_length=6)

    imprint: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def check_pause(self):
        if self.imprint is not None and (not self.imprint.strip() or len(self.imprint.encode("utf-16-le")) > 128):
            raise ValueError("纸笺文字超出阅读器范围")
        if self.pause > len(self.lines) or (self.branches and self.pause != len(self.lines)):
            raise ValueError("停顿必须在正文范围内，分支位于开场末尾")
        if any(path.turns for path in self.branches):
            self._validate_paths()
        elif len(self.branches) > 2:
            raise ValueError("单幕试读最多两个选项")
        return self

    def _validate_paths(self):
        # 所有路线共享开场。每次选择只公开到下一次选择之前，不能按排列顺序猜测同名路线。
        seen = {}
        names = set()
        for path in self.branches:
            if not path.turns or path.changes or path.label in names:
                raise ValueError("试读路线缺少分岔或重复")
            names.add(path.label)
            prefix = ()
            for i, turn in enumerate(path.turns):
                following = i + 1 < len(path.turns)
                end = path.turns[i + 1].at if following else len(path.lines)
                if (not i and turn.at != 0) or turn.at >= end or not turn.label.strip():
                    raise ValueError("分岔位置无效")
                prefix += (turn.label,)
                segment = (following, path.lines[turn.at:end])
                if seen.setdefault(prefix, segment) != segment:
                    raise ValueError("相同选择的已读内容不一致")
            if path.label != " → ".join(prefix):
                raise ValueError("路线名称不匹配")


class Snapshot(_Record):
    title: str = Field(min_length=1, max_length=80)
    question: str = Field(min_length=1, max_length=240)
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    passage: ReadingText


class Publish(_Record):
    days: Literal[1, 7, 30]
    snapshot: Snapshot


def _now() -> datetime:
    # 与数据库的无时区时间列保持一致，接口统一以 UTC 表达。
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _describe(link: ReadingLink) -> dict:
    return {"id": link.id, "title": link.title, "expires": link.expires_at.isoformat() + "Z",
            "created": link.created_at.isoformat() + "Z",
            "revoked": link.revoked, "expired": link.expires_at <= _now(), "reviewed": link.reviewed}


def _missing():
    raise HTTPException(404, "试读链接不存在或已经失效", headers={"Cache-Control": "private, no-store"})


@reading_router.post("/api/reading-links")
def publish(data: Publish, user: dict = Depends(get_current_user)):
    if get_disable_public_share():
        raise HTTPException(403, "disabled")
    owner = int(user["user_id"])
    raw = data.snapshot.model_dump_json(exclude_none=True)
    if len(raw.encode("utf-8")) > 256 * 1024:
        raise HTTPException(413, "size")
    reviewed = is_force_public_share_review_effective()
    if reviewed:
        try:
            result = review_share_text(str(owner), raw, "试读信所选正文、附言及随附结局公开分享")
        except Exception as exc:
            raise HTTPException(503, "review_failed") from exc
        if result.decision != "PASS":
            raise HTTPException(403, "rejected")
    if get_disable_public_share() or (not reviewed and is_force_public_share_review_effective()):
        raise HTTPException(403, "disabled")
    now = _now()
    link = ReadingLink(id=str(uuid4()), user_id=owner, title=data.snapshot.title, created_at=now,
                       expires_at=now + timedelta(days=data.days), reviewed=reviewed, snapshot=raw)
    with UserInfoSession() as session:
        session.add(link)
        session.commit()
        return _describe(link)


@reading_router.get("/api/reading-links")
def owned(user: dict = Depends(get_current_user)):
    with UserInfoSession() as session:
        query = select(ReadingLink).where(ReadingLink.user_id == int(user["user_id"])).order_by(
            ReadingLink.created_at.desc()).options(defer(ReadingLink.snapshot))
        return JSONResponse({"disabled": get_disable_public_share(),
                             "review": is_force_public_share_review_effective(),
                             "links": [_describe(link) for link in session.scalars(query)]},
                            headers={"Cache-Control": "private, no-store"})


def _owned_link(key: UUID, user: dict):
    return select(ReadingLink).where(ReadingLink.id == str(key), ReadingLink.user_id == int(user["user_id"]))


@reading_router.get("/api/reading-links/{key}")
def owned_copy(key: UUID, user: dict = Depends(get_current_user)):
    """仅供作者核对留存快照。公开访问仍须另行检查过期、撤回和审核状态。"""
    with UserInfoSession() as session:
        link = session.scalar(_owned_link(key, user))
        if link is None:
            _missing()
        return _snapshot_response(link)


def _withdraw(key: UUID, user: dict, remove: bool):
    with UserInfoSession() as session:
        link = session.scalar(_owned_link(key, user).with_for_update())
        if link is None:
            _missing()
        if remove:
            session.delete(link)
        else:
            link.revoked = True
        session.commit()
    return {"success": True}


@reading_router.post("/api/reading-links/{key}/revoke")
def revoke(key: UUID, user: dict = Depends(get_current_user)):
    return _withdraw(key, user, False)


@reading_router.delete("/api/reading-links/{key}")
def delete(key: UUID, user: dict = Depends(get_current_user)):
    return _withdraw(key, user, True)


@reading_router.get("/api/play/letters/{key}")
def public_copy(key: UUID):
    if get_disable_public_share():
        _missing()
    with UserInfoSession() as session:
        link = session.get(ReadingLink, str(key))
        if (link is None or link.revoked or link.expires_at <= _now()
                or (not link.reviewed and is_force_public_share_review_effective())):
            _missing()
        return _snapshot_response(link)


def _snapshot_response(link: ReadingLink) -> JSONResponse:
    snapshot = Snapshot.model_validate_json(link.snapshot)
    data = snapshot.model_dump(exclude_none=True)
    # 与阅读器的文字稿版本一致。读者端即使在局域网 HTTP 下也可带回正确稿号。
    payload = json.dumps(["sparkarc.letter.reply.v1", data["passage"]], ensure_ascii=False, separators=(",", ":"))
    data["version"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return JSONResponse(data, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })
