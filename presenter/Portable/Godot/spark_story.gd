class_name SparkStory
extends RefCounted

## 外部只绑定已知动作。存档恢复仅还原位置，不重新派发动作。
signal action(name: String, args: Array)

var _lines: Array = []
var _at: int = -1
var _revision := ""
var _marks: Dictionary = {}
var _rules: Dictionary = {}
var _values: Dictionary = {}
var pending := false


func waiting_for() -> String:
	return _rules[_lines[_at].scene].event if pending else ""


func pending_scene() -> String:
	return _lines[_at].scene if pending else ""


func missing_counter() -> Dictionary:
	if pending_reason() == "missing":
		for test in _rules[pending_scene()].tests:
			if not _values.has(test.key):
				return {"key": test.key, "value": int(test.value)}
	return {}


func open_package(source: String, saved: Variant = null, initial: Array = []) -> bool:
	var parser := JSON.new()
	if parser.parse(source) != OK or not parser.data is Dictionary:
		return false
	var data: Dictionary = parser.data
	if data.get("format") not in ["sparkarc.game.v1", "sparkarc.game.v2"] or not data.get("lines") is Array:
		return false
	var lines: Array = data.lines
	if not _valid_index(data.get("entry"), lines.size(), false) or not data.get("revision") is String or data.revision.is_empty():
		return false
	var rules := {}
	var tasks: bool = data.format == "sparkarc.game.v2"
	if not data.get("rules", []) is Array or tasks == data.get("rules", []).is_empty():
		return false
	for rule in data.get("rules", []):
		if not rule is Dictionary or not rule.get("scene") is String or rules.has(rule.scene):
			return false
		if not _valid_index(rule.get("entry"), lines.size(), false) or not rule.get("tests") is Array or not rule.get("changes") is Array:
			return false
		if not rule.get("once") is String or not rule.get("event") is String:
			return false
		if not lines[int(rule.entry)] is Dictionary or lines[int(rule.entry)].get("scene") != rule.scene:
			return false
		rules[rule.scene] = rule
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
		if tasks and not rules.has(line.scene):
			return false
		var edges: Array = [line.get("advance")] if line.choices.is_empty() else line.choices
		for edge in edges:
			if not edge is Dictionary or not _valid_index(edge.get("to"), lines.size(), true):
				return false
			if not edge.get("mark") is String or not edge.get("label") is String:
				return false
	if tasks and rules[lines[int(data.entry)].scene].entry != data.entry:
		return false
	if not initial.is_empty() and (saved != null or not tasks or not _valid_counters(initial)):
		return false
	if saved != null and (not saved is Dictionary or not _valid_save(saved, data.revision, lines, rules)):
		return false
	_rules = rules
	_lines = lines
	_revision = data.revision
	if saved != null:
		return restore(saved)
	_marks.clear()
	_values.clear()
	for item in initial:
		_values[item.key] = int(item.value)
	_enter(int(data.entry))
	return true


func _valid_index(value: Variant, size: int, allow_end: bool) -> bool:
	return (value is int or value is float) and value >= (-1 if allow_end else 0) and value < size and value == int(value)


func _enter(index: int) -> void:
	_at = index
	pending = index >= 0 and not _rules.is_empty() and _rules[_lines[index].scene].entry == index
	if pending:
		resume()
	elif index >= 0:
		_dispatch()


func _dispatch() -> void:
	for item in _lines[_at].actions:
		action.emit(item.name, item.args.duplicate())


func _counter_valid(value: Variant) -> bool:
	return (value is int or value is float) and value >= -2147483648 and value <= 2147483647 and value == int(value)


func set_counter(key: String, value: int) -> bool:
	if _rules.is_empty() or key.strip_edges().is_empty() or key.length() > 128 or not _counter_valid(value):
		return false
	if _values.size() >= 32 and not _values.has(key):
		return false
	_values[key] = value
	return true


func pending_reason() -> String:
	if not pending:
		return ""
	var rule: Dictionary = _rules[_lines[_at].scene]
	if _marks.has(rule.once):
		return "played"
	var missing := false
	for test in rule.tests:
		if not _values.has(test.key):
			missing = true
			continue
		var n: int = _values[test.key]
		var v := int(test.value)
		match test.op:
			"==":
				if n != v: return "blocked"
			"!=":
				if n == v: return "blocked"
			"<":
				if n >= v: return "blocked"
			">":
				if n <= v: return "blocked"
			"<=":
				if n > v: return "blocked"
			">=":
				if n < v: return "blocked"
			_: return "unsupported"
	if missing:
		return "missing"
	return "ready" if rule.event.is_empty() else "event"


func resume(event: String = "") -> bool:
	if not pending or event != waiting_for() or pending_reason() != ("ready" if event.is_empty() else "event"):
		return false
	pending = false
	_dispatch()
	return true


func _settle(rule: Dictionary) -> bool:
	var next := _values.duplicate()
	for change in rule.changes:
		match change.op:
			"unset": next.erase(change.key)
			"set": next[change.key] = int(change.value)
			"add":
				var total := int(next.get(change.key, 0)) + int(change.value)
				if not _counter_valid(total): return false
				next[change.key] = total
			_: return false
	if next.size() > 32:
		return false
	_values = next
	return true


func current() -> Dictionary:
	return {} if _at < 0 or pending else _lines[_at].duplicate(true)


func advance(choice: int = -1) -> bool:
	if _at < 0 or pending:
		return false
	var line: Dictionary = _lines[_at]
	if line.choices.is_empty():
		if choice != -1:
			return false
	elif choice < 0 or choice >= line.choices.size():
		return false
	var edge: Dictionary = line.advance if choice == -1 else line.choices[choice]
	if not _rules.is_empty() and (edge.to < 0 or _rules[_lines[int(edge.to)].scene].entry == edge.to):
		if not _settle(_rules[line.scene]):
			return false
	if not edge.mark.is_empty():
		_marks[edge.mark] = true
	_enter(int(edge.to))
	return true


func snapshot() -> Dictionary:
	var counters := []
	for key in _values:
		counters.append({"key": key, "value": _values[key]})
	return {"revision": _revision, "at": _at, "marks": _marks.keys(), "pending": pending, "counters": counters}


## 候选游标共享只读剧情，不继承外部动作订阅。
func fork():
	var child = get_script().new()
	child._lines = _lines
	child._rules = _rules
	child._revision = _revision
	if not child.restore(snapshot()):
		return null
	return child


func _valid_save(saved: Dictionary, revision: String, lines: Array, rules: Dictionary) -> bool:
	if revision.is_empty() or saved.get("revision") != revision or not saved.get("marks") is Array:
		return false
	for mark in saved.marks:
		if not mark is String or mark.is_empty():
			return false
	if not _valid_index(saved.get("at"), lines.size(), true) or not saved.get("pending", false) is bool:
		return false
	if saved.get("pending", false) and (rules.is_empty() or saved.at < 0 or rules[lines[int(saved.at)].scene].entry != saved.at):
		return false
	if not rules.is_empty() and not saved.has("counters"):
		return false
	if not saved.get("counters", []) is Array or (rules.is_empty() and not saved.get("counters", []).is_empty()):
		return false
	return _valid_counters(saved.get("counters", []))


func _valid_counters(counters: Array) -> bool:
	if counters.size() > 32:
		return false
	var keys := {}
	for item in counters:
		if not item is Dictionary or not item.get("key") is String or not _counter_valid(item.get("value")):
			return false
		if item.key.strip_edges().is_empty() or item.key.length() > 128 or keys.has(item.key):
			return false
		keys[item.key] = true
	return true


func restore(saved: Dictionary) -> bool:
	if not _valid_save(saved, _revision, _lines, _rules):
		return false
	pending = saved.get("pending", false)
	_values.clear()
	for item in saved.get("counters", []):
		_values[item.key] = int(item.value)
	_at = int(saved.at)
	_marks.clear()
	for mark in saved.marks:
		_marks[mark] = true
	return true
