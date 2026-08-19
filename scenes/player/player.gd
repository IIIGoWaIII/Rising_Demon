extends CharacterBody2D

## Player controller for the slingshot climber — a faithful port of the Unity
## original. All physics is in world units (25 px = 1 world unit); sprites are
## rendered at 1/25 scale.

# Physics constants (match the original Unity numbers).
const GRAVITY := 29.43            # Unity 9.81 * gravityScale 3
const POWER := 10.0
const MAX_DRAG := 5.0
const WALL_RESTITUTION := 0.3
const GIGAFALL_SPEED := 20.0      # velocity.y > 20 (fast fall) triggers gigafall

# Public state read by the level / camera scripts.
var is_grounded := false
var is_crouching := false
var gigafall_active := false
var gigajump_dust := false
var jumps_count := 0
var falls_count := 0

# Drag / slingshot input state.
var dragging := false
var pressed_prev := false
var drag_start := Vector2.ZERO
var drag_current := Vector2.ZERO

# Current animation name, for change detection.
var current_anim := ""

# True while the body was touching a wall on the previous physics frame, so the
# collision sound only plays once per new contact (like Unity's OnCollisionEnter2D).
var _wall_contact_prev := false


func _ready() -> void:
	add_to_group("player")
	_build_sprite_frames()
	$Sprite.play("idle")
	jumps_count = SaveManager.get_jumps_count()
	falls_count = SaveManager.get_falls_count()
	global_position = SaveManager.get_position()
	$Sprite.flip_h = not SaveManager.get_facing_right()


func _process(_delta: float) -> void:
	_handle_drag_input()
	_update_animation()


func _physics_process(delta: float) -> void:
	# At rest on the ground: apply no gravity and do not move. The player only
	# becomes airborne again via a slingshot launch (drag release), which sets
	# velocity and is_grounded = false in _handle_drag_input.
	if is_grounded:
		_wall_contact_prev = false
		_update_animation()
		return

	var prev_velocity := velocity

	velocity.y += GRAVITY * delta

	var collision := move_and_collide(velocity * delta)

	if collision:
		var collider := collision.get_collider()
		var layer: int = collider.collision_layer
		var n := collision.get_normal()

		if layer & (2 | 32):
			# Ground or Platform: only land when standing on the top surface
			# (collision normal points up). Hitting the underside or a side of a
			# platform body bounces instead of grounding the player.
			if n.y < -0.5:
				if prev_velocity.y > GIGAFALL_SPEED:
					AudioManager.play("gigafall")
					falls_count += 1
					SaveManager.set_falls_count(falls_count)
					SaveManager.write_save()
					gigajump_dust = false
				velocity = Vector2.ZERO
				is_grounded = true
				gigafall_active = false
				_wall_contact_prev = false
				SaveManager.set_position(global_position, not $Sprite.flip_h)
				SaveManager.write_save()
				GameTimer.save()
			else:
				velocity = _bounce_velocity(velocity, n, WALL_RESTITUTION)
				if not _wall_contact_prev:
					AudioManager.play("collision")
				_wall_contact_prev = true
		elif layer & 4:
			# Wall: bounce with restitution along the surface normal (so hitting a
			# horizontal underside also kills the vertical velocity). Do NOT land.
			velocity = _bounce_velocity(velocity, n, WALL_RESTITUTION)
			if not _wall_contact_prev:
				AudioManager.play("collision")
			_wall_contact_prev = true
		elif layer & 8:
			# Slope: frictionless slide along the surface (no bounce, no grounding).
			velocity = velocity - velocity.dot(n) * n
			_wall_contact_prev = false

	if not collision:
		_wall_contact_prev = false

	# Gigafall triggers on a fast fall.
	if velocity.y > GIGAFALL_SPEED:
		gigafall_active = true
		gigajump_dust = true

	_update_animation()


func _bounce_velocity(v: Vector2, n: Vector2, restitution: float) -> Vector2:
	# Reflect the component of velocity along the surface normal with the given
	# restitution, leaving the tangential component untouched. This resolves both
	# side-wall and underside hits; for a pure horizontal side hit it reduces to
	# v.x = -v.x * restitution, matching the original port behavior.
	var into_surface := v.dot(n)
	if into_surface >= 0.0:
		return v
	return v - (1.0 + restitution) * into_surface * n


func _handle_drag_input() -> void:
	var pressed := Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)

	if pressed and not pressed_prev and is_grounded:
		# Press while grounded: begin dragging (crouch).
		dragging = true
		is_crouching = true
		drag_start = get_global_mouse_position()
		drag_current = drag_start
		$DragLine.points = [$DragLine.to_local(drag_start), $DragLine.to_local(drag_start)]
		$DragLine.visible = true
		$DragCircle.global_position = drag_start
		$DragCircle.visible = true
	elif pressed and dragging:
		# Continue dragging, limited to MAX_DRAG.
		drag_current = drag_start + (get_global_mouse_position() - drag_start).limit_length(MAX_DRAG)
		$DragLine.points = [$DragLine.to_local(drag_start), $DragLine.to_local(drag_current)]
		$DragCircle.global_position = drag_current
		$Sprite.flip_h = drag_start.x > drag_current.x
	elif not pressed and pressed_prev and dragging:
		# Released: launch if the drag was downward, otherwise just un-crouch.
		if drag_current.y > drag_start.y:
			var force := (drag_start - drag_current) * POWER
			velocity = force
			is_grounded = false
			is_crouching = false
			gigafall_active = false
			gigajump_dust = false
			AudioManager.play("jump")
			jumps_count += 1
			GameTimer.start()
			SaveManager.set_jumps_count(jumps_count)
			SaveManager.write_save()
		else:
			is_crouching = false
		dragging = false
		$DragLine.visible = false
		$DragCircle.visible = false

	pressed_prev = pressed


func _update_animation() -> void:
	var new_anim := ""

	if is_crouching:
		new_anim = "crouch"
		gigafall_active = false
	elif gigafall_active:
		new_anim = "gigafall"
	elif is_grounded:
		if velocity.length() > 0.1:
			new_anim = "sliding"
		else:
			new_anim = "idle"
	else:
		# Airborne.
		if velocity.y < 0.0:
			new_anim = "jump"
		else:
			new_anim = "falling"

	if new_anim != current_anim:
		current_anim = new_anim
		$Sprite.play(new_anim)


func _build_sprite_frames() -> void:
	var sheet := load("res://assets/sprites/player/character_spritesheet.png") as Texture2D
	var giga := load("res://assets/sprites/player/gigafall.png") as Texture2D

	var frames := SpriteFrames.new()

	var anims := {
		"idle": [0, 32, 64, 96],
		"crouch": [128, 160, 192, 224],
		"jump": [288],
		"falling": [256],
		"sliding": [256],
	}
	for anim_name: String in anims:
		frames.add_animation(anim_name)
		frames.set_animation_speed(anim_name, 12.0)
		for x: int in anims[anim_name]:
			var at := AtlasTexture.new()
			at.atlas = sheet
			at.region = Rect2(x, 0, 32, 32)
			frames.add_frame(anim_name, at)

	frames.add_animation("gigafall")
	frames.set_animation_speed("gigafall", 12.0)
	frames.add_frame("gigafall", giga)

	$Sprite.sprite_frames = frames
