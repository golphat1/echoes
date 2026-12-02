extends RefCounted
## Small helpers for building UI in code.
##
## The screens build their controls in _ready() instead of in .tscn files.
## That keeps every layout decision visible in one script while the game is
## a prototype. Once the design settles, screens can move into the editor.
##
## Use with:  const UI = preload("res://scripts/ui.gd")

const GOOD := Color(0.55, 0.85, 0.55)
const BAD := Color(0.95, 0.5, 0.45)
const MUTED := Color(0.7, 0.72, 0.75)
const ACCENT := Color(0.91, 0.76, 0.45)


static func label(text: String, size: int = 16, color: Color = Color.WHITE) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


static func wrapped(text: String, size: int = 14, color: Color = Color.WHITE) -> Label:
	var l := label(text, size, color)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


static func button(text: String, on_pressed: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(on_pressed)
	return b


static func line_edit(placeholder: String, secret: bool = false) -> LineEdit:
	var e := LineEdit.new()
	e.placeholder_text = placeholder
	e.secret = secret
	e.custom_minimum_size = Vector2(320, 0)
	return e


static func section(title: String) -> Label:
	return label(title, 15, ACCENT)


static func panel(color: Color) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(8)
	s.set_content_margin_all(10)
	return s
