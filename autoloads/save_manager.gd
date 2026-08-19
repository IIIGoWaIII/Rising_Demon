extends Node

## SaveManager autoload — persists player/game state to user://save.json.
## Works on desktop and on the web (user:// maps to IndexedDB in the web export).

const SAVE_PATH := "user://save.json"

var data: Dictionary = {
	"position": {"x": 0.0, "y": 0.0},
	"facing_right": true,
	"jumps_count": 0,
	"falls_count": 0,
	"timer": 0.0,
	"music_volume": 1.0,
	"sfx_volume": 1.0,
	"live_timer_enabled": false,
	"npc_progress": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
}


func _ready() -> void:
	load_save()


func load_save() -> void:
	if not FileAccess.file_exists(SAVE_PATH):
		return

	var file := FileAccess.open(SAVE_PATH, FileAccess.READ)
	if file == null:
		return

	var parsed = JSON.parse_string(file.get_as_text())
	file.close()

	if typeof(parsed) != TYPE_DICTIONARY:
		return

	# Merge parsed data over the defaults so any missing keys fall back
	# to the default values (e.g. new keys added in later versions).
	for key: Variant in parsed:
		data[key] = parsed[key]


func write_save() -> void:
	var file := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if file == null:
		push_error("SaveManager: could not open save file for writing.")
		return

	file.store_string(JSON.stringify(data))
	file.close()


# --- Typed helpers. These only mutate `data`; callers call write_save(). ---

func set_position(pos: Vector2, facing_right: bool) -> void:
	data["position"] = {"x": pos.x, "y": pos.y}
	data["facing_right"] = facing_right


func get_position() -> Vector2:
	var p: Dictionary = data.get("position", {})
	return Vector2(float(p.get("x", 0.0)), float(p.get("y", 0.0)))


func get_facing_right() -> bool:
	return bool(data.get("facing_right", true))


func set_jumps_count(n: int) -> void:
	data["jumps_count"] = n


func get_jumps_count() -> int:
	return int(data.get("jumps_count", 0))


func set_falls_count(n: int) -> void:
	data["falls_count"] = n


func get_falls_count() -> int:
	return int(data.get("falls_count", 0))


func set_timer(t: float) -> void:
	data["timer"] = t


func get_timer() -> float:
	return float(data.get("timer", 0.0))


func set_music_volume(v: float) -> void:
	data["music_volume"] = v


func get_music_volume() -> float:
	return float(data.get("music_volume", 1.0))


func set_sfx_volume(v: float) -> void:
	data["sfx_volume"] = v


func get_sfx_volume() -> float:
	return float(data.get("sfx_volume", 1.0))


func set_live_timer_enabled(b: bool) -> void:
	data["live_timer_enabled"] = b


func get_live_timer_enabled() -> bool:
	return bool(data.get("live_timer_enabled", false))


func set_npc_progress(index: int, value: int) -> void:
	var progress: Array = data.get("npc_progress", [])
	if index >= 0 and index < progress.size():
		progress[index] = value


func get_npc_progress(index: int) -> int:
	var progress: Array = data.get("npc_progress", [])
	if index >= 0 and index < progress.size():
		return int(progress[index])
	return 0


func reset_npc_progress() -> void:
	data["npc_progress"] = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
