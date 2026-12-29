"""只暴露随服务发布的静态创作指南，隔离个人技能和宿主文件。"""
from pathlib import Path
from typing import Literal, get_args

QualityTopic = Literal["critic", "director", "lorebook", "muse", "scriptwriter", "showrunner"]
Topic = Literal["start", "novel", "interactive", "unity", "art", "access", "workflow", QualityTopic]
ROOT = Path(__file__).resolve().parents[1] / "skills" / "sparkarc"
GAME_GUIDE = ROOT.parent / "sparkarc-game" / "SKILL.md"


def guide_path(topic: Topic) -> Path:
    if topic not in get_args(Topic):
        raise ValueError("未知指南")
    path = ROOT / ("SKILL.md" if topic == "start" else f"references/{topic}.md")
    if not path.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("无效的指南路径")
    return path


def read_guide(topic: Topic = "start") -> str:
    return guide_path(topic).read_text(encoding="utf-8")


def published_guides() -> list[Path]:
    """发行包和项目安装共用白名单，不遍历用户或开发中的其他技能。"""
    return [guide_path(topic) for topic in get_args(Topic)] + [GAME_GUIDE]
