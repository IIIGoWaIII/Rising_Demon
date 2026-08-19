extends AnimatableBody2D

## Moving platform — a port of the Unity "MovingPlatforms" script.
## The platform sits idle until the player is launched past it fast enough,
## then it travels back and forth between two Marker2D children named
## PointA and PointB. Because it is an AnimatableBody2D, the resting player
## is carried along while it moves.

@export var move_speed := 5.0
@export var trigger_velocity := 10.0

var moving := false
var toward_b := false
var has_triggered := false


func _physics_process(delta: float) -> void:
	var player := get_tree().get_first_node_in_group("player")
	if player == null:
		return

	# Trigger only on a fresh launch; re-arms once the player is at rest again.
	if not has_triggered and player.velocity.length() > trigger_velocity:
		moving = true
		has_triggered = true

	if moving:
		var target: Marker2D = $PointB if toward_b else $PointA
		global_position = global_position.move_toward(
			target.global_position, move_speed * delta
		)
		if global_position.distance_to(target.global_position) < 0.01:
			toward_b = not toward_b
			moving = false

	if player.velocity.length() < 0.01:
		has_triggered = false
