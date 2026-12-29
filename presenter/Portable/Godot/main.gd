extends Control

const Session = preload("res://spark_session.gd")
const Bookmarks = preload("res://sample_bookmarks.gd")
var story: Session
var source := ""
var bookmarks: Bookmarks
var game: Dictionary
var decision: Dictionary = {}
var panel := VBoxContainer.new()
var scroll := ScrollContainer.new()
var first_action: Button
var scheduled: RefCounted
var voice := AudioStreamPlayer.new()
var heard: Dictionary = {}
var captions: Dictionary = {}
var caption_language := ""
var original := false


# 独立字幕不改变游标、配音或存档。文件无效时整份忽略。
func _load_captions() -> void:
	captions.clear()
	original = false
	if not FileAccess.file_exists("res://captions.json"):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://captions.json"))
	if not data is Dictionary or data.get("format") != "sparkarc.captions.v1" or data.get("revision") != game.slot.story.revision:
		return
	if not data.get("language") is String or data.language.strip_edges().is_empty():
		return
	if not data.get("lines") is Array or data.lines.size() > 1536:
		return
	var parsed := {}
	for row in data.lines:
		if not row is Dictionary or not row.get("text") is String or row.text.strip_edges().is_empty():
			return
		if typeof(row.get("at")) not in [TYPE_INT, TYPE_FLOAT] or row.at < 0 or row.at != int(row.at) or parsed.has(int(row.at)):
			return
		parsed[int(row.at)] = row.text
	caption_language = data.language
	captions = parsed


func _toggle_original() -> void:
	original = not original
	_render()


# 只在成功换句或恢复书签后切换声音，界面重绘和操作失败不重复播放。
func _sync_voice() -> void:
	var slot: Dictionary = game.slot if not story.current().is_empty() else {}
	if is_same(heard, slot):
		return
	voice.stop()
	voice.stream = null
	heard = slot
	if slot.is_empty():
		return
	var revision: String = slot.story.revision
	if revision.length() != 64 or not revision.is_valid_hex_number(false):
		return
	var path := "res://voices/%s/%d.wav" % [revision, int(slot.story.at)]
	if not ResourceLoader.exists(path, "AudioStream"):
		return
	voice.stream = load(path) as AudioStream
	if voice.stream:
		voice.play()


## 模拟过场播放完毕。重开后旧通知不能推进新局。
func _notify_later(wait: RefCounted, event: String) -> void:
	scheduled = wait
	_render()
	await get_tree().create_timer(2.0, true, false, true).timeout
	if scheduled == wait:
		scheduled = null
	if story.resume_wait(wait, event) or story.capture_wait() == wait:
		_render()


const INK := Color("#203958")
const BLUE := Color("#436990")


## 只在窗口尺寸或灯光变化时重画，波纹不随翻页抖动。
func _draw() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 174
	for layer in 9:
		var coast := PackedVector2Array([Vector2(0, size.y), size])
		var depth := 12.0 + layer * 6
		for x in range(int(size.x) + 8, -8, -6):
			var u := x / size.x
			var wave := sin(u * 13 + layer * 0.4) * 4 + cos(u * 24) * 2
			var shore := depth * pow(abs(u - 0.48) * 2, 2) + 9
			coast.append(Vector2(x, size.y - shore + wave + rng.randf_range(-2, 2)))
		draw_colored_polygon(coast, Color(BLUE, 0.042))
	var beacon := Vector2(size.x - 46, size.y - (54 if size.x > 800 else 32))
	draw_colored_polygon(PackedVector2Array([
		beacon + Vector2(-4, 4), beacon + Vector2(4, 4),
		beacon + Vector2(8, 30), beacon + Vector2(-8, 30)
	]), BLUE)
	draw_line(beacon + Vector2(-5, -4), beacon + Vector2(0, -8), BLUE, 2, true)
	draw_line(beacon + Vector2(0, -8), beacon + Vector2(5, -4), BLUE, 2, true)
	draw_line(beacon + Vector2(-4, -4), beacon + Vector2(-4, 4), BLUE, 1, true)
	draw_line(beacon + Vector2(4, -4), beacon + Vector2(4, 4), BLUE, 1, true)
	draw_circle(beacon + Vector2(0, 13), 1.6, Color.WHITE)
	draw_line(beacon + Vector2(-6, 4), beacon + Vector2(6, 4), BLUE, 2, true)
	if game.get("lamp", false):
		for radius in range(4, 43, 3):
			draw_circle(beacon, radius, Color(0.99, 0.52, 0.31, 0.085))
	draw_circle(beacon, 3.5, Color.WHITE if game.get("lamp", false) else Color.WHITE_SMOKE)


func _layout_page() -> void:
	var width := minf(696, size.x - clampf(size.x * 0.1, 28, 92))
	scroll.size = Vector2(width, maxf(1, size.y - 80))
	scroll.position = (size - scroll.size) / 2
	queue_redraw()


func _ready() -> void:
	add_child(voice)
	source = FileAccess.get_file_as_string("res://story.json")
	bookmarks = Bookmarks.new(source)
	get_window().min_size = Vector2i(320, 300)
	add_child(scroll)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	scroll.add_child(panel)
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
	panel.alignment = BoxContainer.ALIGNMENT_CENTER
	var typeface := SystemFont.new()
	typeface.font_names = PackedStringArray(["LXGW WenKai", "霞鹜文楷", "KaiTi", "STKaiti", "SimSun", "Noto Serif CJK SC"])
	panel.theme = Theme.new()
	panel.theme.default_font = typeface
	resized.connect(_layout_page)
	_layout_page()
	panel.add_theme_constant_override("separation", 16)
	_start()


func _start() -> void:
	decision = {}
	scheduled = null
	game = {"slot": {"version": 0}, "lamp": false, "notice": ""}
	story = Session.new(_commit)
	if not story.start(source):
		_label("无法载入 story.json，请按示例说明编译剧情包。", 22)
		return
	_load_captions()
	_render()


func _remember() -> void:
	_render("已在本机留下书签。" if bookmarks.save(game) else "书签写入失败，先前的进度仍保留。")


func _resume() -> void:
	var result := bookmarks.latest(source, _commit)
	match result.status:
		"empty":
			_render("这版故事还没有本机书签。")
		"ok":
			scheduled = null
			decision = {}
			story = result.session
			game = result.game
			_render("最新书签无法读取，已回到较早的书签。" if result.older else "已回到上次留下的书签。")
		_:
			_render("书签无法读取，当前进度未改变。")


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
	if updated.lamp != game.lamp: queue_redraw()
	game = updated
	return true


func _label(value: String, size: int) -> void:
	var label := Label.new()
	label.text = value
	label.add_theme_color_override("font_color", INK if size >= 22 else BLUE)
	label.add_theme_constant_override("line_spacing", 5)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size", size)
	panel.add_child(label)


func _paper(fill: Color, edge: Color) -> StyleBoxFlat:
	var paper := StyleBoxFlat.new()
	paper.bg_color = fill
	paper.border_color = edge
	paper.set_border_width_all(1)
	paper.set_corner_radius_all(8)
	return paper


func _button(title: String, callback: Callable) -> void:
	var button := Button.new()
	if not first_action: first_action = button
	button.add_theme_stylebox_override("normal", _paper(Color(Color.WHITE, 0.58), Color(BLUE, 0.25)))
	button.add_theme_stylebox_override("hover", _paper(Color("#e9eff7"), Color(BLUE, 0.5)))
	button.add_theme_stylebox_override("pressed", _paper(Color("#dae6f2"), BLUE))
	button.add_theme_stylebox_override("focus", _paper(Color.TRANSPARENT, BLUE))
	# 用标签计算多行按钮高度，兼容不支持按钮自动折行的引擎。
	var caption := Label.new()
	caption.text = title
	caption.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caption.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	caption.add_theme_font_size_override("font_size", 19)
	caption.add_theme_color_override("font_color", INK)
	button.add_child(caption)
	caption.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 10)
	caption.minimum_size_changed.connect(func():
		button.custom_minimum_size.y = maxf(48, caption.get_minimum_size().y + 22)
	)
	button.custom_minimum_size.y = 48
	button.pressed.connect(callback, CONNECT_ONE_SHOT)
	panel.add_child(button)


func _next(index: int) -> void:
	# 提交成功会整体替换 game，保留选择前的世界状态，不逆向重放事件。
	var previous := game
	if story.advance(index):
		if index >= 0:
			decision = previous
		_render()


func _reconsider() -> void:
	var restored := Session.new(_commit)
	if decision.is_empty() or not restored.load_slot(source, decision.slot):
		_render("无法回到上个选择，当前进度未改变。")
		return
	scheduled = null
	story = restored
	game = decision
	decision = {}
	_render()


func _render(message: String = "") -> void:
	_sync_voice()
	first_action = null
	queue_redraw()
	for child in panel.get_children():
		panel.remove_child(child)
		child.queue_free()
	var line := story.current()
	var tools := HFlowContainer.new()
	panel.add_child(tools)
	tools.add_theme_constant_override("h_separation", 12)
	var actions := [["留下书签", _remember], ["回到书签", _resume]]
	if not decision.is_empty():
		actions.append(["回到上个选择", _reconsider])
	for action in actions:
		var button := Button.new()
		button.text = action[0]
		button.flat = true
		for state in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color"]:
			button.add_theme_color_override(state, BLUE if state == "font_color" else INK)
		button.add_theme_stylebox_override("hover", _paper(Color(BLUE, 0.08), Color.TRANSPARENT))
		button.add_theme_stylebox_override("pressed", _paper(Color(BLUE, 0.15), Color.TRANSPARENT))
		button.add_theme_stylebox_override("focus", _paper(Color.TRANSPARENT, BLUE))
		button.pressed.connect(action[1], CONNECT_ONE_SHOT)
		tools.add_child(button)
	if not message.is_empty():
		_label(message, 17)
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
		var at := int(game.slot.story.at)
		_label(line.text if original else captions.get(at, line.text), 26)
		if line.choices.is_empty():
			_button("继续", _next.bind(-1))
		for i in line.choices.size():
			_button(line.choices[i].label, _next.bind(i))
		if captions.has(at):
			_button("查看字幕 · " + caption_language if original else "查看原文", _toggle_original)
	# 翻页从首行读起，长稿不因默认焦点跳到末尾的选项。
	scroll.scroll_vertical = 0
	_focus_page(first_action, tools.get_child(0))


func _focus_page(action: Button, bookmark: Button) -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	if not is_instance_valid(action) or first_action != action or scroll.scroll_vertical > 0:
		return
	if action.get_global_rect().end.y <= scroll.get_global_rect().end.y:
		action.grab_focus()
	else:
		bookmark.grab_focus()
