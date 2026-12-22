"""作者审阅与外部改稿命令共享的值对象。"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

REQUEST = r"^[A-Za-z0-9_-]{1,64}$"


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search: str = Field(min_length=1, max_length=4096)
    replacement: str = Field(min_length=1, max_length=4096)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=512)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    edits: list[Edit] = Field(min_length=1, max_length=32)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=REQUEST)
    digest: str
    action: Literal["apply", "reject", "reverse"]
    selected: list[int] = Field(default_factory=list, max_length=32)


class ChangeReceipt(BaseModel):
    request_id: str
    digest: str
    proposal: Proposal
    source: Literal["cli", "reverse"]
    status: Literal["preview", "pending", "applying", "verify", "committed", "rejected", "conflict"]
    selected: list[int] = Field(default_factory=list)
    revision: str | None = None
