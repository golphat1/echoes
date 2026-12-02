extends Control
## Main: swaps between the three screens.
##
##   LoginScreen  --logged_in-->  SettleScreen  --ready_to_play-->  GameScreen
##        ^                                                              |
##        +---------------------------- logged_out ---------------------+
##   GameScreen --needs_new_settler--> SettleScreen  (after a Charter is sealed)

const LoginScreen = preload("res://scripts/login_screen.gd")
const SettleScreen = preload("res://scripts/settle_screen.gd")
const GameScreen = preload("res://scripts/game_screen.gd")


func _ready() -> void:
	RenderingServer.set_default_clear_color(Color(0.11, 0.14, 0.17))
	show_login()


func _swap(screen: Control) -> void:
	for child in get_children():
		child.queue_free()
	add_child(screen)
	screen.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


func show_login() -> void:
	Session.clear()
	var screen: Control = LoginScreen.new()
	# connect("signal_name", ...) works on a variable typed as plain Control.
	screen.connect("logged_in", show_settle)
	_swap(screen)


func show_settle() -> void:
	var screen: Control = SettleScreen.new()
	screen.connect("ready_to_play", show_game)
	screen.connect("logged_out", show_login)
	_swap(screen)


func show_game() -> void:
	var screen: Control = GameScreen.new()
	screen.connect("logged_out", show_login)
	screen.connect("needs_new_settler", show_settle)
	_swap(screen)
