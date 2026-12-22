class_name SparkStory
extends RefCounted

## 外部只绑定已知动作。存档恢复仅还原位置，不重新派发动作。
signal action(name: String, args: Array)

var _lines: Array = []
var _at: int = -1
var _revision := ""
var _marks: Dictionary = {}


func open_package(source: String, saved: Variant = null) -> bool:
	var parser := JSON.new()
	if parser.parse(source) != OK or not parser.data is Dictionary:
		return false
	var data: Dictionary = parser.data
	if data.get("format") != "sparkarc.game.v1" or not data.get("lines") is Array:
		return false
	var lines: Array = data.lines
	if not _valid_index(data.get("entry"), lines.size(), false) or not data.get("revision") is String or data.revision.is_empty():
		return false
	for line in lines:
		if not line is Dictionary or not line.get("choices") is Array or not line.get("actions") is Array:
			return false
		for key in ["speaker", "text", "scene"]:
			if not line.get(key) is String:
				return false
		for item in line.actions:
			if not item is Dictionary or not item.get("name") is String or not item.get("args") is Array:
				return false
			for arg in item.args:
				if not arg is String:
					return false
		var edges: Array = [line.get("advance")] if line.choices.is_empty() else line.choices
		for edge in edges:
			if not edge is Dictionary or not _valid_index(edge.get("to"), lines.size(), true):
				return false
			if not edge.get("mark") is String or not edge.get("label") is String:
				return false
	if saved != null and (not saved is Dictionary or not _valid_save(saved, data.revision, lines.size())):
		return false
	_lines = lines
	_revision = data.revision
	if saved != null:
		return restore(saved)
	_marks.clear()
	_enter(int(data.entry))
	return true


func _valid_index(value: Variant, size: int, allow_end: bool) -> bool:
	return (value is int or value is float) and value >= (-1 if allow_end else 0) and value < size and value == int(value)


func _enter(index: int) -> void:
	_at = index
	if _at >= 0:
		for item in _lines[_at].actions:
			action.emit(item.name, item.args.duplicate())


func current() -> Dictionary:
	return {} if _at < 0 else _lines[_at].duplicate(true)


func advance(choice: int = -1) -> bool:
	if _at < 0:
		return false
	var line: Dictionary = _lines[_at]
	if line.choices.is_empty():
		if choice != -1:
			return false
	elif choice < 0 or choice >= line.choices.size():
		return false
	var edge: Dictionary = line.advance if choice == -1 else line.choices[choice]
	if not edge.mark.is_empty():
		_marks[edge.mark] = true
	_enter(int(edge.to))
	return true


func snapshot() -> Dictionary:
	return {"revision": _revision, "at": _at, "marks": _marks.keys()}


func _valid_save(saved: Dictionary, revision: String, size: int) -> bool:
	if revision.is_empty() or saved.get("revision") != revision or not saved.get("marks") is Array:
		return false
	for mark in saved.marks:
		if not mark is String or mark.is_empty():
			return false
	return _valid_index(saved.get("at"), size, true)


func restore(saved: Dictionary) -> bool:
	if not _valid_save(saved, _revision, _lines.size()):
		return false
	_at = int(saved.at)
	_marks.clear()
	for mark in saved.marks:
		_marks[mark] = true
	return true
