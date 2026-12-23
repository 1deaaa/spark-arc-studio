"""构建可独立解压的引火终端。仅收录明确指定的业务模块、指南和示例。"""
import argparse
import hashlib
import json
import re
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "commands": "__init__ __main__ catalog guides bench bench_cases offline",
    "core": "json_state manuscript_identity manuscript_lock project_private prompt_text text_patch text_revision text_source utils",
    "llm": "external_session",
    "story": ("__init__ adaptation arc_compatibility arc_objects arc_parser arc_recut arc_references arc_replay change_contract conception file_naming game_check "
              "game_package manuscript novel_archive novel_restore passage presentation_audit presentation_manifest reading_order route_assertions route_check route_exploration route_walker route_knowledge route_sandbox sample work_inventory "
              "work_search workspace_check"),
}
DEPENDENCIES = ("charset-normalizer", "filelock", "httpx", "pydantic")
START = """# 从任何工作目录运行，用户输入的本地文件路径仍相对于调用方。
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "server"))
from commands.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
"""


def _requirements() -> str:
    result = []
    lines = (ROOT / "server/requirements.txt").read_text(encoding="utf8").splitlines()
    for name in DEPENDENCIES:
        matches = [line for line in lines if re.fullmatch(re.escape(name) + r"~=[0-9]+(?:\.[0-9]+)+", line)]
        if len(matches) != 1:
            raise ValueError(f"请核对终端依赖 {name} 的版本声明")
        result.extend(matches)
    return "\n".join(result) + "\n"


def _members() -> dict[str, bytes]:
    result = {"__main__.py": START.encode(), "requirements.txt": _requirements().encode()}
    for name in ("core", "llm"):
        result[f"server/{name}/__init__.py"] = b""
    paths = {"LICENSE": "LICENSE", "README.md": "docs/project/cli-portable.zh-CN.md"}
    actions = "presenter/Portable/actions.json"
    paths[actions] = actions
    for package, names in MODULES.items():
        for name in names.split():
            path = f"server/{package}/{name}.py"
            paths[path] = path
    for leaf in ("SKILL.md", "references/novel.md", "references/interactive.md", "references/unity.md",
                 "references/access.md"):
        path = "server/skills/sparkarc/" + leaf
        paths[path] = path
    for leaf in ("adaptation.json", "manifest.json", "routes.json", "story.arc", "novel.md", "fog.svg"):
        path = "client/src/examples/fog-harbor/" + leaf
        paths[path] = path
    for name, source in paths.items():
        path = ROOT / source
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"请核对终端构建输入 {source}")
        result[name] = path.read_text(encoding="utf8").encode()
    return result


def build(output: Path) -> str:
    files = _members()
    manifest = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
    files["SHA256.json"] = json.dumps(manifest, sort_keys=True, indent=2).encode()
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo("sparkarc-cli/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open("xb") as handle:
        handle.write(buffer.getvalue())
    return hashlib.sha256(buffer.getvalue()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="构建独立引火 CLI 压缩包，不覆盖已有文件")
    parser.add_argument("output", type=Path)
    print(build(parser.parse_args().output))
