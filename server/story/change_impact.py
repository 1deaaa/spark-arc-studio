"""核对正文提案的实际变化，按解析出的选项路径向作者说明影响。"""
import json
import re
from collections import Counter, defaultdict

from core.text_patch import plan_patch
from story.arc_compatibility import inspect_arc
from story.arc_parser import format_speaker_marker, parse_arc
from story.arc_replay import Walker
from story.change_contract import ChangeImpact, DialogueChange, Edit, ReplayEdit, SpeakerEdits
from story.conception import strip_conception_blocks


def find_change_targets(user: str, project: str, path: str, search: str, start: int, *,
                        with_context: bool = False) -> dict:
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
    lines = visible.split("\n")
    for number, (raw, line) in enumerate(zip(source.split("\n"), lines, strict=True), 1):
        if raw == line:
            pos = line.find(search, max(0, start - offset))
            while pos >= 0:
                if len(hits) == 10:
                    return {"base": snapshot.revision, "hits": hits, "next": offset + pos}
                hits.append({"line": number, "offset": offset + pos,
                             "before": line[max(0, pos - 32):pos], "after": line[pos + len(search):pos + len(search) + 32]})
                if with_context:
                    hits[-1]["previous"] = lines[number - 2][-64:] if number > 1 else ""
                    hits[-1]["following"] = lines[number][:64] if number < len(lines) else ""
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


def _dialogue_offsets(source: str, texts: set[str]):
    """按正文行找出所有候选位置。保留原始换行宽度，构思中的同句不占序号。"""
    normalized = source.replace("\r\n", "\n").replace("\r", "\n")
    visible = strip_conception_blocks(normalized, preserve_lines=True, strict=True).split("\n")
    offsets = defaultdict(list)
    for match, shown in zip(re.finditer(r"([^\r\n]*)(?:\r\n?|\n|$)", source), visible):
        line = match[1]
        text = line.strip()
        if line == shown and text and text in texts:
            offsets[text].append(match.start() + line.index(text))
    return offsets


def preserve_dialogue_layout(source: str, edited: str) -> str:
    """仅当逐句回填能完整重建编辑器提交的解析树时，沿用原稿排版。"""
    def parse(text):
        return parse_arc(text.replace("\r\n", "\n").replace("\r", "\n"))

    def signature(scenes):
        # 只归一化场景字段的顺序，保留节点内动作的派发顺序和元数据值类型。
        return json.dumps([dict(sorted(scene.items())) for scene in scenes], ensure_ascii=False, allow_nan=False)

    try:
        before, after = parse(source), parse(edited)
        old = [node for scene in before for node, _ in _dialogues(scene["dia"])]
        new = [node for scene in after for node, _ in _dialogues(scene["dia"])]
        if len(old) != len(new):
            return edited
        counts = Counter(node.get("txt") for node in old)
        changes = []
        seen = Counter()
        for left, right in zip(old, new):
            text, replacement = left.get("txt"), right.get("txt")
            if text != replacement:
                if not text or not replacement or "\n" in text or "\n" in replacement:
                    return edited
                changes.append((text, replacement, seen[text]))
                left["txt"] = replacement
            seen[text] += 1
        if not changes or signature(before) != signature(after) or inspect_arc(edited).issue:
            return edited
        texts = {text for text, _, _ in changes}
        positions = _dialogue_offsets(source, texts)
        if any(len(positions[text]) != counts[text] for text in texts):
            return edited
        result = plan_patch(source, [(a, b) for a, b, _ in changes],
                            offsets=[positions[a][ordinal] for a, _, ordinal in changes])
        if signature(parse(result.content)) == signature(after):
            return result.content
    except (ValueError, RecursionError):
        pass
    return edited


def speaker_edits(source: str, request: SpeakerEdits) -> list[Edit]:
    """按场景内的对白顺序核对选择，再用全稿同文序号定位，避免误改旁人或分支中的同句。"""
    parsed = inspect_arc(source)
    if parsed.issue:
        raise ValueError("请先核对剧本结构")
    selected = {(row.scene_index, row.ordinal): row for row in request.lines}
    if len(selected) != len(request.lines):
        raise ValueError("请勿重复选择同一句")
    texts = {row.search for row in request.lines}
    positions = _dialogue_offsets(source, texts)
    counts = Counter()
    edits = []
    for index, scene in enumerate(parsed.scenes):
        for ordinal, (node, choices) in enumerate(_dialogues(scene["dia"])):
            text = node.get("txt")
            occurrence = counts[text]
            counts[text] += 1
            row = selected.get((index, ordinal))
            if not row:
                continue
            speaker = format_speaker_marker(node.get("chr"), node.get("speaker") or "")[1:-1]
            if (scene["scene"] != row.scene or speaker != request.speaker or list(choices) != row.choices
                    or text != row.search or occurrence >= len(positions[text])):
                raise ValueError("场景、说话人、选项或对白与当前原稿不一致")
            edits.append(Edit(search=text, replacement=row.replacement, offset=positions[text][occurrence]))
    if len(edits) != len(selected) or any(len(positions[text]) != counts[text] for text in texts):
        raise ValueError("无法唯一定位所选对白")
    return edits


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
    offsets = _dialogue_offsets(source, {request.search})[request.search]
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
