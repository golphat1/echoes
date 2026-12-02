extends RefCounted
## Catalog: display names, costs and descriptions shared by every screen.
##
## This is a DISPLAY copy of the server's rules (app/rules/structures.py and
## app/rules/decisions.py). The server decides what is allowed and what it
## costs. If these numbers ever drift, the server's error message wins, so
## a mismatch shows up as a clear error, not as cheating.
##
## Use with:  const Catalog = preload("res://scripts/catalog.gd")

const ORDER := ["well", "cistern", "irrigated_plot", "pump_house", "filter_bed"]

const STRUCTURES := {
	"well": {"name": "Well", "cost": {"stone": 10, "timber": 5}, "needs": "",
		"effect": "+10 water supply"},
	"cistern": {"name": "Cistern", "cost": {"stone": 20, "timber": 10}, "needs": "",
		"effect": "stores 100 water"},
	"irrigated_plot": {"name": "Irrigated plot", "cost": {"timber": 10, "fibre": 5}, "needs": "",
		"effect": "+8 food a day, +4 water demand"},
	"pump_house": {"name": "Pump House", "cost": {"metal": 30, "stone": 20}, "needs": "an Industrial vote",
		"effect": "+40 water, river -2 a day"},
	"filter_bed": {"name": "Filter Bed", "cost": {"stone": 15, "fibre": 10}, "needs": "Filtration research",
		"effect": "river +1 a day"},
}

const POLICY_ORDER := ["industrial", "conserve", "share"]

const POLICIES := {
	"industrial": {"name": "Industrial", "blurb": "Unlocks the Pump House: plenty of water, a dying river."},
	"conserve": {"name": "Conserve", "blurb": "Protect the river. Slow, careful growth."},
	"share": {"name": "Share", "blurb": "Rationing: water demand falls by 20% at once."},
}


static func name_of(key: String) -> String:
	if STRUCTURES.has(key):
		return str(STRUCTURES[key]["name"])
	return key


static func cost_text(cost: Dictionary) -> String:
	var parts := PackedStringArray()
	for resource in cost:
		parts.append("%d %s" % [int(cost[resource]), resource])
	return ", ".join(parts)


static func repair_cost(key: String) -> Dictionary:
	## Half the build cost, rounded up (server: app/rules/structures.repair_cost).
	var result := {}
	var cost: Dictionary = STRUCTURES[key]["cost"]
	for resource in cost:
		result[resource] = ceili(int(cost[resource]) / 2.0)
	return result


static func policy_from_unlocks(unlocks: Array) -> String:
	## "decision:industrial" -> "industrial"; "" if no policy has been chosen.
	for u in unlocks:
		var s := str(u)
		if s.begins_with("decision:"):
			return s.trim_prefix("decision:")
	return ""
