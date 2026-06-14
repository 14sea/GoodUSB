MCU_SERIES = f4
CMSIS_MCU = STM32F411xE
AF_FILE = boards/stm32f411_af.csv
LD_FILES = boards/stm32f411.ld boards/common_ifs.ld
TEXT0_ADDR = 0x08000000
TEXT1_ADDR = 0x08020000

MICROPY_VFS_LFS2 = 1

# YD board uses the 8MHz external crystal and internal flash filesystem.
XTAL_FREQ_MHZ ?= 8

BUILD := $(BUILD)_XTAL_$(XTAL_FREQ_MHZ)M

CFLAGS += -DMICROPY_HW_HSE_SPEED_MHZ="($(XTAL_FREQ_MHZ))"