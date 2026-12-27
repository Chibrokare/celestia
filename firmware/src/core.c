/**
 * @file core.c
 * @brief Portable core of the CELESTIA RTC module firmware (PROTOCOL.md, version 1).
 *
 * No dynamic allocation, no global state outside this file, nothing here runs
 * in interrupt context: the interrupt handler only captures a timestamp
 * (hal_pico.c) and the main loop hands it to core_on_edge().
 *
 * Write protection (D-017): the commands that write the time (T), the aging
 * register (A) and the EEPROM record (W) are refused unless the jumper is
 * fitted when the command is executed. Nothing else writes to the DS3231 time
 * or to the EEPROM, and no command bypasses this check.
 */
#include "core.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hal.h"

#define DS3231_ADDRESS 0x68
#define DS3231_REG_TIME 0x00
#define DS3231_REG_GENERATION 0x07 /* Alarm 1 seconds and minutes: battery-backed, alarms off. */
#define DS3231_REG_CONTROL 0x0E
#define DS3231_REG_STATUS 0x0F
#define DS3231_REG_AGING 0x10
#define DS3231_STATUS_OSF 0x80
/** Time from the start of the I2C write to the acknowledge of the seconds byte (400 kHz). */
#define DS3231_SET_LEAD_US 70

#define EEPROM_FIRST_ADDRESS 0x50
#define EEPROM_LAST_ADDRESS 0x57
#define EEPROM_PAGE 32
#define EEPROM_WRITE_CYCLE_US 10000
#define EEPROM_MAGIC_0 'C'
#define EEPROM_MAGIC_1 'L'
#define EEPROM_HEADER 3 /* magic (2 bytes) + length (1 byte) */

#define SECONDS_PER_DAY 86400u
#define MAX_FIELDS 6
#define RTC_SECONDS_END 3155760000u /* 2100-01-01: the DS3231 calendar ends in 2099 */

static uint8_t eeprom_address;
static uint32_t edge_sequence;
static uint64_t last_edge_us;
/** Edges captured before this instant belong to the time that was replaced: not reported. */
static uint64_t edges_valid_from_us;

static unsigned from_bcd(uint8_t value) {
    return (unsigned)(value >> 4) * 10u + (value & 0x0Fu);
}

static uint8_t to_bcd(unsigned value) {
    return (uint8_t)(((value / 10u) << 4) | (value % 10u));
}

/* Days since 2000-01-01 of a date of the proleptic Gregorian calendar (Hinnant). */
static uint32_t days_from_calendar(unsigned year, unsigned month, unsigned day) {
    unsigned y = month <= 2 ? year - 1 : year;
    unsigned era = y / 400;
    unsigned yoe = y - era * 400;
    unsigned doy = (153 * (month > 2 ? month - 3 : month + 9) + 2) / 5 + day - 1;
    unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097u + doe - 730425u; /* 730425: days from 0000-03-01 to 2000-01-01 */
}

uint32_t core_seconds_from_calendar(unsigned year, unsigned month, unsigned day, unsigned hour,
                                    unsigned minute, unsigned second) {
    return days_from_calendar(year, month, day) * SECONDS_PER_DAY + hour * 3600u + minute * 60u +
           second;
}

/* Inverse of days_from_calendar (Hinnant). */
static void calendar_from_days(uint32_t days, unsigned *year, unsigned *month, unsigned *day) {
    uint32_t z = days + 730425u;
    uint32_t era = z / 146097u;
    uint32_t doe = z - era * 146097u;
    uint32_t yoe = (doe - doe / 1460u + doe / 36524u - doe / 146096u) / 365u;
    uint32_t doy = doe - (365u * yoe + yoe / 4u - yoe / 100u);
    uint32_t mp = (5u * doy + 2u) / 153u;
    *day = (unsigned)(doy - (153u * mp + 2u) / 5u + 1u);
    *month = (unsigned)(mp < 10u ? mp + 3u : mp - 9u);
    *year = (unsigned)(yoe + era * 400u + (*month <= 2 ? 1u : 0u));
}

static bool rtc_read(uint8_t reg, uint8_t *data, size_t length) {
    return hal_i2c_transfer(DS3231_ADDRESS, &reg, 1, data, length);
}

static bool rtc_write(uint8_t reg, const uint8_t *data, size_t length) {
    uint8_t buffer[9];
    if (length > sizeof buffer - 1) {
        return false;
    }
    buffer[0] = reg;
    memcpy(buffer + 1, data, length);
    return hal_i2c_transfer(DS3231_ADDRESS, buffer, length + 1, NULL, 0);
}

static unsigned current_flags(bool rtc_ok, uint8_t status) {
    unsigned flags = 0;
    if (!rtc_ok) {
        flags |= CORE_FLAG_RTC_ERROR;
    } else if (status & DS3231_STATUS_OSF) {
        flags |= CORE_FLAG_OSF;
    }
    if (hal_jumper_present()) {
        flags |= CORE_FLAG_JUMPER;
    }
    if (eeprom_address != 0) {
        flags |= CORE_FLAG_EEPROM;
    }
    return flags;
}

static unsigned read_generation(void) {
    uint8_t raw[2];
    if (!rtc_read(DS3231_REG_GENERATION, raw, sizeof raw)) {
        return 0;
    }
    return (unsigned)raw[0] | ((unsigned)raw[1] << 8);
}

/* Frame "CL..." as "$CL...*hh\r\n" and send it. */
static void send_sentence(const char *format, ...) {
    char line[CORE_LINE_SIZE];
    va_list arguments;
    va_start(arguments, format);
    int length = vsnprintf(line + 1, sizeof line - 6, format, arguments);
    va_end(arguments);
    if (length < 0 || (size_t)length >= sizeof line - 6) {
        return;
    }
    uint8_t checksum = 0;
    for (int i = 1; i <= length; i++) {
        checksum ^= (uint8_t)line[i];
    }
    line[0] = '$';
    int tail = snprintf(line + 1 + length, 6, "*%02X\r\n", checksum);
    hal_send(line, (size_t)(1 + length + tail));
}

void core_init(void) {
    const uint8_t control = 0x00; /* oscillator on, 1 Hz square wave, alarms off */
    rtc_write(DS3231_REG_CONTROL, &control, 1);
    eeprom_address = 0;
    for (uint8_t address = EEPROM_LAST_ADDRESS; address >= EEPROM_FIRST_ADDRESS; address--) {
        const uint8_t pointer[2] = {0, 0};
        uint8_t byte;
        if (hal_i2c_transfer(address, pointer, sizeof pointer, &byte, 1)) {
            eeprom_address = address;
            break;
        }
    }
    edge_sequence = 0;
    last_edge_us = hal_time_us();
    edges_valid_from_us = 0;
}

void core_on_edge(uint64_t edge_us) {
    uint8_t r[0x13];
    if (edge_us < edges_valid_from_us) {
        /* Captured while a time setting was waiting for its instant: the time read now
         * would not be the one of this edge. */
        return;
    }
    bool ok = rtc_read(DS3231_REG_TIME, r, sizeof r);
    uint32_t rtc_s = 0;
    int temperature = 0;
    if (ok) {
        unsigned year = 2000u + from_bcd(r[6]);
        rtc_s = core_seconds_from_calendar(year, from_bcd(r[5] & 0x1F), from_bcd(r[4] & 0x3F),
                                           from_bcd(r[2] & 0x3F), from_bcd(r[1] & 0x7F),
                                           from_bcd(r[0] & 0x7F));
        /* Signed integer part, two fractional bits of 0.25 degree. */
        temperature = (int8_t)r[0x11] * 100 + (r[0x12] >> 6) * 25;
    }
    edge_sequence++;
    last_edge_us = edge_us;
    send_sentence("CLE,%lu,%lu,%llu,%d,%u", (unsigned long)edge_sequence, (unsigned long)rtc_s,
                  (unsigned long long)edge_us, temperature,
                  current_flags(ok, ok ? r[DS3231_REG_STATUS] : 0));
}

void core_tick(uint64_t now_us) {
    if (now_us - last_edge_us < CORE_EDGE_TIMEOUT_US) {
        return;
    }
    last_edge_us = now_us;
    edge_sequence++;
    send_sentence("CLE,%lu,0,%llu,0,%u", (unsigned long)edge_sequence, (unsigned long long)now_us,
                  current_flags(false, 0));
}

static void acknowledge(char command, const char *token, const char *status) {
    send_sentence("CLA,%c,%s,%s", command, token, status);
}

static bool parse_integer(const char *text, int64_t *value) {
    char *end;
    if (*text == '\0') {
        return false;
    }
    long long parsed = strtoll(text, &end, 10);
    if (*end != '\0') {
        return false;
    }
    *value = parsed;
    return true;
}

static void command_hello(void) {
    char id[HAL_UNIQUE_ID_SIZE];
    uint8_t status = 0;
    bool ok = rtc_read(DS3231_REG_STATUS, &status, 1);
    hal_unique_id(id);
    send_sentence("CLH,%d,%d,%s,%s,%u,%u", CORE_PROTOCOL_MAJOR, CORE_PROTOCOL_MINOR,
                  CORE_FIRMWARE_VERSION, id, current_flags(ok, status), read_generation());
}

static void command_set_time(const char *token, const char *seconds_text, const char *at_text) {
    int64_t rtc_s, at_us;
    if (!parse_integer(seconds_text, &rtc_s) || !parse_integer(at_text, &at_us) || rtc_s < 0 ||
        rtc_s >= (int64_t)RTC_SECONDS_END) {
        acknowledge('T', token, "BADARG");
        return;
    }
    int64_t ahead = at_us - (int64_t)hal_time_us();
    if (ahead <= DS3231_SET_LEAD_US || ahead > CORE_SET_HORIZON_US) {
        acknowledge('T', token, "BADARG");
        return;
    }
    unsigned year, month, day;
    uint32_t days = (uint32_t)rtc_s / SECONDS_PER_DAY;
    uint32_t in_day = (uint32_t)rtc_s % SECONDS_PER_DAY;
    calendar_from_days(days, &year, &month, &day);
    const uint8_t time[7] = {
        to_bcd(in_day % 60u),          to_bcd(in_day / 60u % 60u), to_bcd(in_day / 3600u),
        (uint8_t)((days + 6u) % 7u + 1u), /* 2000-01-01 was a Saturday: day 7 */
        to_bcd(day),                   to_bcd(month),              to_bcd(year - 2000u),
    };
    /* The second restarts at the acknowledge of the seconds byte (data sheet). */
    hal_wait_until_us((uint64_t)at_us - DS3231_SET_LEAD_US);
    if (!rtc_write(DS3231_REG_TIME, time, sizeof time)) {
        acknowledge('T', token, "I2C");
        return;
    }
    /* The countdown chain restarted at at_us: earlier edges are void, and the first edge of
     * the new time is due one second later, whenever the last edge of the old time was. */
    edges_valid_from_us = (uint64_t)at_us;
    last_edge_us = (uint64_t)at_us;
    const uint8_t status = 0x00; /* clears OSF, 32 kHz output off */
    unsigned generation = (read_generation() + 1u) & 0xFFFFu;
    const uint8_t raw[2] = {(uint8_t)(generation & 0xFFu), (uint8_t)(generation >> 8)};
    if (!rtc_write(DS3231_REG_STATUS, &status, 1) ||
        !rtc_write(DS3231_REG_GENERATION, raw, sizeof raw)) {
        acknowledge('T', token, "I2C");
        return;
    }
    send_sentence("CLA,T,%s,OK,%u", token, generation);
}

static void command_read_aging(const char *token) {
    uint8_t aging;
    if (!rtc_read(DS3231_REG_AGING, &aging, 1)) {
        acknowledge('G', token, "I2C");
        return;
    }
    send_sentence("CLA,G,%s,OK,%d", token, (int8_t)aging);
}

static void command_write_aging(const char *token, const char *text) {
    int64_t value;
    if (!parse_integer(text, &value) || value < -128 || value > 127) {
        acknowledge('A', token, "BADARG");
        return;
    }
    const uint8_t aging = (uint8_t)(int8_t)value;
    if (!rtc_write(DS3231_REG_AGING, &aging, 1)) {
        acknowledge('A', token, "I2C");
        return;
    }
    send_sentence("CLA,A,%s,OK,%d", token, (int8_t)aging);
}

static bool eeprom_read(uint16_t offset, uint8_t *data, size_t length) {
    const uint8_t pointer[2] = {(uint8_t)(offset >> 8), (uint8_t)(offset & 0xFFu)};
    return hal_i2c_transfer(eeprom_address, pointer, sizeof pointer, data, length);
}

static bool eeprom_write(uint16_t offset, const uint8_t *data, size_t length) {
    while (length > 0) {
        size_t chunk = EEPROM_PAGE - offset % EEPROM_PAGE;
        if (chunk > length) {
            chunk = length;
        }
        uint8_t buffer[2 + EEPROM_PAGE];
        buffer[0] = (uint8_t)(offset >> 8);
        buffer[1] = (uint8_t)(offset & 0xFFu);
        memcpy(buffer + 2, data, chunk);
        if (!hal_i2c_transfer(eeprom_address, buffer, 2 + chunk, NULL, 0)) {
            return false;
        }
        hal_wait_until_us(hal_time_us() + EEPROM_WRITE_CYCLE_US);
        offset = (uint16_t)(offset + chunk);
        data += chunk;
        length -= chunk;
    }
    return true;
}

static void command_read_record(const char *token) {
    static const char digits[] = "0123456789ABCDEF";
    uint8_t stored[EEPROM_HEADER + CORE_RECORD_MAX];
    char hex[2 * CORE_RECORD_MAX + 1];
    if (eeprom_address == 0) {
        acknowledge('R', token, "NOEEPROM");
        return;
    }
    if (!eeprom_read(0, stored, sizeof stored)) {
        acknowledge('R', token, "I2C");
        return;
    }
    size_t length = stored[2];
    if (stored[0] != EEPROM_MAGIC_0 || stored[1] != EEPROM_MAGIC_1 || length == 0 ||
        length > CORE_RECORD_MAX) {
        acknowledge('R', token, "EMPTY");
        return;
    }
    for (size_t i = 0; i < length; i++) {
        hex[2 * i] = digits[stored[EEPROM_HEADER + i] >> 4];
        hex[2 * i + 1] = digits[stored[EEPROM_HEADER + i] & 0x0Fu];
    }
    hex[2 * length] = '\0';
    send_sentence("CLA,R,%s,OK,%s", token, hex);
}

static int hex_value(char digit) {
    if (digit >= '0' && digit <= '9') {
        return digit - '0';
    }
    if (digit >= 'A' && digit <= 'F') {
        return digit - 'A' + 10;
    }
    if (digit >= 'a' && digit <= 'f') {
        return digit - 'a' + 10;
    }
    return -1;
}

static void command_write_record(const char *token, const char *hex) {
    uint8_t stored[EEPROM_HEADER + CORE_RECORD_MAX];
    size_t digits = strlen(hex);
    if (eeprom_address == 0) {
        acknowledge('W', token, "NOEEPROM");
        return;
    }
    if (digits == 0 || digits % 2 != 0 || digits / 2 > CORE_RECORD_MAX) {
        acknowledge('W', token, "BADARG");
        return;
    }
    for (size_t i = 0; i < digits / 2; i++) {
        int high = hex_value(hex[2 * i]);
        int low = hex_value(hex[2 * i + 1]);
        if (high < 0 || low < 0) {
            acknowledge('W', token, "BADARG");
            return;
        }
        stored[EEPROM_HEADER + i] = (uint8_t)(high << 4 | low);
    }
    stored[0] = EEPROM_MAGIC_0;
    stored[1] = EEPROM_MAGIC_1;
    stored[2] = (uint8_t)(digits / 2);
    acknowledge('W', token, eeprom_write(0, stored, EEPROM_HEADER + digits / 2) ? "OK" : "I2C");
}

/* Check the frame "$...*hh", copy the body and split it at the commas. */
static int split_sentence(const char *line, char *body, size_t size, char *fields[MAX_FIELDS]) {
    size_t length = strlen(line);
    while (length > 0 && (line[length - 1] == '\r' || line[length - 1] == ' ')) {
        length--;
    }
    if (length < 7 || length - 4 >= size || line[0] != '$' || line[length - 3] != '*') {
        return 0;
    }
    int high = hex_value(line[length - 2]);
    int low = hex_value(line[length - 1]);
    uint8_t checksum = 0;
    for (size_t i = 1; i < length - 3; i++) {
        checksum ^= (uint8_t)line[i];
    }
    if (high < 0 || low < 0 || checksum != (uint8_t)(high << 4 | low)) {
        return 0;
    }
    memcpy(body, line + 1, length - 4);
    body[length - 4] = '\0';
    int count = 0;
    char *cursor = body;
    while (count < MAX_FIELDS) {
        fields[count++] = cursor;
        cursor = strchr(cursor, ',');
        if (cursor == NULL) {
            return count;
        }
        *cursor++ = '\0';
    }
    return 0; /* too many fields */
}

void core_on_line(const char *line, uint64_t rx_us) {
    char body[CORE_LINE_SIZE];
    char *field[MAX_FIELDS];
    int count = split_sentence(line, body, sizeof body, field);
    if (count < 2 || strcmp(field[0], "CLQ") != 0 || strlen(field[1]) != 1) {
        return;
    }
    char command = field[1][0];
    if (command == 'H' && count == 2) {
        command_hello();
        return;
    }
    if (count < 3 || field[2][0] == '\0' || strlen(field[2]) > 20) {
        return;
    }
    const char *token = field[2];
    if (command == 'P' && count == 3) {
        send_sentence("CLP,%s,%llu,%llu", token, (unsigned long long)rx_us,
                      (unsigned long long)hal_time_us());
    } else if (command == 'G' && count == 3) {
        command_read_aging(token);
    } else if (command == 'R' && count == 3) {
        command_read_record(token);
    } else if (command == 'T' || command == 'A' || command == 'W') {
        /* D-017: every write needs the jumper, checked here and nowhere bypassed. */
        if (!hal_jumper_present()) {
            acknowledge(command, token, "NOJUMPER");
        } else if (command == 'T' && count == 5) {
            command_set_time(token, field[3], field[4]);
        } else if (command == 'A' && count == 4) {
            command_write_aging(token, field[3]);
        } else if (command == 'W' && count == 4) {
            command_write_record(token, field[3]);
        } else {
            acknowledge(command, token, "BADARG");
        }
    }
}
