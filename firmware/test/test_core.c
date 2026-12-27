/**
 * @file test_core.c
 * @brief Host tests of the firmware core against the simulated hardware.
 *
 * Without argument: runs the assertions, prints a summary, exits 0 on success.
 * With "script": executes directives read on standard input and prints what
 * the core sends, so that the host software (Python) can be checked against
 * this very code:
 *   T <us>     set the simulated time        J <0|1>  remove / fit the jumper
 *   S <rtc_s>  set the simulated RTC         O <0|1>  clear / raise OSF
 *   E          one 1 Hz edge now             K        periodic tick
 *   X <0|1>    remove / connect the DS3231   M <0|1>  remove / connect the EEPROM
 *   L <line>   one line from the host        I        core_init()
 *   ?          print "#" (end-of-answer marker)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "core.h"
#include "hal_sim.h"

static int failures;
static int checks;

#define CHECK(condition)                                                                           \
    do {                                                                                           \
        checks++;                                                                                  \
        if (!(condition)) {                                                                        \
            failures++;                                                                            \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);                            \
        }                                                                                          \
    } while (0)

static const char *frame(const char *body) {
    static char line[CORE_LINE_SIZE];
    unsigned checksum = 0;
    for (const char *c = body; *c != '\0'; c++) {
        checksum ^= (unsigned char)*c;
    }
    snprintf(line, sizeof line, "$%s*%02X", body, checksum);
    return line;
}

static void host(const char *body) {
    sim_clear_output();
    core_on_line(frame(body), sim_time_us);
}

static bool sent(const char *body) {
    char expected[CORE_LINE_SIZE + 4];
    snprintf(expected, sizeof expected, "%s\r\n", frame(body));
    return strcmp(sim_output, expected) == 0;
}

static void test_calendar(void) {
    CHECK(core_seconds_from_calendar(2000, 1, 1, 0, 0, 0) == 0);
    CHECK(core_seconds_from_calendar(2000, 3, 1, 0, 0, 0) == 60u * 86400u); /* 2000 is leap */
    CHECK(core_seconds_from_calendar(2026, 12, 26, 12, 0, 6) == 851601606u);
    CHECK(core_seconds_from_calendar(2099, 12, 31, 23, 59, 59) == 3155759999u);
}

static void test_edges_and_hello(void) {
    sim_reset();
    core_init();
    CHECK(sim_register[0x0E] == 0x00); /* 1 Hz square wave, alarms off */
    sim_set_rtc(851601606u);
    sim_time_us = 5000000;
    sim_clear_output();
    core_on_edge(4999000);
    /* Power-on state: OSF raised (1), EEPROM found (4); 27.25 degrees. */
    CHECK(sent("CLE,1,851601611,4999000,2725,5"));
    sim_register[0x11] = 0xFB; /* -5.00 degrees, then +0.75 */
    sim_register[0x12] = 0xC0;
    sim_clear_output();
    core_on_edge(5999000);
    CHECK(sent("CLE,2,851601611,5999000,-425,5"));
    host("CLQ,H");
    CHECK(sent("CLH,1,0,1.0.1,E661A4D1234567AB,5,0"));
    host("CLQ,P,42");
    CHECK(sent("CLP,42,5000000,5000000"));
}

static void test_missing_rtc(void) {
    sim_reset();
    sim_rtc_present = false;
    sim_eeprom_present = false;
    core_init();
    sim_clear_output();
    sim_time_us = 1000000;
    core_tick(sim_time_us);
    CHECK(sim_output_length == 0); /* not yet overdue */
    sim_time_us = 1500000;
    core_tick(sim_time_us);
    CHECK(sent("CLE,1,0,1500000,0,8"));
    sim_clear_output();
    core_on_edge(1600000);
    CHECK(sent("CLE,2,0,1600000,0,8"));
    host("CLQ,G,1");
    CHECK(sent("CLA,G,1,I2C"));
    host("CLQ,R,2");
    CHECK(sent("CLA,R,2,NOEEPROM"));
    sim_jumper = true;
    host("CLQ,W,3,41");
    CHECK(sent("CLA,W,3,NOEEPROM"));
    host("CLQ,A,4,5");
    CHECK(sent("CLA,A,4,I2C"));
    host("CLQ,T,5,851601606,2000000");
    CHECK(sent("CLA,T,5,I2C"));
}

static void test_write_protection(void) {
    sim_reset();
    core_init();
    sim_time_us = 1000000;
    sim_set_rtc(1000);
    /* Without the jumper every write is refused and nothing changes (D-017). */
    host("CLQ,T,1,851601606,1500000");
    CHECK(sent("CLA,T,1,NOJUMPER"));
    host("CLQ,A,2,-10");
    CHECK(sent("CLA,A,2,NOJUMPER"));
    host("CLQ,W,3,434C31");
    CHECK(sent("CLA,W,3,NOJUMPER"));
    CHECK(sim_rtc_seconds() == 1000);
    CHECK(sim_register[0x10] == 0);
    CHECK(sim_eeprom[0] == 0xFF);
    CHECK(sim_register[0x0F] & 0x80);
    host("CLQ,R,4");
    CHECK(sent("CLA,R,4,EMPTY"));
}

static void test_set_time(void) {
    sim_reset();
    core_init();
    sim_jumper = true;
    sim_set_rtc(1000);
    sim_time_us = 1000000;
    host("CLQ,T,7,851601606,1400000");
    CHECK(sent("CLA,T,7,OK,1"));
    /* The second 851601606 began at 1400000 us: the write was issued 70 us earlier. */
    CHECK(sim_time_us == 1400000);
    CHECK(sim_rtc_seconds() == 851601606u);
    CHECK((sim_register[0x0F] & 0x80) == 0); /* OSF cleared */
    CHECK(sim_register[3] == 7);             /* 2026-12-26 is a Saturday */
    /* An edge of the replaced time, captured while the command waited, is not reported: the
     * time read now is not the one of that edge. */
    sim_clear_output();
    core_on_edge(1150000);
    CHECK(sim_output_length == 0);
    /* The first edge of the new time is due at 2400000, however old the last edge of the
     * replaced time: no "missing signal" sentence until 1.5 s after the setting. */
    core_tick(2899999);
    CHECK(sim_output_length == 0);
    sim_time_us = 2400000;
    core_on_edge(2400000);
    CHECK(sent("CLE,1,851601607,2400000,2725,6")); /* jumper (2) + EEPROM (4) */
    host("CLQ,H");
    CHECK(sent("CLH,1,0,1.0.1,E661A4D1234567AB,6,1"));
    /* Each write of the time increments the generation; it wraps at 65536. */
    sim_register[0x07] = 0xFF;
    sim_register[0x08] = 0xFF;
    host("CLQ,T,8,0,2500000");
    CHECK(sent("CLA,T,8,OK,0"));
    CHECK(sim_rtc_seconds() == 0);
    /* Refused: in the past, too close, too far, out of the calendar, not numbers. */
    host("CLQ,T,9,851601606,2500000");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,851601606,2500050");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,851601606,5000001");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,3155760000,2600000");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,-1,2600000");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,x,2600000");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,5,");
    CHECK(sent("CLA,T,9,BADARG"));
    host("CLQ,T,9,5");
    CHECK(sent("CLA,T,9,BADARG"));
    CHECK(sim_rtc_seconds() == 0);
}

static void test_calendar_round_trip(void) {
    /* Every 9973 s plus the ends of the calendar: core conversion vs day-counting model. */
    sim_reset();
    core_init();
    sim_jumper = true;
    char body[80];
    for (uint64_t rtc_s = 0; rtc_s < 3155760000u; rtc_s += 9973u * 311u) {
        sim_time_us += 1000000;
        snprintf(body, sizeof body, "CLQ,T,1,%llu,%llu", (unsigned long long)rtc_s,
                 (unsigned long long)(sim_time_us + 1000));
        host(body);
        if (sim_rtc_seconds() != rtc_s) {
            CHECK(sim_rtc_seconds() == rtc_s);
            break;
        }
    }
    CHECK(checks > 0);
    sim_time_us += 1000000;
    snprintf(body, sizeof body, "CLQ,T,1,3155759999,%llu", (unsigned long long)(sim_time_us + 1000));
    host(body);
    CHECK(sim_rtc_seconds() == 3155759999u);
}

static void test_aging(void) {
    sim_reset();
    core_init();
    sim_jumper = true;
    host("CLQ,A,1,-10");
    CHECK(sent("CLA,A,1,OK,-10"));
    CHECK(sim_register[0x10] == 0xF6);
    host("CLQ,G,2");
    CHECK(sent("CLA,G,2,OK,-10"));
    host("CLQ,A,3,127");
    CHECK(sent("CLA,A,3,OK,127"));
    host("CLQ,A,4,128");
    CHECK(sent("CLA,A,4,BADARG"));
    host("CLQ,A,4,-129");
    CHECK(sent("CLA,A,4,BADARG"));
    host("CLQ,A,4,1.5");
    CHECK(sent("CLA,A,4,BADARG"));
    host("CLQ,A,4");
    CHECK(sent("CLA,A,4,BADARG"));
    CHECK(sim_register[0x10] == 127);
}

static void test_record(void) {
    sim_reset();
    core_init();
    sim_jumper = true;
    /* 40 bytes: crosses a 32-byte EEPROM page with the 3-byte header. */
    const char *hex = "434C313B313739383238363434313B313B303B3835313630313631333235303935303030302C"
                      "3238";
    char body[CORE_LINE_SIZE];
    snprintf(body, sizeof body, "CLQ,W,1,%s", hex);
    host(body);
    CHECK(sent("CLA,W,1,OK"));
    CHECK(sim_eeprom[0] == 'C' && sim_eeprom[1] == 'L' && sim_eeprom[2] == 40);
    CHECK(sim_eeprom[3] == 0x43 && sim_eeprom[42] == 0x38 && sim_eeprom[43] == 0xFF);
    CHECK(sim_time_us == 20000); /* two page writes of 10 ms */
    host("CLQ,R,2");
    snprintf(body, sizeof body, "CLA,R,2,OK,%s", hex);
    CHECK(sent(body));
    sim_jumper = false;
    host("CLQ,R,3"); /* reading needs no jumper */
    snprintf(body, sizeof body, "CLA,R,3,OK,%s", hex);
    CHECK(sent(body));
    sim_jumper = true;
    host("CLQ,W,4,4"); /* odd number of digits */
    CHECK(sent("CLA,W,4,BADARG"));
    host("CLQ,W,4,4G");
    CHECK(sent("CLA,W,4,BADARG"));
    host("CLQ,W,4,");
    CHECK(sent("CLA,W,4,BADARG"));
    /* Largest record: 192 bytes accepted, 193 refused. */
    char big[2 * 193 + 16];
    int offset = snprintf(big, sizeof big, "CLQ,W,5,");
    memset(big + offset, 'a', 2 * 192);
    big[offset + 2 * 192] = '\0';
    host(big);
    CHECK(sent("CLA,W,5,OK"));
    CHECK(sim_eeprom[2] == 192 && sim_eeprom[3 + 191] == 0xAA);
    memset(big + offset, 'A', 2 * 193);
    big[offset + 2 * 193] = '\0';
    host(big);
    CHECK(sent("CLA,W,5,BADARG"));
    sim_eeprom[2] = 0; /* length zero: nothing stored */
    host("CLQ,R,6");
    CHECK(sent("CLA,R,6,EMPTY"));
}

static void test_ignored_lines(void) {
    sim_reset();
    core_init();
    sim_jumper = true;
    /* Badly framed lines. */
    static const char *const raw[] = {
        "",
        "$CLQ,H*00",             /* wrong checksum */
        "$CLQ,H*ZZ",             /* checksum not hexadecimal */
        "CLQ,H*3A",              /* no dollar */
        "$CLQ,H3A",              /* no star */
    };
    for (size_t i = 0; i < sizeof raw / sizeof raw[0]; i++) {
        sim_clear_output();
        core_on_line(raw[i], sim_time_us);
        CHECK(sim_output_length == 0);
    }
    /* Well framed, but not a request this firmware answers. */
    static const char *const bodies[] = {
        "GNRMC,040000.00,A",             /* another protocol */
        "CLQ",                           /* no command */
        "CLQ,HH",                        /* command of two letters */
        "CLQ,P",                         /* token missing */
        "CLQ,P,",                        /* empty token */
        "CLQ,Z,1",                       /* unknown command */
        "CLQ,H,1",                       /* hello takes no argument */
        "CLQ,P,1,2",                     /* ping takes one argument */
        "CLQ,G,1,2",                     /* reading the aging register takes one argument */
        "CLQ,R,1,2",                     /* reading the record takes one argument */
        "CLQ,P,123456789012345678901",   /* token too long */
        "CLQ,T,1,2,3,4,5,6",             /* too many fields */
        "CLE,1,2,3,4,5",                 /* a sentence of the module, not of the host */
    };
    for (size_t i = 0; i < sizeof bodies / sizeof bodies[0]; i++) {
        host(bodies[i]);
        if (sim_output_length != 0) {
            printf("answered to ignored request %zu: %s", i, sim_output);
        }
        CHECK(sim_output_length == 0);
    }
    /* Trailing carriage return and lower-case checksum are accepted. */
    sim_clear_output();
    core_on_line("$CLQ,H*3a\r", sim_time_us);
    CHECK(sim_output_length > 0);
}

static int run_script(void) {
    static char line[CORE_LINE_SIZE + 8];
    sim_reset();
    core_init();
    sim_clear_output();
    while (fgets(line, sizeof line, stdin) != NULL) {
        line[strcspn(line, "\r\n")] = '\0';
        const char *argument = strlen(line) > 2 ? line + 2 : "";
        switch (line[0]) {
        case 'T':
            sim_time_us = strtoull(argument, NULL, 10);
            break;
        case 'S':
            sim_set_rtc((uint32_t)strtoul(argument, NULL, 10));
            break;
        case 'J':
            sim_jumper = argument[0] == '1';
            break;
        case 'O':
            sim_register[0x0F] = argument[0] == '1' ? 0x80 : 0x00;
            break;
        case 'X':
            sim_rtc_present = argument[0] == '1';
            break;
        case 'M':
            sim_eeprom_present = argument[0] == '1';
            break;
        case 'I':
            core_init();
            break;
        case 'E':
            core_on_edge(sim_time_us);
            break;
        case 'K':
            core_tick(sim_time_us);
            break;
        case 'L':
            core_on_line(argument, sim_time_us);
            break;
        case '?':
            puts("#"); /* end-of-answer marker for the driving program */
            break;
        default:
            break;
        }
        fputs(sim_output, stdout);
        fflush(stdout);
        sim_clear_output();
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "script") == 0) {
        return run_script();
    }
    test_calendar();
    test_edges_and_hello();
    test_missing_rtc();
    test_write_protection();
    test_set_time();
    test_calendar_round_trip();
    test_aging();
    test_record();
    test_ignored_lines();
    printf("%d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
