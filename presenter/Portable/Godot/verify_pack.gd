extends SceneTree

## 从交付目录外启动。只对刚从可信样例生成的包执行，不接受外部脚本或资源路径。
func _initialize() -> void:
	call_deferred("_check")


func _fail(reason: String) -> void:
	push_error(reason)
	quit(1)


func _check() -> void:
	var args := OS.get_cmdline_user_args()
	var digest := FileAccess.get_sha256("res://story.json")
	if args.size() != 1 or digest.is_empty() or digest != args[0].to_lower():
		_fail("包内剧情缺失或与交付稿不一致")
		return
	for file in ["routes.json", "verify.gd", "verify_pack.gd", "guild_host.gd", ".sparkarc-replay.json"]:
		var path := "res://" + str(file)
		if FileAccess.file_exists(path) or FileAccess.file_exists(path + ".remap"):
			_fail("包内含有开发文件 " + str(file))
			return
	var packed = load("res://main.tscn")
	if not packed is PackedScene:
		_fail("无法加载主场景")
		return
	var stage = packed.instantiate()
	root.add_child(stage)
	if not stage.get("story") or not stage.get("game") or stage.game.slot.version != 1:
		_fail("主场景未成功建立剧情会话")
		return
	var saved = JSON.parse_string(JSON.stringify(stage.game.slot))
	var session = stage.story.get_script().new(Callable())
	if not session.load_slot(FileAccess.get_file_as_string("res://story.json"), saved) \
			or session.version() != stage.story.version() or session.current() != stage.story.current() \
			or session.pending_reason() != stage.story.pending_reason() or session.waiting_for() != stage.story.waiting_for():
		_fail("重新载入包内首个存档失败")
		return
	print("SPARKARC_PACK_OK ", digest)
	quit(0)
