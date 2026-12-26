/**
 * @file hal_sim.c
 * @brief Simulated hardware (see hal_sim.h). The DS3231 model follows the data
 *        sheet: BCD time registers, the second restarts when the seconds
 *        register is written, the registers 0x07 to 0x12 are plain bytes.
 */
#include "hal_sim.h"

#include <string.h>

#include "core.h"
#include "hal.h"

uint64_t sim_time_us;
bool sim_jumper;
bool sim_rtc_present;
bool sim_eeprom_present;
uint8_t sim_register[0x13];
uint8_t sim_eeprom[4096];
char sim_output[SIM_OUTPUT_SIZE];
size_t sim_output_length;

static uint32_t rtc_base_s;
static uint64_t rtc_base_us;
static uint8_t rtc_pointer;
static uint16_t eeprom_pointer;

static uint8_t bcd(unsigned value) {
    return (uint8_t)(((value / 10u) << 4) | (value % 10u));
}

static unsigned unbcd(uint8_t value) {
    return (unsigned)(value >> 4) * 10u + (value & 0x0Fu);
}

void sim_clear_output(void) {
    sim_output_length = 0;
    sim_output[0] = '\0';
}

void sim_set_rtc(uint32_t rtc_s) {
    rtc_base_s = rtc_s;
    rtc_base_us = sim_time_us;
}

uint32_t sim_rtc_seconds(void) {
    return rtc_base_s + (uint32_t)((sim_time_us - rtc_base_us) / 1000000u);
}

void sim_reset(void) {
    sim_time_us = 0;
    sim_jumper = false;
    sim_rtc_present = true;
    sim_eeprom_present = true;
    memset(sim_register, 0, sizeof sim_register);
    sim_register[0x0E] = 0x1C; /* power-on control register (data sheet) */
    sim_register[0x0F] = 0x88; /* power-on status: OSF and EN32kHz set */
    sim_register[0x11] = 0x1B; /* 27.25 degrees */
    sim_register[0x12] = 0x40;
    memset(sim_eeprom, 0xFF, sizeof sim_eeprom);
    rtc_pointer = 0;
    eeprom_pointer = 0;
    sim_set_rtc(0);
    sim_clear_output();
}

/* Independent calendar conversion (day counting loop), to cross-check the core. */
static bool leap(unsigned year) {
    return (year % 4 == 0 && year % 100 != 0) || year % 400 == 0;
}

static void load_time_registers(void) {
    static const unsigned month_days[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    uint32_t seconds = sim_rtc_seconds();
    uint32_t days = seconds / 86400u;
    uint32_t in_day = seconds % 86400u;
    unsigned weekday = (unsigned)((days + 6u) % 7u + 1u);
    unsigned year = 2000;
    while (days >= (leap(year) ? 366u : 365u)) {
        days -= leap(year) ? 366u : 365u;
        year++;
    }
    unsigned month = 0;
    for (;;) {
        unsigned length = month_days[month] + (month == 1 && leap(year) ? 1u : 0u);
        if (days < length) {
            break;
        }
        days -= length;
        month++;
    }
    sim_register[0] = bcd(in_day % 60u);
    sim_register[1] = bcd(in_day / 60u % 60u);
    sim_register[2] = bcd(in_day / 3600u);
    sim_register[3] = (uint8_t)weekday;
    sim_register[4] = bcd((unsigned)days + 1u);
    sim_register[5] = bcd(month + 1u);
    sim_register[6] = bcd(year - 2000u);
}

static void store_time_registers(void) {
    uint32_t seconds =
        core_seconds_from_calendar(2000u + unbcd(sim_register[6]), unbcd(sim_register[5] & 0x1F),
                                   unbcd(sim_register[4] & 0x3F), unbcd(sim_register[2] & 0x3F),
                                   unbcd(sim_register[1] & 0x7F), unbcd(sim_register[0] & 0x7F));
    sim_set_rtc(seconds);
}

uint64_t hal_time_us(void) {
    return sim_time_us;
}

void hal_wait_until_us(uint64_t target_us) {
    if (target_us > sim_time_us) {
        sim_time_us = target_us;
    }
}

static bool rtc_transfer(const uint8_t *write_data, size_t write_len, uint8_t *read_data,
                         size_t read_len) {
    if (!sim_rtc_present) {
        return false;
    }
    if (write_len > 0) {
        rtc_pointer = write_data[0];
        bool time_written = false;
        for (size_t i = 1; i < write_len; i++) {
            if (rtc_pointer < sizeof sim_register) {
                if (rtc_pointer == 0 && write_len - i < 7) {
                    load_time_registers(); /* partial write: keep the other fields */
                }
                sim_register[rtc_pointer] = write_data[i];
                time_written = time_written || rtc_pointer <= 6;
            }
            rtc_pointer++;
        }
        if (time_written) {
            /* The second restarts at the write; the bus takes 70 us at 400 kHz. */
            sim_time_us += 70;
            store_time_registers();
        }
    }
    if (read_len > 0) {
        load_time_registers();
        for (size_t i = 0; i < read_len; i++) {
            read_data[i] = rtc_pointer < sizeof sim_register ? sim_register[rtc_pointer] : 0xFF;
            rtc_pointer++;
        }
    }
    return true;
}

static bool eeprom_transfer(const uint8_t *write_data, size_t write_len, uint8_t *read_data,
                            size_t read_len) {
    if (!sim_eeprom_present || write_len < 2) {
        return false;
    }
    eeprom_pointer = (uint16_t)((write_data[0] << 8 | write_data[1]) % sizeof sim_eeprom);
    /* A page write wraps inside its 32-byte page (data sheet). */
    uint16_t page = (uint16_t)(eeprom_pointer & ~31u);
    for (size_t i = 2; i < write_len; i++) {
        sim_eeprom[page + (eeprom_pointer + (i - 2)) % 32u] = write_data[i];
    }
    for (size_t i = 0; i < read_len; i++) {
        read_data[i] = sim_eeprom[(eeprom_pointer + i) % sizeof sim_eeprom];
    }
    return true;
}

bool hal_i2c_transfer(uint8_t address, const uint8_t *write_data, size_t write_len,
                      uint8_t *read_data, size_t read_len) {
    if (address == 0x68) {
        return rtc_transfer(write_data, write_len, read_data, read_len);
    }
    if (address == 0x57) {
        return eeprom_transfer(write_data, write_len, read_data, read_len);
    }
    return false;
}

bool hal_jumper_present(void) {
    return sim_jumper;
}

void hal_unique_id(char text[HAL_UNIQUE_ID_SIZE]) {
    memcpy(text, "E661A4D1234567AB", HAL_UNIQUE_ID_SIZE);
}

void hal_send(const char *text, size_t length) {
    if (sim_output_length + length < SIM_OUTPUT_SIZE) {
        memcpy(sim_output + sim_output_length, text, length);
        sim_output_length += length;
        sim_output[sim_output_length] = '\0';
    }
}
