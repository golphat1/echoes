extends Control
## LoginScreen: server address, username, password. Log in or register.

signal logged_in

const UI = preload("res://scripts/ui.gd")

var _server: LineEdit
var _username: LineEdit
var _password: LineEdit
var _status: Label
var _buttons: Array[Button] = []


func _ready() -> void:
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	center.add_child(box)

	box.add_child(UI.label("ECHOES OF TOMORROW", 32, UI.ACCENT))
	box.add_child(UI.label("The world remembers.", 16, UI.MUTED))
	box.add_child(HSeparator.new())

	_server = UI.line_edit("Server address")
	_server.text = Api.base_url
	box.add_child(UI.label("Server", 13, UI.MUTED))
	box.add_child(_server)

	_username = UI.line_edit("Username")
	_password = UI.line_edit("Password (8+ characters)", true)
	_password.text_submitted.connect(func(_t: String) -> void: _on_login())
	box.add_child(_username)
	box.add_child(_password)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	var login := UI.button("Log in", _on_login)
	var register := UI.button("Create account", _on_register)
	_buttons = [login, register]
	row.add_child(login)
	row.add_child(register)
	box.add_child(row)

	_status = UI.wrapped("", 14, UI.MUTED)
	_status.custom_minimum_size = Vector2(320, 0)
	box.add_child(_status)

	_username.grab_focus()


func _set_busy(busy: bool, message: String = "") -> void:
	for b in _buttons:
		b.disabled = busy
	_status.text = message
	_status.add_theme_color_override("font_color", UI.MUTED)


func _show_error(message: String) -> void:
	_set_busy(false)
	_status.text = message
	_status.add_theme_color_override("font_color", UI.BAD)


func _on_login() -> void:
	Api.base_url = _server.text.strip_edges().trim_suffix("/")
	_set_busy(true, "Logging in…")
	var r: Dictionary = await Api.login(_username.text.strip_edges(), _password.text)
	if not r["ok"]:
		_show_error(r["message"])
		return

	var me: Dictionary = await Api.get_json("/auth/me")
	if not me["ok"]:
		_show_error(me["message"])
		return
	Session.account = me["data"]
	logged_in.emit()


func _on_register() -> void:
	Api.base_url = _server.text.strip_edges().trim_suffix("/")
	_set_busy(true, "Creating account…")
	var r: Dictionary = await Api.register(_username.text.strip_edges(), _password.text)
	if not r["ok"]:
		_show_error(r["message"])
		return
	await _on_login()
