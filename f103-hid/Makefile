# USB HID keyboard for the STM32F103C6 minimal board.
#
#   make          build f103-hid.bin
#   make flash    flash it over the USART1 ISP bootloader (BOOT0=1, BOOT1=0)
#
# libopencm3 must be cloned and built here first:
#   git clone --depth 1 https://github.com/libopencm3/libopencm3
#   make -C libopencm3 TARGETS=stm32/f1

BINARY      = f103-hid
OPENCM3_DIR = libopencm3
TOOLCHAIN   = $(wildcard ../toolchain/*/bin)
PREFIX      = $(if $(TOOLCHAIN),$(TOOLCHAIN)/,)arm-none-eabi-

CC      = $(PREFIX)gcc
LD      = $(PREFIX)gcc
OBJCOPY = $(PREFIX)objcopy
SIZE    = $(PREFIX)size

ARCH_FLAGS = -mthumb -mcpu=cortex-m3 -msoft-float
CFLAGS  = -Os -g -Wall -Wextra -std=c11 -fno-common -ffunction-sections \
          -fdata-sections $(ARCH_FLAGS) -DSTM32F1 -I$(OPENCM3_DIR)/include
LDFLAGS = --static -nostartfiles -T f103c6.ld $(ARCH_FLAGS) \
          -L$(OPENCM3_DIR)/lib -L$(OPENCM3_DIR)/ld \
          -Wl,--gc-sections -Wl,--print-memory-usage
LDLIBS  = -lopencm3_stm32f1 \
          -Wl,--start-group -lc -lgcc -lnosys -Wl,--end-group

SERIAL ?= /dev/ttyUSB0
PYTHON ?= ../.venv/bin/python

all: $(BINARY).bin

$(BINARY).elf: src/main.c f103c6.ld
	$(CC) $(CFLAGS) $(LDFLAGS) src/main.c $(LDLIBS) -o $@
	$(SIZE) $@

$(BINARY).bin: $(BINARY).elf
	$(OBJCOPY) -Obinary $< $@

flash: $(BINARY).bin
	$(PYTHON) -m stm32loader -p $(SERIAL) -f F1 -e -w -v $(BINARY).bin

clean:
	rm -f $(BINARY).elf $(BINARY).bin

.PHONY: all flash clean
