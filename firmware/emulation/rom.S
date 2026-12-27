/**
 * @file rom.S
 * @brief Minimal stand-in for the RP2040 boot ROM, for the emulated module only
 *        (firmware/emulation/README.md). Written for CELESTIA, MIT licence.
 *
 * The firmware image is started at the beginning of the flash, so nothing here
 * boots anything. The Pico SDK only needs the ROM header (RP2040 datasheet,
 * 2.8.3 "Bootrom contents"), the table lookup helper and a few routines:
 * memory and bit operations, and three flash routines that have nothing to do
 * on an emulated flash. The soft-float tables point to a breakpoint: the
 * firmware uses no floating point, and the emulator reports any breakpoint as
 * a failure.
 */
    .syntax unified
    .cpu cortex-m0plus
    .thumb
    .section .text
    .global _start
_start:
    .word 0x20041f00            /* initial stack pointer (unused) */
    .word trap + 1              /* reset */
    .word trap + 1              /* NMI */
    .word trap + 1              /* HardFault */
    .byte 'M', 'u', 0x01        /* magic */
    .byte 3                     /* ROM version: 3, as on the RP2040-B2 */
    .short function_table
    .short data_table
    .short table_lookup + 1
    .short 0

    .macro entry first, second, value
    .byte \first, \second
    .short \value
    .endm

    .balign 2
function_table:
    entry 'M', 'C', copy + 1          /* memcpy */
    entry 'C', '4', copy + 1          /* memcpy44 */
    entry 'M', 'S', fill + 1          /* memset */
    entry 'S', '4', fill + 1          /* memset4 */
    entry 'P', '3', popcount32 + 1
    entry 'L', '3', clz32 + 1
    entry 'T', '3', ctz32 + 1
    entry 'R', '3', reverse32 + 1
    entry 'I', 'F', nothing + 1       /* connect_internal_flash */
    entry 'E', 'X', nothing + 1       /* flash_exit_xip */
    entry 'F', 'C', nothing + 1       /* flash_flush_cache */
    .short 0
data_table:
    entry 'S', 'F', float_table
    entry 'S', 'D', float_table
    .short 0

    /* void *table_lookup(uint16_t *table, uint32_t code): 0 when the code is absent. */
    .thumb_func
table_lookup:
1:  ldrh r2, [r0]
    cmp r2, #0
    beq 2f
    ldrh r3, [r0, #2]
    adds r0, #4
    cmp r2, r1
    bne 1b
    movs r0, r3
    bx lr
2:  movs r0, #0
    bx lr

    /* void *copy(void *destination, const void *source, uint32_t length) */
    .thumb_func
copy:
    mov ip, r0
    cmp r2, #0
    beq 2f
1:  ldrb r3, [r1]
    strb r3, [r0]
    adds r0, #1
    adds r1, #1
    subs r2, #1
    bne 1b
2:  mov r0, ip
    bx lr

    /* void *fill(void *destination, uint8_t value, uint32_t length) */
    .thumb_func
fill:
    mov ip, r0
    cmp r2, #0
    beq 2f
1:  strb r1, [r0]
    adds r0, #1
    subs r2, #1
    bne 1b
2:  mov r0, ip
    bx lr

    .thumb_func
popcount32:
    movs r1, #0
1:  cmp r0, #0
    beq 2f
    lsrs r0, r0, #1
    bcc 1b
    adds r1, #1
    b 1b
2:  movs r0, r1
    bx lr

    .thumb_func
clz32:
    movs r1, #32
    cmp r0, #0
    beq 2f
    movs r1, #0
1:  cmp r0, #0
    bmi 2f
    lsls r0, r0, #1
    adds r1, #1
    b 1b
2:  movs r0, r1
    bx lr

    .thumb_func
ctz32:
    movs r1, #32
    cmp r0, #0
    beq 2f
    movs r1, #0
1:  lsrs r0, r0, #1
    bcs 2f
    adds r1, #1
    b 1b
2:  movs r0, r1
    bx lr

    .thumb_func
reverse32:
    movs r1, #0
    movs r2, #32
1:  lsrs r0, r0, #1
    adcs r1, r1
    subs r2, #1
    bne 1b
    movs r0, r1
    bx lr

    .thumb_func
nothing:
    bx lr

    .thumb_func
trap:
    bkpt #0x5f
    b trap

    /* Soft-float tables (32 entries; their length in words sits two bytes before). */
    .balign 4
    .byte 0, 0, 32, 0
float_table:
    .rept 32
    .word trap + 1
    .endr
