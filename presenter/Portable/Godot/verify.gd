extends SceneTree

var actions: Array = []
const Session = preload("res://spark_session.gd")
var session: Session
var last_wait: RefCounted
var stored := ""
var version := 0
var attempts := 0
var commands: Array = []
const CHECKPOINTS := "res://.sparkarc-replay.json"
var previous := ""
var resume_slot := ""
var loaded := false
var source := ""


func _initialize() -> void:
	source = FileAccess.get_file_as_string("res://story.json")
	var inputs := FileAccess.get_file_as_string("res://routes.json")
	var routes = JSON.parse_string(inputs)
	if not routes is Array or routes.is_empty():
		quit(1)
		return
	var args := OS.get_cmdline_user_args()
	var mode := args[0] if not args.is_empty() else "run"
	var fingerprints := source.sha256_text() + " " + inputs.sha256_text()
	var pid := OS.get_process_id()
	var raw := ""
	var book := {"inputs": fingerprints, "writer": pid, "slots": []}
	if mode == "restore":
		raw = FileAccess.get_file_as_string(CHECKPOINTS)
		var saved = JSON.parse_string(raw)
		if not saved is Dictionary or saved.get("inputs") != fingerprints or not saved.get("slots") is Array \
				or saved.slots.size() != routes.size() or not (saved.get("writer") is float or saved.get("writer") is int) \
				or saved.writer <= 0 or saved.writer != int(saved.writer) or saved.writer == pid:
			push_error("试演存档与当前输入不符，或未重开引擎")
			quit(1)
			return
		book = saved
	elif mode != "run" and mode != "save":
		quit(1)
		return
	var ids := {}
	for route in routes:
		if not route is Dictionary or not route.get("id") is String or route.id.is_empty() or ids.has(route.id):
			quit(1)
			return
		if mode == "restore":
			var slot = book.slots[ids.size()]
			if not slot is String or slot.is_empty():
				quit(1)
				return
			resume_slot = slot
		ids[route.id] = true
		if not _replay(route):
			push_error("路线验证失败 " + str(route.id))
			quit(1)
			return
		if mode == "save":
			book.slots.append(_checkpoint())
		print("SparkArc ", route.id, " actions=", actions.size())
	if mode == "save":
		if FileAccess.file_exists(CHECKPOINTS):
			push_error("请用新工程保存试演进度")
			quit(1)
			return
		raw = JSON.stringify(book)
		var file := FileAccess.open(CHECKPOINTS, FileAccess.WRITE)
		if file == null:
			quit(1)
			return
		file.store_string(raw)
		file.close()
		if FileAccess.get_file_as_string(CHECKPOINTS) != raw:
			quit(1)
			return
	print("SparkArc.Replay.v1 Godot ", fingerprints)
	print("SparkArc.Memory.v1 Godot ", fingerprints)
	if mode != "run":
		print("SparkArc.Restart.v1 Godot ", fingerprints, " ", mode, " ", raw.sha256_text(), " ", int(book.writer), " ", pid)
	quit(0)


func _checkpoint() -> String:
	return previous if not previous.is_empty() else stored


func _replay(route: Dictionary) -> bool:
	loaded = false
	previous = ""
	var stop: String = route.get("stop", "")
	var ending: String = route.get("ending", "")
	if stop.is_empty() != route.get("stop_scene", "").is_empty() or (stop.is_empty() and ending.is_empty()):
		return false
	if not route.get("choices") is Array or not route.get("marks") is Array:
		return false
	actions.clear()
	session = Session.new(_commit)
	version = 0
	stored = ""
	var story = preload("res://spark_story.gd").new()
	story.action.connect(func(event, args):
		actions.append({"name": event, "args": args})
	)
	if not story.open_package(source, null, route.get("initial", [])):
		return false
	if not _check(story, session.start.bind(source, route.get("initial", []))):
		return false
	var seen := ending.is_empty()
	var choice := 0
	var consumed := 0
	var events: Array = route.get("events", [])
	for step in 4096:
		if story.pending:
			var wait = JSON.parse_string(JSON.stringify(story.snapshot()))
			if not story.open_package(source, wait) or not story.pending or story.advance():
				return false
			if story.resume(story.waiting_for() + "?"):
				return false
			if consumed == events.size():
				if stop != story.pending_reason() or route.get("stop_scene") != story.pending_scene():
					return false
				if stop != "event" and story.resume(story.waiting_for()):
					return false
				return _reload(story) and _matches(route, story.snapshot(), seen, choice)
			if not story.resume(events[consumed]) or not _check_signal(story, events[consumed]):
				return false
			consumed += 1
		var line: Dictionary = story.current()
		if line.is_empty():
			return false
		if ending in line.text:
			seen = true
		var save = JSON.parse_string(JSON.stringify(story.snapshot()))
		if not story.open_package(source, save) or not story.restore(save):
			return false
		save.revision = "old"
		if story.open_package(source, save) or story.restore(save) or story.advance(999):
			return false
		var selected := -1
		if not line.choices.is_empty():
			if choice >= route.choices.size():
				return false
			for i in line.choices.size():
				if line.choices[i].label == route.choices[choice]:
					if selected != -1:
						return false
					selected = i
			choice += 1
		if not story.advance(selected) or not _check(story, session.advance.bind(selected)):
			return false
		var state: Dictionary = story.snapshot()
		if state.at == -1:
			return stop.is_empty() and consumed == events.size() and _reload(story) and _matches(route, state, seen, choice)
	return false


## 每步先拒写一次，确认重试只提交本步动作，结果与直接播放一致。
func _commit(expected: int, slot: Dictionary, batch: Array) -> bool:
	if version != expected or slot.version != expected + 1 or session.version() != expected:
		return false
	if session.advance() or session.resume(session.waiting_for()):
		return false
	attempts += 1
	if attempts == 1:
		return false
	previous = stored
	stored = JSON.stringify(slot)
	commands = batch
	version += 1
	return true


func _check_signal(direct, event: String) -> bool:
	var wait := session.capture_wait()
	if wait == null or session.resume_wait(wait, event + "?") or session.resume_wait(last_wait, event):
		return false
	last_wait = wait
	# 同一进度重新读档，不得接受之前的等待对象。
	var restored := Session.new(_commit)
	if not restored.load_slot(source, JSON.parse_string(stored)) or restored.capture_wait() == null:
		return false
	var before := attempts
	if restored.resume_wait(wait, event) or attempts != before:
		return false
	# 失败时可重试，成功后不能重放。
	if not _check(direct, session.resume_wait.bind(wait, event)):
		return false
	return not session.resume_wait(wait, event)


func _check(direct, move: Callable) -> bool:
	attempts = 0
	if move.call() or attempts != 1 or session.version() != version:
		return false
	if not move.call() or attempts != 2 or session.version() != version:
		return false
	# 在同一状态接续后面的动作。版本随每次提交递增，终点再核对确实使用了指定的档位。
	if resume_slot == stored:
		var restored := Session.new(_commit)
		if not restored.load_slot(source, JSON.parse_string(resume_slot)) or attempts != 2 \
				or restored.version() != version or restored.pending_reason() != direct.pending_reason() \
				or restored.current() != direct.current():
			return false
		session = restored
		loaded = true
	var expected := {"version": version, "story": direct.snapshot()}
	return stored == JSON.stringify(expected) and commands == direct.current().get("actions", [])


func _reload(direct) -> bool:
	if not resume_slot.is_empty() and (not loaded or resume_slot != _checkpoint()):
		return false
	var restored := Session.new(_commit)
	var calls := attempts
	return restored.load_slot(source, JSON.parse_string(stored)) and attempts == calls and restored.version() == version \
		and restored.pending_reason() == direct.pending_reason() and restored.pending_scene() == direct.pending_scene() \
		and restored.current() == direct.current()


func _matches(route: Dictionary, state: Dictionary, seen: bool, choice: int) -> bool:
	if state.counters.size() != route.get("counters", []).size():
		return false
	var keys := {}
	for pair in route.get("counters", []):
		if keys.has(pair.key) or not state.counters.any(func(item): return item.key == pair.key and item.value == pair.value):
			return false
		keys[pair.key] = true
	if not seen or choice != route.choices.size() or actions != route.get("actions"):
		return false
	for mark in state.marks:
		if not route.marks.has(mark):
			return false
	return state.marks.size() == route.marks.size()
