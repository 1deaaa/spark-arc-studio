extends RefCounted

## 只给独立试玩样例使用。正式游戏继续由宿主提交世界状态和剧情槽。
const Session = preload("res://spark_session.gd")
const MAX_BYTES := 4194304
var _folder: String


func _init(source: String, base: String = "user://sparkarc-preview") -> void:
	_folder = base.path_join(source.sha256_text())


func save(game: Dictionary) -> bool:
	if DirAccess.make_dir_recursive_absolute(_folder) != OK:
		return false
	var data := JSON.stringify(game)
	if data.to_utf8_buffer().size() > MAX_BYTES:
		return false
	var stamp := "%016d-%d-%d" % [int(Time.get_unix_time_from_system() * 1000000), OS.get_process_id(), Time.get_ticks_usec()]
	var target := _folder.path_join(stamp + ".json")
	var temp := _folder.path_join(stamp + ".pending")
	if FileAccess.file_exists(target) or FileAccess.file_exists(temp):
		return false
	var file := FileAccess.open(temp, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(data)
	file.flush()
	var status := file.get_error()
	file.close()
	if status != OK or FileAccess.get_file_as_string(temp) != data:
		return false
	return DirAccess.rename_absolute(temp, target) == OK


## 先在独立会话中核对，失败不能替换正在玩的这一局。旧书签永不覆盖。
func latest(source: String, commit: Callable) -> Dictionary:
	if not DirAccess.dir_exists_absolute(_folder):
		return {"status": "empty"}
	var dir := DirAccess.open(_folder)
	if dir == null:
		return {"status": "failed"}
	var names := dir.get_files()
	names.sort()
	names.reverse()
	var attempted := 0
	for name in names:
		if not name.ends_with(".json") or dir.is_link(name):
			continue
		var file := FileAccess.open(_folder.path_join(name), FileAccess.READ)
		attempted += 1
		if file == null or file.get_length() > MAX_BYTES:
			continue
		var parser := JSON.new()
		if parser.parse(file.get_as_text()) != OK:
			continue
		var game = parser.data
		if not game is Dictionary or not game.get("slot") is Dictionary \
				or not game.get("lamp") is bool or not game.get("notice") is String:
			continue
		var session := Session.new(commit)
		if session.load_slot(source, game.slot):
			return {"status": "ok", "game": game, "session": session, "older": attempted > 1}
	return {"status": "failed" if attempted else "empty"}
