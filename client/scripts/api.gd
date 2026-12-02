extends Node
## Api: the only place the client talks to the Echoes backend.
##
## Registered as an autoload, so any script can call it:
##     var r: Dictionary = await Api.get_json("/colonies", false)
##
## Every call returns ONE Dictionary shape, success or failure:
##     {"ok": true,  "status": 200, "data": <parsed JSON>}
##     {"ok": false, "status": 400, "code": "insufficient_resources",
##      "message": "Not enough materials to build a Well.", "details": {...}}
##
## The server is the authority. This script never decides game rules; it
## only sends requests and reports what the server said.

const TIMEOUT_SECONDS := 10.0

var base_url: String = "http://127.0.0.1:8001"
var token: String = ""


# ---------------------------------------------------------------------------
# Low-level HTTP
# ---------------------------------------------------------------------------

func get_json(path: String, auth: bool = true) -> Dictionary:
	return await _send(HTTPClient.METHOD_GET, path, null, auth)


func post_json(path: String, body: Variant = null, auth: bool = true) -> Dictionary:
	return await _send(HTTPClient.METHOD_POST, path, body, auth)


func _send(method: HTTPClient.Method, path: String, body: Variant, auth: bool) -> Dictionary:
	# A fresh HTTPRequest per call means several requests can run at once.
	var http := HTTPRequest.new()
	http.timeout = TIMEOUT_SECONDS
	add_child(http)

	var headers := PackedStringArray(["Content-Type: application/json", "Accept: application/json"])
	if auth and token != "":
		headers.append("Authorization: Bearer " + token)

	var payload: String = "" if body == null else JSON.stringify(body)
	var err := http.request(base_url + path, headers, method, payload)
	if err != OK:
		http.queue_free()
		return _failure(0, "request_failed", "Could not start the request (Godot error %d)." % err)

	# request_completed gives: [result, response_code, headers, body]
	var response: Array = await http.request_completed
	http.queue_free()

	var result: int = response[0]
	var status: int = response[1]
	var raw: PackedByteArray = response[3]

	if result != HTTPRequest.RESULT_SUCCESS:
		return _failure(0, "network_error", "Can't reach the server at %s. Is uvicorn running?" % base_url)

	var text := raw.get_string_from_utf8()
	var parsed: Variant = null
	if text != "":
		parsed = JSON.parse_string(text)

	if status >= 200 and status < 300:
		return {"ok": true, "status": status, "data": parsed}
	return _error_from(status, parsed)


func _error_from(status: int, parsed: Variant) -> Dictionary:
	# Game rule errors:  {"detail": {"code": ..., "message": ..., "details": ...}}
	# Schema errors 422: {"detail": [{"msg": ..., "loc": [...]}, ...]}
	if parsed is Dictionary and parsed.has("detail"):
		var detail: Variant = parsed["detail"]
		if detail is Dictionary and detail.has("code"):
			var r := _failure(status, str(detail["code"]), str(detail.get("message", "")))
			r["details"] = detail.get("details", {})
			return r
		if detail is Array and detail.size() > 0 and detail[0] is Dictionary:
			return _failure(status, "invalid_request", str(detail[0].get("msg", "Invalid request.")))
	return _failure(status, "http_%d" % status, "The server answered %d." % status)


func _failure(status: int, code: String, message: String) -> Dictionary:
	return {"ok": false, "status": status, "code": code, "message": message, "details": {}}


# ---------------------------------------------------------------------------
# Game-level calls
# ---------------------------------------------------------------------------

func login(username: String, password: String) -> Dictionary:
	var r := await post_json("/auth/login", {"username": username, "password": password}, false)
	if r["ok"]:
		token = str(r["data"]["access_token"])
	return r


func register(username: String, password: String) -> Dictionary:
	return await post_json("/auth/register", {"username": username, "password": password}, false)


func command(character_id: String, action: Dictionary) -> Dictionary:
	## Send one player action. The command id is created ONCE and reused if we
	## retry, so the server applies it at most once (Stage 1 idempotency).
	var body := {"client_command_id": new_uuid(), "character_id": character_id, "action": action}
	var r := await post_json("/commands", body)
	if not r["ok"] and r["code"] == "network_error":
		r = await post_json("/commands", body)  # one retry, same id
	return r


func track(event_type: String, data: Dictionary = {}) -> void:
	## Report an engagement event for playtest metrics (Stage 9).
	## Call WITHOUT await: it runs in the background, and a failure is ignored,
	## because measurement must never get in the player's way.
	var body := {"event_type": event_type, "data": data}
	var character_id := Session.character_id()
	if character_id != "":
		body["character_id"] = character_id
	await post_json("/telemetry", body)


static func new_uuid() -> String:
	## A random version-4 UUID, e.g. "3f2a9c1e-5b7d-4e8a-9c21-7d4e5f6a8b90".
	var b := Crypto.new().generate_random_bytes(16)
	b[6] = (b[6] & 0x0f) | 0x40  # version 4
	b[8] = (b[8] & 0x3f) | 0x80  # RFC 4122 variant
	var h := b.hex_encode()
	return "%s-%s-%s-%s-%s" % [h.substr(0, 8), h.substr(8, 4), h.substr(12, 4), h.substr(16, 4), h.substr(20, 12)]
