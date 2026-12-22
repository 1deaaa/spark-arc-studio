extends CenterContainer

const Story = preload("res://spark_story.gd")
var story := Story.new()
var lamp := false
var panel := VBoxContainer.new()


func _ready() -> void:
	add_child(panel)
	panel.custom_minimum_size.x = 680
	panel.add_theme_constant_override("separation", 16)
	story.action.connect(_on_action)
	_start()


func _start() -> void:
	lamp = false
	if not story.open_package(FileAccess.get_file_as_string("res://story.json")):
		_label("无法载入 story.json，请按示例说明编译剧情包。", 22)
		return
	_render()


func _on_action(event: String, args: Array) -> void:
	if event == "light" and args == ["main"]:
		lamp = true
	else:
		push_warning("未绑定事件 " + event)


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
	_label("雾港来信    /    " + ("灯塔已点亮" if lamp else "灯塔未亮"), 17)
	if line.is_empty():
		_label("潮声渐远", 32)
		_button("重新开始", _start)
	else:
		_label(line.scene + "    ·    " + line.speaker, 21)
		_label(line.text, 29)
		if line.choices.is_empty():
			_button("继续", _next.bind(-1))
		for i in line.choices.size():
			_button(line.choices[i].label, _next.bind(i))
	panel.get_child(-1).grab_focus()
