"""账号内显式共享的系列设定。每次发布只保存选中的内容，不跟踪项目文件。"""
import re
from contextlib import contextmanager
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, ValidationError, model_validator

from core.json_state import json_state_lock, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.project_private import series_shelf_path
from core.utils import project_instance_key

Label = Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f\x7f\u2028\u2029]+$")]
LIMIT = 1024 * 1024


class ShelfConflict(ValueError):
    pass


class ShelfFull(ValueError):
    pass


class Entry(BaseModel, extra="forbid"):
    title: Label
    body: str = Field(max_length=LIMIT)


class World(BaseModel, extra="forbid"):
    format: Literal["sparkarc.world.v1"]
    series: Label
    edition: Label
    entries: list[Entry] = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def check(self):
        labels = [self.series, self.edition, *(item.title for item in self.entries)]
        if any(s.strip() != s or len(s.encode("utf-16-le")) > 320 for s in labels):
            raise ValueError("名称包含首尾空格或过长")
        if len({item.title for item in self.entries}) != len(self.entries):
            raise ValueError("请先区分同名模块")
        for item in self.entries:
            if "\x00" in item.body or "\r" in item.body or re.search(r"^##\s+.+", item.body, re.M):
                raise ValueError("模块含无效字符或其他同级标题")
        if len(self.model_dump_json().encode()) > LIMIT:
            raise ValueError("设定版本超过 1 MiB")
        return self


class Edition(BaseModel, extra="forbid"):
    id: UUID
    series: str
    edition: str
    count: int


class ReferenceConflict(ValueError):
    pass


class BookReference(BaseModel, extra="forbid"):
    scope: str = Field(pattern=r"^[0-9a-f]{64}$")
    pinned: UUID | None


class PinChange(BookReference):
    target: UUID | None


class BookCatalog(BookReference):
    editions: list[Edition]
    updates: list[UUID]


class Shelf(BaseModel, extra="forbid"):
    versions: dict[UUID, World]
    pins: dict[str, UUID] = Field(default_factory=dict)

    def book(self, user: str, project: str, change: PinChange | None = None) -> BookCatalog:
        scope = project_instance_key(user, project)
        pinned = self.pins.get(scope)
        if change is not None:
            if change.scope != scope or change.pinned != pinned:
                raise ReferenceConflict
            pinned = change.target
            if pinned is None:
                self.pins.pop(scope, None)
            elif pinned not in self.versions:
                raise KeyError(pinned)
            else:
                self.pins[scope] = pinned
        updates = []
        if pinned is not None:
            # 同一系列按实际上架顺序排列，版名可以是“冬”“初稿”等任意名称。
            series = self.versions[pinned].series
            for key, world in reversed(self.versions.items()):
                if key == pinned:
                    break
                if world.series == series:
                    updates.append(key)
        return BookCatalog(scope=scope, pinned=pinned, editions=self.catalog(), updates=updates)

    def catalog(self) -> list[Edition]:
        return [Edition(id=key, series=item.series, edition=item.edition, count=len(item.entries))
                for key, item in reversed(self.versions.items())]

    def get(self, key: UUID) -> World:
        return self.versions[key]

    def publish(self, world: World) -> None:
        for existing in self.versions.values():
            if (world.series, world.edition) == (existing.series, existing.edition):
                if world == existing:
                    return
                raise ShelfConflict
        if len(self.versions) >= 128:
            raise ShelfFull
        self.versions[uuid4()] = world

    def withdraw(self, key: UUID) -> None:
        del self.versions[key]
        self.pins = {scope: target for scope, target in self.pins.items() if target != key}


@contextmanager
def open_shelf(user: str):
    path = series_shelf_path(user)
    with json_state_lock(str(path)), manuscript_lock(str(path), "notes"):
        if series_shelf_path(user) != path:
            raise OSError("书架位置变更")
        try:
            shelf = Shelf.model_validate_json(path.read_bytes()) if path.exists() else Shelf(versions={})
        except ValidationError as error:
            # 文件损坏时禁止以空书架覆盖。
            raise OSError("设定书架无法读取") from error
        before = tuple(shelf.versions), shelf.pins.copy()
        yield shelf
        if before != (tuple(shelf.versions), shelf.pins):
            if len(shelf.model_dump_json().encode()) > 16 * LIMIT:
                raise ShelfFull
            save_json_file_atomic(str(path), shelf.model_dump(mode="json"))
