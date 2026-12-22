"""个人用量区间由路由校验，无需访问真实用量库。"""
from datetime import timedelta
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import routes_admin


def test_my_usage_range_contract(monkeypatch):
    app = FastAPI()
    app.include_router(routes_admin.admin_router)
    app.dependency_overrides[routes_admin.get_current_user] = lambda: {"user_id": 1}
    service = SimpleNamespace(
        get_user_usage_last_24h=lambda _: "day", get_user_usage_last_week=lambda _: "week",
        _get_user_usage_summary=lambda _, since: "month" if since == timedelta(days=30) else "all",
        get_user_usage_total=lambda _: {}, get_user_usage_stats=lambda *a, **kw: {},
        get_usage_by_agent=lambda *a, **kw: {},
    )
    monkeypatch.setattr(routes_admin, "matchbox", lambda: service)
    with TestClient(app) as api:
        endpoint = "/api/admin/my-usage"
        for period, expected in [("", "day"), ("24h", "day"), ("7d", "week"), ("30d", "month"), ("total", "all")]:
            result = api.get(endpoint, params={"range": period} if period else {})
            assert result.status_code == 200
            assert result.json()["data"]["range_stats"] == expected
        assert api.get(endpoint, params={"range": "unknown"}).status_code == 422
