/* STM32F103C6: 32 KiB flash, 10 KiB RAM.
 * The silkscreen claims C8T6 (64K/20K) but the die reports 0x412 / 32 KiB,
 * so the smaller map is the honest one. */
MEMORY
{
	rom (rx)  : ORIGIN = 0x08000000, LENGTH = 32K
	ram (rwx) : ORIGIN = 0x20000000, LENGTH = 10K
}

INCLUDE cortex-m-generic.ld
