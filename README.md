# STM32 USB HID — YD STM32F411CEU6

A MicroPython runtime that turns a **YD STM32F411CEU6** ("blackpill"-class) board
into a USB HID keyboard bridge:

- the onboard button (`PB3`) types `Hello World!`
- text received over an **HC-05** Bluetooth module (`UART2`, `PA2/PA3` @ 9600) is
  re-typed to the host as USB HID keystrokes
- a WS2812 RGB LED (`PB4`) gives visual feedback, `LED1` (`PC13`) is the USB-ready
  indicator

There are two layers in this repo:

1. **Runtime (primary):** the Python in [`src/`](src/) runs on a stock
   WeAct-compatible MicroPython image and adapts the YD board's pin differences at
   runtime. This is the day-to-day path.
2. **Custom firmware (optional):** [`firmware-src/`](firmware-src/) is a full
   MicroPython tree with a custom `YD_STM32F411CEU6` board definition that bakes the
   correct pin/clock config into the firmware itself. Building it is supported (see
   below) but **not required** for the runtime to work.

> This project is developed on **Windows + WSL**. The board is exposed to WSL via
> `usbipd`, and all tooling here runs inside WSL/Linux.

---

## Quick start (WSL / Linux)

### 1. Attach the board to WSL

On the **Windows** side (PowerShell, admin), forward the MicroPython USB device into
WSL:

```powershell
usbipd list                              # find the busid of the Pyboard VCP
usbipd attach --wsl --busid <BUSID>
```

In WSL it then appears as `/dev/ttyACM0` (your user must be in the `dialout` group).

```bash
lsusb | grep -i pyboard      # f055:9801 MicroPython Pyboard Virtual Comm Port
ls -l /dev/ttyACM0
```

### 2. Python environment

`mpremote` is installed into a local virtualenv (`.venv`):

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip mpremote
```

Confirm the board responds:

```bash
.venv/bin/mpremote connect /dev/ttyACM0 exec "import sys,os; print(sys.version); print(os.listdir())"
```

### 3. Deploy and test

```bash
./deploy_and_test.sh deploy   # copy src/*.py, set main.py, reset
./deploy_and_test.sh hc05     # 45s HC-05 listen test @ 9600 (send text from phone)
./deploy_and_test.sh repl     # open the REPL
```

---

## Building the custom firmware (optional)

This repo tracks **only the custom board definition** as an overlay under
[`boards/YD_STM32F411CEU6/`](boards/YD_STM32F411CEU6). The full MicroPython tree
(`firmware-src/`, ~1.6 GB, its own git repo) is **not committed** — clone it
separately and `build_firmware.sh` copies the overlay into it before building:

```bash
git clone https://github.com/micropython/micropython firmware-src
./build_firmware.sh
```

The board overlay differs from the upstream `WEACT_F411_BLACKPILL` in:

- **8 MHz** HSE crystal (vs 25 MHz)
- `PB3` user button (`SW`) instead of `PA0`
- `PB4` exposed as RGB / WS2812 data (`NEOPIXEL`)
- `PC13` status LED as `pyb.LED(1)`

### Toolchain (one-time)

The build needs the **Arm GNU `arm-none-eabi` toolchain**. Installed locally under
`./toolchain/` (no root required):

```bash
mkdir -p toolchain && cd toolchain
curl -fLO https://developer.arm.com/-/media/Files/downloads/gnu/13.2.rel1/binrel/arm-gnu-toolchain-13.2.rel1-x86_64-arm-none-eabi.tar.xz
tar -xf arm-gnu-toolchain-13.2.rel1-x86_64-arm-none-eabi.tar.xz
cd ..
```

(Alternatively `sudo apt install gcc-arm-none-eabi`.) You also need host `gcc`,
`make`, `git`, and `python3`.

### Build

```bash
./build_firmware.sh
```

This builds `mpy-cross`, fetches the port submodules (`CMSIS_6`, `stm32lib`,
`tinyusb`, `libhydrogen`), and compiles the firmware. Artifacts land in
`firmware-src/ports/stm32/build-YD_STM32F411CEU6_XTAL_8M/`:

- `firmware.dfu` — for DFU flashing (STM32CubeProgrammer / `dfu-util`)
- `firmware.hex`, `firmware0.bin` + `firmware1.bin`, `firmware.elf`

### Flashing (not yet performed)

Flashing **replaces the working firmware and reformats the internal-flash
filesystem** — back up the board's `.py` files first (see `board-backup/`).

1. Enter the built-in DFU bootloader from the running board:
   ```bash
   .venv/bin/mpremote connect /dev/ttyACM0 exec "import machine; machine.bootloader()"
   ```
   The USB ID switches to `0483:df11` (ST DFU). **Re-attach it in WSL** with
   `usbipd attach` from Windows.
2. Flash with `dfu-util` (`sudo apt install dfu-util`):
   ```bash
   dfu-util -a 0 -D firmware-src/ports/stm32/build-YD_STM32F411CEU6_XTAL_8M/firmware.dfu
   ```
3. After flashing, re-deploy the runtime with `./deploy_and_test.sh deploy`.

---

## Wiring summary

Confirmed active pins:

| Pin     | Function                                    |
| ------- | ------------------------------------------- |
| `PB3`   | user button, active low                     |
| `PB4`   | RGB / WS2812 data                           |
| `PC13`  | LED1 via `pyb.LED(1)` (USB-ready indicator) |
| `PA2`   | HC-05 `RXD` target — `UART2_TX`             |
| `PA3`   | HC-05 `TXD` source — `UART2_RX`             |
| `PA1`   | HC-05 `STATE`                               |
| `PA0`   | optional HC-05 `EN/KEY`                     |
| `PA11/12` | USB FS                                    |

HC-05 wiring: `RXD ← PA2`, `TXD → PA3`, `STATE → PA1`, `EN/KEY → PA0` (when needed),
`GND → GND`, `VCC` per module (usually 5V on breakout boards, 3.3V on bare modules).

Detailed notes: [src/YD_pin_mapping.md](src/YD_pin_mapping.md).

---

## Runtime behavior

After boot (`main.py` → `board_main.py`):

1. prints a startup summary on the REPL (via `board_diag`)
2. waits a short USB startup delay, then turns `LED1` on
3. runs the RGB startup sequence (red → blue → green)
4. enters the combined input loop:
   - button `PB3` → type `Hello World!`
   - HC-05 serial text → type the same text over USB HID

RGB feedback: idle = dim green; button send = blue→green flash;
HC-05 text send = yellow→green flash.

### HC-05 text macros

The HC-05 path is line-buffered: received text is accumulated until a newline,
then the line is checked against a macro table before being typed. A trimmed line
that exactly matches a trigger is expanded; everything else passes through
unchanged. Triggers use a `\` prefix, which is safe because the HID keymap can't
type a backslash, so it never collides with normal text.

Defined in `HC05_EXPANSIONS` in [`src/hid_keyboard_demo.py`](src/hid_keyboard_demo.py):

| Send over Bluetooth | Typed to host |
| ------------------- | ------------- |
| `\ls` + newline     | `ls -al` + Enter |

Add more by extending the dict, e.g. `"\\ll": "ls -alh"`. A partial line with no
trailing newline is still expanded/typed after a short quiet period
(`HC05_LINE_FLUSH_MS`).

> **Testing HID under WSL — important.** While the board is *attached to WSL*
> (`usbipd attach`), WSL owns the USB HID interface, so keystrokes go to the Linux
> USB stack and **never reach Windows**. To test typing into a Windows window,
> leave the board **detached from WSL** (a `mpremote reset` re-enumerates it back to
> Windows) and let `main.py` free-run the bridge. Re-attach to WSL only when you
> want to talk to the board with `mpremote`. To verify the *receive + expansion*
> path while attached to WSL, run the bridge logic with `type_text` stubbed to
> print (it confirms the macro fires without needing HID-to-Windows).

---

## USB mode & maintenance (`boot.py`)

`boot.py` runs before `main.py` and chooses the USB mode:

- **normal boot →** `VCP+HID` (`pyb.usb_mode('VCP+HID', hid=pyb.hid_keyboard)`) —
  this is what makes the board a USB keyboard. Without `boot.py` there is **no HID
  interface** and the bridge can't type.
- **button held at boot →** `VCP+MSC` (mass storage) — a maintenance mode that
  exposes the filesystem as a USB drive so you can edit files without `mpremote`.

> On the current stock (WeAct) firmware `pyb.Switch()` reads `PA0`; on the custom
> YD firmware it reads `PB3` (the real board button). Either way normal boot lands
> in HID mode.

## Source files

`src/` is the source of truth:

| File                    | Role                                                          |
| ----------------------- | ------------------------------------------------------------- |
| `boot.py`               | runs first at boot; sets USB mode (see below)                 |
| `board_main.py`         | startup entry, deployed to the board as `main.py`             |
| `hid_keyboard_demo.py`  | USB HID helpers, button loop, HC-05→HID bridge, RGB feedback  |
| `hc05_uart_test.py`     | standalone HC-05 UART test + baud-scan / listen tool          |
| `board_diag.py`         | board self-test / startup summary helper                      |
| `yd_pin_probe.py`       | original pin-probe helper used to confirm `PB3`               |
| `YD_pin_mapping.md`     | verified pin mapping and wiring notes                         |

Project root:

- `boards/YD_STM32F411CEU6/` — tracked custom board overlay (synced into
  `firmware-src` at build time)
- `build_firmware.sh` — build the custom firmware (Linux/WSL)
- `deploy_and_test.sh` — deploy `src/*.py` and run the HC-05 test
- `board-backup/` — local snapshot of the files on the board (gitignored)

---

## Verified status (2026-06-14, on WSL)

- ✅ Custom `YD_STM32F411CEU6` firmware **compiles cleanly** with the local
  `arm-none-eabi` 13.2 toolchain (`firmware.dfu`/`.hex`/`.bin` produced, board name
  baked in). *(Fixed a bug: the board's `stm32f4xx_hal_conf.h` had its `#include`
  line duplicated on one line.)*
- ✅ Board enumerates as MicroPython VCP at `/dev/ttyACM0` (firmware reports
  `WEACT_F411_BLACKPILL` — the current stock image; the custom build was not flashed).
- ✅ `UART2` (`PA2/PA3`) @ 9600 opens, TX works, STATE pin (`PA1`) reads.
- ✅ **HC-05 receive verified**: text sent from a phone over Bluetooth was received
  and decoded as UTF-8 over `UART2`.
- ℹ️ HC-05 `STATE` on `PA1` read `0` even while data was flowing — verify that the
  module's `STATE` line is actually wired to `PA1`. The RX bridge works regardless.
