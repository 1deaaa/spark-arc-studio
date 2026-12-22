"""隔离作者状态与改稿回执，覆盖文件和回执之间的中断。"""
from pathlib import Path

import pytest

from core.utils import ensure_project_directory
from story import changes
from story.change_contract import Decision


@pytest.fixture
def draft(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = Path(ensure_project_directory("1", "故事"))
    folder = root / "stories"
    folder.mkdir()
    path = folder / "开头.__spark__chap=001.scene=001.order=001001.arc"
    path.write_text("# 开头\n[灯塔]\n天快亮了\n@act light:main", encoding="utf-8")
    book = changes.ChangeBook("1", "故事")
    book.authorize(True)
    base = book.external("inspect", path=path.name)["revision"]
    proposal = dict(path=path.name, base=base, edits=[dict(search="天快亮了", replacement="破晓了")])
    return book, proposal, path


@pytest.mark.parametrize("search,replacement", [
    ("main", "side"), ("天快亮了", "@next end"), ("亮", "<choice>"), ("天", "晚\n"),
    ("开头", "序章"), ("灯塔", "别人"), ("不存在", "临时"), ("天", "天"),
])
def test_preserve_arc_controls(draft, search, replacement):
    book, proposal, _ = draft
    proposal["edits"] = [dict(search=search, replacement=replacement)]
    with pytest.raises(ValueError):
        book.external("propose", input=proposal, request_id="one", dry_run=False)
    assert book.inbox()["total"] == 0


def test_interrupted_receipt_reconciles_without_rewriting(draft, monkeypatch):
    book, proposal, path = draft
    item = book.external("propose", input=proposal, request_id="one", dry_run=False)
    decision = Decision(request_id="one", digest=item["digest"], action="apply", selected=[0])
    save = changes.save_json_file_atomic

    def interrupt(file, data):
        if data.get("status") == "committed":
            raise OSError
        save(file, data)

    with monkeypatch.context() as m:
        m.setattr(changes, "save_json_file_atomic", interrupt)
        with pytest.raises(OSError):
            book.decide(decision)
    current = changes.read_text_snapshot(str(path))
    assert "破晓了" in current.content
    assert book.inbox()["items"][0]["status"] == "committed"
    assert book.decide(decision)["revision"] == current.revision
    assert changes.read_text_snapshot(str(path)) == current


def test_stale_baseline_and_expiry(draft, monkeypatch):
    book, proposal, path = draft
    item = book.external("propose", input=proposal, request_id="one", dry_run=False)
    path.write_text("作者新稿", encoding="utf-8")
    with pytest.raises(changes.ChangeConflict):
        book.decide(Decision(request_id="one", digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf-8") == "作者新稿"
    monkeypatch.setattr(changes.time, "time", lambda: 1e12)
    with pytest.raises(PermissionError):
        book.external("inspect", path=path.name)
    assert book.decide(Decision(request_id="one", digest=item["digest"], action="reject"))["status"] == "rejected"
