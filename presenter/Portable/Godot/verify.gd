extends SceneTree

var lights := 0


func _initialize() -> void:
	var source := FileAccess.get_file_as_string("res://story.json")
	var routes = JSON.parse_string(FileAccess.get_file_as_string("res://routes.json"))
	if not routes is Array or routes.is_empty():
		quit(1)
		return
	for route in routes:
		if not _replay(source, route):
			push_error("路线验证失败 " + str(route.id))
			quit(1)
			return
		print("SparkArc ", route.id, " light=", lights)
	quit(0)


func _replay(source: String, route: Dictionary) -> bool:
	lights = 0
	var story = preload("res://spark_story.gd").new()
	story.action.connect(func(event, args):
		if event == "light" and args == ["main"]:
			lights += 1
	)
	if not story.open_package(source):
		return false
	var seen := false
	var choice := 0
	for step in 128:
		var line: Dictionary = story.current()
		if line.is_empty():
			return seen and choice == route.choices.size() and lights == route.lights and story.snapshot().marks.has("fog_final")
		if route.ending in line.text:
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
					selected = i
			choice += 1
		if not story.advance(selected):
			return false
	return false
