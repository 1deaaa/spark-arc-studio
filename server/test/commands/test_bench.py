import json

from commands.__main__ import main


def test_bench_without_secrets_or_upstream(monkeypatch, capsys):
    monkeypatch.setenv("SPARKARC_MCP_KEY", "sensitive-test-marker")
    assert main(["bench", "run", "--json"]) == 0
    output = capsys.readouterr().out
    assert all(marker not in output for marker in ("sensitive-test-marker", "口令", "船票", "Users", "projects"))
    data = json.loads(output)["data"]
    assert data["true_positive"] == 2
    assert data["precision"] == data["recall"] == 1
    assert data["usage"] is data["model"] is None
    assert len(data["cases"]) == 16


def test_bench_localizes_failure_without_dropping_remaining_cases(monkeypatch, capsys):
    def fail(*_, **__):
        raise OSError("不应出现在输出中的用户路径")

    monkeypatch.setattr("commands.bench.commit_text", fail)
    assert main(["bench", "run", "--json"]) == 5
    output = capsys.readouterr().out
    assert "用户路径" not in output
    cases = json.loads(output)["data"]["cases"]
    assert [(item["case"], item["stage"]) for item in cases if not item["passed"]] == [
        ("save.stale", "persistence")]
    assert cases[-1]["passed"]
