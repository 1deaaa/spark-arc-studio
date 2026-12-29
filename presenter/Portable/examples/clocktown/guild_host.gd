extends SceneTree

## 仅用于钟城隔离工程。游戏拥有背包与任务，剧情状态随它们一起存档。
const Session = preload("res://spark_session.gd")
var world := {"letters": 2, "silver": 40, "notices": 0, "paid": false, "slot": {"version": 0}}


# 仅在可写的隔离工程内演练。正式导出游戏应接入宿主存档服务。
var slot_dir := "res://.sparkarc-guild"
var source := ""
var evidence := PackedStringArray()


func _record(version: int) -> String:
	return slot_dir.path_join("slot-%d.json" % version)


func _head() -> int:
	if not DirAccess.dir_exists_absolute(slot_dir):
		return 0
	var dir := DirAccess.open(slot_dir)
	if dir == null:
		return -1
	var latest := 0
	var count := 0
	for file in dir.get_files():
		if not file.begins_with("slot-") or not file.ends_with(".json"):
			continue
		var number := file.trim_prefix("slot-").trim_suffix(".json").to_int()
		if number <= 0 or file != _record(number).get_file():
			return -1
		latest = maxi(number, latest)
		count += 1
	return latest if latest == count else -1


func _consistent(data: Variant, version: int) -> bool:
	if not data is Dictionary or not data.get("slot") is Dictionary or data.slot.get("version") != version:
		return false
	var story = data.slot.get("story")
	if not story is Dictionary or not story.get("marks") is Array or not story.get("counters") is Array:
		return false
	for key in ["letters", "silver", "notices"]:
		var value = data.get(key)
		if not (value is int or value is float) or value < 0 or value != int(value):
			return false
	if data.get("paid") != ("letter_paid" in story.marks) or story.counters.size() != 2:
		return false
	var values := {}
	for item in story.counters:
		if not item is Dictionary or not item.get("key") is String:
			return false
		values[item.key] = item.get("value")
	return values.get("letter") == data.letters and values.get("coin") == data.silver


func _publish(expected: int, next: Dictionary) -> bool:
	if not _consistent(next, expected + 1) or DirAccess.make_dir_recursive_absolute(slot_dir) != OK:
		return false
	var temp := slot_dir.path_join("pending")
	var file := FileAccess.open(temp, FileAccess.WRITE)
	if file == null:
		return false
	var data := JSON.stringify(next)
	file.store_string(data)
	file.flush()
	var status := file.get_error()
	file.close()
	if status != OK or FileAccess.get_file_as_string(temp) != data or _head() != expected:
		return false
	return DirAccess.rename_absolute(temp, _record(expected + 1)) == OK


func _restore(write: Callable = _commit) -> Session:
	var version := _head()
	if version <= 0:
		return null
	var saved = JSON.parse_string(FileAccess.get_file_as_string(_record(version)))
	var session := Session.new(write)
	if not _consistent(saved, version) or not session.load_slot(source, saved.slot):
		return null
	world = saved
	return session


func _commit(expected: int, slot: Dictionary, commands: Array) -> bool:
	if _head() != expected or world.slot.version != expected:
		return false
	var next := {"slot": slot, "letters": 0, "silver": 0, "notices": int(world.notices), "paid": "letter_paid" in slot.story.marks}
	for item in slot.story.counters:
		match item.key:
			"letter": next.letters = item.value
			"coin": next.silver = item.value
			_: return false
	if next.letters < 0 or next.silver < 0:
		return false
	for command in commands:
		if command.name != "notice" or command.args.size() != 1:
			return false
		next.notices += 1
	if not _publish(expected, next):
		return false
	# 仅记录已提交的通知和背包变化，不输出物品标识、余额或动作参数。
	var delivered := int(next.notices) - int(world.notices)
	if delivered > 0:
		evidence.append("action:%d:%d" % [slot.story.at, delivered])
	var changed := int(next.silver != world.silver) + int(next.letters != world.letters)
	if changed > 0:
		evidence.append("state:%d:%d" % [world.slot.story.at, changed])
	world = next
	return true


func _deposit() -> bool:
	var current := Session.new(_commit)
	var inventory := [{"key": "letter", "value": world.letters}, {"key": "coin", "value": world.silver}]
	if not current.start(source, inventory) or not current.advance(0) or not current.advance():
		return false
	if world.notices != 1 or world.silver != 40 or not current.advance(0):
		return false
	return true


func _settle() -> bool:
	var current := _restore()
	var stale := _restore()
	if current == null or stale == null or world.paid or world.silver != 40 or world.notices != 1:
		return false
	if not current.advance() or stale.advance():
		return false
	return current.pending_reason() == "played" and stale.version() == current.version() - 1


func _verify() -> bool:
	var restored := _restore()
	return restored != null and restored.pending_reason() == "played" and not restored.resume() \
		and world.letters == 1 and world.silver == 45 and world.paid and world.notices == 1


# 模拟存档已经发布，但成功回执未送达。恢复前保留旧世界，靠磁盘版本挡住重放。
func _lose_ack(expected: int, slot: Dictionary, commands: Array) -> bool:
	var previous := world
	if _commit(expected, slot, commands):
		world = previous
	return false


func _check_lost_ack() -> bool:
	var stale := _restore()
	var current := _restore(_lose_ack)
	if current == null or stale == null:
		return false
	var before := current.version()
	if current.advance() or current.version() != before or _head() != before + 1:
		return false
	if stale.advance() or _head() != before + 1 or not _verify():
		return false
	return true


func _check_recovery() -> bool:
	if not _deposit():
		return false
	var current := _restore()
	if current == null:
		return false
	var expected := current.version()
	# 在本次生成的隔离槽制造临时文件冲突，确认失败不推进剧情。
	var obstacle := slot_dir.path_join("pending")
	if DirAccess.make_dir_absolute(obstacle) != OK:
		return false
	if current.advance() or current.version() != expected or _head() != expected or world.silver != 40 or world.paid:
		return false
	evidence.append("rejected:%d:0" % world.slot.story.at)
	if DirAccess.remove_absolute(obstacle) != OK or not _check_lost_ack():
		return false
	# 最新版本损坏时必须停止，不自动回滚到旧版本。
	var broken := FileAccess.open(_record(_head() + 1), FileAccess.WRITE)
	if broken == null:
		return false
	broken.store_string("{}")
	broken.close()
	return _restore() == null


func _initialize() -> void:
	source = FileAccess.get_file_as_string("res://story.json")
	var args := OS.get_cmdline_user_args()
	var phase := args[0] if not args.is_empty() else "run"
	var ok := false
	match phase:
		"deposit": ok = _deposit()
		"settle": ok = _settle()
		"verify": ok = _verify()
		"run":
			slot_dir += "-%d-%d" % [OS.get_process_id(), Time.get_ticks_usec()]
			ok = _check_recovery()
	if not ok:
		push_error("交信、旧游标拒绝或游戏存档恢复错误")
		quit(1)
		return
	if phase == "run":
		print("SparkArc.LostAck.v1 Godot ", source.sha256_text())
		print("SparkArc.Host.v1 Godot ", source.sha256_text(), " ", " ".join(evidence))
	if phase == "run" or phase == "verify":
		print("SparkArc GuildHost OK letters=1 silver=45 paid=true notices=1")
	else:
		print("SparkArc GuildHost %s OK" % phase)
	quit(0)
