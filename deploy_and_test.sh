#!/usr/bin/env bash
#
# Deploy the runtime Python files to the board and (optionally) run the HC-05 test.
# Works against the board's MicroPython VCP at /dev/ttyACM0 (WSL passthrough).
#
# Usage:
#   ./deploy_and_test.sh deploy          # copy src/*.py to the board, set main.py, reset
#   ./deploy_and_test.sh hc05            # run a 45s HC-05 listen test at 9600 baud
#   ./deploy_and_test.sh repl            # open the REPL
#
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-/dev/ttyACM0}"
MP="$PROJECT_DIR/.venv/bin/mpremote"

[ -x "$MP" ] || { echo "ERROR: mpremote not found at $MP (create the .venv first)" >&2; exit 1; }

cmd="${1:-deploy}"
case "$cmd" in
	deploy)
		echo "== deploying src/*.py to $PORT"
		for f in boot.py hid_keyboard_demo.py hc05_uart_test.py board_diag.py; do
			"$MP" connect "$PORT" fs cp "$PROJECT_DIR/src/$f" ":$f"
		done
		# board_main.py is deployed as main.py (boot entry)
		"$MP" connect "$PORT" fs cp "$PROJECT_DIR/src/board_main.py" :main.py
		"$MP" connect "$PORT" reset
		echo "== deployed and reset"
		;;
	hc05)
		echo "== HC-05 listen test (45s @ 9600). Connect phone over Bluetooth and send text."
		"$MP" connect "$PORT" exec "import hc05_uart_test as t; t.listen(baudrate=9600, seconds=45, send_probe=True)"
		;;
	repl)
		"$MP" connect "$PORT" repl
		;;
	*)
		echo "usage: $0 {deploy|hc05|repl}" >&2
		exit 1
		;;
esac
