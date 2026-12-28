"""批量交付不覆盖已有目录，失败不留下可误用的半套工程。"""
from pathlib import Path

import pytest
from pydantic import ValidationError

from commands import game_delivery
from commands.catalog import BundleInput


@pytest.mark.parametrize("second", ["first", "../escape", "C:bad", "name.", "Foo"])
def test_units_use_distinct_portable_ids(tmp_path, second):
    with pytest.raises(ValidationError):
        BundleInput(input=[dict(id=name, source=".", title="同名允许") for name in ("first", second)],
                    output=str(tmp_path / "out"))


def test_stage_failure_does_not_publish_partial_workspace(tmp_path, monkeypatch):
    examples = Path(__file__).resolve().parents[3] / "presenter/Portable/examples"
    args = BundleInput(output=str(tmp_path / "out"), input=[
        dict(id=name, source=str(examples / name), title=name) for name in ("ferry", "clocktown")
    ])
    stage = game_delivery.stage_files

    def interrupted(folder, files):
        stage(folder, files)
        if folder.name == "unit-clocktown":
            raise OSError(28, "模拟磁盘写满")

    monkeypatch.setattr(game_delivery, "stage_files", interrupted)
    report = game_delivery.bundle_game(args)
    assert report.failed == 1 and report.output is None
    assert report.items[1].status == "failed" and report.items[1].error
    assert not list(tmp_path.iterdir())
