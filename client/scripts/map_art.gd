extends Control
## MapArt: draws the colony map with simple shapes, no image files.
##
## Everything is drawn in _draw() from the world state:
##   - the river's colour follows river_health (clear blue -> muddy brown)
##   - the colony shows one small icon per structure; broken ones are dimmed
## Call set_world() after each refresh; it triggers a redraw.
##
## Trees and rocks use a fixed random seed, so the map looks the same every
## time instead of reshuffling on each redraw.

const ZONE_FOREST := Rect2(20, 20, 250, 220)
const ZONE_QUARRY := Rect2(590, 20, 250, 220)
const ZONE_RIVER := Rect2(20, 400, 250, 220)
const ZONE_RUINS := Rect2(590, 400, 250, 220)
const ZONE_COLONY := Rect2(300, 190, 260, 260)

const GROUND := Color(0.24, 0.26, 0.2)
const RIVER_CLEAN := Color(0.2, 0.45, 0.75)
const RIVER_SICK := Color(0.42, 0.35, 0.22)

var river_health := 70
var structures: Array = []


func set_world(colony: Dictionary, structure_list: Array) -> void:
	river_health = int(colony.get("river_health", 70))
	structures = structure_list
	queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), GROUND)
	var rng := RandomNumberGenerator.new()
	rng.seed = 2147  # the year of the Withdrawal: same map every time
	_draw_forest(rng)
	_draw_quarry(rng)
	_draw_river()
	_draw_ruins(rng)
	_draw_colony()


# ---------------------------------------------------------------------------
# Zones
# ---------------------------------------------------------------------------

func _draw_forest(rng: RandomNumberGenerator) -> void:
	draw_rect(ZONE_FOREST, Color(0.17, 0.3, 0.17))
	for _i in 28:
		var p := ZONE_FOREST.position + Vector2(rng.randf_range(18, 232), rng.randf_range(18, 202))
		draw_rect(Rect2(p + Vector2(-2, 4), Vector2(4, 10)), Color(0.33, 0.22, 0.12))
		draw_circle(p, rng.randf_range(9, 15), Color(0.18, rng.randf_range(0.42, 0.55), 0.2))


func _draw_quarry(rng: RandomNumberGenerator) -> void:
	draw_rect(ZONE_QUARRY, Color(0.36, 0.36, 0.37))
	for _i in 16:
		var c := ZONE_QUARRY.position + Vector2(rng.randf_range(20, 230), rng.randf_range(20, 200))
		var r := rng.randf_range(8, 18)
		var rock := PackedVector2Array([
			c + Vector2(-r, r * 0.4), c + Vector2(-r * 0.5, -r * 0.7), c + Vector2(r * 0.6, -r * 0.8),
			c + Vector2(r, r * 0.2), c + Vector2(r * 0.3, r * 0.7),
		])
		var shade := rng.randf_range(0.5, 0.66)
		draw_colored_polygon(rock, Color(shade, shade, shade + 0.02))


func _draw_river() -> void:
	draw_rect(ZONE_RIVER, Color(0.3, 0.33, 0.22))  # the bank
	var health := clampf(river_health / 100.0, 0.0, 1.0)
	var water := RIVER_SICK.lerp(RIVER_CLEAN, health)
	var channel := Rect2(ZONE_RIVER.position + Vector2(0, 70), Vector2(ZONE_RIVER.size.x, 90))
	draw_rect(channel, water)
	for row in 3:
		var y := channel.position.y + 22 + row * 24
		var points := PackedVector2Array()
		for x in range(0, int(channel.size.x) + 1, 10):
			points.append(Vector2(channel.position.x + x, y + sin(x * 0.12 + row) * 3))
		draw_polyline(points, water.lightened(0.25), 1.5)
	# Reeds (fibre) along the banks
	for i in 12:
		var x := ZONE_RIVER.position.x + 12 + i * 20
		draw_line(Vector2(x, channel.end.y + 4), Vector2(x + 3, channel.end.y + 22), Color(0.55, 0.6, 0.3), 2)
		draw_line(Vector2(x + 6, channel.position.y - 4), Vector2(x + 4, channel.position.y - 20), Color(0.55, 0.6, 0.3), 2)


func _draw_ruins(rng: RandomNumberGenerator) -> void:
	draw_rect(ZONE_RUINS, Color(0.33, 0.27, 0.22))
	for _i in 7:
		var p := ZONE_RUINS.position + Vector2(rng.randf_range(15, 200), rng.randf_range(15, 170))
		var w := rng.randf_range(20, 45)
		var h := rng.randf_range(25, 55)
		draw_rect(Rect2(p, Vector2(w, h)), Color(0.48, 0.42, 0.38))
		# A broken top edge
		draw_colored_polygon(PackedVector2Array([
			p, p + Vector2(w * 0.4, -h * 0.25), p + Vector2(w * 0.6, 0),
		]), Color(0.48, 0.42, 0.38))
		draw_rect(Rect2(p + Vector2(w * 0.3, h * 0.3), Vector2(w * 0.25, h * 0.25)), Color(0.2, 0.17, 0.15))


# ---------------------------------------------------------------------------
# The colony and its structures
# ---------------------------------------------------------------------------

func _draw_colony() -> void:
	draw_rect(ZONE_COLONY, Color(0.55, 0.47, 0.34))
	draw_rect(ZONE_COLONY, Color(0.4, 0.33, 0.22), false, 3.0)
	# Structures sit in a grid below the colony title (the title is a Label).
	var cell := Vector2(48, 48)
	var origin := ZONE_COLONY.position + Vector2(14, 120)
	var columns := 5
	for i in structures.size():
		if i >= columns * 3:
			break  # room for 15 icons; the panel lists the rest
		var s: Dictionary = structures[i]
		var center := origin + Vector2((i % columns) * cell.x + cell.x / 2, floori(float(i) / columns) * cell.y + cell.y / 2)
		var working := int(s.get("condition", 100)) >= 50
		_draw_structure(str(s.get("structure_type", "")), center, working)


func _draw_structure(kind: String, c: Vector2, working: bool) -> void:
	var dim := 1.0 if working else 0.45
	match kind:
		"well":
			draw_circle(c, 14, Color(0.5, 0.5, 0.52) * dim)
			draw_circle(c, 9, Color(0.15, 0.3, 0.55) * dim)
		"cistern":
			draw_rect(Rect2(c - Vector2(16, 14), Vector2(32, 28)), Color(0.45, 0.47, 0.5) * dim)
			draw_rect(Rect2(c - Vector2(12, 4), Vector2(24, 14)), Color(0.2, 0.4, 0.7) * dim)
		"irrigated_plot":
			draw_rect(Rect2(c - Vector2(18, 14), Vector2(36, 28)), Color(0.35, 0.25, 0.15) * dim)
			for row in 3:
				draw_line(c + Vector2(-15, -8 + row * 8), c + Vector2(15, -8 + row * 8), Color(0.35, 0.65, 0.25) * dim, 3)
		"pump_house":
			draw_rect(Rect2(c - Vector2(16, 6), Vector2(32, 22)), Color(0.5, 0.4, 0.35) * dim)
			draw_colored_polygon(PackedVector2Array([c + Vector2(-19, -6), c + Vector2(0, -20), c + Vector2(19, -6)]),
				Color(0.35, 0.2, 0.15) * dim)
			draw_rect(Rect2(c + Vector2(8, -22), Vector2(6, 12)), Color(0.3, 0.3, 0.3) * dim)
		"filter_bed":
			draw_rect(Rect2(c - Vector2(18, 12), Vector2(36, 24)), Color(0.6, 0.55, 0.4) * dim)
			draw_rect(Rect2(c - Vector2(14, 8), Vector2(28, 16)), Color(0.3, 0.6, 0.7) * dim)
		_:
			draw_circle(c, 10, Color(0.8, 0.8, 0.8) * dim)
	if not working:
		# A red cross marks a structure that has stopped working.
		draw_line(c + Vector2(-10, -10), c + Vector2(10, 10), Color(0.9, 0.3, 0.25), 3)
		draw_line(c + Vector2(10, -10), c + Vector2(-10, 10), Color(0.9, 0.3, 0.25), 3)
