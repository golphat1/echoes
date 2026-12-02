extends AcceptDialog
## ArchiveView: the Memory Archive, navigable by cause and effect.
##
## Left: every memory in the colony, oldest first.
## Right: the selected memory's full record, then buttons for what CAUSED it
## and what it LED TO (from GET /memory-seeds/{id}). Clicking one jumps there,
## so a player can walk history backwards ("why is the river dying?") or
## forwards ("what came of the first Pump House?").
##
## Usage:
##     var view := ArchiveView.new()
##     view.seeds = archive_seeds
##     add_child(view)
##     view.popup_centered()

const UI = preload("res://scripts/ui.gd")

var seeds: Array = []

var _list: ItemList
var _detail: RichTextLabel
var _links: VBoxContainer
var _index_by_id: Dictionary = {}
var _request_counter := 0


func _ready() -> void:
	title = "The Witness: %s" % Session.colony.get("name", "the colony")
	size = Vector2i(940, 600)
	ok_button_text = "Close"
	confirmed.connect(queue_free)
	canceled.connect(queue_free)

	var split := HSplitContainer.new()
	split.custom_minimum_size = Vector2(900, 520)
	add_child(split)

	_list = ItemList.new()
	_list.custom_minimum_size = Vector2(330, 0)
	_list.item_selected.connect(_on_user_selected)
	split.add_child(_list)

	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	split.add_child(right)

	_detail = RichTextLabel.new()
	_detail.bbcode_enabled = true
	_detail.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_detail.custom_minimum_size = Vector2(540, 300)
	right.add_child(_detail)

	right.add_child(UI.section("Cause and effect"))
	_links = VBoxContainer.new()
	right.add_child(_links)

	Api.track("archive_opened", {"memories": seeds.size()})

	for i in seeds.size():
		var memory: Dictionary = seeds[i]
		_list.add_item("Day %d · %s" % [int(memory["day"]), memory["title"]])
		_index_by_id[str(memory["id"])] = i

	if seeds.is_empty():
		_detail.text = "Nothing has been remembered yet. Change the world, and the Witness will notice."
	else:
		_select(seeds.size() - 1)  # start at the newest memory


func _select(index: int) -> void:
	## Select a memory from code (opening the archive, or following a link).
	_list.select(index)
	_list.ensure_current_is_visible()
	_on_selected(index)


func _on_user_selected(index: int) -> void:
	## The player clicked a memory in the list: that's a real "memory viewed"
	## for playtest metrics. The automatic selection on opening is not tracked.
	Api.track("memory_viewed", {"seed_id": str(seeds[index]["id"])})
	_on_selected(index)


func _on_selected(index: int) -> void:
	var memory: Dictionary = seeds[index]
	_detail.text = _describe(memory)

	for child in _links.get_children():
		child.queue_free()
	_links.add_child(UI.label("Looking up links…", 12, UI.MUTED))

	# If the player clicks quickly, only the latest lookup may update the view.
	_request_counter += 1
	var mine := _request_counter
	var r: Dictionary = await Api.get_json("/memory-seeds/%s" % memory["id"], false)
	if mine != _request_counter or not is_inside_tree():
		return

	for child in _links.get_children():
		child.queue_free()
	if not r["ok"]:
		_links.add_child(UI.label(str(r["message"]), 12, UI.BAD))
		return

	var causes: Array = r["data"]["causes"]
	var consequences: Array = r["data"]["consequences"]
	if causes.is_empty() and consequences.is_empty():
		_links.add_child(UI.label("No recorded causes or consequences.", 12, UI.MUTED))
	for link in causes:
		var verb := _verb(str(link["link_type"]))
		var prefix := verb if verb == "Repairs" else verb + " by"
		_links.add_child(_link_button("← %s: %s" % [prefix, link["seed"]["title"]], link))
	for link in consequences:
		_links.add_child(_link_button("→ %s: %s" % [_led_to(str(link["link_type"])), link["seed"]["title"]], link))


func _link_button(text: String, link: Dictionary) -> Button:
	var target_id := str(link["seed"]["id"])
	var b := UI.button(text, func() -> void: _follow(target_id))
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.disabled = not _index_by_id.has(target_id)
	return b


func _follow(target_id: String) -> void:
	## The player followed a cause/effect link: both a link and a view.
	var current := _list.get_selected_items()
	var from_id := str(seeds[current[0]]["id"]) if current.size() > 0 else ""
	Api.track("link_followed", {"from": from_id, "to": target_id})
	Api.track("memory_viewed", {"seed_id": target_id})
	_select(int(_index_by_id[target_id]))


func _describe(memory: Dictionary) -> String:
	var factors: Dictionary = memory.get("factors", {})
	var factor_text := PackedStringArray()
	for name_ in ["impact", "novelty", "consequence", "effort", "participation", "duration"]:
		if factors.has(name_):
			factor_text.append("%s %d" % [name_, int(factors[name_])])
	return "[font_size=20][b]%s[/b][/font_size]\n[color=#b5b9be]Day %d · %s · significance %d[/color]\n\n%s\n\n[color=#8a8f95]Why it mattered: %s[/color]" % [
		_escape(str(memory["title"])), int(memory["day"]), str(memory["category"]).capitalize(),
		int(memory["significance"]), _escape(str(memory["summary"])), ", ".join(factor_text),
	]


static func _verb(link_type: String) -> String:
	# Label for a CAUSE of the selected memory: "← Worsened by: The first Pump House".
	match link_type:
		"caused":
			return "Caused"
		"worsened":
			return "Worsened"
		"repaired":
			return "Repairs"
		"enabled":
			return "Enabled"
	return link_type.capitalize()


static func _led_to(link_type: String) -> String:
	# Label for a CONSEQUENCE of the selected memory: "→ Repaired by: The Well restored".
	match link_type:
		"caused":
			return "Led to"
		"worsened":
			return "Worsened"
		"repaired":
			return "Repaired by"
		"enabled":
			return "Enabled"
	return link_type.capitalize()


static func _escape(s: String) -> String:
	return s.replace("[", "[lb]")
