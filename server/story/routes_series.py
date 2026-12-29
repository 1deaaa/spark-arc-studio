"""作者个人书架。不接收账号、项目或原稿路径。"""
from contextlib import contextmanager
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response

from core.auth import get_current_user
from story.series_shelf import BookCatalog, Edition, PinChange, ReferenceConflict, ShelfConflict, ShelfFull, World, open_shelf

router = APIRouter(prefix="/api/series-shelf")


@contextmanager
def _access(user: dict, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        with open_shelf(str(user["user_id"])) as shelf:
            yield shelf
    except ReferenceConflict:
        raise HTTPException(412, "本书或所选参考版已变化，请重新核对") from None
    except ShelfConflict:
        raise HTTPException(409, "同名版本已存在，请改用新版本名") from None
    except ShelfFull:
        raise HTTPException(413, "书架已满") from None
    except ValueError:
        raise HTTPException(400, "项目名称无效") from None
    except LookupError:
        raise HTTPException(404, "未找到该版本") from None
    except OSError:
        raise HTTPException(503, "书架暂不可用") from None


@router.get("")
def catalog(response: Response, user: dict = Depends(get_current_user)) -> list[Edition]:
    with _access(user, response) as shelf:
        return shelf.catalog()


@router.post("")
def publish(data: World, response: Response, user: dict = Depends(get_current_user)) -> list[Edition]:
    with _access(user, response) as shelf:
        shelf.publish(data)
        return shelf.catalog()


@router.get("/{key}")
def read(key: UUID, response: Response, user: dict = Depends(get_current_user)) -> World:
    with _access(user, response) as shelf:
        return shelf.get(key)


@router.delete("/{key}")
def withdraw(key: UUID, response: Response, user: dict = Depends(get_current_user)) -> list[Edition]:
    with _access(user, response) as shelf:
        shelf.withdraw(key)
        return shelf.catalog()


@router.get("/books/{project}")
def book(project: str, response: Response, user: dict = Depends(get_current_user)) -> BookCatalog:
    with _access(user, response) as shelf:
        return shelf.book(str(user["user_id"]), project)


@router.put("/books/{project}")
def pin(project: str, data: PinChange, response: Response, user: dict = Depends(get_current_user)) -> BookCatalog:
    with _access(user, response) as shelf:
        return shelf.book(str(user["user_id"]), project, data)
