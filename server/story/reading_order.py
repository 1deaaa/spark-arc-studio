"""编辑器、正文盘点与作者存档采用相同的分卷顺序。"""
import json
import re
from pathlib import Path

from core.utils import get_project_path
from story.file_naming import parse_chapter_identity_from_title, story_sort_key


class ReadingOrder:
    def __init__(self, user: str, project: str):
        path = Path(get_project_path(user, project)) / "stories_order.json"
        if path.resolve() != path.absolute():
            raise ValueError("顺序清单路径无效")
        try:
            orders = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            orders = {}
        if not isinstance(orders, dict):
            raise ValueError("顺序清单格式错误")
        self.ranks = {}
        for parent, names in orders.items():
            if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
                raise ValueError("顺序清单内容无效")
            self.ranks[parent.replace("\\", "/")] = {name: index for index, name in enumerate(names)}

    def folder(self, parent: str, name: str) -> tuple:
        rank = self.ranks.get(parent, {}).get(name)
        if rank is not None:
            return (0, rank, name.lower(), name)
        chapter = parse_chapter_identity_from_title(name)
        if chapter is None:
            # 兼容旧目录中的「外传第2章」和「01开端」。
            match = re.search(r"第(\d+)章", name) or re.match(r"^(\d+)", name)
            chapter = int(match.group(1)) if match else 999999
        return (1, chapter, name.lower(), name)

    def manuscript(self, relative: str) -> tuple:
        """逐层先排子目录，进入同一目录后才比较正文序号。"""
        parts = relative.split("/")
        branch = [(0, self.folder("/".join(parts[:i]), name)) for i, name in enumerate(parts[:-1])]
        return (*branch, (1, story_sort_key(relative), relative))
