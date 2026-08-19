extends StaticBody2D

## Destroyable platform — a port of the Unity "DestroyablePlatforms" script.
## The player smashes it by landing on it hard (or otherwise hitting it with
## enough speed). Each hit fades the platform; when hits run out it breaks
## (collision disabled), then rebuilds after a short delay.
##
## Expected node structure:
##   - CollisionShape2D  (the solid platform)
##   - HitArea (Area2D, slightly larger CollisionShape2D so the player is
##     detected just before contact)
##   - optional Sprite2D / Polygon2D for visuals

@export var hit_points := 3
@export var hit_speed := 20.5

var hits := 0


func _ready() -> void:
	if has_node("HitArea"):
		$HitArea.body_entered.connect(_on_hit)


func _on_hit(body: Node2D) -> void:
	if body.name != "Player":
		return
	if not ("velocity" in body) or body.velocity.length() <= hit_speed:
		return

	hits += 1
	_fade_visuals(1.0 - float(hits) / float(hit_points))
	if hits >= hit_points:
		_break()


func _break() -> void:
	var shape := get_node_or_null("CollisionShape2D")
	if shape != null:
		shape.set_deferred("disabled", true)

	await get_tree().create_timer(1.0).timeout

	if shape != null:
		shape.set_deferred("disabled", false)
	hits = 0
	_fade_visuals(1.0)


func _fade_visuals(alpha: float) -> void:
	modulate.a = alpha
	for child in get_children():
		if child is Sprite2D or child is Polygon2D:
			child.modulate.a = alpha
