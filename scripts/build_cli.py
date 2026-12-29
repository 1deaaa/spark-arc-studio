"""构建可独立解压的引火终端。仅收录明确指定的业务模块、指南和示例。"""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "commands": "__init__ __main__ catalog guides bench bench_cases offline acp line_link game_delivery game_sync skill_install studio",
    "core": "json_state manuscript_identity manuscript_lock project_private prompt_text text_patch text_revision text_source utils",
    "llm": "external_session",
    "story": ("__init__ adaptation arc_compatibility arc_objects arc_parser arc_recut arc_references arc_replay art_package change_contract conception file_naming game_check "
              "context_pack game_bindings game_package game_review game_runtime game_voice trial_bookmark thread_revision idea_contract dialogue_cues recording_guide manuscript novel_archive novel_parser novel_restore passage presentation_audit presentation_manifest reading_order route_assertions route_check route_exploration route_walker route_knowledge route_sandbox sample work_inventory "
              "work_search text_metrics visual_brief workspace_check"),
}
DEPENDENCIES = ("charset-normalizer", "filelock", "httpx", "websockets", "pydantic", "Pillow")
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
    paths["scripts/verify_game.py"] = "scripts/verify_game.py"
    result["client/package.json"] = b'{"type":"module"}'
    for leaf in ("scripts/compile-idea.mjs", "src/services/ideaFile.ts", "src/services/ideaSequence.ts",
                 "src/services/gameProposal.ts", "src/services/yarnBridge.ts", "src/services/excerptScene.ts",
                 "src/services/questRules.ts", "src/services/dialogueCues.ts",
                 "src/services/seriesWorld.ts", "src/utils/worldviewMarkdown.ts", "src/utils/worldviewCards.ts",
                 "src/services/characterIdentity.ts", "src/services/arcParser.ts"):
        paths[f"client/{leaf}"] = f"client/{leaf}"
    questions = "client/src/i18n/readingQuestions.json"
    paths[questions] = questions
    for locale in ("zh-CN", "en-US", "ja-JP", "ko-KR"):
        sequence = f"client/src/examples/linked-scenes/{locale}.sequence.json"
        paths[sequence] = sequence
    starts = "client/src/examples/story-starts"
    catalog = f"{starts}/catalog.json"
    paths[catalog] = catalog
    sample_hashes = {}
    if (ROOT / catalog).resolve() != ROOT / catalog:
        raise ValueError("请核对开场样例目录")
    for entry in json.loads((ROOT / catalog).read_text(encoding="utf8"))["entries"]:
        if not re.fullmatch(r"[a-z]{2}-[A-Z]{2}/[a-z0-9-]+\.idea\.json", entry["path"]):
            raise ValueError("无效的开场样例路径")
        path = f"{starts}/{entry['path']}"
        if path in sample_hashes:
            raise ValueError(f"开场样例重复 {path}")
        sample_hashes[path] = entry["sha256"]
        paths[path] = path
    actions = "presenter/Portable/actions.json"
    paths[actions] = actions
    for name in ("bundle.json", "ferry/SparkArc.idea.json", "ferry/last-light.yarn"):
        example_path = f"presenter/Portable/examples/{name}"
        paths[example_path] = example_path
    for example in ("ferry", "clocktown"):
        extras = ("GuildHost.cs", "guild_host.gd", "example-host.json") if example == "clocktown" else ("context.json", "novel.md", "review.json")
        for name in ("story.arc", "routes.json", "actions.json", *extras):
            path = f"presenter/Portable/examples/{example}/{name}"
            paths[path] = path
    kit = "presenter/Portable/kit.json"
    paths[kit] = kit
    for name in json.loads((ROOT / kit).read_text(encoding="utf8")):
        path = "presenter/Portable/" + name
        if not (ROOT / path).resolve().is_relative_to(ROOT / "presenter/Portable"):
            raise ValueError("样例资源路径越界")
        paths[path] = path
    for package, names in MODULES.items():
        for name in names.split():
            path = f"server/{package}/{name}.py"
            paths[path] = path
    # 隔离模式下也只从本仓库加载静态指南清单，避免把未公开草稿一起打包。
    sys.path.insert(0, str(ROOT / "server"))
    try:
        from commands.guides import published_guides
    finally:
        sys.path.pop(0)
    for guide in published_guides():
        path = guide.relative_to(ROOT).as_posix()
        paths[path] = path
    for leaf in ("adaptation.json", "manifest.json", "routes.json", "story.arc", "novel.md", "fog.svg"):
        path = "client/src/examples/fog-harbor/" + leaf
        paths[path] = path
    for name, source in paths.items():
        path = ROOT / source
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"请核对终端构建输入 {source}")
        result[name] = path.read_text(encoding="utf8").encode()
        if source in sample_hashes and hashlib.sha256(result[name]).hexdigest() != sample_hashes[source]:
            raise ValueError(f"请核对开场样例版本 {source}")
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
