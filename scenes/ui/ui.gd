extends CanvasLayer

## UI overlay — port of the Unity LiveTimer, Stats, PauseMenu and SettingsMenu.
## Lives above the whole game and keeps working while the game is paused
## (process_mode = ALWAYS on the root).

const RESTART_POSITION := Vector2(1.18, 4.681)   # Unity RestartRun spawn point
const FONT_PIXEL := "res://assets/fonts/Pixellari.ttf"

@onready var stats_label: Label = $StatsLabel
@onready var pause_button: TextureButton = $PauseButton
@onready var pause_menu: Control = $PauseMenu
@onready var settings_panel: Control = $SettingsPanel
@onready var credits_panel: Control = $CreditsPanel
@onready var resume_button: Button = $PauseMenu/Center/VBox/ResumeButton
@onready var settings_button: Button = $PauseMenu/Center/VBox/SettingsButton
@onready var credits_button: Button = $PauseMenu/Center/VBox/CreditsButton
@onready var restart_button: Button = $PauseMenu/Center/VBox/RestartButton
@onready var wipe_save_button: Button = $PauseMenu/Center/VBox/WipeSaveButton
@onready var music_slider: HSlider = $SettingsPanel/Center/VBox/MusicRow/MusicSlider
@onready var sfx_slider: HSlider = $SettingsPanel/Center/VBox/SfxRow/SFXSlider
@onready var live_timer_toggle: CheckButton = $SettingsPanel/Center/VBox/LiveTimerToggle
@onready var back_button: Button = $SettingsPanel/Center/VBox/BackButton
@onready var credits_back_button: Button = $CreditsPanel/Center/VBox/BackButton
@onready var player = _resolve_player()
@onready var level = _resolve_level()


func _ready() -> void:
	# Load saved settings into the controls.
	music_slider.value = SaveManager.get_music_volume()
	sfx_slider.value = SaveManager.get_sfx_volume()
	live_timer_toggle.button_pressed = SaveManager.get_live_timer_enabled()

	# Wire up signals.
	pause_button.pressed.connect(_on_pause_pressed)
	resume_button.pressed.connect(_on_resume)
	settings_button.pressed.connect(_on_settings_pressed)
	credits_button.pressed.connect(_on_credits_pressed)
	back_button.pressed.connect(_on_back_pressed)
	credits_back_button.pressed.connect(_on_credits_back_pressed)
	restart_button.pressed.connect(_on_restart)
	wipe_save_button.pressed.connect(_on_wipe_save)
	music_slider.value_changed.connect(_on_music_changed)
	sfx_slider.value_changed.connect(_on_sfx_changed)
	live_timer_toggle.toggled.connect(_on_live_timer_toggled)


func _process(_delta: float) -> void:
	if player == null:
		return
	var text := ""
	if GameTimer.enabled:
		text += "Time: " + GameTimer.formatted() + "\n"
	text += "Jumps: " + str(player.jumps_count) + "\n"
	text += "Falls: " + str(player.falls_count)
	stats_label.text = text


func _resolve_player():
	var found := get_tree().get_first_node_in_group("player")
	if found == null:
		found = get_node_or_null("../Player")
	return found


func _resolve_level():
	return get_node_or_null("../")


# --- Pause menu ---

func _on_pause_pressed() -> void:
	AudioManager.play("button_click")
	get_tree().paused = true
	pause_button.hide()
	pause_menu.show()


func _on_resume() -> void:
	AudioManager.play("button_click")
	get_tree().paused = false
	pause_menu.hide()
	pause_button.show()


func _on_settings_pressed() -> void:
	AudioManager.play("button_click")
	pause_menu.hide()
	settings_panel.show()


func _on_credits_pressed() -> void:
	AudioManager.play("button_click")
	pause_menu.hide()
	credits_panel.show()


func _on_back_pressed() -> void:
	AudioManager.play("button_click")
	settings_panel.hide()
	pause_menu.show()


func _on_credits_back_pressed() -> void:
	AudioManager.play("button_click")
	credits_panel.hide()
	pause_menu.show()


func _on_restart() -> void:
	AudioManager.play("button_click")
	get_tree().paused = false
	pause_menu.hide()
	pause_button.show()

	GameTimer.reset()

	if player != null:
		player.global_position = RESTART_POSITION
		player.velocity = Vector2.ZERO
		player.is_grounded = true
		player.is_crouching = false
		player.dragging = false
		player.gigafall_active = false
		player.jumps_count = 0
		player.falls_count = 0
		player.get_node("Sprite").flip_h = true   # face left, like the original

	SaveManager.set_position(RESTART_POSITION, false)
	SaveManager.set_jumps_count(0)
	SaveManager.set_falls_count(0)
	SaveManager.set_timer(0.0)
	SaveManager.reset_npc_progress()
	SaveManager.write_save()

	for npc in get_tree().get_nodes_in_group("npc_text"):
		npc.reset()

	if level != null:
		level.reset_camera()


func _on_wipe_save() -> void:
	# The Unity original shipped this button without any logic; we make it work.
	AudioManager.play("button_click")
	SaveManager.data = {
		"position": {"x": RESTART_POSITION.x, "y": RESTART_POSITION.y},
		"facing_right": false,
		"jumps_count": 0,
		"falls_count": 0,
		"timer": 0.0,
		"music_volume": music_slider.value,
		"sfx_volume": sfx_slider.value,
		"live_timer_enabled": live_timer_toggle.button_pressed,
		"npc_progress": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
	}
	SaveManager.write_save()

	if player != null:
		player.global_position = RESTART_POSITION
		player.velocity = Vector2.ZERO
		player.is_grounded = true
		player.is_crouching = false
		player.dragging = false
		player.gigafall_active = false
		player.jumps_count = 0
		player.falls_count = 0
		player.get_node("Sprite").flip_h = true

	GameTimer.reset()

	for npc in get_tree().get_nodes_in_group("npc_text"):
		npc.reset()

	if level != null:
		level.reset_camera()


# --- Settings ---

func _on_music_changed(value: float) -> void:
	AudioManager.set_music_volume(value)
	SaveManager.set_music_volume(value)
	SaveManager.write_save()


func _on_sfx_changed(value: float) -> void:
	AudioManager.set_sfx_volume(value)
	SaveManager.set_sfx_volume(value)
	SaveManager.write_save()


func _on_live_timer_toggled(pressed: bool) -> void:
	GameTimer.set_enabled(pressed)
