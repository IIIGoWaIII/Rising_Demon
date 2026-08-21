extends Node2D

## Test level controller: lazy vertical camera follow, ported from the Unity
## CameraPositionController. The camera only re-centers vertically when the
## player is at rest on the ground; while airborne it stays put. The fly-up
## never moves the camera downward.
##
## When the player falls out of the bottom of the view we start a fast chase
## (Unity used a trigger zone below the camera for this; a continuous check is
## more robust — it cannot be skipped by fast falls or missed entry events).

const CAMERA_DISTANCE = 5.0
const FLY_UP_DURATION = 0.25     # Unity scene: cameraFlyDurationUp 0.25
const FLY_DOWN_DURATION = 0.5    # Unity scene: cameraFlyDurationDown 0.5
const CHASE_OFFSET = 6.0         # player this far below the camera starts a chase

@onready var player = $Player
@onready var camera = $Camera

var moving := false
var camera_down := false
var start_time := 0.0
var old_y := 0.0


func _ready() -> void:
	# Match the Unity Start(): snap to the initial follow height.
	camera.position.y = player.global_position.y - CAMERA_DISTANCE
	old_y = camera.position.y


func _process(_delta: float) -> void:
	var now := Time.get_ticks_msec() / 1000.0

	if not camera_down and player.global_position.y > camera.position.y + CHASE_OFFSET:
		_start_chase()

	if camera_down:
		# Fast fly-down: chase the player until they land and come to rest.
		var t := clampf((now - start_time) / FLY_DOWN_DURATION, 0.0, 1.0)
		var target_y: float = player.global_position.y - CAMERA_DISTANCE
		camera.position.y = lerpf(old_y, target_y, smoothstep(0.0, 1.0, t))
		if player.is_grounded and player.velocity.length() < 0.01:
			camera_down = false
			moving = false
			old_y = camera.position.y
	elif player.is_grounded and player.velocity.length() < 0.01:
		# At rest on the ground: smoothly re-center the camera on the player.
		if not moving:
			moving = true
			start_time = now
			old_y = camera.position.y
		var t := clampf((now - start_time) / FLY_UP_DURATION, 0.0, 1.0)
		var target_y: float = player.global_position.y - CAMERA_DISTANCE
		if old_y > target_y:
			# Fly up only (in Godot's Y-down coordinates "up" is a smaller y).
			camera.position.y = lerpf(old_y, target_y, smoothstep(0.0, 1.0, t))
		if player.is_crouching:
			# Crouching snaps the camera instantly to the target height.
			camera.position.y = target_y
			old_y = target_y
			moving = false
		elif t >= 1.0:
			old_y = target_y
			moving = false
	# Vertical-only game: the camera X stays fixed at 0.
	camera.position.x = 0.0


func _start_chase() -> void:
	camera_down = true
	moving = false
	start_time = Time.get_ticks_msec() / 1000.0
	old_y = camera.position.y


## Snap the camera back onto the player (used by Restart Run).
func reset_camera() -> void:
	camera_down = false
	moving = false
	camera.position.y = player.global_position.y - CAMERA_DISTANCE
	old_y = camera.position.y
