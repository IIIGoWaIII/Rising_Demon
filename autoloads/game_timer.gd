extends Node

## GameTimer autoload — tracks the run clock. The timer accumulates
## `base_time` (persisted via SaveManager) plus live elapsed time while
## `ticking`. The live display can be toggled on/off.

var timer := 0.0
var base_time := 0.0
var start_time := 0.0
var ticking := false
var enabled := true


func _ready() -> void:
	base_time = SaveManager.get_timer()
	timer = base_time
	enabled = SaveManager.get_live_timer_enabled()


func _process(_delta: float) -> void:
	if ticking:
		timer = base_time + (Time.get_ticks_msec() / 1000.0 - start_time)


func start() -> void:
	if not ticking:
		ticking = true
		start_time = Time.get_ticks_msec() / 1000.0


func save() -> void:
	base_time = timer
	SaveManager.set_timer(timer)
	SaveManager.write_save()


func reset() -> void:
	timer = 0.0
	base_time = 0.0
	ticking = false


func formatted() -> String:
	var total := int(timer)
	var hours := int(float(total) / 3600.0)
	var minutes := int(float(total % 3600) / 60.0)
	var seconds := total % 60
	return "%02d:%02d:%02d" % [hours, minutes, seconds]


func set_enabled(b: bool) -> void:
	enabled = b
	SaveManager.set_live_timer_enabled(b)
	SaveManager.write_save()
