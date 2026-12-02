extends AcceptDialog
## MetricsDialog (facilitator): playtest numbers for every Charter of the colony.
##
## Reads GET /colonies/{id}/charters, then GET /charters/{id}/metrics for each.
## The headline is IWER (Inherited World Engagement Rate, Stage 0): the share
## of a Charter's settlers who actively engaged with what earlier Charters left.

const UI = preload("res://scripts/ui.gd")

const REASON_NAMES := {
	"repaired_inherited": "repaired an inherited structure",
	"continued_inherited_project": "continued an inherited project",
	"completed_inherited_mission": "completed an inherited mission",
	"viewed_inherited_memory": "read an earlier Charter's memory",
	"followed_history_link": "followed a cause/effect link",
}

var _text: RichTextLabel


func _ready() -> void:
	title = "Playtest metrics"
	ok_button_text = "Close"
	size = Vector2i(720, 600)
	confirmed.connect(queue_free)
	canceled.connect(queue_free)

	var box := VBoxContainer.new()
	add_child(box)
	_text = RichTextLabel.new()
	_text.bbcode_enabled = true
	_text.custom_minimum_size = Vector2(680, 500)
	_text.text = "Loading…"
	box.add_child(_text)
	box.add_child(UI.button("Refresh", _load))
	_load()


func _load() -> void:
	var charters: Dictionary = await Api.get_json("/colonies/%s/charters" % Session.colony_id(), false)
	if not is_inside_tree():
		return
	if not charters["ok"]:
		_text.text = "[color=#f28b82]%s[/color]" % charters["message"]
		return

	var parts := PackedStringArray()
	for charter in charters["data"]:
		var r: Dictionary = await Api.get_json("/charters/%s/metrics" % charter["id"])
		if not is_inside_tree():
			return
		parts.append(_describe(r["data"]) if r["ok"] else "[color=#f28b82]%s[/color]" % r["message"])
	_text.text = "\n\n".join(parts)


func _describe(m: Dictionary) -> String:
	var lines := PackedStringArray()
	lines.append("[font_size=18][b]Charter %d[/b][/font_size]  [color=#b5b9be](%s)[/color]" % [int(m["charter_number"]), m["status"]])
	lines.append("Settlers %d · actions %d · memories %d · missions %d/%d · inherited conditions %d" % [
		int(m["settlers"]), int(m["commands"]), int(m["memories_recorded"]),
		int(m["missions_completed"]), int(m["missions_total"]), int(m["inherited_conditions"]),
	])

	var e: Dictionary = m["engagement"]
	if e["iwer"] == null:
		lines.append("[color=#b5b9be]IWER: not applicable (Charter 1 inherits nothing).[/color]")
	else:
		lines.append("[b]IWER %.1f%%[/b]: %d of %d settlers engaged with their inheritance." % [
			float(e["iwer"]), int(e["engaged"]), int(e["exposed"])
		])
		for reason in REASON_NAMES:
			var n := int(e["by_reason"].get(reason, 0))
			if n > 0:
				lines.append("   %d %s" % [n, REASON_NAMES[reason]])
		for s in m["engaged_settlers"]:
			lines.append("   [color=#b5b9be]%s: %s[/color]" % [str(s["name"]).replace("[", "[lb]"), ", ".join(PackedStringArray(s["reasons"]))])

	var t: Dictionary = m["telemetry_counts"]
	if not t.is_empty():
		var tp := PackedStringArray()
		for k in t:
			tp.append("%s %d" % [k, int(t[k])])
		lines.append("[color=#8a8f95]Client events: %s[/color]" % ", ".join(tp))
	return "\n".join(lines)
