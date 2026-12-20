cmake_minimum_required(VERSION 3.24)
project(GameCubicleDesktop LANGUAGES C)

if(NOT CMAKE_SYSTEM_NAME STREQUAL "Darwin" OR NOT CMAKE_SYSTEM_PROCESSOR STREQUAL "arm64"
   OR (CMAKE_OSX_ARCHITECTURES AND NOT CMAKE_OSX_ARCHITECTURES STREQUAL "arm64"))
  message(FATAL_ERROR "The desktop player supports macOS arm64")
endif()

find_package(GameCubicle CONFIG REQUIRED)
find_package(SDL3 3.4.22 EXACT CONFIG REQUIRED)
file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/consumer-inputs-$<CONFIG>.txt"
  CONTENT "${GameCubicle_DIR}\n$<TARGET_FILE:GameCubicle::gamecubicle>\n$<TARGET_FILE:SDL3::SDL3>\n")

add_library(desktop_player STATIC player.c)
target_link_libraries(desktop_player PUBLIC GameCubicle::gamecubicle SDL3::SDL3)
set_target_properties(desktop_player PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)

add_executable(gamecubicle-desktop main.c)
target_link_libraries(gamecubicle-desktop PRIVATE desktop_player)
set_target_properties(gamecubicle-desktop PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)

option(GAMECUBICLE_DESKTOP_TESTS "Build the background SDL player smoke test" OFF)
if(GAMECUBICLE_DESKTOP_TESTS)
  add_executable(desktop_smoke smoke.c)
  target_link_libraries(desktop_smoke PRIVATE desktop_player)
  set_target_properties(desktop_smoke PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
endif()

foreach(target IN ITEMS desktop_player gamecubicle-desktop desktop_smoke)
  if(TARGET "${target}")
    target_compile_options("${target}" PRIVATE -Wall -Wextra -Wpedantic -Werror)
  endif()
endforeach()
