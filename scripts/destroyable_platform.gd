extends StaticBody2D

## Destroyable platform — a port of the Unity "DestroyablePlatforms" script.
## The player smashes it by hitting it with enough speed. Each hit fades the
## platform; when hits run out it breaks (all collision disabled), then
## rebuilds after a short delay.
##
## Node structure (see destroyable_platform.tscn):
##   - CollisionShape2D  (the solid platform)
##   - HitArea (Area2D, slightly larger shape so the hit is detected just
##     before contact)

@export var hit_points := 3
@export var hit_speed := 20.5

var hits := 0
var broken := false


func _ready() -> void:
	$HitArea.body_entered.connect(_on_hit)


func _on_hit(body: Node2D) -> void:
	if broken or body.name != "Player":
		return
	if not ("velocity" in body) or body.velocity.length() <= hit_speed:
		return

	hits += 1
	_fade_visuals(1.0 - float(hits) / float(hit_points))
	if hits >= hit_points:
		_break()


func _break() -> void:
	broken = true
	for shape in _all_shapes():
		shape.set_deferred("disabled", true)
	$HitArea.set_deferred("monitoring", false)
	$HitArea.set_deferred("monitorable", false)

	await get_tree().create_timer(1.0).timeout

	hits = 0
	broken = false
	for shape in _all_shapes():
		shape.set_deferred("disabled", false)
	$HitArea.set_deferred("monitoring", true)
	$HitArea.set_deferred("monitorable", true)
	_fade_visuals(1.0)


func _all_shapes() -> Array[CollisionShape2D]:
	var shapes: Array[CollisionShape2D] = []
	if $CollisionShape2D is CollisionShape2D:
		shapes.append($CollisionShape2D)
	return shapes


func _fade_visuals(alpha: float) -> void:
	modulate.a = alpha
	for child in get_children():
		if child is Sprite2D or child is Polygon2D:
			child.modulate.a = alpha
