extends Control
## GameScreen: the colony map, HUD and the player's tools.
##
## Every action goes to the server as a command. The screen then shows what
## the server says happened: the client never changes the world itself.
##
## Layout (1280 x 720):
##   +-------------------------------- HUD ---------------------------- [Refresh][Log out]+
##   | map (860 x 640, drawn by MapArt)             | tabs: Build | Society | Colony |     |
##   |  Forest            Quarry                    |       History | Facilitator         |
##   |          Colony (structure icons)            |                                     |
##   |  Riverbank   toasts   Ruins                  |                                     |
##   +----------------------------------------------+-------------------------------------+
##
## Stage 8 split the side panel into tabs, and moved voting, projects and
## repair into their own panel scripts (scripts/panels/). Each panel sends
## its own commands and emits `acted(result, kind)`; this screen shows the
## outcome and refreshes.

signal logged_out
signal needs_new_settler

const UI = preload("res://scripts/ui.gd")
const Catalog = preload("res://scripts/catalog.gd")
const MapArt = preload("res://scripts/map_art.gd")
const DecisionPanel = preload("res://scripts/panels/decision_panel.gd")
const ProjectsPanel = preload("res://scripts/panels/projects_panel.gd")
const StructuresPanel = preload("res://scripts/panels/structures_panel.gd")
const ArchiveView = preload("res://scripts/archive_view.gd")
const IntroDialog = preload("res://scripts/intro_dialog.gd")
const MetricsDialog = preload("res://scripts/metrics_dialog.gd")

const ZONES := [
	{"source": "forest", "title": "Forest", "yields": "timber", "rect": Rect2(20, 20, 250, 220)},
	{"source": "quarry", "title": "Quarry", "yields": "stone", "rect": Rect2(590, 20, 250, 220)},
	{"source": "riverbank", "title": "Riverbank", "yields": "fibre", "rect": Rect2(20, 400, 250, 220)},
	{"source": "ruins", "title": "Ruins", "yields": "metal", "rect": Rect2(590, 400, 250, 220)},
]
const COLONY_RECT := Rect2(300, 190, 260, 260)
const MAP_ORIGIN := Vector2(10, 54)
const MAP_SIZE := Vector2(860, 640)
const TOAST_SECONDS := 5.0

var _busy := false
var _sealed := false
var _inventory: Dictionary = {}
var _archive: Array = []

var _hud: Label
var _who: Label
var _map: Control
var _colony_label: Label
var _settler: ColorRect
var _toasts: VBoxContainer
var _tabs: TabContainer
var _inventory_label: Label
var _build_buttons: Array[Button] = []
var _sealed_box: VBoxContainer
var _decision_panel: VBoxContainer
var _projects_panel: VBoxContainer
var _structures_panel: VBoxContainer
var _missions_box: VBoxContainer
var _memories_box: VBoxContainer


# ===========================================================================
# Building the screen
# ===========================================================================

func _ready() -> void:
	_build_hud()
	_build_map()
	_build_tabs()
	_refresh()

	# Stage 9: playtest measurement and onboarding.
	Api.track("game_opened")
	_tabs.tab_changed.connect(_on_tab_changed)
	var character_id := Session.character_id()
	if not Session.intro_seen.has(character_id):
		Session.intro_seen[character_id] = true
		_show_intro()


func _build_hud() -> void:
	var bar := PanelContainer.new()
	bar.add_theme_stylebox_override("panel", UI.panel(Color(0.08, 0.1, 0.12)))
	bar.position = Vector2.ZERO
	bar.size = Vector2(1280, 44)
	add_child(bar)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	bar.add_child(row)
	_hud = UI.label("Loading…", 15)
	_hud.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hud.clip_text = true
	row.add_child(_hud)
	_who = UI.label("", 14, UI.MUTED)
	row.add_child(_who)
	var help := UI.button("?", _show_intro)
	help.tooltip_text = "MARA: what is this place, and what did we inherit?"
	row.add_child(help)
	row.add_child(UI.button("Refresh", _refresh))
	row.add_child(UI.button("Log out", func() -> void: logged_out.emit()))


func _build_map() -> void:
	_map = MapArt.new()
	_map.position = MAP_ORIGIN
	_map.size = MAP_SIZE
	add_child(_map)

	for zone in ZONES:
		var rect: Rect2 = zone["rect"]
		var title := UI.label("%s · gather %s" % [zone["title"], zone["yields"]], 15)
		title.add_theme_color_override("font_outline_color", Color.BLACK)
		title.add_theme_constant_override("outline_size", 4)
		title.position = rect.position + Vector2(8, 6)
		_map.add_child(title)

		# An invisible button over the whole zone makes it clickable.
		var click := Button.new()
		click.flat = true
		click.position = rect.position
		click.size = rect.size
		click.tooltip_text = "Send your settler to gather %s" % zone["yields"]
		click.pressed.connect(_gather.bind(zone["source"], rect.get_center()))
		_map.add_child(click)

	var colony_title := UI.label("The colony", 17, Color(0.1, 0.08, 0.05))
	colony_title.position = COLONY_RECT.position + Vector2(12, 8)
	_map.add_child(colony_title)
	_colony_label = UI.wrapped("", 13, Color(0.12, 0.1, 0.07))
	_colony_label.position = COLONY_RECT.position + Vector2(12, 36)
	_colony_label.size = Vector2(COLONY_RECT.size.x - 24, 80)
	_map.add_child(_colony_label)

	_settler = ColorRect.new()
	_settler.color = UI.ACCENT
	_settler.size = Vector2(18, 18)
	_settler.position = COLONY_RECT.position + Vector2(COLONY_RECT.size.x - 30, 12)
	_map.add_child(_settler)

	_toasts = VBoxContainer.new()
	_toasts.position = Vector2(280, 460)
	_toasts.size = Vector2(300, 170)
	_toasts.add_theme_constant_override("separation", 4)
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_map.add_child(_toasts)


func _build_tabs() -> void:
	_tabs = TabContainer.new()
	_tabs.position = Vector2(880, 54)
	_tabs.size = Vector2(390, 656)
	add_child(_tabs)

	# --- Build ---
	var build := _tab("Build")
	build.add_child(UI.section("Inventory"))
	_inventory_label = UI.label("…", 15)
	build.add_child(_inventory_label)
	build.add_child(UI.section("Build alone"))
	for key in Catalog.ORDER:
		var info: Dictionary = Catalog.STRUCTURES[key]
		var b := UI.button("%s  (%s)" % [info["name"], Catalog.cost_text(info["cost"])], _build.bind(key))
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.tooltip_text = str(info["effect"])
		if str(info["needs"]) != "":
			b.tooltip_text += "\nNeeds %s." % info["needs"]
		_build_buttons.append(b)
		build.add_child(b)
	build.add_child(UI.wrapped("Bigger builds? Start a community project in the Society tab.", 12, UI.MUTED))
	_sealed_box = VBoxContainer.new()
	_sealed_box.visible = false
	_sealed_box.add_child(UI.wrapped("This Charter has been sealed. Your settler's story is now history.", 14, UI.ACCENT))
	_sealed_box.add_child(UI.button("Settle in the new Charter", func() -> void: needs_new_settler.emit()))
	build.add_child(_sealed_box)

	# --- Society: vote and projects ---
	var society := _tab("Society")
	_decision_panel = DecisionPanel.new()
	_decision_panel.connect("acted", _on_panel_acted)
	society.add_child(_decision_panel)
	society.add_child(HSeparator.new())
	_projects_panel = ProjectsPanel.new()
	_projects_panel.connect("acted", _on_panel_acted)
	society.add_child(_projects_panel)

	# --- Colony: structures and repair ---
	var colony := _tab("Colony")
	_structures_panel = StructuresPanel.new()
	_structures_panel.connect("acted", _on_panel_acted)
	colony.add_child(_structures_panel)

	# --- History: missions and memories ---
	var history := _tab("History")
	history.add_child(UI.section("Inherited missions"))
	_missions_box = VBoxContainer.new()
	history.add_child(_missions_box)
	history.add_child(HSeparator.new())
	history.add_child(UI.section("The Witness remembers"))
	_memories_box = VBoxContainer.new()
	history.add_child(_memories_box)
	history.add_child(UI.button("Open the archive", _open_archive))

	# --- Facilitator tools ---
	if Session.is_facilitator():
		var tools := _tab("Facilitator")
		tools.add_child(UI.section("Time"))
		tools.add_child(UI.button("Advance 1 day", _advance.bind(1)))
		tools.add_child(UI.button("Advance 5 days", _advance.bind(5)))
		tools.add_child(UI.section("Charter"))
		tools.add_child(UI.wrapped("Sealing ends this Charter for everyone. The next cohort inherits the world.", 12, UI.MUTED))
		tools.add_child(UI.button("Seal this Charter", _seal))
		tools.add_child(UI.wrapped("Close the Water Decision vote from the Society tab.", 12, UI.MUTED))
		tools.add_child(UI.section("Playtest"))
		tools.add_child(UI.wrapped("Engagement numbers for every Charter, including IWER.", 12, UI.MUTED))
		tools.add_child(UI.button("Playtest metrics", _open_metrics))


func _tab(title: String) -> VBoxContainer:
	## A scrollable tab. TabContainer uses each child's node name as its tab title.
	var scroll := ScrollContainer.new()
	scroll.name = title
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_tabs.add_child(scroll)
	var box := VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.add_theme_constant_override("separation", 8)
	scroll.add_child(box)
	return box


# ===========================================================================
# Reading the world
# ===========================================================================

func _refresh() -> void:
	var colony_id := Session.colony_id()
	var charter_id := Session.charter_id

	var colony: Dictionary = await Api.get_json("/colonies/%s" % colony_id, false)
	if not _check(colony):
		return
	var structures: Array = colony["data"]["structures"]
	_show_colony(colony["data"])
	_map.call("set_world", colony["data"], structures)
	_show_colony_summary(structures)

	var me: Dictionary = await Api.get_json("/characters/%s" % Session.character_id(), false)
	if _check(me):
		_inventory = me["data"]["inventory"]
		_show_inventory()

	var charter: Dictionary = await Api.get_json("/charters/%s" % charter_id, false)
	var unlocks: Array = []
	if _check(charter):
		_set_sealed(str(charter["data"]["status"]) != "open")
		unlocks = charter["data"]["unlocks"]
		_who.text = "%s · Charter %d" % [Session.character.get("name", "?"), int(charter["data"]["number"])]

	var decisions: Dictionary = await Api.get_json("/charters/%s/decisions" % charter_id, false)
	if _check(decisions):
		_decision_panel.call("show_state", decisions["data"], unlocks, _sealed)

	var projects: Dictionary = await Api.get_json("/colonies/%s/projects" % colony_id, false)
	if _check(projects):
		_projects_panel.call("show_state", projects["data"], _inventory, _sealed)

	_structures_panel.call("show_state", structures, _inventory, _sealed)

	var missions: Dictionary = await Api.get_json("/charters/%s/missions" % charter_id, false)
	if _check(missions):
		_show_missions(missions["data"])

	var archive: Dictionary = await Api.get_json("/colonies/%s/archive" % colony_id, false)
	if _check(archive):
		_archive = archive["data"]["seeds"]
		_show_memories()


func _show_colony(c: Dictionary) -> void:
	var drift := int(c["river_health_drift"])
	_hud.text = "Day %d · %s · Water %d/%d (stored %d/%d) · Food %d (+%d, eats 10) · River %d%s" % [
		int(c["day"]), str(c["stage"]).capitalize(),
		int(c["water_supply"]), int(c["water_demand"]), int(c["water_stored"]), int(c["water_storage"]),
		int(c["food_stock"]), int(c["food_production"]),
		int(c["river_health"]), "" if drift == 0 else " (%+d/day)" % drift,
	]
	var short := int(c["water_supply"]) < int(c["water_demand"])
	_hud.add_theme_color_override("font_color", UI.BAD if short else Color.WHITE)


func _show_colony_summary(structures: Array) -> void:
	if structures.is_empty():
		_colony_label.text = "Nothing built yet. Gather, then build a Well."
		return
	var counts := {}
	var broken := 0
	for s in structures:
		var key := str(s["structure_type"])
		counts[key] = int(counts.get(key, 0)) + 1
		if int(s["condition"]) < 50:
			broken += 1
	var parts := PackedStringArray()
	for key in counts:
		parts.append("%s × %d" % [Catalog.name_of(key), counts[key]])
	var text := ", ".join(parts)
	if broken > 0:
		text += "\n%d not working: see the Colony tab" % broken
	_colony_label.text = text


func _show_inventory() -> void:
	_inventory_label.text = "Timber %d   Stone %d   Fibre %d   Metal %d" % [
		int(_inventory.get("timber", 0)), int(_inventory.get("stone", 0)),
		int(_inventory.get("fibre", 0)), int(_inventory.get("metal", 0)),
	]


func _show_missions(missions: Array) -> void:
	for child in _missions_box.get_children():
		child.queue_free()
	if missions.is_empty():
		_missions_box.add_child(UI.label("None. This Charter inherited no unfinished work.", 13, UI.MUTED))
		return
	for m in missions:
		var done := str(m["status"]) == "completed"
		_missions_box.add_child(UI.wrapped(("✓ " if done else "• ") + str(m["title"]), 14, UI.GOOD if done else Color.WHITE))
		if not done:
			_missions_box.add_child(UI.wrapped(str(m["description"]), 12, UI.MUTED))


func _show_memories() -> void:
	for child in _memories_box.get_children():
		child.queue_free()
	if _archive.is_empty():
		_memories_box.add_child(UI.label("Nothing yet. Change the world.", 13, UI.MUTED))
		return
	var newest := _archive.slice(maxi(0, _archive.size() - 8))
	newest.reverse()
	for memory in newest:
		_memories_box.add_child(UI.wrapped("Day %d · %s" % [int(memory["day"]), memory["title"]], 14))


func _set_sealed(sealed: bool) -> void:
	_sealed = sealed
	_sealed_box.visible = sealed
	for b in _build_buttons:
		b.disabled = sealed
	if sealed:
		_tabs.current_tab = 0  # show the "Settle in the new Charter" button


# ===========================================================================
# Acting on the world
# ===========================================================================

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
		# Gathering changes only inventory, so the panels that show it update cheaply.
		_projects_panel_refresh_inventory()


func _build(structure: String) -> void:
	if _busy or _sealed:
		return
	_busy = true
	var r: Dictionary = await Api.command(Session.character_id(), {"type": "build", "structure": structure})
	_busy = false
	if _handle(r):
		_toast("Built: %s" % Catalog.name_of(structure), UI.GOOD)
		_refresh()


func _on_panel_acted(r: Dictionary, kind: String) -> void:
	if kind == "close":
		if _check(r):
			var result := str(r["data"]["decision"]["result"])
			_toast("The colony chose %s." % Catalog.POLICIES[result]["name"], UI.ACCENT)
			_toast("The Witness recorded: %s" % r["data"]["memory"]["title"], UI.ACCENT)
	else:
		if _handle(r):
			_describe_effects(r["data"]["effects"])
	_refresh()


func _describe_effects(effects: Dictionary) -> void:
	## Short confirmations for the Stage 8 actions.
	if effects.has("vote"):
		_toast("Vote cast: %s." % Catalog.POLICIES[str(effects["vote"]["option"])]["name"], UI.GOOD)
	if effects.has("project"):
		var p: Dictionary = effects["project"]
		if p.get("started", false):
			_toast("Project started: %s." % Catalog.name_of(str(p["type"])), UI.GOOD)
		elif p.get("completed", false):
			_toast("Project complete: %s!" % Catalog.name_of(str(p["type"])), UI.GOOD)
		else:
			_toast("%s project: %d%% funded." % [Catalog.name_of(str(p["type"])), int(p["progress"])], UI.MUTED)
	if effects.has("repair"):
		_toast("Repaired: %s." % Catalog.name_of(str(effects["repair"]["type"])), UI.GOOD)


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
	_inventory = data["inventory"]
	_show_inventory()
	_show_colony(data["colony"])
	for m in data["memories"]:
		_toast("The Witness recorded: %s" % m["title"], UI.ACCENT)
	for m in data["missions_completed"]:
		_toast("Mission complete: %s" % m["title"], UI.GOOD)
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


func _projects_panel_refresh_inventory() -> void:
	## After gathering, "Give N stone" buttons and repair buttons depend on the
	## new inventory. A full refresh would work too; this keeps clicks snappy.
	if _tabs.current_tab == 1 or _tabs.current_tab == 2:
		_refresh()


# ===========================================================================
# Presentation helpers
# ===========================================================================

func _move_settler(to: Vector2) -> void:
	var tween := create_tween()
	tween.tween_property(_settler, "position", to, 0.3).set_trans(Tween.TRANS_SINE)
	await tween.finished


func _toast(text: String, color: Color = Color.WHITE) -> void:
	var l := UI.wrapped(text, 14, color)
	l.custom_minimum_size = Vector2(300, 0)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 3)
	_toasts.add_child(l)
	while _toasts.get_child_count() > 6:
		var oldest := _toasts.get_child(0)
		_toasts.remove_child(oldest)
		oldest.queue_free()
	# The tween belongs to the label: if the label is removed early, its fade
	# stops with it instead of animating a deleted node.
	var tween := l.create_tween()
	tween.tween_interval(TOAST_SECONDS)
	tween.tween_property(l, "modulate:a", 0.0, 0.6)
	tween.tween_callback(l.queue_free)


func _show_intro() -> void:
	var intro := IntroDialog.new()
	add_child(intro)
	intro.popup_centered()


func _open_metrics() -> void:
	var dialog := MetricsDialog.new()
	add_child(dialog)
	dialog.popup_centered()


func _on_tab_changed(index: int) -> void:
	Api.track("tab_viewed", {"tab": _tabs.get_tab_title(index)})


func _open_archive() -> void:
	var view := ArchiveView.new()
	view.set("seeds", _archive)
	add_child(view)
	view.popup_centered()
