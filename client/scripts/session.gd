extends Node
## Session: who is playing, and where. An autoload, filled in as the player
## logs in and settles. Nothing here is saved to disk: closing the game logs out.

var account: Dictionary = {}     # from GET /auth/me
var colony: Dictionary = {}      # from GET /colonies
var charter_id: String = ""      # the colony's open Charter
var character: Dictionary = {}   # the player's character in that Charter


func is_facilitator() -> bool:
	return str(account.get("role", "")) == "facilitator"


func character_id() -> String:
	return str(character.get("id", ""))


func colony_id() -> String:
	return str(colony.get("id", ""))


func clear() -> void:
	account = {}
	colony = {}
	charter_id = ""
	character = {}
	Api.token = ""
