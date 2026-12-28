"""同一审稿笺只选择本地问题，不加载项目或提交写入。"""
import json
from pathlib import Path

from commands.__main__ import main


def test_reading_card(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    path = Path("review.json")
    card = {"format": "sparkarc.reading-card.v1", "questions": ["cost", "voice"]}

    def inspect(value, code=0, language="zh-CN"):
        path.write_text(json.dumps(value), encoding="utf8")
        assert main(["review", "card", "--input", str(path), "--language", language, "--json"]) == code
        return json.loads(capsys.readouterr().out)

    data = [inspect(card, language=lang)["data"] for lang in ("zh-CN", "en-US", "ja-JP", "ko-KR")]
    assert all(list(row["questions"]) == ["voice", "cost"] for row in data)
    assert len({row["evidence"] for row in data}) == 4
    for invalid in [dict(card, questions=[]), dict(card, questions=["cost", "cost"]), dict(card, questions=["execute"]),
                    dict(card, approved=True), dict(card, questions=["a" * 2049])]:
        assert inspect(invalid, 2)["status"] == "error"
    assert list(tmp_path.iterdir()) == [tmp_path / path]
