/**
 * @file hal.h
 * @brief Hardware abstraction of the CELESTIA RTC module (D-016, D-022).
 *
 * The core (core.c) is portable C11; everything that touches the hardware goes
 * through these functions. Two implementations: hal_pico.c (Raspberry Pi Pico,
 * Pico SDK) and test/hal_sim.c (simulated DS3231 and EEPROM, for host tests).
 */
#ifndef CELESTIA_HAL_H
#define CELESTIA_HAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/** Length of the unique identifier text, terminator included (16 hex digits). */
#define HAL_UNIQUE_ID_SIZE 17

/** Microseconds since power-up (monotonic, 64 bits). */
uint64_t hal_time_us(void);

/** Busy-wait until hal_time_us() reaches @p target_us. */
void hal_wait_until_us(uint64_t target_us);

/**
 * Write @p write_len bytes to the I2C device @p address, then, if
 * @p read_len is not zero, read @p read_len bytes after a repeated start.
 * @return true if the device acknowledged every byte.
 */
bool hal_i2c_transfer(uint8_t address, const uint8_t *write_data, size_t write_len,
                      uint8_t *read_data, size_t read_len);

/** true while the write-enable jumper is fitted (D-017). */
bool hal_jumper_present(void);

/** Write the unique identifier of the microcontroller as 16 hex digits. */
void hal_unique_id(char text[HAL_UNIQUE_ID_SIZE]);

/** Send @p length bytes to the host (USB-CDC). */
void hal_send(const char *text, size_t length);

#endif
