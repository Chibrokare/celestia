# CELESTIA — firmware of the RTC module (RP2040 + DS3231), D-016, D-022.
#
# Pico SDK version frozen here (CONVENTIONS.md §5): the SDK is fetched from
# GitHub at this tag unless PICO_SDK_PATH points to a local copy of the same tag.
cmake_minimum_required(VERSION 3.13)

set(PICO_SDK_FETCH_FROM_GIT_TAG "2.1.1")
if(NOT DEFINED ENV{PICO_SDK_PATH} AND NOT DEFINED PICO_SDK_PATH)
    set(PICO_SDK_FETCH_FROM_GIT ON)
endif()
if(NOT DEFINED PICO_BOARD)
    set(PICO_BOARD pico)
endif()
include(pico_sdk_import.cmake)

project(celestia_fw C CXX ASM)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

pico_sdk_init()

add_executable(celestia-fw src/main.c src/core.c)
target_include_directories(celestia-fw PRIVATE src)
set_source_files_properties(src/main.c src/core.c PROPERTIES COMPILE_OPTIONS
                            "-Wall;-Wextra;-Werror")
target_link_libraries(celestia-fw pico_stdlib pico_unique_id hardware_i2c hardware_gpio
                      hardware_sync)

# USB-CDC only (no UART): recognised without driver by Windows 10/11 and Linux (C-07).
pico_enable_stdio_usb(celestia-fw 1)
pico_enable_stdio_uart(celestia-fw 0)
target_compile_definitions(celestia-fw PRIVATE
    PICO_STDIO_USB_CONNECT_WAIT_TIMEOUT_MS=0
    PICO_STDIO_DEFAULT_CRLF=0
    PICO_STDIO_USB_ENABLE_RESET_VIA_BAUD_RATE=1)

pico_set_program_name(celestia-fw "CELESTIA RTC module")
pico_set_program_version(celestia-fw "1.0.1")
pico_add_extra_outputs(celestia-fw)   # celestia-fw.uf2
