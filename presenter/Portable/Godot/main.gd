extends CenterContainer

const Session = preload("res://spark_session.gd")
var story: Session
var game: Dictionary
var panel := VBoxContainer.new()
var scheduled: RefCounted


## 模拟过场播放完毕。重开后旧通知不能推进新局。
func _notify_later(wait: RefCounted, event: String) -> void:
	scheduled = wait
	_render()
	await get_tree().create_timer(2.0, true, false, true).timeout
	if scheduled == wait:
		scheduled = null
	if story.resume_wait(wait, event) or story.capture_wait() == wait:
		_render()


func _ready() -> void:
	add_child(panel)
	panel.custom_minimum_size.x = 680
	panel.add_theme_constant_override("separation", 16)
	_start()


func _start() -> void:
	game = {"slot": {"version": 0}, "lamp": false, "notice": ""}
	story = Session.new(_commit)
	if not story.start(FileAccess.get_file_as_string("res://story.json")):
		_label("无法载入 story.json，请按示例说明编译剧情包。", 22)
		return
	_render()


## 正式项目在自己的保存事务中提交候选状态，成功后再更新画面。
func _commit(expected: int, slot: Dictionary, commands: Array) -> bool:
	if game.slot.version != expected:
		return false
	var updated := {"slot": slot, "lamp": game.lamp, "notice": game.notice}
	for command in commands:
		if command.name == "light" and command.args == ["main"]:
			updated.lamp = true
		elif command.name == "notice" and command.args.size() == 1:
			updated.notice = command.args[0]
		else:
			push_warning("未绑定事件 " + command.name)
	game = updated
	return true


func _label(value: String, size: int) -> void:
	var label := Label.new()
	label.text = value
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size", size)
	panel.add_child(label)


func _button(title: String, callback: Callable) -> void:
	var button := Button.new()
	button.text = title
	button.custom_minimum_size.y = 46
	button.pressed.connect(callback, CONNECT_ONE_SHOT)
	panel.add_child(button)


func _next(index: int) -> void:
	if story.advance(index):
		_render()


func _render() -> void:
	for child in panel.get_children():
		panel.remove_child(child)
		child.queue_free()
	var line := story.current()
	var status := PackedStringArray()
	if game.lamp: status.append("灯已点亮")
	if not game.notice.is_empty(): status.append(game.notice)
	for counter in game.slot.story.counters:
		status.append("%s × %d" % [counter.key, counter.value])
	if not status.is_empty(): _label("   ·   ".join(status), 17)
	if story.pending():
		_label(story.pending_scene(), 24)
		match story.pending_reason():
			"played": _label("这个任务已经完成，奖励不会重复发放。", 20)
			"blocked": _label("当前资源不足或尚未满足进入条件。", 20)
			"missing":
				var item := story.missing_counter()
				_button("模拟提供  %s × %d" % [item.key, item.value], func():
					story.supply(item.key, item.value)
					_render()
				)
			"event":
				var wait := story.capture_wait()
				var event := story.waiting_for()
				_button("模拟事件  " + event, func():
					if story.resume_wait(wait, event):
						_render()
				)
				if scheduled == wait:
					_label("等待通知中，可以试试重新开始。", 17)
				else:
					_button("两秒后通知", _notify_later.bind(wait, event))
		_button("重新开始", _start)
	elif line.is_empty():
		_label("故事结束", 32)
		_button("重新开始", _start)
	else:
		_label(line.scene + "    ·    " + line.speaker, 21)
		_label(line.text, 29)
		if line.choices.is_empty():
			_button("继续", _next.bind(-1))
		for i in line.choices.size():
			_button(line.choices[i].label, _next.bind(i))
	panel.get_child(-1).grab_focus()
