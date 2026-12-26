/**
 * @file main.c
 * @brief CELESTIA RTC module on a Raspberry Pi Pico (RP2040) with a DS3231 (D-016, D-022).
 *
 * Wiring (README.md): I2C0 on GP4 (SDA) and GP5 (SCL), 1 Hz square wave of the
 * DS3231 on GP6, write-enable jumper between GP7 and GND.
 *
 * The interrupt handler only stores the counter at the falling edge (it marks
 * the seconds); everything else runs in the main loop.
 */
#include <stdio.h>
#include <string.h>

#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "hardware/sync.h"
#include "pico/stdlib.h"
#include "pico/unique_id.h"

#include "core.h"
#include "hal.h"

#define PIN_SDA 4
#define PIN_SCL 5
#define PIN_SQW 6
#define PIN_JUMPER 7
#define I2C_BAUD_HZ 400000
#define I2C_TIMEOUT_US 20000

static volatile uint64_t edge_us;
static volatile bool edge_pending;

static void on_square_wave(uint gpio, uint32_t events) {
    (void)gpio;
    (void)events;
    edge_us = time_us_64();
    edge_pending = true;
}

uint64_t hal_time_us(void) {
    return time_us_64();
}

void hal_wait_until_us(uint64_t target_us) {
    busy_wait_until(from_us_since_boot(target_us));
}

bool hal_i2c_transfer(uint8_t address, const uint8_t *write_data, size_t write_len,
                      uint8_t *read_data, size_t read_len) {
    int written = i2c_write_timeout_us(i2c0, address, write_data, write_len, read_len != 0,
                                       I2C_TIMEOUT_US);
    if (written != (int)write_len) {
        return false;
    }
    if (read_len == 0) {
        return true;
    }
    return i2c_read_timeout_us(i2c0, address, read_data, read_len, false, I2C_TIMEOUT_US) ==
           (int)read_len;
}

bool hal_jumper_present(void) {
    return !gpio_get(PIN_JUMPER); /* pulled up; the jumper ties it to GND */
}

void hal_unique_id(char text[HAL_UNIQUE_ID_SIZE]) {
    pico_get_unique_board_id_string(text, HAL_UNIQUE_ID_SIZE);
}

void hal_send(const char *text, size_t length) {
    stdio_put_string(text, (int)length, false, false);
    stdio_flush();
}

int main(void) {
    static char line[CORE_LINE_SIZE];
    size_t length = 0;
    bool overflow = false;

    stdio_init_all();
    i2c_init(i2c0, I2C_BAUD_HZ);
    gpio_set_function(PIN_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_SCL, GPIO_FUNC_I2C);
    gpio_pull_up(PIN_SDA);
    gpio_pull_up(PIN_SCL);
    gpio_init(PIN_JUMPER);
    gpio_set_dir(PIN_JUMPER, GPIO_IN);
    gpio_pull_up(PIN_JUMPER);
    gpio_init(PIN_SQW);
    gpio_set_dir(PIN_SQW, GPIO_IN);
    gpio_pull_up(PIN_SQW); /* the DS3231 output is open drain */
    core_init();
    gpio_set_irq_enabled_with_callback(PIN_SQW, GPIO_IRQ_EDGE_FALL, true, on_square_wave);

    for (;;) {
        if (edge_pending) {
            uint32_t state = save_and_disable_interrupts();
            uint64_t captured = edge_us;
            edge_pending = false;
            restore_interrupts(state);
            core_on_edge(captured);
        }
        int character = getchar_timeout_us(0);
        if (character == PICO_ERROR_TIMEOUT) {
            core_tick(time_us_64());
            continue;
        }
        if (character == '\n') {
            if (!overflow) {
                line[length] = '\0';
                core_on_line(line, time_us_64());
            }
            length = 0;
            overflow = false;
        } else if (length < sizeof line - 1) {
            line[length++] = (char)character;
        } else {
            overflow = true; /* line too long: dropped whole */
        }
    }
}
