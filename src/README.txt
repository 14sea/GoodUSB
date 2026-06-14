STM32 USB HID Prototype Notes (src/)
====================================

This `src` directory is the source-of-truth for the YD STM32F411CEU6 runtime.
Start with the project-level README for the full WSL/Linux workflow:

- ../README.md

This file focuses on the live source files and what runs on the board.


Current Runtime Summary
-----------------------
The board-side app runs on the stock WeAct-compatible MicroPython image and
adapts the YD board's pin differences in Python (custom firmware is optional).

It currently:
- enumerates as a USB HID-capable device
- uses Pin.cpu.B3 as the board button (active low)
- uses Pin.cpu.B4 as the WS2812 RGB data line
- reads HC-05 on UART2 (PA2/PA3) at 9600
- reads HC-05 STATE on PA1
- types button and Bluetooth input to the host via pyb.USB_HID()

Active runtime behavior:
- button press on B3 -> type "Hello World!"
- text received from HC-05 -> type the same text as USB HID keyboard input


Files In This Directory
-----------------------
- boot.py               runs first at boot; sets USB mode VCP+HID (or VCP+MSC
                        mass-storage maintenance mode if the button is held at
                        boot). Required for the HID keyboard to exist.
- board_main.py         startup entry; deployed to the board as main.py
- hid_keyboard_demo.py  USB HID helpers, button loop, HC-05->HID bridge, RGB
- hc05_uart_test.py     standalone HC-05 test + baud scan / listen helper
- board_diag.py         board self-test and startup summary helper
- yd_pin_probe.py       original probe helper used to confirm B3
- YD_pin_mapping.md     verified live-board mapping and HC-05 wiring notes


Deployment (WSL / Linux)
------------------------
Use mpremote from the project virtualenv against /dev/ttyACM0. The helper
script wraps the common steps:

    ../deploy_and_test.sh deploy   # copy src/*.py, set main.py, reset
    ../deploy_and_test.sh hc05     # 45s HC-05 listen test @ 9600
    ../deploy_and_test.sh repl     # open the REPL

Equivalent raw commands:

    .venv/bin/mpremote connect /dev/ttyACM0 fs cp src/hid_keyboard_demo.py :hid_keyboard_demo.py
    .venv/bin/mpremote connect /dev/ttyACM0 fs cp src/board_main.py :main.py
    .venv/bin/mpremote connect /dev/ttyACM0 reset


Validation Notes
----------------
Known-good results:
- B3 is the usable button input and is active low
- the bridge uses pyb.UART(2) (more reliable here than the machine.UART probe)
- UART2 PA2/PA3 at 9600 is the working HC-05 data path
- phone text sent to HC-05 is received by the STM32 and re-typed as USB HID

Note: HC-05 STATE on PA1 may read 0 even while data flows if the module's STATE
line is not wired to PA1 -- the RX path works regardless.


Optional: Custom Firmware
-------------------------
A custom YD board definition exists under
firmware-src/ports/stm32/boards/YD_STM32F411CEU6 and builds cleanly on WSL via
../build_firmware.sh. It is not required for the runtime above. See ../README.md
"Building the custom firmware" for the toolchain and flashing steps.
