extends VBoxContainer
## ProjectsPanel: structures the whole colony funds together.
##
## "Start" sends start_project (free; the structure must be unlocked).
## "Give N stone" sends contribute with as much as you have, capped at what
## the project still needs (the server caps it too). The contribution that
## completes a project builds the structure and credits every contributor,
## including settlers from earlier Charters.

signal acted(result: Dictionary, kind: String)

const UI = preload("res://scripts/ui.gd")
const Catalog = preload("res://scripts/catalog.gd")

var _choice: OptionButton
var _start_button: Button
var _list: VBoxContainer


func _ready() -> void:
	add_theme_constant_override("separation", 6)
	add_child(UI.section("Community projects"))
	add_child(UI.wrapped("Start a structure everyone can fund. Unfinished projects pass to the next Charter.", 12, UI.MUTED))

	var row := HBoxContainer.new()
	_choice = OptionButton.new()
	for key in Catalog.ORDER:
		_choice.add_item(Catalog.name_of(key))
	_choice.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(_choice)
	_start_button = UI.button("Start", _start)
	row.add_child(_start_button)
	add_child(row)

	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 10)
	add_child(_list)


func show_state(projects: Array, inventory: Dictionary, sealed: bool) -> void:
	_start_button.disabled = sealed
	for child in _list.get_children():
		child.queue_free()

	var active: Array = []
	var completed: Array = []
	for p in projects:
		if str(p["status"]) == "active":
			active.append(p)
		else:
			completed.append(p)

	if active.is_empty():
		_list.add_child(UI.label("No active projects.", 13, UI.MUTED))
	for p in active:
		_list.add_child(_project_card(p, inventory, sealed))

	if not completed.is_empty():
		_list.add_child(UI.label("Completed", 13, UI.MUTED))
		for p in completed.slice(maxi(0, completed.size() - 3)):
			_list.add_child(UI.label("✓ %s · %d contributor%s" % [
				Catalog.name_of(str(p["structure_type"])), int(p["contributor_count"]),
				"" if int(p["contributor_count"]) == 1 else "s",
			], 13, UI.GOOD))


func _project_card(p: Dictionary, inventory: Dictionary, sealed: bool) -> Control:
	var card := VBoxContainer.new()
	var progress := int(p["progress"])
	card.add_child(UI.label("%s · %d%%" % [Catalog.name_of(str(p["structure_type"])), progress], 15))

	var bar := ProgressBar.new()
	bar.max_value = 100
	bar.value = progress
	bar.show_percentage = false
	bar.custom_minimum_size = Vector2(0, 10)
	card.add_child(bar)

	var remaining: Dictionary = p["remaining"]
	var helpers := int(p["contributor_count"])
	card.add_child(UI.wrapped("Still needs %s · %d contributor%s so far" % [
		Catalog.cost_text(remaining), helpers, "" if helpers == 1 else "s",
	], 12, UI.MUTED))

	# HFlowContainer wraps buttons onto a new line when the panel is narrow.
	var buttons := HFlowContainer.new()
	for resource in remaining:
		var give := mini(int(inventory.get(resource, 0)), int(remaining[resource]))
		var label := ("Give %d %s" % [give, resource]) if give > 0 else ("No %s to give" % resource)
		var b := UI.button(label, _contribute.bind(str(p["id"]), str(resource), give))
		b.disabled = sealed or give <= 0
		buttons.add_child(b)
	card.add_child(buttons)
	return card


func _start() -> void:
	var key: String = Catalog.ORDER[_choice.selected]
	_start_button.disabled = true
	var r: Dictionary = await Api.command(Session.character_id(), {"type": "start_project", "structure": key})
	acted.emit(r, "command")


func _contribute(project_id: String, resource: String, amount: int) -> void:
	var r: Dictionary = await Api.command(Session.character_id(), {
		"type": "contribute", "project_id": project_id, "resource": resource, "amount": amount,
	})
	acted.emit(r, "command")
