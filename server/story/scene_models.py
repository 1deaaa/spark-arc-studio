
import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

LEGACY_SCENE_KEYS = {"guide", "intro", "scene", "dia", "button_text", "buttonText", "btn", "conditions", "cond", "effects", "trigger_event", "priority", "once_key", "hiden", "hidden"}
LEGACY_DIALOG_KEYS = {"id", "chr", "speaker", "txt", "opt", "act", "next", "presentation", "show"}
LEGACY_OPTION_KEYS = {"optn", "dia"}


def _deepcopy(value: Any) -> Any:
    return copy.deepcopy(value)


def _strip_private_fields(payload: Any) -> Any:
    if isinstance(payload, dict):
        for key in list(payload.keys()):
            if isinstance(key, str) and key.startswith("__"):
                del payload[key]
            else:
                _strip_private_fields(payload[key])
    elif isinstance(payload, list):
        for item in payload:
            _strip_private_fields(item)
    return payload


@dataclass
class DialogueOption:
    name: str
    dialogues: List["DialogueNode"] = field(default_factory=list)

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "DialogueOption":
        opt_name = str(payload.get("optn", ""))
        raw_dialogues = payload.get("dia") or []
        dialogues = [DialogueNode.from_dict(d) for d in raw_dialogues if isinstance(d, dict)]
        return cls(name=opt_name, dialogues=dialogues)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "optn": self.name,
            "dia": [dialogue.to_dict() for dialogue in self.dialogues],
        }


@dataclass
class DialogueNode:
    identifier: int
    character: int | str
    text: str
    speaker: Optional[str] = None
    options: List[DialogueOption] = field(default_factory=list)
    act: Optional[Dict[str, Any]] = None
    presentation: Optional[Dict[str, Any]] = None
    next_scene: Optional[str] = None

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "DialogueNode":
        identifier = int(payload.get("id", 0) or 0)
        raw_character = payload.get("chr", payload.get("speaker", -1))
        try:
            character: int | str = int(raw_character)
        except (TypeError, ValueError):
            character = str(raw_character or "").strip() or -1
        raw_speaker = payload.get("speaker")
        speaker = str(raw_speaker or "").strip()
        if not speaker and isinstance(character, str):
            speaker = character
        text = str(payload.get("txt", ""))
        options_payload = payload.get("opt") or []
        options = [DialogueOption.from_dict(opt) for opt in options_payload if isinstance(opt, dict)]
        act_payload = payload.get("act") if isinstance(payload.get("act"), dict) else None
        raw_show = payload.get("show") if isinstance(payload.get("show"), dict) else payload.get("presentation")
        presentation_payload = raw_show if isinstance(raw_show, dict) else None
        next_scene = payload.get("next")
        return cls(
            identifier=identifier,
            character=character,
            text=text,
            speaker=speaker or None,
            options=options,
            act=_deepcopy(act_payload) if act_payload else None,
            presentation=_deepcopy(presentation_payload) if presentation_payload else None,
            next_scene=str(next_scene) if isinstance(next_scene, str) else None,
        )

    def to_dict(self) -> Dict[str, Any]:
        node: Dict[str, Any] = {
            "id": self.identifier,
            "chr": self.character,
            "txt": self.text,
        }
        if self.speaker:
            node["speaker"] = self.speaker
        if self.options:
            node["opt"] = [option.to_dict() for option in self.options]
        if self.act:
            node["act"] = _deepcopy(self.act)
        if self.presentation:
            node["presentation"] = _deepcopy(self.presentation)
        if self.next_scene:
            node["next"] = self.next_scene
        return node


@dataclass
class SceneModel:
    name: str
    guide: str
    intro: str
    dialogues: List[DialogueNode]
    button_text: Optional[str] = None
    conditions: Optional[Any] = None
    effects: Optional[Any] = None
    trigger_event: Optional[str] = None
    priority: int = 0
    once_key: Optional[str] = None
    hidden: Optional[bool] = None
    extras: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "SceneModel":
        sanitized = _strip_private_fields(_deepcopy(payload or {}))
        name = str(sanitized.get("scene") or sanitized.get("Scene") or "")
        guide = str(sanitized.get("guide", ""))
        intro = str(sanitized.get("intro", "") or "")
        raw_dialogues = sanitized.get("dia") or []
        dialogues = [DialogueNode.from_dict(d) for d in raw_dialogues if isinstance(d, dict)]

        button_text = sanitized.get("button_text") or sanitized.get("buttonText") or sanitized.get("btn")
        if isinstance(button_text, str):
            button_text = button_text.strip()

        conditions = sanitized.get("conditions")
        if conditions is None:
            conditions = sanitized.get("cond")
        effects = sanitized.get("effects")
        trigger_event = sanitized.get("trigger_event")
        priority_raw = sanitized.get("priority")
        hidden = sanitized.get("hiden") if "hiden" in sanitized else sanitized.get("hidden")
        hidden_value = bool(hidden) if isinstance(hidden, (bool, int)) else None

        try:
            priority = int(priority_raw) if priority_raw is not None else 0
        except (TypeError, ValueError):
            priority = 0

        once_key = sanitized.get("once_key")

        extras = {
            key: _deepcopy(value)
            for key, value in sanitized.items()
            if key not in LEGACY_SCENE_KEYS and key != "scene" and key != "guide" and key != "dia" and key != "pgrs" and key != "thought"
        }

        return cls(
            name=name,
            guide=guide,
            intro=intro.strip(),
            dialogues=dialogues,
            button_text=button_text if button_text else None,
            conditions=_deepcopy(conditions) if isinstance(conditions, (dict, list)) else None,
            effects=_deepcopy(effects) if isinstance(effects, (dict, list)) else None,
            trigger_event=str(trigger_event).strip() if isinstance(trigger_event, str) and trigger_event.strip() else None,
            priority=priority,
            once_key=str(once_key).strip() if isinstance(once_key, str) and once_key.strip() else None,
            hidden=hidden_value,
            extras=extras,
        )

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "scene": self.name,
            "guide": self.guide,
            "dia": [dialogue.to_dict() for dialogue in self.dialogues],
        }
        if self.intro:
            data["intro"] = self.intro
        if self.button_text:
            data["button_text"] = self.button_text
        if self.conditions is not None:
            data["conditions"] = _deepcopy(self.conditions)
        if self.effects is not None:
            data["effects"] = _deepcopy(self.effects)
        if self.trigger_event:
            data["trigger_event"] = self.trigger_event
        if self.priority:
            data["priority"] = self.priority
        if self.once_key:
            data["once_key"] = self.once_key
        if self.hidden is not None:
            data["hiden"] = self.hidden
        data.update(_deepcopy(self.extras))
        return data


def scene_models_from_payload(payload: Any) -> List[SceneModel]:
    if not isinstance(payload, list):
        return []
    models: List[SceneModel] = []
    for raw_scene in payload:
        if isinstance(raw_scene, dict):
            models.append(SceneModel.from_dict(raw_scene))
    return models


def scene_models_to_plain(models: List[SceneModel]) -> List[Dict[str, Any]]:
    return [model.to_dict() for model in models]
