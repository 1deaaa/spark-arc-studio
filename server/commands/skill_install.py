"""仅向指定的本地项目添加随包发布的文本技能。"""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .guides import ROOT, published_guides

Host = Literal["codex", "claude", "opencode", "antigravity", "workbuddy", "codebuddy"]
HOST_DIRS: dict[Host, str] = {
    "codex": ".agents", "opencode": ".agents", "antigravity": ".agents",
    "claude": ".claude", "workbuddy": ".codebuddy", "codebuddy": ".codebuddy",
}


class SkillFile(BaseModel):
    path: str
    state: Literal["new", "same", "conflict", "created", "failed"]


class InstallReport(BaseModel):
    host: Host
    mode: Literal["preview", "apply"]
    files: list[SkillFile]
    ready: bool


def _target(root: Path, relative: str) -> Path:
    path = root / relative
    if path.resolve() != path or any(
        parent.exists() and not parent.is_dir() for parent in path.parents if parent.is_relative_to(root)
    ):
        raise ValueError("技能目标路径不可用")
    return path


def install_skills(directory: str, host: Host, apply: bool) -> InstallReport:
    root = Path(directory).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("请指定已有的本地工程目录")
    files: list[SkillFile] = []
    sources = {}
    for source in published_guides():
        if source.resolve() != source or not source.is_file():
            raise ValueError("内置技能文件不可用")
        name = (Path(HOST_DIRS[host]) / "skills" / source.relative_to(ROOT.parent)).as_posix()
        content = source.read_text(encoding="utf8")
        sources[name] = content
        item = SkillFile(path=name, state="new")
        files.append(item)
        try:
            target = _target(root, name)
            if target.exists():
                item.state = "conflict"
                if (target.is_file() and target.stat().st_size <= 2 * len(content.encode("utf8"))
                        and target.read_text(encoding="utf8") == content):
                    item.state = "same"
        except (ValueError, OSError, RuntimeError):
            item.state = "conflict"

    # 任何已知冲突都阻止整次安装。意外中断后只重试缺失文件，不覆盖之前的成果。
    if apply and not any(item.state == "conflict" for item in files):
        for item in sorted(files, key=lambda f: f.path.endswith("/SKILL.md")):
            if item.state != "new":
                continue
            try:
                target = _target(root, item.path)
                target.parent.mkdir(parents=True, exist_ok=True)
                with _target(root, item.path).open("x", encoding="utf8", newline="") as out:
                    out.write(sources[item.path])
                item.state = "created"
            except (OSError, ValueError, RuntimeError):
                item.state = "failed"
                break
    return InstallReport(host=host, mode="apply" if apply else "preview", files=files,
                         ready=all(item.state in {"same", "created"} for item in files))
