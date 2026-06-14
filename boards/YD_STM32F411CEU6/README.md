# YD_STM32F411CEU6

This board definition adapts the current STM32F411CEU6 YD board package to a
MicroPython board configuration that matches the hardware evidence found in the
vendor materials and on-device testing.

Confirmed board-specific points:

- HSE crystal: 8MHz
- User button: PB3, pulled up, active low
- Status LED: PC13, active low, exposed as `pyb.LED(1)`
- Onboard RGB LED data: PB4
- USB FS device path: working with the current MicroPython F411 port

Why this board exists:

- The upstream `WEACT_F411_BLACKPILL` build exposes `SW` on PA0.
- The YD vendor demo instead uses PB3 as the button input and PB4 as RGB LED
  data output.
- The current generic WeAct firmware therefore misrepresents the YD board's
  switch and PB4 usage.

Build target:

```bash
make -C ports/stm32 BOARD=YD_STM32F411CEU6
```

From the project root, `../../../../../build_firmware.sh` wraps this (toolchain
setup + `mpy-cross` + submodules + firmware). See the top-level `README.md`.

Status: this definition **compiles cleanly** with the Arm `arm-none-eabi` 13.2
toolchain (verified on WSL, 2026-06-14). It has **not yet been flashed/run** on the
board — the runtime currently uses the stock WeAct image. Once the ARM GNU
toolchain is available the resulting firmware can be flashed via STM32CubeProgrammer
or `dfu-util` in USB DFU mode.