"""索引来源不可读时保留旧索引，避免把读取错误显示为最新。"""
import pytest

from agents.vector_index import VectorIndexService


@pytest.fixture
def index(monkeypatch):
    service = object.__new__(VectorIndexService)
    service.user_id, service.project_name, service._persist_dir = "7", "样例", ""
    monkeypatch.setattr(service, "_table_exists", lambda: True)
    monkeypatch.setattr(service, "_load_meta", lambda: {"file_hashes": {}, "file_doc_ids": {}})
    monkeypatch.setattr(service, "_is_embedding_contract_compatible", lambda _: True)
    monkeypatch.setattr(service, "get_build_state", lambda: {"status": "ready"})
    monkeypatch.setattr(service, "start_background_build", lambda **kw: pytest.fail("状态检查不应触发建库"))
    return service


def test_freshness_failure_does_not_claim_ready_or_trigger_embedding(index, monkeypatch):
    def unreadable(*args, **kwargs):
        raise OSError("内部附件路径")

    monkeypatch.setattr("agents.vector_index.service.collect_project_files", lambda *a, **kw: [])
    monkeypatch.setattr("core.project_settings.is_attachment_index_enabled", lambda *_: True)
    monkeypatch.setattr(index, "_collect_attachment_chunks", unreadable)
    result = index.ensure_background_build_started()
    assert result["exists"] and not result["needs_rebuild"]
    assert result["build_state"]["status"] == "error"
    assert result["build_state"]["stage"] == "freshness"
    assert "内部附件路径" not in str(result)
    monkeypatch.setattr(index, "_collect_attachment_chunks", lambda: ({}, {}))
    assert index.get_status()["build_state"]["status"] == "ready"
    monkeypatch.setattr(index, "_collect_attachment_chunks", lambda: ({}, {"新增": "a"}))
    assert index.get_status()["build_state"]["status"] == "stale"


def test_changed_sources_only_describe_safe_names_without_second_scan(index, monkeypatch):
    hashes = {"stories/卷一/港口.md": "a", "stories/未寄.arc": "b", "../secret.md": "removed",
              ".attachments/private/full.txt":"old"}
    monkeypatch.setattr(index, "_load_meta", lambda: {"file_hashes": hashes, "file_doc_ids": {}})
    calls = []

    def current(limits):
        calls.append(True)
        return {"stories/卷一/港口.md": "revised", "世界观.txt": "new"}

    monkeypatch.setattr(index, "_compute_file_hashes", current)
    assert not index.get_status(check_freshness=False)["source_changes"]
    result = index.get_status()["source_changes"]
    assert calls == [True]
    assert result["changed_files"] == {"count": 1, "titles": ["卷一/港口.md"]}
    assert result["added_files"] == {"count": 1, "titles": ["世界观.txt"]}
    assert result["removed_files"]["count"] == 3
    assert "secret" not in str(result) and "private" not in str(result)


def test_partial_coverage_is_not_a_reason_to_rebuild(index, monkeypatch):
    def current(limits):
        limits.update(partial_files=["stories/首章.md"], skipped_files=["", "stories/次章.md"])
        return {}

    monkeypatch.setattr(index, "_compute_file_hashes", current)
    status = index.get_status()
    assert not status["needs_rebuild"]
    assert status["source_changes"]["skipped_files"] == {"count": 2, "titles": ["次章.md"]}


def test_index_without_metadata_requires_rebuild(index, monkeypatch):
    monkeypatch.setattr(index, "_load_meta", lambda: {})
    result = index.get_status()
    assert result["needs_rebuild"] and result["build_state"]["status"] == "stale"
