import pyb

try:
	import board_diag
except ImportError:
	board_diag = None

import hid_keyboard_demo

SHOW_STARTUP_SUMMARY = True
USB_READY_LED = 1
USB_STARTUP_DELAY_MS = 1500


def set_ready_led(enabled):
	try:
		led = pyb.LED(USB_READY_LED)
	except Exception:
		return False

	if enabled:
		led.on()
	else:
		led.off()
	return True


def startup():
	set_ready_led(False)
	if SHOW_STARTUP_SUMMARY and board_diag is not None:
		board_diag.print_startup_summary()
	elif SHOW_STARTUP_SUMMARY:
		print("diag   : board_diag module not present")
	print("usb    : arming HID after startup delay -> LED1 on")
	print("button : Pin.cpu.B3, idle=HIGH, pressed=LOW")
	print("rgb    : Pin.cpu.B4 WS2812 status LED")
	print("bt     : HC-05 UART2 Pin.cpu.A2/Pin.cpu.A3 @ 9600")
	print("bt     : Pin.cpu.A1 reads HC-05 STATE")
	print("hid    : import hid_keyboard_demo as hk")
	print("hid    : hk.type_text('Hello World!\\n')")
	print("hid    : hk.run_hid_bridge()")


def run_diagnostics(interactive=False):
	if board_diag is None:
		print("diag   : board_diag module not present")
		return False
	return board_diag.run_self_test(interactive=interactive)


def run_hid_demo(seconds=15, message=hid_keyboard_demo.DEFAULT_BUTTON_MESSAGE):
	return hid_keyboard_demo.watch_switch_demo(seconds=seconds, message=message)


def run_button_app(message=hid_keyboard_demo.DEFAULT_BUTTON_MESSAGE):
	return hid_keyboard_demo.run_button_printer(message=message)


def run_hid_bridge(message=hid_keyboard_demo.DEFAULT_BUTTON_MESSAGE):
	return hid_keyboard_demo.run_hid_bridge(message=message)


def main():
	startup()
	mode = pyb.usb_mode()
	hid_ready = bool(mode and 'HID' in mode)
	if hid_ready:
		# Don't gate the HID app on USB_VCP().isconnected(): on this board that
		# depends on an open serial session, which breaks button typing after a
		# plain reconnect with no REPL client attached.
		pyb.delay(USB_STARTUP_DELAY_MS)
		set_ready_led(True)
		print("usb    : HID startup delay elapsed, LED1 on")
		hid_keyboard_demo.startup_rgb_sequence()
		print("hid    : auto-listener active (button + HC-05)")
		hid_keyboard_demo.run_hid_bridge()
	else:
		set_ready_led(False)
		print("usb    : HID mode not active, LED1 off")
	return None

if __name__ == "__main__":
	main()