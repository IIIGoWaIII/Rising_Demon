extends Node

## AudioManager autoload — centralizes SFX playback, music playback, and
## music/SFX bus volume control. Volumes are sourced from SaveManager.

const MUSIC_STREAM := "res://assets/audio/music/witness---extended-version by oliver-michael Artlist.mp3"
const MUSIC_VOLUME := 0.507      # Unity Hell Biome Theme AudioSource volume

const SFX_STREAMS := {
	"jump": "res://assets/audio/jump.wav",
	"collision": "res://assets/audio/collision.wav",
	"gigafall": "res://assets/audio/giga_fall.wav",
	"button_click": "res://assets/audio/button_click.wav",
}

var _music_bus := -1
var _sfx_bus := -1
var _music_player: AudioStreamPlayer
var _sfx_players: Dictionary = {}
var _fade_tween: Tween


func _ready() -> void:
	_music_bus = _ensure_bus("Music")
	_sfx_bus = _ensure_bus("SFX")

	AudioServer.set_bus_volume_db(_music_bus, linear_to_db(SaveManager.get_music_volume()))
	AudioServer.set_bus_volume_db(_sfx_bus, linear_to_db(SaveManager.get_sfx_volume()))

	for sfx_name: String in SFX_STREAMS:
		var player := AudioStreamPlayer.new()
		player.stream = load(SFX_STREAMS[sfx_name]) as AudioStream
		player.bus = "SFX"
		add_child(player)
		_sfx_players[sfx_name] = player

	_music_player = AudioStreamPlayer.new()
	_music_player.stream = load(MUSIC_STREAM) as AudioStream
	_music_player.bus = "Music"
	_music_player.volume_db = linear_to_db(MUSIC_VOLUME)
	add_child(_music_player)


func _ensure_bus(bus_name: String) -> int:
	var idx := AudioServer.get_bus_index(bus_name)
	if idx == -1:
		idx = AudioServer.bus_count
		AudioServer.add_bus()
		AudioServer.set_bus_name(idx, bus_name)
	AudioServer.set_bus_send(idx, "Master")
	return idx


func play(sfx_name: String) -> void:
	var player: AudioStreamPlayer = _sfx_players.get(sfx_name)
	if player == null:
		push_warning("AudioManager: unknown SFX '%s'" % sfx_name)
		return
	player.play()


func play_music() -> void:
	_music_player.play()


func stop_music() -> void:
	_music_player.stop()


func set_music_volume(v: float) -> void:
	AudioServer.set_bus_volume_db(_music_bus, linear_to_db(v))


func set_sfx_volume(v: float) -> void:
	AudioServer.set_bus_volume_db(_sfx_bus, linear_to_db(v))


func fade_music_in(duration: float) -> void:
	_kill_fade()
	_music_player.play()
	var bus := AudioServer.get_bus_index("Music")
	_fade_tween = create_tween()
	_fade_tween.tween_method(
		_set_bus_volume.bind(bus),
		AudioServer.get_bus_volume_db(bus),
		linear_to_db(SaveManager.get_music_volume()),
		duration
	)


func fade_music_out(duration: float) -> void:
	_kill_fade()
	var bus := AudioServer.get_bus_index("Music")
	_fade_tween = create_tween()
	_fade_tween.tween_method(
		_set_bus_volume.bind(bus),
		AudioServer.get_bus_volume_db(bus),
		linear_to_db(0.0001),
		duration
	)
	_fade_tween.tween_callback(stop_music)


func _set_bus_volume(volume_db: float, bus: int) -> void:
	# tween_method supplies the interpolated volume as the first argument.
	AudioServer.set_bus_volume_db(bus, volume_db)


func _kill_fade() -> void:
	if _fade_tween != null and _fade_tween.is_valid():
		_fade_tween.kill()
