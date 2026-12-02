extends AcceptDialog
## IntroDialog: MARA welcomes a new settler.
##
## Charter 1: who MARA is, what the Witness is, and what to do first.
## Charter 2+: the same, plus what this Charter INHERITED, read from
## GET /charters/{id}/inheritance. This is the moment a new cohort first
## learns that the world was shaped by real players before them.
##
## Shown automatically once per character per run; the "?" button in the HUD
## reopens it.

const UI = preload("res://scripts/ui.gd")

var _text: RichTextLabel


func _ready() -> void:
	title = "MARA, archivist of the Witness"
	ok_button_text = "Begin"
	size = Vector2i(680, 560)
	confirmed.connect(queue_free)
	canceled.connect(queue_free)

	_text = RichTextLabel.new()
	_text.bbcode_enabled = true
	_text.custom_minimum_size = Vector2(640, 470)
	_text.text = "…"
	add_child(_text)

	Api.track("intro_viewed")
	_load()


func _load() -> void:
	var r: Dictionary = await Api.get_json("/charters/%s/inheritance" % Session.charter_id, false)
	if not is_inside_tree():
		return
	var conditions: Array = []
	var inherited := false
	if r["ok"]:
		conditions = r["data"]["conditions"]
		inherited = r["data"]["from_charter_id"] != null
	if inherited:
		Api.track("inheritance_viewed", {"conditions": conditions.size()})
	_text.text = _welcome(inherited) + (_inheritance(conditions) if inherited else _first_steps())


func _welcome(inherited: bool) -> String:
	var name_ := _escape(str(Session.character.get("name", "settler")))
	var lines := PackedStringArray()
	lines.append("[font_size=20][b]Welcome, %s.[/b][/font_size]\n" % name_)
	lines.append("I'm MARA. I was a junior archivist when ORIGIN withdrew in 2147. It left us one thing: [b]the Witness[/b]. It cannot predict anything any more. It only [i]remembers[/i].")
	lines.append("Whatever this colony does that truly matters, the Witness records, along with [i]why[/i] it happened. Open the [b]History[/b] tab and you can walk that record from effect to cause.")
	if inherited:
		lines.append("\nYou are not the first to live here. Another Charter came before you. What they built, broke, decided and left unfinished is now [b]yours[/b].")
	return "\n".join(lines)


func _inheritance(conditions: Array) -> String:
	var lines := PackedStringArray()
	lines.append("\n[font_size=17][b]What you inherit[/b][/font_size]")
	if conditions.is_empty():
		lines.append("[color=#b5b9be]The records are thin. Look around.[/color]")
	for c in conditions:
		lines.append("• [b]%s[/b]: [color=#b5b9be]%s[/color]" % [_escape(str(c["title"])), _escape(str(c["description"]))])
	lines.append("\nYour [b]inherited missions[/b] are in the History tab. You can continue what they started, repair what they left, or change course entirely. In the Society tab you can even overturn their decisions.")
	return "\n".join(lines)


func _first_steps() -> String:
	var lines := PackedStringArray()
	lines.append("\n[font_size=17][b]Your first days[/b][/font_size]")
	lines.append("• The colony needs [b]45 water[/b] a day and makes only [b]30[/b]. Food lasts about six days.")
	lines.append("• Click the [b]Quarry[/b] and [b]Forest[/b] on the map to gather, then build a [b]Well[/b] from the Build tab.")
	lines.append("• The [b]Society[/b] tab holds the Water Decision vote and projects you can fund together.")
	lines.append("\nRemember: someone will inherit what you leave behind.")
	return "\n".join(lines)


static func _escape(s: String) -> String:
	return s.replace("[", "[lb]")
