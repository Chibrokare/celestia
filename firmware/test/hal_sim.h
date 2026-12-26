/**
 * @file hal_sim.h
 * @brief Simulated hardware for host tests of the firmware core: DS3231 register
 *        model (data sheet behaviour), AT24C32, jumper, captured output.
 */
#ifndef CELESTIA_HAL_SIM_H
#define CELESTIA_HAL_SIM_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define SIM_OUTPUT_SIZE 8192

extern uint64_t sim_time_us;
extern bool sim_jumper;
extern bool sim_rtc_present;
extern bool sim_eeprom_present;
extern uint8_t sim_register[0x13];
extern uint8_t sim_eeprom[4096];
extern char sim_output[SIM_OUTPUT_SIZE];
extern size_t sim_output_length;

/** Reset every simulated device to power-on state at time zero. */
void sim_reset(void);

/** Set the RTC so that the second @p rtc_s (since 2000) begins now. */
void sim_set_rtc(uint32_t rtc_s);

/** Seconds since 2000 currently held by the simulated RTC. */
uint32_t sim_rtc_seconds(void);

/** Forget the captured output. */
void sim_clear_output(void);

#endif
