import machine
from machine import Pin
import pyb

MOD_NONE = 0x00
MOD_LEFT_CTRL = 0x01
MOD_LEFT_SHIFT = 0x02

KEY_1 = 0x1E
KEY_ENTER = 0x28
KEY_SPACE = 0x2C
KEY_MINUS = 0x2D
KEY_SEMICOLON = 0x33
KEY_COMMA = 0x36
KEY_DOT = 0x37
KEY_SLASH = 0x38

DEFAULT_BUTTON_MESSAGE = "Hello World!\n"
BUTTON_CPU_NAME = "B3"
BUTTON_PULL = Pin.PULL_UP
BUTTON_PRESSED = 0
RGB_CPU_NAME = "B4"
WS2812_TIMING = (400, 850, 800, 450)
HC05_UART_ID = 2
HC05_UART_BAUDRATE = 9600
HC05_UART_TX_CPU_NAME = "A2"
HC05_UART_RX_CPU_NAME = "A3"
HC05_STATE_CPU_NAME = "A1"

# Text macros for the HC-05 bridge: when a received line (trimmed) exactly
# matches a key, it is expanded to the value before being typed as HID.
# The "\" prefix can't be produced by the HID keymap, so it makes a safe,
# collision-free trigger that never clashes with normal passthrough text.
HC05_EXPANSIONS = {
	"\\ls": "ls -al",
}

# A trailing partial line (no newline received yet) is flushed after this many
# milliseconds of UART silence, so plain text without a newline still types.
HC05_LINE_FLUSH_MS = 200

_BASE_KEYCODES = {
	"a": 0x04,
	"b": 0x05,
	"c": 0x06,
	"d": 0x07,
	"e": 0x08,
	"f": 0x09,
	"g": 0x0A,
	"h": 0x0B,
	"i": 0x0C,
	"j": 0x0D,
	"k": 0x0E,
	"l": 0x0F,
	"m": 0x10,
	"n": 0x11,
	"o": 0x12,
	"p": 0x13,
	"q": 0x14,
	"r": 0x15,
	"s": 0x16,
	"t": 0x17,
	"u": 0x18,
	"v": 0x19,
	"w": 0x1A,
	"x": 0x1B,
	"y": 0x1C,
	"z": 0x1D,
	"1": KEY_1,
	"2": 0x1F,
	"3": 0x20,
	"4": 0x21,
	"5": 0x22,
	"6": 0x23,
	"7": 0x24,
	"8": 0x25,
	"9": 0x26,
	"0": 0x27,
	" ": KEY_SPACE,
	"-": KEY_MINUS,
	",": KEY_COMMA,
	".": KEY_DOT,
	"/": KEY_SLASH,
	"\n": KEY_ENTER,
}

_SHIFTED_KEYCODES = {
	"!": KEY_1,
	"_": KEY_MINUS,
	":": KEY_SEMICOLON,
}


def _hid():
	return pyb.USB_HID()


def _open_rgb_pin():
	pin_id = getattr(Pin.cpu, RGB_CPU_NAME)
	return Pin(pin_id, Pin.OUT)


def _grb_bytes(red, green, blue):
	return bytes((green & 0xFF, red & 0xFF, blue & 0xFF))


def set_rgb(red, green, blue):
	try:
		machine.bitstream(_open_rgb_pin(), 0, WS2812_TIMING, _grb_bytes(red, green, blue))
		return True
	except Exception as exc:
		print("rgb unavailable: {}".format(exc))
		return False


def clear_rgb():
	return set_rgb(0, 0, 0)


def flash_rgb(color, flashes=1, on_ms=90, off_ms=70):
	red, green, blue = color
	for _ in range(flashes):
		set_rgb(red, green, blue)
		pyb.delay(on_ms)
		clear_rgb()
		pyb.delay(off_ms)


def _empty_report():
	return bytearray(8)


def release_all(delay_ms=35):
	_hid().send(_empty_report())
	pyb.delay(delay_ms)


def send_keycode(keycode, modifier=MOD_NONE, hold_ms=40, gap_ms=35):
	report = _empty_report()
	report[0] = modifier
	report[2] = keycode
	_hid().send(report)
	pyb.delay(hold_ms)
	release_all(gap_ms)


def _encode_char(char):
	if char in _BASE_KEYCODES:
		return _BASE_KEYCODES[char], MOD_NONE
	if "A" <= char <= "Z":
		return _BASE_KEYCODES[char.lower()], MOD_LEFT_SHIFT
	if char in _SHIFTED_KEYCODES:
		return _SHIFTED_KEYCODES[char], MOD_LEFT_SHIFT
	raise ValueError("unsupported character: {!r}".format(char))


def type_text(text, hold_ms=35, gap_ms=25):
	for char in text:
		keycode, modifier = _encode_char(char)
		send_keycode(keycode, modifier=modifier, hold_ms=hold_ms, gap_ms=gap_ms)


def demo_sequence(message=DEFAULT_BUTTON_MESSAGE):
	print("Sending HID demo text: {!r}".format(message))
	flash_rgb((0, 0, 24), flashes=1)
	type_text(message)
	flash_rgb((0, 18, 0), flashes=1)
	return message



def _open_button_pin():
	pin_id = getattr(Pin.cpu, BUTTON_CPU_NAME)
	return Pin(pin_id, Pin.IN, BUTTON_PULL)


def _open_hc05_uart(timeout=20, timeout_char=10):
	return pyb.UART(
		HC05_UART_ID,
		HC05_UART_BAUDRATE,
		bits=8,
		parity=None,
		stop=1,
		timeout=timeout,
		timeout_char=timeout_char,
	)


def _hc05_state_value():
	try:
		pin_id = getattr(Pin.cpu, HC05_STATE_CPU_NAME)
		return Pin(pin_id, Pin.IN, Pin.PULL_DOWN).value()
	except Exception:
		return None


def _button_pressed(pin):
	return pin.value() == BUTTON_PRESSED


def _decode_uart_text(data, previous_was_cr=False):
	# Decode incoming bytes to a printable string, collapsing CR / CRLF / LF to
	# a single "\n". Unlike the final HID step, this keeps every printable ASCII
	# char (including "\") so multi-char macro triggers survive intact.
	chars = []
	last_was_cr = previous_was_cr

	for byte in data:
		if byte == 0x0D:
			chars.append("\n")
			last_was_cr = True
			continue
		if byte == 0x0A:
			if not last_was_cr:
				chars.append("\n")
			last_was_cr = False
			continue

		last_was_cr = False
		if 0x20 <= byte <= 0x7E:
			chars.append(chr(byte))
		# non-printable bytes are dropped

	return "".join(chars), last_was_cr


def expand_macros(line, expansions=HC05_EXPANSIONS):
	# Whole-line expansion: if the trimmed line is a known trigger, return its
	# expansion; otherwise return the line unchanged.
	key = line.strip()
	if key in expansions:
		return expansions[key], True
	return line, False


def _filter_typeable(text):
	# Drop characters the HID keymap can't produce (e.g. a stray "\").
	out = []
	skipped = 0
	for char in text:
		try:
			_encode_char(char)
		except ValueError:
			skipped += 1
			continue
		out.append(char)
	return "".join(out), skipped


def _emit_hc05_segment(segment, with_enter):
	# Expand a completed line segment, then type the HID-typeable result.
	# with_enter appends a newline (Enter) when the segment was newline-terminated.
	expanded, matched = expand_macros(segment)
	out = expanded + ("\n" if with_enter else "")
	typeable, skipped = _filter_typeable(out)

	if matched:
		print("hc05 macro {!r} -> {!r}".format(segment.strip(), expanded))
	if skipped:
		print("hc05 skipped {} unsupported char(s)".format(skipped))
	if typeable:
		flash_rgb((18, 18, 0), flashes=1, on_ms=60, off_ms=30)
		print("hc05 hid -> {!r}".format(typeable))
		type_text(typeable)
		flash_rgb((0, 18, 0), flashes=1, on_ms=60, off_ms=30)


def _watch_button_loop(message, duration_ms=None, poll_ms=20, debounce_ms=40):
	try:
		button = _open_button_pin()
	except Exception as exc:
		print("button unavailable: {}".format(exc))
		return False

	print("Button printer ready on Pin.cpu.{}".format(BUTTON_CPU_NAME))
	print("RGB LED data on Pin.cpu.{}".format(RGB_CPU_NAME))
	print("Press the board button to send: {!r}".format(message))
	set_rgb(0, 12, 0)
	start = pyb.millis()
	last = _button_pressed(button)
	triggered = 0

	try:
		while duration_ms is None or pyb.elapsed_millis(start) < duration_ms:
			value = _button_pressed(button)
			if value and not last:
				triggered += 1
				print("button press -> HID send #{}".format(triggered))
				flash_rgb((0, 0, 24), flashes=1, on_ms=80, off_ms=40)
				type_text(message)
				flash_rgb((0, 18, 0), flashes=1, on_ms=80, off_ms=40)
				while _button_pressed(button):
					pyb.delay(poll_ms)
				pyb.delay(debounce_ms)
			last = value
			pyb.delay(poll_ms)
	except KeyboardInterrupt:
		clear_rgb()
		print("Button printer stopped")

	set_rgb(0, 12, 0)
	print("Button printer sent {} time(s)".format(triggered))
	return triggered


def watch_switch_demo(seconds=15, message=DEFAULT_BUTTON_MESSAGE):
	return _watch_button_loop(message=message, duration_ms=seconds * 1000)


def run_button_printer(message=DEFAULT_BUTTON_MESSAGE):
	return _watch_button_loop(message=message, duration_ms=None)


def _watch_hid_bridge_loop(message, duration_ms=None, poll_ms=20, debounce_ms=40):
	try:
		button = _open_button_pin()
	except Exception as exc:
		print("button unavailable: {}".format(exc))
		return False

	try:
		uart = _open_hc05_uart()
	except Exception as exc:
		print("hc05 unavailable: {}".format(exc))
		return False

	print("Button printer ready on Pin.cpu.{}".format(BUTTON_CPU_NAME))
	print("RGB LED data on Pin.cpu.{}".format(RGB_CPU_NAME))
	print("Press the board button to send: {!r}".format(message))
	print(
		"HC-05 bridge on UART{} Pin.cpu.{}/Pin.cpu.{} @ {} baud".format(
			HC05_UART_ID,
			HC05_UART_TX_CPU_NAME,
			HC05_UART_RX_CPU_NAME,
			HC05_UART_BAUDRATE,
		)
	)
	state = _hc05_state_value()
	if state is not None:
		print("HC-05 STATE Pin.cpu.{}={}".format(HC05_STATE_CPU_NAME, state))
	print("Phone text -> USB HID keyboard output")

	set_rgb(0, 12, 0)
	start = pyb.millis()
	last_button = _button_pressed(button)
	last_state = state
	last_uart_was_cr = False
	line_buffer = ""
	last_rx_ms = None
	button_count = 0
	uart_count = 0

	try:
		while duration_ms is None or pyb.elapsed_millis(start) < duration_ms:
			state = _hc05_state_value()
			if state is not None and state != last_state:
				print("HC-05 STATE Pin.cpu.{}={}".format(HC05_STATE_CPU_NAME, state))
				last_state = state

			button_value = _button_pressed(button)
			if button_value and not last_button:
				button_count += 1
				print("button press -> HID send #{}".format(button_count))
				flash_rgb((0, 0, 24), flashes=1, on_ms=80, off_ms=40)
				type_text(message)
				flash_rgb((0, 18, 0), flashes=1, on_ms=80, off_ms=40)
				while _button_pressed(button):
					pyb.delay(poll_ms)
				pyb.delay(debounce_ms)
			last_button = button_value

			count = uart.any()
			data = uart.read(count) if count else None
			if data:
				uart_count += 1
				decoded, last_uart_was_cr = _decode_uart_text(data, previous_was_cr=last_uart_was_cr)
				print("hc05 rx #{} -> {!r}".format(uart_count, data))
				line_buffer += decoded
				last_rx_ms = pyb.millis()
				while "\n" in line_buffer:
					nl = line_buffer.index("\n")
					segment = line_buffer[:nl]
					line_buffer = line_buffer[nl + 1:]
					_emit_hc05_segment(segment, with_enter=True)
			elif line_buffer and last_rx_ms is not None and pyb.elapsed_millis(last_rx_ms) > HC05_LINE_FLUSH_MS:
				# No newline arrived within the quiet window; flush the partial
				# line so plain text without a trailing newline still types.
				segment = line_buffer
				line_buffer = ""
				last_rx_ms = None
				_emit_hc05_segment(segment, with_enter=False)

			pyb.delay(poll_ms)
	except KeyboardInterrupt:
		clear_rgb()
		print("HC-05 HID bridge stopped")

	set_rgb(0, 12, 0)
	print("Bridge sent button={} uart={}".format(button_count, uart_count))
	return button_count, uart_count


def watch_hid_bridge_demo(seconds=15, message=DEFAULT_BUTTON_MESSAGE):
	return _watch_hid_bridge_loop(message=message, duration_ms=seconds * 1000)


def run_hid_bridge(message=DEFAULT_BUTTON_MESSAGE):
	return _watch_hid_bridge_loop(message=message, duration_ms=None)


def startup_rgb_sequence():
	print("rgb    : startup sequence on Pin.cpu.{}".format(RGB_CPU_NAME))
	flash_rgb((18, 0, 0), flashes=1, on_ms=90, off_ms=40)
	flash_rgb((0, 0, 18), flashes=1, on_ms=90, off_ms=40)
	flash_rgb((0, 18, 0), flashes=1, on_ms=120, off_ms=40)
	set_rgb(0, 12, 0)