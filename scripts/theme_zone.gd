extends Area2D

## Reusable theme-zone trigger. Port of the Unity PlayBiomeTheme fade trigger:
## the player entering the zone fades music in, leaving fades it out.

@export var fade_duration := 1.0


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _on_body_entered(body: Node2D) -> void:
	if body.name == "Player":
		AudioManager.fade_music_in(fade_duration)


func _on_body_exited(body: Node2D) -> void:
	if body.name == "Player":
		AudioManager.fade_music_out(fade_duration)
