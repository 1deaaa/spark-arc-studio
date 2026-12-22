"""核对正文提案的实际变化，按解析出的选项路径向作者说明影响。"""
from story.arc_compatibility import inspect_arc
from story.arc_replay import Walker
from story.change_contract import ChangeImpact, DialogueChange, Edit, ReplayEdit
from story.conception import strip_conception_blocks


def find_change_targets(user: str, project: str, path: str, search: str, start: int) -> dict:
    """给正文提案提供原文件码点位置，避免混用检索视图中已去掉构思和演出后的坐标。"""
    from core.text_revision import read_text_snapshot
    from story.file_naming import resolve_manuscript

    if not search.strip() or "\n" in search or "\r" in search:
        raise ValueError("请输入一行原文")
    snapshot = read_text_snapshot(resolve_manuscript(user, project, path))
    source = snapshot.content
    visible = strip_conception_blocks(source, preserve_lines=True, strict=True)
    hits = []
    offset = 0
    for number, (raw, line) in enumerate(zip(source.split("\n"), visible.split("\n"), strict=True), 1):
        if raw == line:
            pos = line.find(search, max(0, start - offset))
            while pos >= 0:
                if len(hits) == 10:
                    return {"base": snapshot.revision, "hits": hits, "next": offset + pos}
                hits.append({"line": number, "offset": offset + pos,
                             "before": line[max(0, pos - 32):pos], "after": line[pos + len(search):pos + len(search) + 32]})
                pos = line.find(search, pos + 1)
        offset += len(raw) + 1
    return {"base": snapshot.revision, "hits": hits, "next": None}


def _visible_changes(original: str, candidate: str):
    visible = strip_conception_blocks(original, preserve_lines=True, strict=True).split("\n")
    updated = strip_conception_blocks(candidate, preserve_lines=True, strict=True).split("\n")
    for number, (old, new) in enumerate(zip(original.split("\n"), candidate.split("\n"), strict=True), 1):
        if old != new:
            if old != visible[number - 1] or new != updated[number - 1]:
                raise ValueError("请在编辑器中单独修改构思")
            yield number, old.strip(), new.strip()


def _dialogues(nodes, choices=()):
    for node in nodes:
        yield node, choices
        for option in node.get("opt", []):
            yield from _dialogues(option["dia"], (*choices, option["optn"]))


def replay_edit(source: str, request: ReplayEdit) -> Edit:
    """用实际路线定位解析节点，再按正文顺序核对同句的出现次数。"""
    parsed = inspect_arc(source)
    if parsed.issue:
        raise ValueError("请先核对剧本结构")
    walker = Walker(parsed.scenes)
    for step in request.steps:
        walker.advance(step)
    if (not walker.node or list(walker.address()) != request.address
            or walker.node.get("txt") != request.search):
        raise ValueError("回放位置与原句不一致")

    matching = [node for scene in parsed.scenes for node, _ in _dialogues(scene["dia"])
                if node.get("txt") == request.search]
    ordinal = next(i for i, node in enumerate(matching) if node is walker.node)
    visible = strip_conception_blocks(source, preserve_lines=True, strict=True)
    offsets = []
    offset = 0
    for raw, line in zip(source.split("\n"), visible.split("\n"), strict=True):
        if raw == line and line.strip() == request.search:
            offsets.append(offset + line.index(request.search))
        offset += len(raw) + 1
    if len(offsets) != len(matching):
        raise ValueError("无法唯一定位对应的原句")
    return Edit(search=request.search, replacement=request.replacement, offset=offsets[ordinal])


def check_impact(path: str, original: str, candidate: str, *, replay: ReplayEdit | None = None) -> ChangeImpact:
    changed = list(_visible_changes(original, candidate))
    if not changed:
        raise ValueError("提案未改变正文")
    if not path.lower().endswith(".arc"):
        return ChangeImpact(kind="novel", lines=len(changed))

    for _, old, new in changed:
        if any(line.startswith(("@", "[", "#", "__CHOICE_")) or "<" in line or not line for line in (old, new)):
            raise ValueError("不得变更受保护的演出、标记或分支")
    before, after = inspect_arc(original), inspect_arc(candidate)
    if before.issue or after.issue:
        raise ValueError("剧本含无法无损修改的结构，请先核对原稿与提案")

    if replay:
        walker = Walker(after.scenes)
        for step in replay.steps:
            walker.advance(step)
        if (not walker.node or list(walker.address()) != replay.address
                or walker.node.get("txt") != replay.replacement):
            raise ValueError("候选稿回放未抵达指定改句")

    report = ChangeImpact(kind="arc", lines=len(changed))
    pending = iter(changed)
    for scene, revised in zip(before.scenes, after.scenes, strict=True):
        pairs = zip(_dialogues(scene["dia"]), _dialogues(revised["dia"]), strict=True)
        for (node, choices), (other, _) in pairs:
            report.options += len(node.get("opt", []))
            report.jumps += int(bool(node.get("next")))
            report.actions += len(node.get("act", {}))
            report.visuals += len(node.get("show", {}))
            # 两棵临时解析树只剔除对白本身。动作、效果等字段中同名的 txt 键仍参与比较。
            old, new = node.pop("txt", None), other.pop("txt", None)
            if old != new:
                line = next(pending, None)
                if not line or line[1:] != (old, new):
                    raise ValueError("修改行与解析出的对白不一致")
                report.dialogues.append(DialogueChange(line=line[0], scene=scene["scene"], choices=list(choices)))
    if next(pending, None) or before.scenes != after.scenes:
        raise ValueError("只允许修改对白，须保留场景、选项、演出和行为")
    return report
