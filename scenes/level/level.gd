extends Node2D

## Test level controller: lazy vertical camera follow, ported from the Unity
## CameraPositionController. The camera only re-centers vertically when the
## player is at rest on the ground; while airborne it stays put.

const CAMERA_DISTANCE = 5.0
const FLY_UP_DURATION = 1.0
const FLY_DOWN_DURATION = 0.1

@onready var player = $Player
@onready var camera = $Camera

var moving := false
var camera_down := false
var start_time := 0.0
var old_y := 0.0


func _process(_delta: float) -> void:
	var now := Time.get_ticks_msec() / 1000.0

	if camera_down:
		# Fast fly-down: chase the player until they land and come to rest.
		var t := clampf((now - start_time) / FLY_DOWN_DURATION, 0.0, 1.0)
		var target_y: float = player.global_position.y - CAMERA_DISTANCE
		camera.position.y = lerpf(old_y, target_y, smoothstep(0.0, 1.0, t))
		if t >= 1.0 and player.is_grounded and player.velocity.length() < 0.01:
			camera_down = false
	elif player.is_grounded and player.velocity.length() < 0.01:
		# At rest on the ground: smoothly re-center the camera on the player.
		if not moving:
			moving = true
			start_time = now
			old_y = camera.position.y
		var t := clampf((now - start_time) / FLY_UP_DURATION, 0.0, 1.0)
		var target_y: float = player.global_position.y - CAMERA_DISTANCE
		camera.position.y = lerpf(old_y, target_y, smoothstep(0.0, 1.0, t))
		if t >= 1.0:
			moving = false
	# Vertical-only game: the camera X stays fixed at 0.
	camera.position.x = 0.0


func _on_camera_down_trigger_body_entered(body: Node) -> void:
	if body == player:
		camera_down = true
		moving = false
		start_time = Time.get_ticks_msec() / 1000.0
		old_y = camera.position.y