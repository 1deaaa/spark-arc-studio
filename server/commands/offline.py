"""终端专用样本读取，服务端不接收本地路径。"""
import json
from pathlib import Path

from pydantic import TypeAdapter

from story.route_check import Route, Scenario, check_route
from .catalog import (
    ADAPTATION, BENCH, CHECK_ROUTE, MANUSCRIPT, VERIFY_ARCHIVE, GUIDE, GAME_BUILD, GAME_CHECK,
    CheckRouteInput, ManuscriptInput, GameInput, GameCheckInput,
)
from .guides import read_guide
from .bench import run_bench


def run_route(args: CheckRouteInput):
    root = Path(args.bundle).resolve(strict=True)

    def read(name: str) -> str:
        path = (root / name).resolve(strict=True)
        if path.parent != root or not path.is_file() or path.stat().st_size > 4_194_304:
            raise ValueError("样例文件无效")
        return path.read_text(encoding="utf-8-sig")

    manifest = Scenario.model_validate_json(read("manifest.json"))
    routes = TypeAdapter(list[Route]).validate_python(json.loads(read("routes.json")))
    selected = [route for route in routes if route.id == args.route]
    if len(selected) != 1:
        raise ValueError("路线缺失或重复")
    return check_route(read("story.arc"), manifest, selected[0], revision=args.revision, variant=args.variant)


def run_manuscript(args: ManuscriptInput):
    from story.manuscript import Layout, MAX_BYTES, plan

    def numbers(value):
        return None if value is None else [int(item) for item in value.split(",")]

    path = Path(args.file)
    if not path.is_file():
        raise ValueError("无效文件")
    with path.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    layout = Layout(encoding=args.encoding, starts=numbers(args.starts), order=numbers(args.order))
    return plan(raw, path.suffix.lower(), layout)[0]


def _read_game_source(path: Path) -> str:
    from story.game_package import PackageError

    if not path.is_file() or path.suffix.lower() != ".arc":
        raise PackageError("输入应为 ARC 稿件")
    with path.open("rb") as handle:
        raw = handle.read(4_194_305)
    if len(raw) > 4_194_304:
        raise PackageError("单个剧情包的输入上限为 4 MiB")
    return raw.decode("utf-8-sig")


def build_game(args: GameInput):
    from core.text_revision import commit_text, RevisionConflict
    from story.game_package import compile_package, PackageError

    path, output = Path(args.file), Path(args.output)
    if output.suffix.lower() != ".json":
        raise PackageError("输入应为 ARC，输出应为 JSON")
    if output.exists() or output.is_symlink():
        raise PackageError("输出已存在，请指定新文件")
    package, receipt = compile_package(_read_game_source(path))
    try:
        commit_text(str(output), package.model_dump_json(indent=2) + "\n", expected="")
    except RevisionConflict as exc:
        raise PackageError("输出已存在，请指定新文件") from exc
    return receipt


def check_game(args: GameCheckInput):
    from story.arc_recut import CutReport
    from story.game_check import GameRoutes, Manifest, Save, inspect_package
    from story.game_package import GamePackage, PackageError

    def read(name, model):
        path = Path(name)
        if not path.is_file():
            raise PackageError("未找到交付文件")
        with path.open("rb") as handle:
            raw = handle.read(64 * 1024 * 1024 + 1)
        if len(raw) > 64 * 1024 * 1024:
            raise PackageError("单个交付文件上限为 64 MiB")
        try:
            data = json.loads(raw.decode("utf-8-sig"))
            item = model.model_validate(data)
            if model is GamePackage and item.model_dump() != data:
                raise PackageError("剧情包缺少运行时字段")
            return item
        except ValueError as exc:
            raise PackageError(f"{model.__name__} 文件格式错误或字段缺失") from exc

    return inspect_package(read(args.package, GamePackage), read(args.manifest, Manifest),
                           read(args.save, Save) if args.save else None,
                           read(args.routes, GameRoutes) if args.routes else None,
                           source=_read_game_source(Path(args.source)) if args.source else None,
                           origins=read(args.origins, CutReport) if args.origins else None)


def execute_local(command, args):
    if command == VERIFY_ARCHIVE:
        from story.novel_archive import verify_archive

        path = Path(args.file)
        if not path.is_file():
            raise ValueError("未找到小说存档")
        with path.open("rb") as stream:
            return verify_archive(stream).model_dump(), 0
    if command == ADAPTATION:
        from story.adaptation import compare_adaptation
        report = compare_adaptation(args.input)
        return report.model_dump(), 5 if report.needs_review else 0
    if command == GUIDE:
        return read_guide(args.topic), 0
    report = {CHECK_ROUTE: run_route, MANUSCRIPT: run_manuscript, BENCH: run_bench, GAME_BUILD: build_game,
              GAME_CHECK: check_game}[command](args)
    failed = False
    if command == CHECK_ROUTE:
        failed = bool(report.errors) or any(f.result != "valid" for f in report.findings)
    elif command == GAME_CHECK:
        failed = bool(report.issues)
    elif command == BENCH:
        failed = any(not case.passed for case in report.cases)
    return report.model_dump(), 5 if failed else 0
