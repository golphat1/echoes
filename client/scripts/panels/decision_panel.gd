extends VBoxContainer
## DecisionPanel: the Water Decision.
##
## Players vote with a `vote` command (one vote per settler per Charter).
## The facilitator closes the vote; the server counts it, applies the result
## (and reverses an earlier Charter's result if it was overturned), and the
## Witness records the decision.

signal acted(result: Dictionary, kind: String)  # kind: "command" or "close"

const UI = preload("res://scripts/ui.gd")
const Catalog = preload("res://scripts/catalog.gd")

var _policy_label: Label
var _status_label: Label
var _vote_buttons: Dictionary = {}
var _close_button: Button = null


func _ready() -> void:
	add_theme_constant_override("separation", 6)
	add_child(UI.section("The Water Decision"))
	_policy_label = UI.wrapped("", 14)
	add_child(_policy_label)
	_status_label = UI.wrapped("", 13, UI.MUTED)
	add_child(_status_label)

	for key in Catalog.POLICY_ORDER:
		var info: Dictionary = Catalog.POLICIES[key]
		var b := UI.button("Vote %s" % info["name"], _vote.bind(key))
		b.tooltip_text = str(info["blurb"])
		_vote_buttons[key] = b
		add_child(b)
		add_child(UI.wrapped(str(info["blurb"]), 12, UI.MUTED))

	if Session.is_facilitator():
		_close_button = UI.button("Close the vote (facilitator)", _close)
		add_child(_close_button)


func show_state(decisions: Array, unlocks: Array, sealed: bool) -> void:
	var policy := Catalog.policy_from_unlocks(unlocks)
	if policy == "":
		_policy_label.text = "Current policy: none chosen yet."
	else:
		_policy_label.text = "Current policy: %s" % Catalog.POLICIES[policy]["name"]

	var decision: Dictionary = {}
	for d in decisions:
		if str(d["decision_key"]) == "water_policy":
			decision = d

	var status := "none" if decision.is_empty() else str(decision["status"])
	match status:
		"none":
			_status_label.text = "No votes yet in this Charter. The first vote opens it."
		"open":
			_status_label.text = "Voting is open: " + _tally(decision["counts"])
		"closed":
			var result := str(decision["result"])
			_status_label.text = "Decided this Charter: %s  (%s)" % [Catalog.POLICIES[result]["name"], _tally(decision["counts"])]
		_:
			_status_label.text = "This vote expired when the Charter was sealed."

	var my_vote := str(Session.votes.get(Session.charter_id, ""))
	var can_vote := not sealed and (status == "none" or status == "open") and my_vote == ""
	for key in _vote_buttons:
		var b: Button = _vote_buttons[key]
		b.disabled = not can_vote
		var option_name: String = Catalog.POLICIES[key]["name"]
		b.text = ("✓ You voted %s" % option_name) if my_vote == key else ("Vote %s" % option_name)

	if _close_button != null:
		_close_button.disabled = sealed or status != "open"


func _tally(counts: Dictionary) -> String:
	var parts := PackedStringArray()
	for key in Catalog.POLICY_ORDER:
		parts.append("%s %d" % [Catalog.POLICIES[key]["name"], int(counts.get(key, 0))])
	return " · ".join(parts)


func _vote(option: String) -> void:
	for key in _vote_buttons:
		_vote_buttons[key].disabled = true
	var r: Dictionary = await Api.command(Session.character_id(), {
		"type": "vote", "decision": "water_policy", "option": option,
	})
	if r["ok"]:
		Session.votes[Session.charter_id] = option
	elif str(r.get("code", "")) == "already_voted":
		Session.votes[Session.charter_id] = "?"  # voted earlier, e.g. before restarting the game
	acted.emit(r, "command")


func _close() -> void:
	_close_button.disabled = true
	var r: Dictionary = await Api.post_json("/charters/%s/decisions/water_policy/close" % Session.charter_id)
	acted.emit(r, "close")
