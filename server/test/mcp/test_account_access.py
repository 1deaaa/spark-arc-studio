"""临时账号核对密钥状态、撤销和轮换，测试输出不含凭据。"""
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import auth
from core.models import User


def test_revocation_is_scoped_and_does_not_reissue(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'access.sqlite').as_posix()}")
    User.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(auth, "UserInfoSession", sessions)
    with sessions.begin() as session:
        for i in (1, 2):
            session.add(User(id=i, username=f"reader{i}", password_hash="unused", salt="unused"))
    app = FastAPI()
    app.include_router(auth.auth_router)
    actor = {"user_id": 1}
    app.dependency_overrides[auth.get_current_user] = lambda: actor
    root = "/api/user/mcp-key"
    with TestClient(app) as client:
        assert not client.get(root + "/status").json()["configured"]
        created = client.post(root + "/reset?create_only=true")
        assert "no-store" in created.headers["cache-control"]
        old = created.json()["key"]
        assert auth.user_db.verify_mcp_key(old) == 1
        assert client.get(root + "/status").json() == {"success": True, "configured": True}
        assert client.post(root + "/reset?create_only=true").status_code == 409
        assert auth.user_db.verify_mcp_key(old) == 1
        actor["user_id"] = 2
        other = client.post(root + "/reset").json()["key"]
        actor["user_id"] = 1
        current = client.post(root + "/reset").json()["key"]
        assert auth.user_db.verify_mcp_key(old) is None
        assert auth.user_db.verify_mcp_key(current) == 1
        assert client.delete(root).json() == {"success": True, "configured": False}
        assert auth.user_db.verify_mcp_key(current) is None
        assert client.get(root).json()["key"] is None
        assert auth.user_db.verify_mcp_key(other) == 2
    engine.dispose()
