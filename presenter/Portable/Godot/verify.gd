extends SceneTree

var actions: Array = []


func _initialize() -> void:
	var source := FileAccess.get_file_as_string("res://story.json")
	var routes = JSON.parse_string(FileAccess.get_file_as_string("res://routes.json"))
	if not routes is Array or routes.is_empty():
		quit(1)
		return
	var ids := {}
	for route in routes:
		if not route is Dictionary or not route.get("id") is String or route.id.is_empty() or ids.has(route.id):
			quit(1)
			return
		ids[route.id] = true
		if not _replay(source, route):
			push_error("路线验证失败 " + str(route.id))
			quit(1)
			return
		print("SparkArc ", route.id, " actions=", actions.size())
	quit(0)


func _replay(source: String, route: Dictionary) -> bool:
	if not route.get("ending") is String or route.ending.is_empty() or not route.get("choices") is Array or not route.get("marks") is Array:
		return false
	actions.clear()
	var story = preload("res://spark_story.gd").new()
	story.action.connect(func(event, args):
		actions.append({"name": event, "args": args})
	)
	if not story.open_package(source):
		return false
	var seen := false
	var choice := 0
	for step in 4096:
		var line: Dictionary = story.current()
		if line.is_empty():
			return false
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
					if selected != -1:
						return false
					selected = i
			choice += 1
		if not story.advance(selected):
			return false
		var state: Dictionary = story.snapshot()
		if state.at == -1:
			if not seen or choice != route.choices.size() or actions != route.get("actions"):
				return false
			for mark in state.marks:
				if not route.marks.has(mark):
					return false
			return state.marks.size() == route.marks.size()
	return false
