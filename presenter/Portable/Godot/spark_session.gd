class_name SparkSession
extends RefCounted

## 每个游戏存档槽一个会话。宿主同步核对版本并保存剧情、游戏状态和动作结果。
const Story = preload("res://spark_story.gd")
var _commit: Callable
var _live
var _busy := false
var _version := 0
var _wait: RefCounted


func _init(commit: Callable) -> void:
	_commit = commit


func version() -> int:
	return _version


func current() -> Dictionary:
	return _live.current() if _live != null else {}


func pending() -> bool:
	return _live != null and _live.pending


func pending_reason() -> String:
	return _live.pending_reason() if pending() else ""


func pending_scene() -> String:
	return _live.pending_scene() if pending() else ""


func waiting_for() -> String:
	return _live.waiting_for() if pending() else ""


func missing_counter() -> Dictionary:
	return _live.missing_counter() if pending() else {}


func start(source: String, initial: Array = []) -> bool:
	return _live == null and _step(func(player): return player.open_package(source, null, initial))


func load_slot(source: String, slot: Dictionary) -> bool:
	if _busy or _live != null or not slot.get("story") is Dictionary:
		return false
	var number = slot.get("version")
	if not (number is int or number is float) or number < 1 or number > 2147483647 or number != int(number):
		return false
	var player = Story.new()
	if not player.open_package(source, slot.story):
		return false
	_live = player
	_version = int(number)
	return true


func advance(choice: int = -1) -> bool:
	return _live != null and _step(func(player): return player.advance(choice))


func supply(key: String, value: int) -> bool:
	return pending() and pending_reason() != "played" and _step(func(player):
		return player.set_counter(key, value) and (player.pending_reason() != "ready" or player.resume())
	)


func resume(event: String = "", updates: Array = []) -> bool:
	if not pending() or not _live._valid_counters(updates):
		return false
	return _step(func(player):
		for item in updates:
			if not player.set_counter(item.key, int(item.value)):
				return false
		return player.resume(event)
	)


## 等待对象只随异步回调保留，不进入存档。回调到达后要使用宿主当前会话。
func capture_wait() -> RefCounted:
	if _busy or pending_reason() != "event":
		return null
	if _wait == null:
		_wait = RefCounted.new()
	return _wait


func resume_wait(wait: RefCounted, event: String, updates: Array = []) -> bool:
	return wait != null and wait == _wait and resume(event, updates)


func _step(move: Callable) -> bool:
	if _busy or _version == 2147483647 or not _commit.is_valid():
		return false
	var candidate = Story.new() if _live == null else _live.fork()
	if candidate == null:
		return false
	var commands := []
	var collect := func(event, args): commands.append({"name": event, "args": args})
	_busy = true
	candidate.action.connect(collect)
	var moved: bool = move.call(candidate)
	candidate.action.disconnect(collect)
	var accepted := false
	if moved:
		var slot := {"version": _version + 1, "story": candidate.snapshot()}
		var result = _commit.call(_version, slot, commands)
		accepted = result is bool and result
	if accepted:
		_live = candidate
		_wait = null
		_version += 1
	_busy = false
	return accepted
