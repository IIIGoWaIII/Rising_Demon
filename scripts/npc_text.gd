extends Area2D

## NPC dialogue — a port of the Unity "NpcTxt" + "NpcTxtExitCheck" scripts.
## Shows the NPC's lines as a typewriter label while the player is inside the
## trigger area, advancing one line per re-entry. Progress is persisted via
## SaveManager so the dialogue continues where it left off across sessions.
##
## Expected node structure:
##   - CollisionShape2D  (trigger area)
##   - Label             (the dialogue text, named "Label")

@export var npc_index := 0
@export_multiline var lines: PackedStringArray = []

const CHARS_PER_SECOND := 20.0   # ~20 chars/s reveal rate
const CHAR_INTERVAL := 0.05      # reveal a character every 0.05 s
const HOLD_TIME := 5.0           # hold the finished line for ~5 s

var current_line := 0
var typing := false
var first_interaction := true
var did_exit := false
var char_timer := 0.0
var hold_timer := 0.0


func _ready() -> void:
	add_to_group("npc_text")
	if lines.is_empty():
		return
	$Label.visible = false
	current_line = SaveManager.get_npc_progress(npc_index)
	if current_line >= lines.size():
		current_line = lines.size() - 1
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _on_body_entered(body: Node2D) -> void:
	if body.name != "Player" or lines.is_empty():
		return

	if (not typing and current_line < lines.size() and did_exit) or first_interaction:
		current_line = min(current_line + 1, lines.size() - 1)
		typing = true
		char_timer = 0.0
		hold_timer = 0.0
		$Label.visible_characters = 0
		first_interaction = false
		SaveManager.set_npc_progress(npc_index, current_line)
		SaveManager.write_save()
		if current_line >= lines.size():
			current_line = lines.size() - 1


func _on_body_exited(body: Node2D) -> void:
	if body.name == "Player":
		did_exit = true


func _process(delta: float) -> void:
	if not typing:
		$Label.visible = false
		return

	$Label.visible = true
	$Label.text = lines[current_line]

	if $Label.visible_characters < $Label.text.length():
		char_timer += delta
		if char_timer >= CHAR_INTERVAL:
			char_timer = 0.0
			$Label.visible_characters += 1
	else:
		hold_timer += delta
		if hold_timer >= HOLD_TIME:
			typing = false
			did_exit = false
			$Label.visible = false


## Used by the pause-menu restart later: forget progress and start over.
func reset() -> void:
	current_line = 0
	typing = false
	did_exit = false
	char_timer = 0.0
	hold_timer = 0.0
	first_interaction = true
	$Label.visible = false
