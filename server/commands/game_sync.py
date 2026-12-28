"""向已有双引擎交付目录复交。只管理编译输入、剧情包、路线和最后提交的基线。"""
import json
from pathlib import Path

from core.manuscript_lock import manuscript_lock
from core.text_revision import RevisionConflict, commit_text, read_text_source
from story.game_bindings import BindingTrace
from story.game_check import GameRoutes, Manifest, SaveReview, inspect_package
from story.game_package import GamePackage, PackageError, cursor_change
from .catalog import GameSyncInput, GameSyncReceipt, HandoffComparison
from .game_delivery import (
    BASELINE, DeliveryBaseline, HandoffOrigin, _compile_sources, _parse_delivery, delivery_files, digest, read_handoff,
    validate_handoff_baseline,
)


def _target(root: Path, name: str) -> Path:
    path = root / name
    if path.resolve() != path or path.is_symlink():
        raise PackageError(f"交付文件不能经由链接访问：{name}")
    if path.exists() and (not path.is_file() or path.stat().st_size > 64 * 1024 * 1024):
        raise PackageError(f"交付目标不是可用的普通文件：{name}")
    return path


def _snapshot(root: Path, name: str) -> tuple[str, str]:
    path = _target(root, name)
    if not path.exists():
        return "", ""
    snapshot, raw = read_text_source(str(path))
    return snapshot.revision, raw


def _commit(root: Path, before: dict[str, tuple[str, str]], files: dict[str, str], result: GameSyncReceipt):
    # 单文件按版本原子提交。只有所有输入和两端产物一致后才能推进基线。
    saved: dict[str, str] = {}
    try:
        for name in result.changed:
            if name == BASELINE:
                continue
            path = _target(root, name)
            saved[name] = commit_text(str(path), files[name], expected=before[name][0]).revision
        for name in files:
            if name != BASELINE and _snapshot(root, name)[0] != saved.get(name, before[name][0]):
                raise RevisionConflict(None)
        name = BASELINE
        commit_text(str(_target(root, name)), files[name], expected=before[name][0])
        result.status = "applied"
    except (RevisionConflict, OSError, ValueError):
        result.status = "rolled_back"
        result.conflicts.append(name)
        for target, version in reversed(saved.items()):
            try:
                commit_text(str(_target(root, target)), before[target][1], expected=version)
            except (RevisionConflict, OSError, ValueError):
                # 失败后他人写入的内容不能被回滚覆盖。
                result.status = "incomplete"
                result.conflicts.append(target)


def _compare(origin: HandoffOrigin | None, local: HandoffOrigin, incoming: HandoffOrigin):
    def differs(left, right):
        return [key for key in HandoffOrigin.model_fields if getattr(left, key) != getattr(right, key)]

    different = differs(local, incoming)
    if not origin:
        return HandoffComparison(state="unbased" if different else "same", different=different)
    local_edits = differs(origin, local)
    # 双方恰好做出同一修改时不产生冲突。整份替换会丢失任何仅在工程侧发生的修改。
    diverged = any(key in local_edits for key in different)
    return HandoffComparison(state="diverged" if diverged else "matched" if different else "same",
                             different=different, local_edits=local_edits, incoming_edits=differs(origin, incoming))


def _prior_trace(before: dict[str, tuple[str, str]], previous: DeliveryBaseline) -> tuple[GamePackage, BindingTrace] | None:
    # 手改过的旧稿不能冒充上次交付。两个引擎共用一份编译结果和验收路线。
    def verified(*names):
        for name in names:
            version, raw = before[name]
            if version and digest(raw) == previous.files[name]:
                return raw
        return None

    actions = verified("source/actions.json")
    story = verified("Godot/story.json", "Unity/Assets/story.json")
    routes = verified("source/routes.json", "Godot/routes.json", "Unity/Assets/routes.json")
    if not (actions and story and routes):
        return None
    trace = BindingTrace()
    package = _parse_delivery(story, GamePackage)
    report = inspect_package(package, _parse_delivery(actions, Manifest),
                             None, _parse_delivery(routes, GameRoutes), trace=trace)
    return (package, trace) if report.revision == previous.revision and not report.issues else None


def _sync(root: Path, args: GameSyncInput) -> GameSyncReceipt:
    version, manifest = _snapshot(root, BASELINE)
    previous = DeliveryBaseline.model_validate_json(manifest) if version else None
    if not previous and (args.source or args.handoff):
        raise PackageError("旧交付没有基线，先仅用 --directory 预览并核对原稿与两端资源")
    source = Path(args.source) if args.source else root / "source"
    if not args.source:
        for name in ("story.arc", "routes.json", "actions.json"):
            _target(root, f"source/{name}")
    # 版本与正文来自同一份快照，不能在检查和提交之间重新读取交接单。
    brief = read_handoff(args.handoff) if args.handoff else None
    if brief is not None and "reader_review" in brief:
        raise PackageError("读者复测单只包含待验路线，请用 game init 在独立目录试演，不能覆盖现有工程")
    trace = BindingTrace()
    package, receipt, check, sources, intent = _compile_sources(source, source / "actions.json", brief, trace=trace)
    result = GameSyncReceipt(status="invalid", package=receipt, check=check)

    intent_digest = previous.intent if previous and not args.handoff else digest(intent)
    files, updated = delivery_files(package, receipt, sources, intent_digest)
    if previous:
        if previous.files.keys() != updated.files.keys():
            raise PackageError("交付基线的文件范围不匹配，请核对原始交付目录")
        result.previous_revision = previous.revision
        result.intent_changed = previous.intent != updated.intent
        result.routes_added = sorted(updated.routes.keys() - previous.routes.keys())
        result.routes_removed = sorted(previous.routes.keys() - updated.routes.keys())
        result.routes_changed = sorted(key for key in previous.routes.keys() & updated.routes.keys()
                                       if previous.routes[key] != updated.routes[key])
        result.actions_added = sorted(set(updated.actions) - set(previous.actions))
        result.actions_removed = sorted(set(previous.actions) - set(updated.actions))

    before = {BASELINE: (version, manifest)}
    for name in updated.files:
        revision, raw = before[name] = _snapshot(root, name)
        if revision and raw == files[name]:
            continue
        # 本地稿件或游戏资源可能被独立修改。即使下一版不改该文件也不能把分歧当作同步成功。
        if not revision or not previous or digest(raw) != previous.files[name]:
            result.conflicts.append(name)
        else:
            result.changed.append(name)
    if result.changed or result.conflicts or check.issues:
        prior = _prior_trace(before, previous) if previous else None
        check.bindings = trace.review(prior[1] if prior else None)
        if prior and not check.issues:
            old = prior[0]
            check.save_review = SaveReview(previous_revision=old.revision, change=cursor_change(old, package),
                                           recommendation="compare")
    if check.issues:
        return result
    if result.conflicts:
        result.status = "conflict"
        return result
    origin = None
    if brief is not None:
        arc = sources["source/story.arc"]
        routes = json.loads(sources["source/routes.json"])
        validate_handoff_baseline(brief, arc, routes, intent)
        if "origin" in brief:
            try:
                origin = HandoffOrigin.model_validate(brief["origin"])
            except ValueError as exc:
                raise PackageError("交接单来源版本无效，请重新导出") from exc
        local = HandoffOrigin.from_content(before["source/story.arc"][1],
                                           json.loads(before["source/routes.json"][1]), previous.intent)
        incoming = HandoffOrigin.from_content(arc, routes, intent_digest)
        result.comparison = _compare(origin, local, incoming)
        if result.comparison.state in ("unbased", "diverged") and not args.resolve:
            result.conflicts.append("handoff." + result.comparison.state)
            result.status = "conflict"
            return result
    if not version or manifest != files[BASELINE]:
        result.changed.append(BASELINE)
    if not result.changed:
        result.status = "current"
        return result
    basis = [str(root), {k: v[0] for k, v in before.items()}, files[BASELINE]]
    if brief is not None:
        basis.extend([origin.model_dump() if origin else None, args.resolve])
    result.plan = digest(json.dumps(basis, sort_keys=True, ensure_ascii=False))
    if not args.apply:
        result.status = "preview"
    elif args.plan != result.plan:
        result.status = "stale"
    else:
        _commit(root, before, files, result)
    return result


def sync_game(args: GameSyncInput) -> GameSyncReceipt:
    if args.resolve and not args.handoff:
        raise PackageError("--resolve 仅用于核对交接单分叉")
    if args.source and args.handoff:
        raise PackageError("请选择剧情目录或交接单中的一种")
    if args.apply != bool(args.plan):
        raise PackageError("先预览，再同时指定 --apply 与 --plan")
    root = Path(args.directory).resolve(strict=True)
    if not root.is_dir():
        raise PackageError("请指定已有的交付目录")
    if not args.apply:
        return _sync(root, args)
    with manuscript_lock(str(root / BASELINE), "runtime"):
        return _sync(root, args)
