"""核对正文提案的实际变化，按解析出的选项路径向作者说明影响。"""
from story.arc_compatibility import inspect_arc
from story.change_contract import ChangeImpact, DialogueChange
from story.conception import strip_conception_blocks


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


def check_impact(path: str, original: str, candidate: str) -> ChangeImpact:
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
