# YD STM32F411CEU6 Pin Mapping Notes

Project overview and deployment notes:
- [../README.md](../README.md)

This note records the runtime pin mapping that was verified on the current
MicroPython firmware, plus the matching vendor-package evidence.

## Runtime-Probed Results

Probe script used:
- [yd_pin_probe.py](yd_pin_probe.py)

Observed on the live board:
- `Pin.cpu.B3`
  - Configured as `Pin.IN` with `Pin.PULL_UP`
  - Idle state: `HIGH`
  - Button press: transitions to `LOW`
  - Conclusion: this is the usable board button signal
- `Pin.cpu.A0`
  - Stayed `HIGH` during button presses
  - Conclusion: this is not the active user button on this YD board
- `Pin.cpu.C13`
  - Used by `pyb.LED(1)`
  - Current application uses it as the USB-ready indicator LED
- `Pin.cpu.B4`
  - Read as `LOW` during probing and did not follow button presses
  - Conclusion: not the user button signal

## Vendor Package Correlation

Source:
- [vendor demo main.py](C:/test/STM32-F4_demo/YD-STM32F411CEU6/micropython-TESTDOME/PYBFLASH/main.py)

Vendor demo evidence:
- `PB3` was configured as input with `Pin.PULL_UP` and falling-edge IRQ
- `PB4` was used as the output pin for the onboard LED/NeoPixel logic

This matches the runtime probe above.

## Practical Mapping For The Current Firmware

- User button: `Pin.cpu.B3`
- Button polarity: idle `HIGH`, pressed `LOW`
- Status LED: `pyb.LED(1)` on `PC13`
- RGB/NeoPixel data line: `Pin.cpu.B4`
- USB FS: `PA11` / `PA12` from the board package and current working USB device
  behavior

## Current Hello World Path

The current plan does not require rebuilding firmware.

Board-side Python now uses:
- `Pin.cpu.B3` as the button input
- `pyb.USB_HID()` for keyboard output
- `pyb.LED(1)` as the USB-enumerated indicator
- `machine.bitstream()` on `Pin.cpu.B4` to drive the onboard RGB / WS2812 LED
- `pyb.UART(2)` on `Pin.cpu.A2` / `Pin.cpu.A3` for HC-05 serial input
- `Pin.cpu.A1` as the HC-05 `STATE` input
- a short fixed USB startup delay before arming the input bridge loop

Why the fixed delay is used:
- `USB_VCP().isconnected()` was not a reliable proxy for "HID ready" on this
  board during normal reconnects with no serial client attached.
- A short startup delay allows HID keyboard output to work even when no REPL
  session is open.

RGB status behavior on the current scripts:
- startup sequence on `B4`: red -> blue -> green
- idle/listening state: dim green
- button press confirmation: blue flash before typing, green flash after typing
- HC-05 text confirmation: yellow flash before typing, green flash after typing

Expected behavior after deploying the updated scripts:
- USB enumerates
- LED1 turns on
- the RGB LED on `B4` runs a startup sequence and then stays dim green while
  listening
- pressing the board button types `Hello World!`
- each button press also flashes the RGB LED for visual confirmation
- connecting a phone to HC-05 drives `Pin.cpu.A1` high
- text received over HC-05 at `9600` baud is typed back to the USB host as a
  HID keyboard

## Recommended HC-05 Wiring

Preferred UART on this board:
- `USART2`
- STM32 TX: `PA2`
- STM32 RX: `PA3`

Recommended connections:
- `HC-05 RXD` <- `STM32 PA2` (`USART2_TX`)
- `HC-05 TXD` -> `STM32 PA3` (`USART2_RX`)
- `HC-05 STATE` -> `STM32 PA1` as a digital input
- `HC-05 EN/KEY` -> `STM32 PA0` as a digital output, if you want firmware
  control of AT-mode entry
- `HC-05 GND` -> `STM32 GND`
- `HC-05 VCC` -> module-dependent:
  - typical breakout board: usually `5V` power input is acceptable
  - bare core module: use `3.3V` only

Why this mapping is recommended:
- `PA2/PA3` are already defined as `UART2` in the current board definition.
- They avoid the current USB pins `PA11/PA12`.
- They avoid the verified button on `PB3` and RGB LED data line on `PB4`.
- They avoid `UART1` on `PA9/PA10`, which is a less attractive choice here
  because the board definition currently assigns `UART1` as the UART REPL.
- `PA1/PA0` are adjacent free GPIOs, so they keep HC-05 wiring compact.

Practical note:
- For simple Bluetooth serial use, `STATE` and `EN/KEY` are optional.
- Minimum required wiring is usually just `VCC`, `GND`, `TXD`, and `RXD`.
- `STATE` is only needed if firmware wants to read link status.
- `EN/KEY` is only needed if firmware wants to drive AT-mode entry.