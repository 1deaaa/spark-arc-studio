"""人工回放、自动探索、改动分析共用的 ARC 结构游标。"""
from collections import defaultdict

from story.route_sandbox import Frame, Sandbox


class ReplayError(ValueError):
    """结构回放中断，调用方决定如何展示。"""


class Walker:
    """每层记录对话序号和进入该层的选项序号，离开子层后恢复父层。"""

    def __init__(self, scenes: list[dict], entry: str = ""):
        self.scenes = scenes
        self.targets = defaultdict(list)
        for i, scene in enumerate(scenes):
            self.targets[scene["scene"]].append(i)
        self.entered = []
        self.stack = []
        self._enter(self._resolve(entry) if entry else 0)
        self._locate()

    def _resolve(self, name: str) -> int:
        matches = self.targets[name]
        if len(matches) != 1:
            raise ReplayError(("ambiguous_target:" if matches else "missing_target:") + name)
        return matches[0]

    def _enter(self, index: int):
        self.scene = index
        self.stack.clear()
        if index < len(self.scenes):
            if len(self.entered) >= 16384:
                raise ReplayError("step_limit")
            scene = self.scenes[index]
            self.entered.append(scene["scene"])
            self.stack.append((scene["dia"], 0, None))

    def _locate(self):
        self.node = None
        while self.stack:
            lines, index, _ = self.stack[-1]
            if index < len(lines):
                self.node = lines[index]
                return
            self.stack.pop()
            if self.stack:
                self._increment()
            else:
                self._enter(self.scene + 1)

    def _increment(self):
        lines, index, via = self.stack[-1]
        self.stack[-1] = (lines, index + 1, via)

    def advance(self, choice: int | None):
        if self.node is None:
            raise ReplayError("past_end")
        options = self.node.get("opt") or []
        if options:
            if choice is None or not 0 <= choice < len(options):
                raise ReplayError("invalid_choice")
            self.stack.append((options[choice]["dia"], 0, choice))
        elif choice is not None:
            raise ReplayError("unexpected_choice")
        elif self.node.get("next"):
            self._enter(self._resolve(self.node["next"]))
        else:
            self._increment()
        self._locate()

    def address(self):
        return (self.scene, *(value for _, index, via in self.stack for value in (via, index) if value is not None))

    def transition(self, choice: int | None, sandbox: Sandbox | None, frame: Frame | None) -> bool:
        """同名场景再次进入也要先结算离场效果。"""
        scene = self.scenes[self.scene]
        previous = len(self.entered)
        self.advance(choice)
        entering = self.node is None or previous != len(self.entered)
        if entering and sandbox and frame:
            sandbox.leave(scene, frame)
        return entering
