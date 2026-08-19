extends CanvasLayer

## UI overlay for the slingshot climber — port of the Unity LiveTimer,
## Stats, PauseMenu and SettingsMenu. Lives above the whole game and keeps
## working while the game is paused (process_mode = ALWAYS on the root).

const FONT_PATH := "res://assets/fonts/Pixellari.ttf"

@onready var stats_label: Label = $StatsLabel
@onready var pause_button: TextureButton = $PauseButton
@onready var pause_menu: PanelContainer = $PauseMenu
@onready var settings_panel: PanelContainer = $SettingsPanel
@onready var resume_button: Button = $PauseMenu/VBox/ResumeButton
@onready var settings_button: Button = $PauseMenu/VBox/SettingsButton
@onready var restart_button: Button = $PauseMenu/VBox/RestartButton
@onready var music_slider: HSlider = $SettingsPanel/VBox/MusicSlider
@onready var sfx_slider: HSlider = $SettingsPanel/VBox/SFXSlider
@onready var live_timer_toggle: CheckButton = $SettingsPanel/VBox/LiveTimerToggle
@onready var back_button: Button = $SettingsPanel/VBox/BackButton
@onready var player = _resolve_player()


func _ready() -> void:
	_apply_pixel_font()

	# Load saved settings into the controls.
	music_slider.value = SaveManager.get_music_volume()
	sfx_slider.value = SaveManager.get_sfx_volume()
	live_timer_toggle.button_pressed = SaveManager.get_live_timer_enabled()

	# Wire up signals.
	pause_button.pressed.connect(_on_pause_pressed)
	resume_button.pressed.connect(_on_resume)
	settings_button.pressed.connect(_on_settings_pressed)
	back_button.pressed.connect(_on_back_pressed)
	restart_button.pressed.connect(_on_restart)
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
	# The UI lives as a sibling of the Player under the Level root.
	var found := get_tree().get_first_node_in_group("player")
	if found == null:
		found = get_node_or_null("../Player")
	return found


func _apply_pixel_font() -> void:
	var pixel_font := load(FONT_PATH) as FontFile
	if pixel_font == null:
		push_warning("UI: could not load font at %s" % FONT_PATH)
		return

	var text_controls := [
		stats_label,
		resume_button,
		settings_button,
		restart_button,
		live_timer_toggle,
		back_button,
	]
	for control: Control in text_controls:
		control.add_theme_font_override("font", pixel_font)
		control.add_theme_font_size_override("font_size", 24)
	stats_label.add_theme_font_size_override("font_size", 20)


# --- Pause menu ---

func _on_pause_pressed() -> void:
	get_tree().paused = true
	pause_menu.show()


func _on_resume() -> void:
	get_tree().paused = false
	pause_menu.hide()


func _on_settings_pressed() -> void:
	pause_menu.hide()
	settings_panel.show()


func _on_back_pressed() -> void:
	settings_panel.hide()
	pause_menu.show()


func _on_restart() -> void:
	get_tree().paused = false
	pause_menu.hide()

	GameTimer.reset()

	if player != null:
		player.global_position = Vector2(0, 0)
		player.jumps_count = 0
		player.falls_count = 0
		player.velocity = Vector2.ZERO

	SaveManager.set_jumps_count(0)
	SaveManager.set_falls_count(0)
	SaveManager.set_timer(0.0)
	SaveManager.reset_npc_progress()
	SaveManager.write_save()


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
