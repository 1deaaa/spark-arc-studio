"""选句核对与外部助手共用契约，不引入原稿或项目上下文。"""
import json
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from agents.agent_critic import CriticAgent
from agents.routes import production


def test_thread_review_context_and_validation(monkeypatch):
    calls = []
    owners = []
    principal = {}

    def current():
        if not principal:
            raise HTTPException(401)
        return principal

    def invoke(messages):
        calls.append(messages)
        data = json.loads(messages[-1].content)
        change = dict(position=2 if len(calls)<3 else 1, replacement="铜钥匙", reason="呼应")
        return SimpleNamespace(content=json.dumps(dict(request=data["request"], changes=[change])))

    def critic(owner):
        owners.append(owner)
        instance = object.__new__(CriticAgent)
        instance.llm = SimpleNamespace(invoke=invoke, model_name="offline", max_context_tokens=8192)
        return instance

    monkeypatch.setattr(production, "CriticAgent", critic)
    app = FastAPI()
    app.include_router(production.production_router)
    app.dependency_overrides[production.get_current_user] = current
    url = "/api/ai/critic/thread"
    data = dict(request="a"*32, passages=[
        dict(position=1, role="setup", quote="私密原句", draft="铜", reference=True),
        dict(position=2, role="payoff", quote="银钥匙"),
    ])
    with TestClient(app) as client:
        assert client.post(url, json=data).status_code == 401
        principal["user_id"] = 7
        assert client.post(url, json=dict(data, project="别的项目")).status_code == 422
        assert not calls
        for token in ("a","b"):
            data["request"] = token*32
            result = client.post(url, json=data)
            assert result.status_code == 200 and result.json()["request"] == token*32
            head, tail = calls[-1]
            assert head.type == "system" and "私密原句" not in head.content
            assert tail.type == "human" and json.loads(tail.content) == data
        assert calls[0][0].content == calls[1][0].content
        assert owners == ["7", "7"]
        invalid = client.post(url, json=data)
        assert invalid.status_code == 502 and "私密原句" not in invalid.text
