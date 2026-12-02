extends Control
## SettleScreen: find the colony and your character in its open Charter.
##
##   1. GET /colonies               -> the colony and its open Charter
##      (none yet? a facilitator can bootstrap one from here)
##   2. GET /accounts/me/legacy     -> do I already have a character in this Charter?
##      yes -> straight into the game
##      no  -> show the settle form (name, background, optional ancestor)
##   3. POST /characters

signal ready_to_play
signal logged_out

const UI = preload("res://scripts/ui.gd")
const BACKGROUNDS := ["explorer", "builder", "researcher", "cultivator", "mechanic", "mediator"]

var _box: VBoxContainer
var _status: Label
var _name: LineEdit
var _background: OptionButton
var _ancestor: OptionButton
var _ancestor_ids: Array[String] = []
var _settle_button: Button


func _ready() -> void:
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	_box = VBoxContainer.new()
	_box.add_theme_constant_override("separation", 10)
	_box.custom_minimum_size = Vector2(420, 0)
	center.add_child(_box)

	_status = UI.wrapped("Finding your colony…", 15, UI.MUTED)
	_box.add_child(_status)
	_load()


func _clear() -> void:
	for child in _box.get_children():
		child.queue_free()
	_status = UI.wrapped("", 15, UI.MUTED)


func _load() -> void:
	var colonies: Dictionary = await Api.get_json("/colonies", false)
	if not colonies["ok"]:
		_fail(colonies["message"])
		return

	if colonies["data"].is_empty():
		_no_colony()
		return

	# The prototype has one colony: take the first.
	Session.colony = colonies["data"][0]
	if Session.colony.get("current_charter_id") == null:
		_fail("This colony has no open Charter right now.")
		return
	Session.charter_id = str(Session.colony["current_charter_id"])

	var legacy: Dictionary = await Api.get_json("/accounts/me/legacy")
	if not legacy["ok"]:
		_fail(legacy["message"])
		return

	var former: Array = []
	for c in legacy["data"]["characters"]:
		if str(c["charter_id"]) == Session.charter_id:
			Session.character = c
			ready_to_play.emit()
			return
		if str(c["colony_id"]) == Session.colony_id() and str(c["charter_status"]) == "sealed":
			former.append(c)

	_show_form(former)


func _no_colony() -> void:
	_clear()
	_box.add_child(UI.label("No colony has been founded yet.", 18))
	if Session.is_facilitator():
		_box.add_child(UI.wrapped("You are a facilitator: you can found Aurelia's first colony now.", 14, UI.MUTED))
		_box.add_child(UI.button("Found the colony", _bootstrap))
	else:
		_box.add_child(UI.wrapped("Ask the playtest facilitator to found it, then try again.", 14, UI.MUTED))
		_box.add_child(UI.button("Try again", _reload))
	_box.add_child(_status)
	_box.add_child(UI.button("Log out", func() -> void: logged_out.emit()))


func _bootstrap() -> void:
	_status.text = "Founding the colony…"
	var r: Dictionary = await Api.post_json("/dev/bootstrap")
	if not r["ok"]:
		_fail(r["message"])
		return
	_reload()


func _reload() -> void:
	_clear()
	_box.add_child(_status)
	_status.text = "Finding your colony…"
	_load()


func _show_form(former: Array) -> void:
	_clear()
	var colony: Dictionary = Session.colony
	_box.add_child(UI.label("%s" % colony["name"], 24, UI.ACCENT))
	_box.add_child(UI.label("Charter %d · Day %d · %s" % [
		int(colony["current_charter_number"]), int(colony["day"]), str(colony["stage"]).capitalize()
	], 14, UI.MUTED))
	_box.add_child(HSeparator.new())

	_box.add_child(UI.label("Your settler's name", 13, UI.MUTED))
	_name = UI.line_edit("Name")
	_box.add_child(_name)

	_box.add_child(UI.label("Background", 13, UI.MUTED))
	_background = OptionButton.new()
	for b in BACKGROUNDS:
		_background.add_item(b.capitalize())
	_box.add_child(_background)

	_box.add_child(UI.label("Family line", 13, UI.MUTED))
	_ancestor = OptionButton.new()
	_ancestor.add_item("A newcomer")
	_ancestor_ids = [""]
	for c in former:
		_ancestor.add_item("Descendant of %s (Charter %d)" % [c["name"], int(c["charter_number"])])
		_ancestor_ids.append(str(c["id"]))
	if former.size() > 0:
		_ancestor.select(former.size())  # default: continue your most recent line
	_box.add_child(_ancestor)

	_settle_button = UI.button("Settle", _settle)
	_box.add_child(_settle_button)
	_box.add_child(_status)
	_name.grab_focus()


func _settle() -> void:
	var settler_name := _name.text.strip_edges()
	if settler_name == "":
		_fail("Give your settler a name.")
		return
	_settle_button.disabled = true
	_status.text = "Settling…"

	var body := {
		"charter_id": Session.charter_id,
		"name": settler_name,
		"background": BACKGROUNDS[_background.selected],
	}
	var ancestor_id: String = _ancestor_ids[_ancestor.selected]
	if ancestor_id != "":
		body["ancestor_id"] = ancestor_id

	var r: Dictionary = await Api.post_json("/characters", body)
	if not r["ok"]:
		_settle_button.disabled = false
		_fail(r["message"])
		return
	Session.character = r["data"]
	ready_to_play.emit()


func _fail(message: String) -> void:
	if _status.get_parent() == null:
		_box.add_child(_status)
	_status.text = message
	_status.add_theme_color_override("font_color", UI.BAD)
