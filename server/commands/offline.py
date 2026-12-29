"""终端专用样本读取，服务端不接收本地路径。"""
import json
import re
from pathlib import Path

from pydantic import TypeAdapter

from story.route_check import Route, Scenario, check_route
from .catalog import (
    GAME_BATCH, GAME_PROPOSAL, GAME_ARRIVALS, GAME_BOOKMARK, GAME_REPRODUCE, GAME_BUNDLE, GAME_HANDOFF, GAME_FEEDBACK, GAME_INIT, GAME_REPORT, GAME_SYNC, IDEA_BUILD, YARN_BUILD, INSTALL,
    ADAPTATION, SERIES_COMPARE, SeriesReport, BENCH, CHECK_ROUTE, MANUSCRIPT, VERIFY_ARCHIVE, CHECK_SPRITES, SpriteCheckInput, SpriteCheckReport, SpriteCheckRow, RECEIVE_ART, GUIDE, AGENT_PROBE, AGENT_LINE, AGENT_THREAD, AGENT_LINK, GAME_BUILD, GAME_CHECK,
    CheckRouteInput, ManuscriptInput, TRANSLATIONS, CAPTIONS, CAPTION_CARRY, RECORDING_GUIDE, VOICE_BIND, VOICE_CHECK, VOICE_STAGE, REVIEW_CARD, ReadingCardInput, ReadingQuestions,
)
from .guides import read_guide
from .bench import run_bench
from .game_delivery import build_game, build_idea, reproduce_trial, bundle_game, check_game, check_batch, handoff_game, init_game, report_game


def read_json_file(name: str, limit: int):
    with Path(name).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("输入文件过大")
    return json.loads(raw.decode("utf-8-sig"))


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


def check_sprites(args: SpriteCheckInput) -> SpriteCheckReport:
    from story.presentation_manifest import MAX_IMAGE_BYTES, PresentationAssetError, verify_sprite_png

    if sum(bool(value) for value in (args.package, args.roles, args.files)) > 1:
        raise ValueError("请只选 --files、--package 或 --roles 中的一种核对方式")
    requested = None
    if args.files:
        requested = args.files.split(",")
        if (len(requested) > 16 or len(set(requested)) != len(requested)
                or not all(re.fullmatch(r"sprite-([0-9]{1,20}|s[a-f0-9]{12})-0[1-4]\.png", name)
                           for name in requested)):
            raise ValueError("请提供最多 16 个不重复的委托文件名")
    if args.package:
        from story.art_package import receive_art_package

        requested = receive_art_package(args.package, None).brief.outputFiles
        if not requested:
            raise ValueError("绘图包没有候选清单，请改用 --roles 核对角色")
    root = Path(args.directory)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("需要本地候选目录")
    paths = []
    for path in root.iterdir():
        if path.name.lower().startswith("sprite-"):
            paths.append(path)
            if len(paths) > 16:
                raise ValueError("每批最多 16 张")
    expected = list(dict.fromkeys(args.roles.split(","))) if args.roles else []
    if requested:
        expected = list(dict.fromkeys(name.split("-")[1] for name in requested))
    rows = []
    for path in sorted(paths):
        row = SpriteCheckRow(file=path.name)
        rows.append(row)
        match = re.fullmatch(r"sprite-([0-9]{1,20}|s[a-f0-9]{12})-[0-9]+\.png", path.name, re.IGNORECASE | re.ASCII)
        if not match:
            row.error = "请按 sprite-角色编号-候选号.png 命名"
            continue
        row.character = match[1].lower()
        if requested and row.file not in requested:
            row.error = "不在本次补画清单中"
            continue
        if expected and row.character not in expected:
            row.error = "不在委托的角色中"
            continue
        try:
            if path.is_symlink() or not path.is_file():
                raise PresentationAssetError("需要普通文件")
            with path.open("rb") as source:
                row.width, row.height = verify_sprite_png(source.read(MAX_IMAGE_BYTES + 1))
        except PresentationAssetError as exc:
            row.error = str(exc)
        except OSError:
            row.error = "文件无法读取"
    found = {row.character for row in rows if not row.error}
    missing = [role for role in expected if role not in found]
    valid = {row.file for row in rows if not row.error}
    gaps = [name for name in requested if name not in valid] if requested else None
    return SpriteCheckReport(candidates=rows, missing=missing, missing_files=gaps,
                             ready=bool(valid) and not missing and not gaps and len(valid) == len(rows))


def execute_local(command, args):
    if command == AGENT_LINK:
        from .line_link import connect

        report = connect(args)
        return report.model_dump(), 0 if report.status == "closed" else 5
    if command in (AGENT_LINE, AGENT_THREAD):
        from .acp import rewrite_line

        report = rewrite_line(args)
        return report.model_dump(), 0 if report.status in ("preview", "completed") else 5
    if command == AGENT_PROBE:
        from .acp import probe

        report = probe(args.host)
        return report.model_dump(), 0 if report.status == "ready" else 5
    if command == CHECK_SPRITES:
        result = check_sprites(args)
        return result.model_dump(), 0 if result.ready else 5
    if command == RECEIVE_ART:
        from story.art_package import receive_art_package

        return receive_art_package(args.file, args.output).model_dump(), 0
    if command == GAME_PROPOSAL:
        from .game_delivery import check_proposal

        return check_proposal(args).model_dump(), 0
    if command == GAME_ARRIVALS:
        from .game_delivery import locate_arrivals

        result = locate_arrivals(args)
        return result.model_dump(), 5 if result.invalid_routes else 0
    if command == GAME_BOOKMARK:
        from .game_delivery import verify_bookmark

        result = verify_bookmark(args)
        return result.model_dump(), 0 if result.status == "verified" else 5
    if command == VOICE_STAGE:
        from .game_delivery import stage_voices

        return stage_voices(args).model_dump(), 0
    if command == CAPTION_CARRY:
        from .game_delivery import carry_captions

        report = carry_captions(args)
        return report.model_dump(), 5 if report.review else 0
    if command == CAPTIONS:
        from story.game_voice import check_captions
        from .game_delivery import read_story_package

        return check_captions(read_story_package(args.package), args.input).model_dump(), 0
    if command == VOICE_CHECK:
        from .game_delivery import check_voices

        report = check_voices(args)
        return report.model_dump(mode="json"), 0 if report.complete else 5
    if command == VOICE_BIND:
        from story.game_voice import bind_voices

        return bind_voices(args.input).model_dump(mode="json"), 0
    if command == TRANSLATIONS:
        from story.dialogue_cues import TranslationSheet, check_translations

        template = TranslationSheet.model_validate(read_json_file(args.template, command.input_limit))
        report = check_translations(template, args.input)
        return report.model_dump(), 0 if report.valid else 5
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
    writers = {IDEA_BUILD: build_idea, GAME_HANDOFF: handoff_game, GAME_REPRODUCE: reproduce_trial}
    if command in writers:
        report = writers[command](args)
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
    if command == SERIES_COMPARE:
        from .studio import compile_studio

        snapshots = {name: read_json_file(path, command.input_limit) for name, path in args.model_dump().items()}
        report = SeriesReport.model_validate(compile_studio(json.dumps(snapshots).encode(), mode="series"))
        return report.model_dump(), 0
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
