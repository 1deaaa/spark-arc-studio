import pytest

from agents.outline_export import export_outline
from agents.structure_artifacts import save_project_outline


@pytest.fixture
def stories(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = tmp_path / "uid_7" / "projects" / "demo"
    root.mkdir(parents=True)
    save_project_outline("7", "demo", "## Chapter 1: 灯塔\n海风\n### 城南\n一封信\n## Chapter 2: 灯塔\n大雪")
    return root / "stories"


@pytest.mark.parametrize("kind,suffix", [("novel", ".md"), ("arc", ".arc")])
def test_preview_then_write_one_draft_without_colliding_titles(stories, kind, suffix):
    preview = export_outline("7", "demo", {"check_only": True, "format": kind})
    assert not stories.exists()
    first, second = preview["files"]
    assert first["filename"] == "灯塔" + suffix and first["filename"] != second["filename"]
    request = {"base": preview["base"], "format": kind, "targets": {first["filename"]: ""}}
    result = export_outline("7", "demo", request)
    assert result["success"] and len(result["files"]) == 1
    text = (stories / first["filename"]).read_text(encoding="utf-8")
    assert "一封信" in text and "城南" in text
    assert ("[旁白]" in text) == (kind == "arc")
    assert not (stories / second["filename"]).exists()
    assert not export_outline("7", "demo", {**request, "overwrite": True})["success"]


def test_stale_existing_file_and_outline_abort_before_writing_other_targets(stories):
    stories.mkdir()
    existing = stories / "灯塔.arc"
    existing.write_text("我的原稿", encoding="utf-8")
    plan = export_outline("7", "demo", {"check_only": True})
    request = {"base": plan["base"], "targets": {row["filename"]: row["revision"] for row in plan["files"]}}
    assert export_outline("7", "demo", request)["error"] == "CONFLICT"
    existing.write_text("我的新稿", encoding="utf-8")
    assert export_outline("7", "demo", {**request, "overwrite": True})["error"] == "stale"
    assert existing.read_text(encoding="utf-8") == "我的新稿"
    assert len(list(stories.glob("*.arc"))) == 1
    save_project_outline("7", "demo", "## Chapter 1: 改名")
    assert export_outline("7", "demo", request)["error"] == "stale"


def test_interruption_reports_only_created_files(stories, monkeypatch):
    from agents import outline_export
    commit = outline_export.commit_text

    def interrupt(*args, **kwargs):
        if (stories / "灯塔.arc").exists():
            raise OSError("磁盘不可用")
        return commit(*args, **kwargs)

    monkeypatch.setattr(outline_export, "commit_text", interrupt)
    result = export_outline("7", "demo", {})
    assert not result["success"]
    assert [row["filename"] for row in result["files"]] == ["灯塔.arc"]


def test_compare_and_download_leave_existing_text_intact(stories):
    options = {"check_only": True, "format": "novel"}
    first = export_outline("7", "demo", options)
    request = {**options, "base": first["base"], "download": "灯塔.md"}
    draft = export_outline("7", "demo", request)["draft"]
    assert not stories.exists()
    stories.mkdir()
    path = stories / "灯塔.md"
    path.write_text(draft, encoding="utf-8")
    assert export_outline("7", "demo", options)["files"][0]["unchanged"]
    path.write_text(draft + "手写结尾", encoding="utf-8")
    item = export_outline("7", "demo", options)["files"][0]
    assert not item["unchanged"] and "手写结尾" in item["previous"]
    assert export_outline("7", "demo", request)["draft"] == draft
    assert path.read_text(encoding="utf-8") == draft + "手写结尾"
    with pytest.raises(ValueError):
        export_outline("7", "demo", {**request, "download": "../其他.md"})
    with pytest.raises(ValueError):
        export_outline("7", "demo", {**request, "check_only": False})
    save_project_outline("7", "demo", "## Chapter 1: 灯塔\n" + "风" * 500 + "新句")
    path.write_text("# 灯塔\n\n" + "风" * 500 + "旧句", encoding="utf-8")
    item = export_outline("7", "demo", options)["files"][0]
    assert item["start"] > 0 and "旧句" in item["previous"] and "新句" in item["sample"]
    assert export_outline("7", "demo", request)["error"] == "stale"
