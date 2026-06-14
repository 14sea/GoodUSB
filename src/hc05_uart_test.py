from machine import Pin
from pyb import UART
import pyb

UART_PORTS = {
	1: ("A9", "A10"),
	2: ("A2", "A3"),
}

UART_ID = 2
UART_TX_CPU_NAME, UART_RX_CPU_NAME = UART_PORTS[UART_ID]
STATE_CPU_NAME = "A1"
KEY_CPU_NAME = "A0"

COMMON_BAUDRATES = (9600, 38400, 115200, 57600, 19200, 4800)


def _cpu_pin(name):
	return getattr(Pin.cpu, name)


def _uart_pins(uart_id):
	try:
		return UART_PORTS[uart_id]
	except KeyError:
		raise ValueError("unsupported UART id: {}".format(uart_id))


def _state_pin():
	return Pin(_cpu_pin(STATE_CPU_NAME), Pin.IN, Pin.PULL_DOWN)


def _key_pin(initial=False):
	pin = Pin(_cpu_pin(KEY_CPU_NAME), Pin.OUT)
	pin.value(1 if initial else 0)
	return pin


def read_state():
	try:
		return _state_pin().value()
	except Exception as exc:
		print("state   : unavailable ({})".format(exc))
		return None


def set_key(enabled):
	try:
		pin = _key_pin(initial=enabled)
	except Exception as exc:
		print("key     : unavailable ({})".format(exc))
		return None

	value = 1 if enabled else 0
	pin.value(value)
	print("key     : Pin.cpu.{}={}".format(KEY_CPU_NAME, value))
	return value


def open_uart(baudrate, uart_id=UART_ID, timeout=60, timeout_char=20):
	return UART(uart_id, baudrate, bits=8, parity=None, stop=1, timeout=timeout, timeout_char=timeout_char)


def _flush_rx(uart, quiet_ms=120, poll_ms=20):
	last_data = pyb.millis()
	while pyb.elapsed_millis(last_data) < quiet_ms:
		count = uart.any()
		data = uart.read(count) if count else None
		if data:
			last_data = pyb.millis()
		else:
			pyb.delay(poll_ms)


def _print_rx(data, packet_index):
	print("rx#{:02d}   : {!r}".format(packet_index, data))
	try:
		text = data.decode("utf-8")
	except Exception:
		return
	print("rxtext  : {!r}".format(text))


def send_text(text, baudrate=9600, uart_id=UART_ID, append_newline=True):
	tx_cpu_name, rx_cpu_name = _uart_pins(uart_id)
	uart = open_uart(baudrate, uart_id=uart_id)
	if append_newline and not text.endswith("\r\n"):
		text = text + "\r\n"
	payload = text.encode()
	uart.write(payload)
	print("uart    : UART{} baud={} TX=Pin.cpu.{} RX=Pin.cpu.{}".format(
		uart_id,
		baudrate,
		tx_cpu_name,
		rx_cpu_name,
	))
	print("tx      : {!r}".format(payload))
	return payload


def listen(baudrate=9600, seconds=15, uart_id=UART_ID, send_probe=True, echo_back=False, poll_ms=50):
	tx_cpu_name, rx_cpu_name = _uart_pins(uart_id)
	uart = open_uart(baudrate, uart_id=uart_id)
	print("uart    : UART{} baud={} TX=Pin.cpu.{} RX=Pin.cpu.{}".format(
		uart_id,
		baudrate,
		tx_cpu_name,
		rx_cpu_name,
	))

	state = read_state()
	if state is not None:
		print("state   : Pin.cpu.{}={}".format(STATE_CPU_NAME, state))

	_flush_rx(uart)

	if send_probe:
		probe_line = "STM32 UART{} baud={} test\r\n".format(uart_id, baudrate)
		uart.write(probe_line.encode())
		print("tx      : {!r}".format(probe_line))

	start = pyb.millis()
	last_state = state
	packets = 0

	try:
		while pyb.elapsed_millis(start) < seconds * 1000:
			state = read_state()
			if state is not None and state != last_state:
				print("state   : Pin.cpu.{}={}".format(STATE_CPU_NAME, state))
				last_state = state

			count = uart.any()
			data = uart.read(count) if count else None
			if data:
				packets += 1
				_print_rx(data, packets)
				if echo_back:
					uart.write(b"echo:" + data)

			pyb.delay(poll_ms)
	except KeyboardInterrupt:
		print("listen  : interrupted")

	print("listen  : done, packets={}".format(packets))
	return packets


def scan_common_bauds(seconds_per_baud=4, baudrates=COMMON_BAUDRATES, uart_id=UART_ID, send_probe=True):
	tx_cpu_name, rx_cpu_name = _uart_pins(uart_id)
	print("hc05    : scanning UART{} on Pin.cpu.{} / Pin.cpu.{}".format(
		uart_id,
		tx_cpu_name,
		rx_cpu_name,
	))
	print("hc05    : STATE=Pin.cpu.{} KEY=Pin.cpu.{}".format(STATE_CPU_NAME, KEY_CPU_NAME))
	print("hc05    : send text from phone/PC while the scan is running")

	results = []
	for baudrate in baudrates:
		print("")
		print("scan    : trying baud {}".format(baudrate))
		packets = listen(
			baudrate=baudrate,
			seconds=seconds_per_baud,
			uart_id=uart_id,
			send_probe=send_probe,
		)
		results.append((baudrate, packets, read_state()))

	print("")
	print("summary : baud packets state")
	for baudrate, packets, state in results:
		print("summary : {} {} {}".format(baudrate, packets, state))
	return results


def scan_known_ports(seconds_per_baud=3, baudrates=COMMON_BAUDRATES, uart_ids=(2, 1), send_probe=True):
	all_results = {}
	for uart_id in uart_ids:
		print("")
		print("port    : UART{}".format(uart_id))
		all_results[uart_id] = scan_common_bauds(
			seconds_per_baud=seconds_per_baud,
			baudrates=baudrates,
			uart_id=uart_id,
			send_probe=send_probe,
		)
	return all_results


def main():
	print("hc05    : starting common baud scan")
	print("hc05    : most HC-05 modules use 9600 for data mode and 38400 for AT mode")
	scan_common_bauds()


if __name__ == "__main__":
	main()