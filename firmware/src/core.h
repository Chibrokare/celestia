/**
 * @file core.h
 * @brief Portable core of the CELESTIA RTC module firmware: serial protocol
 *        version 1 (PROTOCOL.md), DS3231 and AT24C32 access.
 */
#ifndef CELESTIA_CORE_H
#define CELESTIA_CORE_H

#include <stdbool.h>
#include <stdint.h>

#define CORE_PROTOCOL_MAJOR 1
#define CORE_PROTOCOL_MINOR 0
#define CORE_FIRMWARE_VERSION "1.0.1"

#define CORE_FLAG_OSF 1u
#define CORE_FLAG_JUMPER 2u
#define CORE_FLAG_EEPROM 4u
#define CORE_FLAG_RTC_ERROR 8u

/** Longest sentence accepted or produced, terminator included. */
#define CORE_LINE_SIZE 512
/** Largest calibration record stored in the EEPROM. */
#define CORE_RECORD_MAX 192
/** A time setting further ahead than this is refused. */
#define CORE_SET_HORIZON_US 2500000
/** Without an edge for this long, an edge sentence flagged RTC_ERROR is sent. */
#define CORE_EDGE_TIMEOUT_US 1500000

/** Configure the DS3231 (1 Hz square wave, alarms off) and look for the EEPROM. */
void core_init(void);

/**
 * Report one falling edge of the 1 Hz output.
 * @param edge_us hal_time_us() captured by the interrupt handler at the edge.
 */
void core_on_edge(uint64_t edge_us);

/**
 * Handle one line received from the host (without its line terminator).
 * @param line  NUL-terminated sentence.
 * @param rx_us hal_time_us() when the end of the line was read.
 */
void core_on_line(const char *line, uint64_t rx_us);

/** Call regularly: reports a missing 1 Hz signal (DS3231 absent or not wired). */
void core_tick(uint64_t now_us);

/** Seconds since 2000-01-01T00:00:00 of a calendar date (2000 to 2099). */
uint32_t core_seconds_from_calendar(unsigned year, unsigned month, unsigned day, unsigned hour,
                                    unsigned minute, unsigned second);

#endif
