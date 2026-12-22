"""只暴露随服务发布的静态创作指南，隔离个人技能和宿主文件。"""
from pathlib import Path
from typing import Literal, get_args

Topic = Literal["start", "novel", "interactive", "unity", "access"]
ROOT = Path(__file__).resolve().parents[1] / "skills" / "sparkarc"


def read_guide(topic: Topic = "start") -> str:
    if topic not in get_args(Topic):
        raise ValueError("未知指南")
    path = ROOT / ("SKILL.md" if topic == "start" else f"references/{topic}.md")
    if not path.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("无效的指南路径")
    return path.read_text(encoding="utf-8")
