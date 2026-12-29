"""终端专用样本读取，服务端不接收本地路径。"""
import json
from pathlib import Path

from pydantic import TypeAdapter

from story.route_check import Route, Scenario, check_route
from .catalog import (
    GAME_BATCH, GAME_BOOKMARK, GAME_BUNDLE, GAME_HANDOFF, GAME_FEEDBACK, GAME_INIT, GAME_REPORT, GAME_SYNC, IDEA_BUILD, YARN_BUILD, INSTALL,
    ADAPTATION, BENCH, CHECK_ROUTE, MANUSCRIPT, VERIFY_ARCHIVE, RECEIVE_ART, GUIDE, GAME_BUILD, GAME_CHECK,
    CheckRouteInput, ManuscriptInput, RECORDING_GUIDE, REVIEW_CARD, ReadingCardInput, ReadingQuestions,
)
from .guides import read_guide
from .bench import run_bench
from .game_delivery import build_game, build_idea, bundle_game, check_game, check_batch, handoff_game, init_game, report_game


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


def read_questions(args: ReadingCardInput) -> ReadingQuestions:
    # 只用随包发布的固定问句。审稿笺不能提供路径、模板正文或授权。
    path = Path(__file__).resolve().parents[2] / "client/src/i18n/readingQuestions.json"
    catalog = json.loads(path.read_text(encoding="utf8"))
    chosen = set(args.input.questions)
    table = catalog["questions"]
    if (args.input.format != catalog["format"] or len(chosen) != len(args.input.questions)
            or not chosen.issubset(table)):
        raise ValueError("请检查审稿笺版本和问题编号")
    return ReadingQuestions(
        questions={key: row[args.language] for key, row in table.items() if key in chosen},
        evidence=catalog["evidence"][args.language],
    )


def execute_local(command, args):
    if command == RECEIVE_ART:
        from story.art_package import receive_art_package

        return receive_art_package(args.file, args.output).model_dump(), 0
    if command == GAME_BOOKMARK:
        from .game_delivery import verify_bookmark

        result = verify_bookmark(args)
        return result.model_dump(), 0 if result.status == "verified" else 5
    if command == RECORDING_GUIDE:
        from story.recording_guide import guide_from_sheets

        sheets = args.input if isinstance(args.input, list) else [args.input]
        return guide_from_sheets(args, sheets).model_dump(mode="json"), 0
    if command == REVIEW_CARD:
        return read_questions(args).model_dump(), 0
    if command == GAME_FEEDBACK:
        from .game_delivery import review_feedback

        return review_feedback(args).model_dump(), 0
    if command == YARN_BUILD:
        from .game_delivery import build_yarn

        report = build_yarn(args)
        return report.model_dump(), 5 if not report.delivery or report.delivery.check.issues else 0
    if command in {IDEA_BUILD, GAME_HANDOFF}:
        report = build_idea(args) if command == IDEA_BUILD else handoff_game(args)
        return report.model_dump(), 5 if report.check.issues else 0
    if command == GAME_SYNC:
        from .game_sync import sync_game

        report = sync_game(args)
        return report.model_dump(), 0 if report.status in {"preview", "current", "applied"} else 5
    if command == INSTALL:
        from .skill_install import install_skills

        report = install_skills(args.directory, args.host, args.apply)
        failed = any(file.state in {"conflict", "failed"} for file in report.files)
        return report.model_dump(), 5 if failed else 0
    if command == GAME_REPORT:
        return report_game(args).model_dump(), 0
    if command in {GAME_BATCH, GAME_BUNDLE}:
        report = check_batch(args) if command == GAME_BATCH else bundle_game(args)
        return report.model_dump(), 5 if report.failed else 0
    if command == GAME_INIT:
        report = init_game(args)
        return report.model_dump(), 5 if report.check.issues else 0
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
