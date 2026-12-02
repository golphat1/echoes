extends VBoxContainer
## StructuresPanel: every structure in the colony, its condition, and repair.
##
## Structures lose 10% condition at each Charter seal. Below 50% they stop
## working and lose their effect (a broken Well gives no water). Repair costs
## half the build cost and restores 100%; repairing a broken structure brings
## its effect back and the Witness links "stopped working" -> "restored".

signal acted(result: Dictionary, kind: String)

const UI = preload("res://scripts/ui.gd")
const Catalog = preload("res://scripts/catalog.gd")

var _list: VBoxContainer


func _ready() -> void:
	add_theme_constant_override("separation", 6)
	add_child(UI.section("Structures"))
	add_child(UI.wrapped("Structures age 10% each Charter. Below 50% they stop working.", 12, UI.MUTED))
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 8)
	add_child(_list)


func show_state(structures: Array, inventory: Dictionary, sealed: bool) -> void:
	for child in _list.get_children():
		child.queue_free()
	if structures.is_empty():
		_list.add_child(UI.label("Nothing built yet.", 13, UI.MUTED))
		return

	# Broken first, then most worn: what needs attention is at the top.
	var sorted := structures.duplicate()
	sorted.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return int(a["condition"]) < int(b["condition"]))
	for s in sorted:
		_list.add_child(_row(s, inventory, sealed))


func _row(s: Dictionary, inventory: Dictionary, sealed: bool) -> Control:
	var key := str(s["structure_type"])
	var condition := int(s["condition"])
	var broken := condition < 50

	var row := VBoxContainer.new()
	var title := "%s · %d%%" % [Catalog.name_of(key), condition]
	if broken:
		title += " · not working"
	row.add_child(UI.label(title, 14, UI.BAD if broken else Color.WHITE))

	var bar := ProgressBar.new()
	bar.max_value = 100
	bar.value = condition
	bar.show_percentage = false
	bar.custom_minimum_size = Vector2(0, 8)
	row.add_child(bar)

	if condition < 100:
		var cost := Catalog.repair_cost(key)
		var b := UI.button("Repair (%s)" % Catalog.cost_text(cost), _repair.bind(str(s["id"])))
		b.disabled = sealed or not _can_afford(cost, inventory)
		if not sealed and b.disabled:
			b.tooltip_text = "Gather the materials first."
		row.add_child(b)
	return row


func _can_afford(cost: Dictionary, inventory: Dictionary) -> bool:
	for resource in cost:
		if int(inventory.get(resource, 0)) < int(cost[resource]):
			return false
	return true


func _repair(structure_id: String) -> void:
	var r: Dictionary = await Api.command(Session.character_id(), {"type": "repair", "structure_id": structure_id})
	acted.emit(r, "command")
