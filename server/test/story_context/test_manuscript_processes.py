"""在独立解释器之间验证正文版本与审批的串行化。"""
import multiprocessing
from pathlib import Path

import pytest


def _worker(root, path, operation, payload, ready, release, results):
    from core import text_revision, utils

    utils.USERDATA_ROOT = root
    if operation == "approve":
        from story.changes import ChangeBook, ChangeConflict
        from story.change_contract import Decision
        book = ChangeBook("1", "故事")
        decision = Decision(**payload)

    if release is not None:
        replace = text_revision.os.replace

        def delayed(source, target):
            if str(target) == path:
                ready.set()
                assert release.wait(15)
            return replace(source, target)

        text_revision.os.replace = delayed
    else:
        ready.set()

    if operation == "approve":
        try:
            results.put(book.decide(decision)["revision"])
        except ChangeConflict:
            results.put("conflict")
    else:
        try:
            result = text_revision.commit_text(path, "甲" if release else "乙", expected=payload)
            results.put(result.revision)
        except text_revision.RevisionConflict:
            results.put("conflict")


@pytest.mark.parametrize("operation", ["edit", "approve"])
def test_contending_processes_share_revision_and_receipt(tmp_path, monkeypatch, operation):
    from core import utils
    from core.text_revision import commit_text, read_text_snapshot
    from story.changes import ChangeBook

    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))
    folder = Path(utils.ensure_project_directory("1", "故事")) / "stories"
    folder.mkdir()
    path = folder / "第一场.md"
    payload = commit_text(str(path), "原稿", expected="").revision
    if operation == "approve":
        book = ChangeBook("1", "故事")
        book.authorize(True)
        item = book.external("propose", request_id="one", dry_run=False, input={
            "path": path.name, "base": payload, "edits": [{"search": "原稿", "replacement": "甲"}],
        })
        payload = dict(request_id="one", digest=item["digest"], action="apply", selected=[0])

    ctx = multiprocessing.get_context("spawn")
    release, first_ready, second_ready = ctx.Event(), ctx.Event(), ctx.Event()
    results = ctx.Queue()
    args = (str(tmp_path), str(path), operation, payload)
    first = ctx.Process(target=_worker, args=(*args, first_ready, release, results))
    second = ctx.Process(target=_worker, args=(*args, second_ready, None, results))
    first.start()
    try:
        assert first_ready.wait(10)
        second.start()
        assert second_ready.wait(10)
        # 让第二个进程在前者已验版但尚未替换的窗口尝试提交。
        second.join(timeout=1)
    finally:
        release.set()
        first.join(timeout=10)
        if second.pid:
            second.join(timeout=10)
    assert first.exitcode == second.exitcode == 0
    saved = read_text_snapshot(str(path))
    assert saved.content == "甲"
    receipts = [results.get(timeout=2), results.get(timeout=2)]
    expected = [saved.revision, "conflict" if operation == "edit" else saved.revision]
    assert sorted(receipts) == sorted(expected)
    if operation == "approve":
        assert book.inbox()["items"][0]["revision"] == saved.revision
