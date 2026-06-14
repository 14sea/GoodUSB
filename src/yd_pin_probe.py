from machine import Pin
import pyb


def _open_input(cpu_name, pull):
	pin_id = getattr(Pin.cpu, cpu_name)
	return Pin(pin_id, Pin.IN, pull)


def _readable(value):
	return "HIGH" if value else "LOW"


def probe(seconds=10, poll_ms=25):
	candidates = []
	definitions = (
		("button_pb3", "B3", Pin.PULL_UP),
		("legacy_weact_sw_pa0", "A0", Pin.PULL_UP),
		("status_led_pc13", "C13", Pin.PULL_UP),
		("rgb_data_pb4", "B4", Pin.PULL_UP),
	)

	for label, cpu_name, pull in definitions:
		try:
			pin = _open_input(cpu_name, pull)
			value = pin.value()
			candidates.append((label, cpu_name, pin, value))
			print("{} ({}) initial={} pull={}".format(label, cpu_name, _readable(value), pull))
		except Exception as exc:
			print("{} ({}) unavailable: {}".format(label, cpu_name, exc))

	print("")
	print("Press and release the board button a few times now...")
	print("")

	start = pyb.millis()
	while pyb.elapsed_millis(start) < seconds * 1000:
		for index, entry in enumerate(candidates):
			label, cpu_name, pin, last = entry
			value = pin.value()
			if value != last:
				print("change {} ({}) -> {} at {} ms".format(
					label,
					cpu_name,
					_readable(value),
					pyb.elapsed_millis(start),
				))
				candidates[index] = (label, cpu_name, pin, value)
		pyb.delay(poll_ms)

	print("")
	print("Probe finished")


probe()