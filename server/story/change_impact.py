"""核对正文提案的实际变化，按解析出的选项路径向作者说明影响。"""
import json
import re
from collections import Counter, defaultdict

from core.text_patch import plan_patch
from story.arc_compatibility import editor_projection, inspect_arc
from story.arc_parser import format_speaker_marker, parse_arc
from story.arc_replay import Walker
from story.change_contract import ChangeImpact, DialogueChange, Edit, ProfileDialogueEdit, ReplayEdit, SpeakerEdits
from story.conception import strip_conception_blocks
from story.text_metrics import iter_arc_nodes
from story.outline_parser import OutlineLine, parse_outline_markup


def _outline_lines(source: str) -> dict[int, OutlineLine]:
    scenes = {}
    parse_outline_markup(source, scene_lines=scenes)
    # 兼容旧稿中解析器会归入描述的控制行，避免把指令或分支当作普通叙述。
    return {number: scenes[number] for number, line in enumerate(source.split("\n"), 1)
            if number in scenes and not line.lstrip().startswith(("@", "#", ">", "[", "<", "```", "__CHOICE_", "->"))}


def outline_impact(original: str, candidate: str) -> ChangeImpact:
    before = _outline_lines(original)
    after = _outline_lines(candidate)
    changed = list(_visible_changes(original, candidate))
    scenes = set()
    for number, old, new in changed:
        if number not in before or before[number] != after.get(number) or old == new:
            raise ValueError("大纲提案仅支持场景描述，不能改变标题、标记、引用和跳转")
        scenes.add(before[number])
    if len(scenes) != 1:
        raise ValueError("一次只送审一个场景的描述")
    return ChangeImpact(kind="outline", lines=len(changed), outline_scene=scenes.pop().label)


def find_change_targets(user: str, project: str, path: str, search: str, start: int, *,
                        with_context: bool = False) -> dict:
    """给正文提案提供原文件码点位置，避免混用检索视图中已去掉构思和演出后的坐标。"""
    from story.review_source import read_review_source

    if not search.strip() or "\n" in search or "\r" in search:
        raise ValueError("请输入一行原文")
    target = read_review_source(user, project, path)
    snapshot = target.snapshot
    source = snapshot.content
    scenes = _outline_lines(source) if target.setting == "outline" else None
    visible = strip_conception_blocks(source, preserve_lines=True, strict=True)
    hits = []
    offset = 0
    lines = visible.split("\n")
    for number, (raw, line) in enumerate(zip(source.split("\n"), lines, strict=True), 1):
        if raw == line and (scenes is None or number in scenes):
            pos = line.find(search, max(0, start - offset))
            while pos >= 0:
                if len(hits) == 10:
                    return {"base": snapshot.revision, "hits": hits, "next": offset + pos}
                hits.append({"line": number, "offset": offset + pos,
                             "before": line[max(0, pos - 32):pos], "after": line[pos + len(search):pos + len(search) + 32]})
                if scenes is not None:
                    hits[-1]["outline_scene"] = scenes[number].label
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


def _dialogues(nodes):
    for kind, node, choices in iter_arc_nodes(nodes):
        if kind == "dialogue":
            yield node, choices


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


def _arc_signature(scenes):
    # 只归一化场景字段的顺序，保留节点内动作的派发顺序和元数据值类型。
    return json.dumps([dict(sorted(scene.items())) for scene in scenes], ensure_ascii=False, allow_nan=False)


def _patch_dialogues(source, counts, changes):
    positions = _dialogue_offsets(source, {text for text, _, _ in changes})
    if any(len(positions[text]) != counts[text] for text, _, _ in changes):
        raise ValueError("无法唯一定位台词")
    return plan_patch(source, [(a, b) for a, b, _ in changes],
                      offsets=[positions[a][ordinal] for a, _, ordinal in changes]).content


def preserve_dialogue_layout(source: str, edited: str) -> str:
    """仅当逐句回填能完整重建编辑器提交的解析树时，沿用原稿排版。"""
    def parse(text):
        return parse_arc(text.replace("\r\n", "\n").replace("\r", "\n"))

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
        if not changes or _arc_signature(before) != _arc_signature(after) or inspect_arc(edited).issue:
            return edited
        result = _patch_dialogues(source, counts, changes)
        if _arc_signature(parse(result)) == _arc_signature(after):
            return result
    except (ValueError, RecursionError):
        pass
    return edited


def _merge_tree(source: str):
    normalized = source.replace("\r\n", "\n").replace("\r", "\n")
    projected, skipped = editor_projection(normalized)
    if inspect_arc(projected).issue:
        raise ValueError("结构异常")
    tree = parse_arc(projected)
    entries = [(scene["scene"], node, path) for scene in tree for node, path in _dialogues(scene["dia"])]
    lines = normalized.split("\n")
    return tree, entries, [lines[issue.line - 1] for issue in skipped]


def merge_dialogues(source: str, base: str, draft: str, decisions: dict | None):
    """以最新原文件为唯一回填目标。预览和提交重新核对三份稿的结构、顺序和每个位置。"""
    current, live, ignored = _merge_tree(source)
    original, old, _ = _merge_tree(base)
    proposed, local, unknown = _merge_tree(draft)
    if unknown or not live or len(live) != len(old) or len(old) != len(local):
        raise ValueError("台词结构不一致")
    # 同一说话人连续台词互换时树形可能完全相同，不能将调序误认为两处独立改写。
    originals = {node["txt"] for _, node, _ in old}
    counts = Counter(node["txt"] for _, node, _ in live)
    seen = Counter()
    rows, changes, required = [], [], set()
    for index, ((scene, node, choices), (_, previous, _), (_, edited, _)) in enumerate(zip(live, old, local, strict=True)):
        text, initial, candidate = node["txt"], previous["txt"], edited["txt"]
        ordinal = seen[text]
        seen[text] += 1
        target = text
        if text != initial or candidate != initial:
            if not all(value and "\n" not in value for value in (text, initial, candidate)):
                raise ValueError("只支持单行台词")
            if any(value != initial and value in originals for value in (text, candidate)):
                raise ValueError("疑似台词调序")
            conflict = text != initial and candidate != initial and text != candidate
            if conflict:
                required.add(str(index))
            if text == initial or (conflict and decisions and decisions.get(str(index)) == "draft"):
                target = candidate
            rows.append(dict(index=index, scene=scene, choices=choices,
                             speaker=format_speaker_marker(node.get("chr"), node.get("speaker") or "")[1:-1],
                             base=initial, current=text, draft=candidate, conflict=conflict))
            if target != text:
                changes.append((text, target, ordinal))
        # 统一台词后比较整棵树，分支、动作、构思等任何其他字段变化都终止合稿。
        node["txt"] = previous["txt"] = edited["txt"] = target
    expected = _arc_signature(current)
    if _arc_signature(original) != expected or _arc_signature(proposed) != expected or not rows:
        raise ValueError("只支持台词变更")
    if decisions is not None and set(decisions) != required:
        raise ValueError("需要逐句核对冲突")
    result = _patch_dialogues(source, counts, changes) if changes else source
    checked, _, preserved = _merge_tree(result)
    if preserved != ignored or _arc_signature(checked) != expected:
        raise ValueError("保留原排版失败")
    return rows, result


def locate_dialogue_edits(source: str, rows: list[ProfileDialogueEdit], *, whole_line: bool) -> list[Edit]:
    """可见正文偏移不直接落盘。先核对路线与说话人，再定位到原稿中的同一句。"""
    parsed = inspect_arc(source)
    if parsed.issue:
        raise ValueError("请先核对剧本结构")
    targets = defaultdict(list)
    for row in rows:
        targets[row.scene_index, row.ordinal].append(row)

    counts = Counter()
    located = []
    for index, scene in enumerate(parsed.scenes):
        for ordinal, (node, choices) in enumerate(_dialogues(scene["dia"])):
            text = node.get("txt") or ""
            occurrence = counts[text]
            counts[text] += 1
            for row in targets.get((index, ordinal), ()):
                speaker = format_speaker_marker(node.get("chr"), node.get("speaker") or "")[1:-1]
                if (scene["scene"] != row.scene or list(choices) != row.choices or speaker != row.speaker
                        or (whole_line and text != row.search)
                        or not text.startswith(row.search, row.offset)):
                    raise ValueError("场景、说话人、选项或对白与当前原稿不一致")
                located.append((row, text, occurrence))
    texts = {text for _, text, _ in located}
    positions = _dialogue_offsets(source, texts)
    if len(located) != len(rows) or any(len(positions[text]) != counts[text] for text in texts):
        raise ValueError("无法唯一定位所选对白")
    return [Edit(search=row.search, replacement=row.replacement, offset=positions[text][occurrence] + row.offset)
            for row, text, occurrence in located]


def speaker_edits(source: str, request: SpeakerEdits) -> list[Edit]:
    """按角色批改要求完整对白，不能通过提供短语绕过整句核对。"""
    if len({(row.scene_index, row.ordinal) for row in request.lines}) != len(request.lines):
        raise ValueError("请勿重复选择同一句")
    rows = [ProfileDialogueEdit(**row.model_dump(), speaker=request.speaker, offset=0) for row in request.lines]
    return locate_dialogue_edits(source, rows, whole_line=True)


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
