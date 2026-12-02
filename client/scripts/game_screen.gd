extends Control
## GameScreen: the colony map, HUD, building, missions and the Witness's memories.
##
## Every action goes to the server as a command. The screen then shows
## whatever the server says happened: the client never changes the world itself.
##
## Layout (1280 x 720):
##   +---------------------------------- HUD ----------------------------------+
##   | map (860 x 640)                            | side panel (390 wide)      |
##   |  Forest            Quarry                  |  settler, inventory        |
##   |          Colony                            |  build buttons             |
##   |  Riverbank  toasts  Ruins                  |  missions, memories        |
##   +--------------------------------------------+  facilitator tools         +

signal logged_out
signal needs_new_settler

const UI = preload("res://scripts/ui.gd")

## Display copy of build costs, for button labels only. The SERVER decides what
## is allowed and what it costs; if the two ever disagree, the server's error wins.
const STRUCTURES := [
	{"key": "well", "name": "Well", "cost": "10 stone, 5 timber"},
	{"key": "cistern", "name": "Cistern", "cost": "20 stone, 10 timber"},
	{"key": "irrigated_plot", "name": "Irrigated plot", "cost": "10 timber, 5 fibre"},
	{"key": "pump_house", "name": "Pump House", "cost": "30 metal, 20 stone (needs Industrial)"},
	{"key": "filter_bed", "name": "Filter Bed", "cost": "15 stone, 10 fibre (needs Filtration)"},
]
const STRUCTURE_NAMES := {
	"well": "Well", "cistern": "Cistern", "irrigated_plot": "Irrigated plot",
	"pump_house": "Pump House", "filter_bed": "Filter Bed",
}
const ZONES := [
	{"source": "forest", "title": "Forest", "yields": "timber", "rect": Rect2(20, 20, 250, 220), "color": Color(0.2, 0.42, 0.24)},
	{"source": "quarry", "title": "Quarry", "yields": "stone", "rect": Rect2(590, 20, 250, 220), "color": Color(0.45, 0.46, 0.48)},
	{"source": "riverbank", "title": "Riverbank", "yields": "fibre", "rect": Rect2(20, 400, 250, 220), "color": Color(0.18, 0.36, 0.58)},
	{"source": "ruins", "title": "Ruins", "yields": "metal", "rect": Rect2(590, 400, 250, 220), "color": Color(0.42, 0.31, 0.24)},
]
const COLONY_RECT := Rect2(300, 190, 260, 260)
const MAP_ORIGIN := Vector2(10, 54)
const MAP_SIZE := Vector2(860, 640)
const TOAST_SECONDS := 5.0

var _busy := false
var _sealed := false

# HUD and panel widgets
var _hud: Label
var _who: Label
var _inventory_label: Label
var _structures_label: Label
var _missions_box: VBoxContainer
var _memories_box: VBoxContainer
var _build_buttons: Array[Button] = []
var _sealed_box: VBoxContainer
var _toasts: VBoxContainer
var _settler: ColorRect
var _archive: Array = []


# ---------------------------------------------------------------------------
# Building the screen
# ---------------------------------------------------------------------------

func _ready() -> void:
	_build_hud()
	_build_map()
	_build_panel()
	_refresh()


func _build_hud() -> void:
	var bar := PanelContainer.new()
	bar.add_theme_stylebox_override("panel", UI.panel(Color(0.08, 0.1, 0.12)))
	bar.position = Vector2(0, 0)
	bar.size = Vector2(1280, 44)
	add_child(bar)
	var row := HBoxContainer.new()
	bar.add_child(row)
	_hud = UI.label("Loading…", 16)
	_hud.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(_hud)
	_who = UI.label("", 14, UI.MUTED)
	row.add_child(_who)


func _build_map() -> void:
	var map := Control.new()
	map.position = MAP_ORIGIN
	map.size = MAP_SIZE
	add_child(map)

	var ground := ColorRect.new()
	ground.color = Color(0.24, 0.26, 0.2)
	ground.size = MAP_SIZE
	map.add_child(ground)

	for zone in ZONES:
		var rect: Rect2 = zone["rect"]
		var area := ColorRect.new()
		area.color = zone["color"]
		area.position = rect.position
		area.size = rect.size
		map.add_child(area)

		var text := UI.label("%s\ngather %s" % [zone["title"], zone["yields"]], 18)
		text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		text.size = rect.size
		area.add_child(text)

		# An invisible button over the whole zone makes it clickable.
		var click := Button.new()
		click.flat = true
		click.size = rect.size
		click.tooltip_text = "Gather %s" % zone["yields"]
		click.pressed.connect(_gather.bind(zone["source"], rect.get_center()))
		area.add_child(click)

	var colony := ColorRect.new()
	colony.color = Color(0.55, 0.47, 0.34)
	colony.position = COLONY_RECT.position
	colony.size = COLONY_RECT.size
	map.add_child(colony)
	var colony_title := UI.label("The colony", 18, Color(0.1, 0.08, 0.05))
	colony_title.position = Vector2(12, 8)
	colony.add_child(colony_title)
	_structures_label = UI.wrapped("No structures yet.", 14, Color(0.12, 0.1, 0.07))
	_structures_label.position = Vector2(12, 40)
	_structures_label.size = Vector2(COLONY_RECT.size.x - 24, COLONY_RECT.size.y - 50)
	colony.add_child(_structures_label)

	_settler = ColorRect.new()
	_settler.color = UI.ACCENT
	_settler.size = Vector2(18, 18)
	_settler.position = COLONY_RECT.get_center() - _settler.size / 2
	map.add_child(_settler)

	_toasts = VBoxContainer.new()
	_toasts.position = Vector2(280, 460)
	_toasts.size = Vector2(300, 170)
	_toasts.add_theme_constant_override("separation", 4)
	map.add_child(_toasts)


func _build_panel() -> void:
	var frame := PanelContainer.new()
	frame.add_theme_stylebox_override("panel", UI.panel(Color(0.08, 0.1, 0.12)))
	frame.position = Vector2(880, 54)
	frame.size = Vector2(390, 656)
	add_child(frame)

	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	frame.add_child(scroll)

	var box := VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 8)
	scroll.add_child(box)

	box.add_child(UI.section("Inventory"))
	_inventory_label = UI.label("…", 15)
	box.add_child(_inventory_label)

	box.add_child(UI.section("Build"))
	for s in STRUCTURES:
		var b := UI.button("%s  (%s)" % [s["name"], s["cost"]], _build.bind(s["key"]))
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_build_buttons.append(b)
		box.add_child(b)

	_sealed_box = VBoxContainer.new()
	_sealed_box.visible = false
	_sealed_box.add_child(UI.wrapped("This Charter has been sealed. Your settler's story is now history.", 14, UI.ACCENT))
	_sealed_box.add_child(UI.button("Settle in the new Charter", func() -> void: needs_new_settler.emit()))
	box.add_child(_sealed_box)

	box.add_child(UI.section("Inherited missions"))
	_missions_box = VBoxContainer.new()
	box.add_child(_missions_box)

	box.add_child(UI.section("The Witness remembers"))
	_memories_box = VBoxContainer.new()
	box.add_child(_memories_box)
	box.add_child(UI.button("Open the full archive", _open_archive))

	if Session.is_facilitator():
		box.add_child(HSeparator.new())
		box.add_child(UI.section("Facilitator"))
		box.add_child(UI.button("Advance 1 day", _advance.bind(1)))
		box.add_child(UI.button("Advance 5 days", _advance.bind(5)))
		box.add_child(UI.button("Seal this Charter", _seal))

	box.add_child(HSeparator.new())
	var row := HBoxContainer.new()
	row.add_child(UI.button("Refresh", _refresh))
	row.add_child(UI.button("Log out", func() -> void: logged_out.emit()))
	box.add_child(row)


# ---------------------------------------------------------------------------
# Reading the world
# ---------------------------------------------------------------------------

func _refresh() -> void:
	var colony_id := Session.colony_id()
	var colony: Dictionary = await Api.get_json("/colonies/%s" % colony_id, false)
	if not _check(colony):
		return
	_show_colony(colony["data"])
	_show_structures(colony["data"]["structures"])

	var me: Dictionary = await Api.get_json("/characters/%s" % Session.character_id(), false)
	if _check(me):
		_show_inventory(me["data"]["inventory"])

	var charter: Dictionary = await Api.get_json("/charters/%s" % Session.charter_id, false)
	if _check(charter):
		_set_sealed(str(charter["data"]["status"]) != "open")
		_who.text = "%s · Charter %d" % [Session.character.get("name", "?"), int(charter["data"]["number"])]

	var missions: Dictionary = await Api.get_json("/charters/%s/missions" % Session.charter_id, false)
	if _check(missions):
		_show_missions(missions["data"])

	var archive: Dictionary = await Api.get_json("/colonies/%s/archive" % colony_id, false)
	if _check(archive):
		_archive = archive["data"]["seeds"]
		_show_memories()


func _show_colony(c: Dictionary) -> void:
	var drift := int(c["river_health_drift"])
	_hud.text = "Day %d  ·  %s  ·  Water %d / %d  (stored %d / %d)  ·  Food %d  (+%d/day, eats 10)  ·  River %d%s" % [
		int(c["day"]), str(c["stage"]).capitalize(),
		int(c["water_supply"]), int(c["water_demand"]), int(c["water_stored"]), int(c["water_storage"]),
		int(c["food_stock"]), int(c["food_production"]),
		int(c["river_health"]), "" if drift == 0 else "  (%+d/day)" % drift,
	]
	var short := int(c["water_supply"]) < int(c["water_demand"])
	_hud.add_theme_color_override("font_color", UI.BAD if short else Color.WHITE)


func _show_structures(structures: Array) -> void:
	if structures.is_empty():
		_structures_label.text = "No structures yet."
		return
	var counts := {}
	var broken := 0
	for s in structures:
		var key := str(s["structure_type"])
		counts[key] = int(counts.get(key, 0)) + 1
		if int(s["condition"]) < 50:
			broken += 1
	var lines: Array[String] = []
	for key in counts:
		lines.append("%s × %d" % [STRUCTURE_NAMES.get(key, key), counts[key]])
	if broken > 0:
		lines.append("(%d not working)" % broken)
	_structures_label.text = "\n".join(PackedStringArray(lines))


func _show_inventory(inventory: Dictionary) -> void:
	_inventory_label.text = "Timber %d   Stone %d   Fibre %d   Metal %d" % [
		int(inventory.get("timber", 0)), int(inventory.get("stone", 0)),
		int(inventory.get("fibre", 0)), int(inventory.get("metal", 0)),
	]


func _show_missions(missions: Array) -> void:
	for child in _missions_box.get_children():
		child.queue_free()
	if missions.is_empty():
		_missions_box.add_child(UI.label("None. This Charter inherited no unfinished work.", 13, UI.MUTED))
		return
	for m in missions:
		var done := str(m["status"]) == "completed"
		var mark := "✓ " if done else "• "
		_missions_box.add_child(UI.wrapped(mark + str(m["title"]), 14, UI.GOOD if done else Color.WHITE))
		if not done:
			_missions_box.add_child(UI.wrapped(str(m["description"]), 12, UI.MUTED))


func _show_memories() -> void:
	for child in _memories_box.get_children():
		child.queue_free()
	if _archive.is_empty():
		_memories_box.add_child(UI.label("Nothing yet. Change the world.", 13, UI.MUTED))
		return
	var newest := _archive.slice(maxi(0, _archive.size() - 6))
	newest.reverse()
	for memory in newest:
		_memories_box.add_child(UI.wrapped("Day %d: %s" % [int(memory["day"]), memory["title"]], 14))


func _set_sealed(sealed: bool) -> void:
	_sealed = sealed
	_sealed_box.visible = sealed
	for b in _build_buttons:
		b.disabled = sealed


# ---------------------------------------------------------------------------
# Acting on the world
# ---------------------------------------------------------------------------

func _gather(source: String, target: Vector2) -> void:
	if _busy or _sealed:
		return
	_busy = true
	var home := _settler.position
	await _move_settler(target - _settler.size / 2)
	var r: Dictionary = await Api.command(Session.character_id(), {"type": "gather", "source": source})
	await _move_settler(home)
	_busy = false
	if _handle(r):
		var gained: Dictionary = r["data"]["effects"]["inventory"]
		for resource in gained:
			_toast("+%d %s" % [int(gained[resource]), resource], UI.MUTED)


func _build(structure: String) -> void:
	if _busy or _sealed:
		return
	_busy = true
	var r: Dictionary = await Api.command(Session.character_id(), {"type": "build", "structure": structure})
	_busy = false
	if _handle(r):
		_toast("Built: %s" % STRUCTURE_NAMES.get(structure, structure), UI.GOOD)
		_refresh()


func _advance(days: int) -> void:
	if _busy:
		return
	_busy = true
	var r: Dictionary = await Api.post_json("/colonies/%s/advance?days=%d" % [Session.colony_id(), days])
	_busy = false
	if not _check(r):
		return
	for day in r["data"]["days"]:
		for m in day["memories"]:
			_toast("Day %d · The Witness recorded: %s" % [int(day["day"]), m["title"]], UI.ACCENT)
		for m in day["missions_completed"]:
			_toast("Mission complete: %s" % m["title"], UI.GOOD)
	_toast("%d day%s passed." % [days, "" if days == 1 else "s"], UI.MUTED)
	_refresh()


func _seal() -> void:
	if _busy:
		return
	_busy = true
	var r: Dictionary = await Api.post_json("/charters/%s/seal" % Session.charter_id)
	_busy = false
	if not _check(r):
		return
	_toast("Charter %d sealed. Charter %d begins." % [
		int(r["data"]["sealed_charter"]["number"]), int(r["data"]["next_charter"]["number"])
	], UI.ACCENT)
	_refresh()


func _handle(r: Dictionary) -> bool:
	## Show the outcome of a command. Returns true if it was accepted.
	if not _check(r):
		if str(r.get("code", "")) == "charter_sealed":
			_set_sealed(true)
		return false
	var data: Dictionary = r["data"]
	_show_inventory(data["inventory"])
	_show_colony(data["colony"])
	for m in data["memories"]:
		_toast("The Witness recorded: %s" % m["title"], UI.ACCENT)
	for m in data["missions_completed"]:
		_toast("Mission complete: %s" % m["title"], UI.GOOD)
	if not data["memories"].is_empty() or not data["missions_completed"].is_empty():
		_refresh()
	return true


func _check(r: Dictionary) -> bool:
	## True if the request succeeded. Otherwise shows the error; an expired
	## login sends the player back to the login screen.
	if r["ok"]:
		return true
	if int(r["status"]) == 401:
		logged_out.emit()
		return false
	_toast(str(r["message"]), UI.BAD)
	return false


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------

func _move_settler(to: Vector2) -> void:
	var tween := create_tween()
	tween.tween_property(_settler, "position", to, 0.3).set_trans(Tween.TRANS_SINE)
	await tween.finished


func _toast(text: String, color: Color = Color.WHITE) -> void:
	var l := UI.wrapped(text, 14, color)
	l.custom_minimum_size = Vector2(300, 0)
	_toasts.add_child(l)
	while _toasts.get_child_count() > 6:
		var oldest := _toasts.get_child(0)
		_toasts.remove_child(oldest)
		oldest.queue_free()
	# The tween belongs to the label: if the label is removed early, its fade
	# is stopped with it instead of animating a deleted node.
	var tween := l.create_tween()
	tween.tween_interval(TOAST_SECONDS)
	tween.tween_property(l, "modulate:a", 0.0, 0.6)
	tween.tween_callback(l.queue_free)


func _open_archive() -> void:
	var dialog := AcceptDialog.new()
	dialog.title = "The Witness: %s" % Session.colony.get("name", "")
	dialog.size = Vector2i(720, 520)
	var text := RichTextLabel.new()
	text.bbcode_enabled = true
	text.custom_minimum_size = Vector2(680, 440)
	var parts: Array[String] = []
	for memory in _archive:
		parts.append("[b]Day %d · %s[/b]\n[color=#b5b9be]%s[/color]\n" % [
			int(memory["day"]), _escape(str(memory["title"])), _escape(str(memory["summary"]))
		])
	text.text = "\n".join(PackedStringArray(parts)) if not parts.is_empty() else "Nothing has been remembered yet."
	dialog.add_child(text)
	add_child(dialog)
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered()


static func _escape(s: String) -> String:
	# Player-chosen names appear in summaries; "[" would start a BBCode tag.
	return s.replace("[", "[lb]")
