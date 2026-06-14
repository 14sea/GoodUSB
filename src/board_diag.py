import gc
import os
import machine
import pyb
import ubinascii

TMP_FILE = "selftest.tmp"


def _result(name, ok, detail=""):
	return (name, ok, str(detail))


def _print_result(result):
	name, ok, detail = result
	status = "ok" if ok else "err"
	print("[{}]  {:<10} {}".format(status, name, detail))


def board_info():
	gc.collect()
	info = os.uname()
	return {
		"machine": info.machine,
		"release": info.release,
		"version": info.version,
		"freq_hz": machine.freq(),
		"uid": ubinascii.hexlify(machine.unique_id()).decode(),
		"mem_free": gc.mem_free(),
		"files": os.listdir(),
		"usb_mode": pyb.usb_mode(),
	}


def print_startup_summary():
	info = board_info()
	print("startup: {} | usb={} | mem_free={}".format(
		info["machine"],
		info["usb_mode"],
		info["mem_free"],
	))
	print("diag   : import main; main.run_diagnostics()")


def test_led(blinks=3, delay_ms=120):
	try:
		led = pyb.LED(1)
		for _ in range(blinks):
			led.on()
			pyb.delay(delay_ms)
			led.off()
			pyb.delay(delay_ms)
		return _result("led", True, "LED(1) blinked {} time(s)".format(blinks))
	except Exception as exc:
		return _result("led", False, exc)


def test_filesystem():
	try:
		stat = os.statvfs(".")
		total_kib = (stat[0] * stat[2]) // 1024
		free_kib = (stat[0] * stat[3]) // 1024

		payload = "stm32f411 micropython self-test\n"
		with open(TMP_FILE, "w") as handle:
			handle.write(payload)
		with open(TMP_FILE, "r") as handle:
			data = handle.read()
		os.remove(TMP_FILE)

		if data != payload:
			raise OSError("readback mismatch")

		return _result("fs", True, "{} KiB total, {} KiB free".format(total_kib, free_kib))
	except Exception as exc:
		try:
			os.remove(TMP_FILE)
		except OSError:
			pass
		return _result("fs", False, exc)


def test_rtc():
	try:
		return _result("rtc", True, pyb.RTC().datetime())
	except Exception as exc:
		return _result("rtc", False, exc)


def test_usb():
	try:
		return _result("usb", True, pyb.usb_mode())
	except Exception as exc:
		return _result("usb", False, exc)


def test_switch():
	try:
		switch = pyb.Switch()
		return _result("switch", True, "value={}".format(switch()))
	except Exception as exc:
		return _result("switch", False, exc)


def watch_switch(seconds=5):
	result = test_switch()
	if not result[1]:
		_print_result(result)
		return

	switch = pyb.Switch()
	print("Watching switch for {}s, press/release now...".format(seconds))
	start = pyb.millis()
	last = switch()
	print("  switch={}".format(last))
	while pyb.elapsed_millis(start) < seconds * 1000:
		value = switch()
		if value != last:
			print("  switch -> {}".format(value))
			last = value
		pyb.delay(25)


def run_self_test(interactive=False):
	info = board_info()
	results = [
		test_led(),
		test_filesystem(),
		test_rtc(),
		test_usb(),
		test_switch(),
	]

	print("\n=== STM32F411 MicroPython self-test ===")
	print("machine  : {}".format(info["machine"]))
	print("release  : {}".format(info["release"]))
	print("version  : {}".format(info["version"]))
	print("freq_hz  : {}".format(info["freq_hz"]))
	print("uid      : {}".format(info["uid"]))
	print("mem_free : {}".format(info["mem_free"]))
	print("files    : {}".format(info["files"]))

	for result in results:
		_print_result(result)

	if interactive:
		watch_switch(5)

	failed = [name for name, ok, _ in results if not ok]
	if failed:
		print("Self-test complete with failures: {}\n".format(", ".join(failed)))
	else:
		print("Self-test complete. REPL ready.\n")

	return results