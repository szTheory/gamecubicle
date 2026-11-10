cmake_minimum_required(VERSION 3.24)
project(GameCubicle VERSION 0.0.0 LANGUAGES C)

add_library(gamecubicle STATIC src/machine.c)
add_library(GameCubicle::gamecubicle ALIAS gamecubicle)
target_include_directories(gamecubicle PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)
set_target_properties(gamecubicle PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
if(MSVC)
  target_compile_options(gamecubicle PRIVATE /W4)
else()
  target_compile_options(gamecubicle PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

include(CTest)
if(BUILD_TESTING)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  set(GUEST_DIR "${CMAKE_CURRENT_BINARY_DIR}/generated")
  add_custom_command(OUTPUT "${GUEST_DIR}/original_sum.h" "${GUEST_DIR}/original-sum.bin"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/check.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
    DEPENDS tools/check.py VERBATIM)
  add_executable(native_api tests/native_api.c "${GUEST_DIR}/original_sum.h")
  target_include_directories(native_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(native_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(native_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  add_test(NAME native_api COMMAND native_api)
  set_tests_properties(native_api PROPERTIES TIMEOUT 10)
endif()
