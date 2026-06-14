#!/usr/bin/env bash
#
# Build the YD_STM32F411CEU6 MicroPython firmware on Linux / WSL.
#
# Prerequisites (one-time):
#   - Arm GNU toolchain (arm-none-eabi-gcc) under ./toolchain  (see README "Toolchain")
#   - host gcc, make, python3, git
#
# Usage:
#   ./build_firmware.sh            # build firmware for YD_STM32F411CEU6
#   BOARD=WEACT_F411_BLACKPILL ./build_firmware.sh
#
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FW="$PROJECT_DIR/firmware-src"
BOARD="${BOARD:-YD_STM32F411CEU6}"

# Locate the local Arm toolchain bin dir (any 13.x rel build under ./toolchain).
TC_BIN="$(find "$PROJECT_DIR/toolchain" -maxdepth 2 -type d -name bin 2>/dev/null | head -1 || true)"
if [ -z "$TC_BIN" ] || [ ! -x "$TC_BIN/arm-none-eabi-gcc" ]; then
	echo "ERROR: arm-none-eabi-gcc not found under $PROJECT_DIR/toolchain" >&2
	echo "Download the Arm GNU toolchain (arm-none-eabi) and extract it there." >&2
	echo "See the README 'Toolchain' section for the exact URL." >&2
	exit 1
fi
export PATH="$TC_BIN:$PATH"

if [ ! -d "$FW/ports/stm32" ]; then
	echo "ERROR: $FW is missing. Clone the MicroPython tree there, e.g.:" >&2
	echo "  git clone https://github.com/micropython/micropython firmware-src" >&2
	echo "(firmware-src is gitignored; this repo tracks only the board overlay.)" >&2
	exit 1
fi

# Sync the tracked board overlay into the (gitignored) firmware tree so the build
# always uses the version-controlled board definition.
OVERLAY="$PROJECT_DIR/boards/YD_STM32F411CEU6"
if [ -d "$OVERLAY" ]; then
	echo "== syncing board overlay -> firmware-src"
	mkdir -p "$FW/ports/stm32/boards/YD_STM32F411CEU6"
	cp "$OVERLAY"/* "$FW/ports/stm32/boards/YD_STM32F411CEU6/"
fi

echo "== toolchain: $(arm-none-eabi-gcc --version | head -1)"
echo "== board    : $BOARD"

echo "== building mpy-cross"
make -C "$FW/mpy-cross" -j"$(nproc)"

echo "== fetching port submodules (CMSIS_6, stm32lib, tinyusb, libhydrogen)"
make -C "$FW/ports/stm32" BOARD="$BOARD" submodules

echo "== building firmware"
make -C "$FW/ports/stm32" BOARD="$BOARD" -j"$(nproc)"

BUILD_DIR="$(find "$FW/ports/stm32" -maxdepth 1 -type d -name "build-${BOARD}*" | head -1)"
echo
echo "== build complete. Artifacts in: $BUILD_DIR"
ls -la "$BUILD_DIR"/firmware.{dfu,hex,elf} "$BUILD_DIR"/firmware0.bin "$BUILD_DIR"/firmware1.bin 2>/dev/null || true
