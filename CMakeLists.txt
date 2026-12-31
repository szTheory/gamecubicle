cmake_minimum_required(VERSION 3.24)
# The product version lives in VERSION so a release tag can be checked against it.
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/VERSION" GAMECUBICLE_VERSION LIMIT_COUNT 1)
if(NOT GAMECUBICLE_VERSION MATCHES "^[0-9]+\\.[0-9]+\\.[0-9]+$")
  message(FATAL_ERROR "VERSION must be MAJOR.MINOR.PATCH")
endif()
project(GameCubicle VERSION ${GAMECUBICLE_VERSION} LANGUAGES C)
option(GAMECUBICLE_SANITIZERS "Instrument development checks with ASan and UBSan" OFF)

# Darwin's install-time ranlib otherwise rewrites the archive index timestamp.
# Scope deterministic archive metadata to archiver commands and installation.
if(APPLE)
  foreach(rule CMAKE_C_ARCHIVE_CREATE CMAKE_C_ARCHIVE_APPEND CMAKE_C_ARCHIVE_FINISH)
    set(scoped_rules "")
    foreach(command IN LISTS ${rule})
      list(APPEND scoped_rules "\"${CMAKE_COMMAND}\" -E env ZERO_AR_DATE=1 ${command}")
    endforeach()
    set(${rule} "${scoped_rules}")
  endforeach()
endif()

set(GAMECUBICLE_CORE_SOURCES src/machine.c src/dol.c src/elf.c)
add_library(gamecubicle STATIC ${GAMECUBICLE_CORE_SOURCES})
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

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
if(GAMECUBICLE_SANITIZERS)
  install(CODE "message(FATAL_ERROR \"Sanitizer development artifacts are not installable; use a normal build\")")
else()
  set(PACKAGE_CONFIG_DIR "${CMAKE_INSTALL_LIBDIR}/cmake/GameCubicle")
  if(APPLE)
    install(CODE "set(ENV{ZERO_AR_DATE} \"1\")")
  endif()
  configure_package_config_file(cmake/GameCubicleConfig.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/GameCubicleConfig.cmake"
    INSTALL_DESTINATION "${PACKAGE_CONFIG_DIR}")
  install(TARGETS gamecubicle EXPORT GameCubicleTargets ARCHIVE DESTINATION "${CMAKE_INSTALL_LIBDIR}")
  install(DIRECTORY include/gamecubicle DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}")
  install(EXPORT GameCubicleTargets FILE GameCubicleTargets.cmake
    NAMESPACE GameCubicle:: DESTINATION "${PACKAGE_CONFIG_DIR}")
  install(FILES "${CMAKE_CURRENT_BINARY_DIR}/GameCubicleConfig.cmake" DESTINATION "${PACKAGE_CONFIG_DIR}")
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
  add_custom_command(OUTPUT "${GUEST_DIR}/original_dol.h" "${GUEST_DIR}/original-dol.dol"
      "${GUEST_DIR}/original_elf.h" "${GUEST_DIR}/original-homebrew.elf"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_dol.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
    DEPENDS tools/build_dol.py fixtures/original-dol.s fixtures/original-dol-golden.json VERBATIM)
  add_custom_command(OUTPUT "${GUEST_DIR}/compiled.elf" "${GUEST_DIR}/compiled_fixture.h"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_compiled.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
    DEPENDS tools/build_compiled.py fixtures/compiled/fixture.elf fixtures/compiled/admission.json
      fixtures/compiled/start.s fixtures/compiled/caller.c fixtures/compiled/callee.c
      fixtures/compiled/link.ld fixtures/compiled/recipe.json fixtures/compiled/oracle.json VERBATIM)
  add_executable(compiled_api tests/compiled_api.c "${GUEST_DIR}/compiled_fixture.h")
  target_include_directories(compiled_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(compiled_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(compiled_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(compiled_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME compiled_api COMMAND compiled_api)
  set_tests_properties(compiled_api PROPERTIES TIMEOUT 10)
  add_custom_command(OUTPUT "${GUEST_DIR}/surface.elf" "${GUEST_DIR}/surface_fixture.h"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_surface.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
    DEPENDS tools/build_surface.py fixtures/surface/fixture.elf fixtures/surface/admission.json
      fixtures/surface/surface.c fixtures/surface/start.s fixtures/surface/link.ld
      fixtures/surface/recipe.json fixtures/surface/oracle.json VERBATIM)
  add_executable(surface_api tests/surface_api.c "${GUEST_DIR}/surface_fixture.h")
  target_include_directories(surface_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(surface_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(surface_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(surface_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME surface_api COMMAND surface_api)
  set_tests_properties(surface_api PROPERTIES TIMEOUT 45)
  add_test(NAME surface_controls COMMAND "${Python3_EXECUTABLE}"
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/surface_controls.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}")
  set_tests_properties(surface_controls PROPERTIES TIMEOUT 45)
  add_executable(forms_api tests/forms_api.c)
  target_link_libraries(forms_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(forms_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(forms_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME forms_api COMMAND forms_api)
  set_tests_properties(forms_api PROPERTIES TIMEOUT 10)
  add_executable(time_mmio_api tests/time_mmio_api.c)
  target_link_libraries(time_mmio_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(time_mmio_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(time_mmio_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME time_mmio_api COMMAND time_mmio_api)
  # About 0.9 s normally and 4 to 6 s under ASan/UBSan on a loaded shared host (one macOS arm64 machine);
  # the timeout is four times the largest sanitizer runtime observed and never below 20 s.
  set_tests_properties(time_mmio_api PROPERTIES TIMEOUT 24)
  add_custom_command(OUTPUT "${GUEST_DIR}/vi.elf" "${GUEST_DIR}/vi_fixture.h"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_vi.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
    DEPENDS tools/build_vi.py tools/probe_vi.py tools/build_surface.py fixtures/vi-probe/probe-report.json
      fixtures/vi/fixture.elf fixtures/vi/admission.json
      fixtures/vi/vi_guest.c fixtures/vi/start.s fixtures/vi/link.ld
      fixtures/vi/recipe.json fixtures/vi/oracle.json VERBATIM)
  add_executable(video_api tests/video_api.c "${GUEST_DIR}/vi_fixture.h")
  target_include_directories(video_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(video_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(video_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(video_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME video_api COMMAND video_api)
  # About 2 s normally (1.90 to 1.99 s) and 6.1 to 6.5 s under ASan/UBSan on a loaded shared host (one macOS
  # arm64 machine); the timeout is four times the largest sanitizer runtime observed and never below 20 s.
  set_tests_properties(video_api PROPERTIES TIMEOUT 26)
  add_executable(homebrew_api tests/homebrew_api.c "${GUEST_DIR}/original_dol.h" "${GUEST_DIR}/original_elf.h")
  target_include_directories(homebrew_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(homebrew_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(homebrew_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  add_test(NAME homebrew_api COMMAND homebrew_api)
  set_tests_properties(homebrew_api PROPERTIES TIMEOUT 45)
  add_library(gamecubicle_alloc_test STATIC ${GAMECUBICLE_CORE_SOURCES})
  target_include_directories(gamecubicle_alloc_test PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
  target_compile_definitions(gamecubicle_alloc_test PRIVATE GC_TEST_ALLOCATIONS=1)
  add_executable(allocation_api tests/allocation_api.c "${GUEST_DIR}/original_dol.h" "${GUEST_DIR}/original_elf.h")
  target_include_directories(allocation_api PRIVATE "${GUEST_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_compile_definitions(allocation_api PRIVATE GC_TEST_ALLOCATIONS=1)
  target_link_libraries(allocation_api PRIVATE gamecubicle_alloc_test)
  foreach(target gamecubicle_alloc_test allocation_api)
    set_target_properties(${target} PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
    if(MSVC)
      target_compile_options(${target} PRIVATE /W4)
    else()
      target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Werror)
    endif()
  endforeach()
  add_test(NAME allocation_api COMMAND allocation_api)
  set_tests_properties(allocation_api PROPERTIES TIMEOUT 45)
  # si_api exercises the SI register file through the private seams of the allocation-test library, so it links
  # that variant and does not define the allocation macro itself.
  add_executable(si_api tests/si_api.c)
  target_include_directories(si_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(si_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(si_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(si_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME si_api COMMAND si_api)
  # About 0.2 s normally and 2.1 s under ASan/UBSan (one macOS arm64 machine, sanitizer lane of 2026-12-01); the
  # timeout is max(10 s, four times the measured sanitizer runtime rounded up), which is the 10 s floor.
  set_tests_properties(si_api PROPERTIES TIMEOUT 10)
  # si_transfer_api: standard-pad transfers, poll delivery and the INBUF lock, same wiring as si_api.
  add_executable(si_transfer_api tests/si_transfer_api.c)
  target_include_directories(si_transfer_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(si_transfer_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(si_transfer_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(si_transfer_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME si_transfer_api COMMAND si_transfer_api)
  # Under 0.1 s normally and about 0.5 s under ASan/UBSan (one macOS arm64 machine, sanitizer lane of 2026-12-01); the
  # timeout is max(10 s, four times the measured sanitizer runtime rounded up), which is the 10 s floor.
  set_tests_properties(si_transfer_api PROPERTIES TIMEOUT 10)
  # pad_api: the Phase 17 poll schedule, host pad API, rumble output, lifecycle and split-invariance cases. Same wiring as
  # si_api; the marker file tests/pad_api.c turns on stage 17 of the canonical gate.
  add_executable(pad_api tests/pad_api.c)
  target_include_directories(pad_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(pad_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(pad_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(pad_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME pad_api COMMAND pad_api)
  # About 0.7 s normally and 2.8 to 3.5 s under ASan/UBSan, three runs at host load average about 13 (one macOS arm64
  # machine, 2026-12-01); the timeout is max(10 s, ceil(4 x the largest measured sanitizer runtime of 3.466 s)) = 14 s.
  set_tests_properties(pad_api PROPERTIES TIMEOUT 14)
  # int_api (stage 19i): the homebrew-int-1 tracer, same wiring as si_api. The marker file tests/int_api.c turns on stage 19i
  # of the canonical gate.
  # About 0.01 s normally and 0.09 s under ASan/UBSan (one macOS arm64 machine, 2026-12-02); the timeout is max(10 s,
  # four times the measured sanitizer runtime), which is the 10 s floor.
  add_executable(int_api tests/int_api.c)
  target_include_directories(int_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_api COMMAND int_api)
  set_tests_properties(int_api PROPERTIES TIMEOUT 10)
  # ai_api is the small Phase 23 profile/device tracer; the larger ai_device_api marker belongs to Plan 23-03.
  add_executable(ai_api tests/ai_api.c)
  target_link_libraries(ai_api PRIVATE gamecubicle_alloc_test)
  target_include_directories(ai_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(ai_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(ai_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME ai_api COMMAND ai_api)
  set_tests_properties(ai_api PROPERTIES TIMEOUT 20)
  # ai_device_api is the complete staged Phase 23d inventory; its source marker activates the gate.
  add_executable(ai_device_api tests/ai_device_api.c)
  target_link_libraries(ai_device_api PRIVATE gamecubicle_alloc_test)
  target_include_directories(ai_device_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(ai_device_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(ai_device_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME ai_device_api COMMAND ai_device_api)
  set_tests_properties(ai_device_api PROPERTIES TIMEOUT 20)
  # audio_api activates stage 24a with the exact public audio inventory and semantic controls.
  add_executable(audio_api tests/audio_api.c)
  target_link_libraries(audio_api PRIVATE gamecubicle_alloc_test)
  target_include_directories(audio_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(audio_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(audio_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME audio_api COMMAND audio_api)
  set_tests_properties(audio_api PROPERTIES TIMEOUT 20)

  # The admission and stage pin land with the installed audio proof.
  if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/ai/admission.json")
    add_custom_command(OUTPUT "${GUEST_DIR}/ai.elf" "${GUEST_DIR}/ai_fixture.h"
        "${CMAKE_CURRENT_BINARY_DIR}/ai-proof.json"
      COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_ai.py"
        --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate-outputs
      DEPENDS tools/build_ai.py tools/ai_reference.py tools/probe_ai.py
        tools/probe_irq.py tools/producer.py tools/build_surface.py
        "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/ai/admission.json" fixtures/ai/recipe.json fixtures/ai/oracle.json
        fixtures/ai-probe/form-rule.json fixtures/ai-probe/gate-decision.json
        fixtures/ai-probe/probe-report.json fixtures/ai-probe/probe.elf
        fixtures/ai-probe/guest.c fixtures/ai-probe/start.s fixtures/ai-probe/link.ld fixtures/ai-probe/fallback.s
        fixtures/ai-oracle/freeze.json fixtures/ai-oracle/vectors.json
        fixtures/ai-oracle/source-inventory.md VERBATIM)
    add_executable(audio_guest_api tests/audio_guest_api.c "${GUEST_DIR}/ai_fixture.h")
    target_include_directories(audio_guest_api PRIVATE "${GUEST_DIR}")
    target_link_libraries(audio_guest_api PRIVATE GameCubicle::gamecubicle)
    set_target_properties(audio_guest_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
    target_compile_options(audio_guest_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
    add_test(NAME audio_guest_api COMMAND audio_guest_api)
    set_tests_properties(audio_guest_api PROPERTIES TIMEOUT 40)
  endif()
  # int_forms_api (stage 19f): the MSR and SRR forms, the class matrix and the neighbour and legacy refusals, same wiring as
  # int_api. The marker file tests/int_forms_api.c turns on stage 19f of the canonical gate.
  # About 0.25 s normally and 5.2 to 5.3 s under ASan/UBSan, three runs each (one macOS arm64 machine, 2026-12-02); the
  # timeout is max(10 s, ceil(4 x the largest measured sanitizer runtime of 5.31 s)) = 22 s.
  add_executable(int_forms_api tests/int_forms_api.c)
  target_include_directories(int_forms_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_forms_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_forms_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_forms_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_forms_api COMMAND int_forms_api)
  set_tests_properties(int_forms_api PROPERTIES TIMEOUT 22)
  # cpu_api: homebrew-cpu-1 against the frozen CPU oracle vectors, public API only. Always built and registered; its
  # stage row in tools/check.py requires the case report and the exit-42 controls.
  add_executable(cpu_api tests/cpu_api.c)
  target_link_libraries(cpu_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(cpu_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(cpu_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME cpu_api COMMAND cpu_api
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/cpu-oracle/inventory.tsv"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/cpu-oracle/vectors.txt"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/cpu-oracle/known-answers.txt")
  set_tests_properties(cpu_api PROPERTIES TIMEOUT 30)
  # cpu_sweep_api: decode accept/refuse sweep of homebrew-cpu-1 against the committed model verdicts (public API only).
  # Always built and registered, like cpu_api. It has its own runtime bound, separate from cpu_fuzz_api.
  add_executable(cpu_sweep_api tests/cpu_sweep_api.c)
  target_link_libraries(cpu_sweep_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(cpu_sweep_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(cpu_sweep_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME cpu_sweep_api COMMAND cpu_sweep_api "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/cpu-oracle/sweep-verdicts.txt")
  set_tests_properties(cpu_sweep_api PROPERTIES TIMEOUT 30)
  # cpu_fuzz_api: seeded fuzz, bounded and sampled full-RAM state digests, partition independence and scheduler
  # recheck of homebrew-cpu-1 (public API only). Always built and registered; separate from cpu_sweep_api so
  # each has its own runtime bound.
  add_executable(cpu_fuzz_api tests/cpu_fuzz_api.c)
  target_link_libraries(cpu_fuzz_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(cpu_fuzz_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(cpu_fuzz_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME cpu_fuzz_api COMMAND cpu_fuzz_api "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/cpu-oracle/vectors.txt")
  set_tests_properties(cpu_fuzz_api PROPERTIES TIMEOUT 30)
  add_executable(fpu_render_api tests/fpu_render_api.c)
  target_include_directories(fpu_render_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(fpu_render_api PRIVATE gamecubicle)
  set_target_properties(fpu_render_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(fpu_render_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME fpu_render_api COMMAND fpu_render_api
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/fpu-oracle/render/buffer.bin"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/fpu-oracle/render/frame.yuyv")
  set_tests_properties(fpu_render_api PROPERTIES TIMEOUT 30)

  add_executable(paired_state tests/paired_state.c)
  target_link_libraries(paired_state PRIVATE gamecubicle_alloc_test)
  target_include_directories(paired_state PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(paired_state PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(paired_state PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME paired_state COMMAND paired_state "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/paired-oracle/transitions.tsv")
  set_tests_properties(paired_state PROPERTIES TIMEOUT 30)
  add_executable(paired_vectors tests/paired_vectors.c)
  target_link_libraries(paired_vectors PRIVATE gamecubicle_alloc_test)
  target_include_directories(paired_vectors PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(paired_vectors PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(paired_vectors PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME paired_vectors COMMAND paired_vectors "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/paired-oracle/native.tsv" transfer)
  set_tests_properties(paired_vectors PROPERTIES TIMEOUT 30)
  add_test(NAME paired_add COMMAND paired_vectors "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/paired-oracle/native.tsv" add)
  set_tests_properties(paired_add PROPERTIES TIMEOUT 30)
  add_executable(paired_sweep tests/paired_sweep.c)
  target_link_libraries(paired_sweep PRIVATE gamecubicle_alloc_test)
  target_include_directories(paired_sweep PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(paired_sweep PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(paired_sweep PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME paired_sweep COMMAND paired_sweep)
  add_test(NAME paired_fuzz COMMAND paired_sweep --fuzz)
  set_tests_properties(paired_sweep paired_fuzz PROPERTIES TIMEOUT 30)
  add_executable(paired_replay consumer/paired_replay.c)
  target_link_libraries(paired_replay PRIVATE gamecubicle)
  target_include_directories(paired_replay PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(paired_replay PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(paired_replay PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME paired_replay COMMAND paired_replay
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/paired-guest/fixture.dol"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/paired-guest/replay.tsv")
  set_tests_properties(paired_replay PROPERTIES TIMEOUT 30)
  add_executable(save_state tests/save_state.c)
  target_link_libraries(save_state PRIVATE gamecubicle_alloc_test)
  target_compile_definitions(save_state PRIVATE GC_TEST_ALLOCATIONS=1)
  target_include_directories(save_state PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(save_state PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(save_state PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME save_state COMMAND save_state
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/vector-relay/game.dol"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/save-state/replay.tsv")
  set_tests_properties(save_state PROPERTIES TIMEOUT 90)

  add_executable(relay tests/relay.c)
  target_link_libraries(relay PRIVATE gamecubicle_alloc_test)
  target_include_directories(relay PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  set_target_properties(relay PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(relay PRIVATE -Wall -Wextra -Wpedantic -Werror)
  set(RELAY_FIXTURE "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/vector-relay")
  add_test(NAME relay_timing COMMAND relay "${RELAY_FIXTURE}/probe.dol")
  add_test(NAME relay_game COMMAND relay "${RELAY_FIXTURE}/game.dol" "${RELAY_FIXTURE}/frames.tsv")
  set_tests_properties(relay_timing relay_game PROPERTIES TIMEOUT 30)
  # fpu_api: homebrew-fpu-1 (profile 8) against the frozen FPU oracle. It links the allocation-test library for
  # the private state seam, includes src/ for the private headers, and takes the three frozen oracle files.
  add_executable(fpu_api tests/fpu_api.c)
  target_include_directories(fpu_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(fpu_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(fpu_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(fpu_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME fpu_api COMMAND fpu_api
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/fpu-oracle/inventory.tsv"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/fpu-oracle/vectors.txt"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/fpu-oracle/known-answers.txt")
  set_tests_properties(fpu_api PROPERTIES TIMEOUT 120)
  # gcrun: the one-command developer runner (public API only; local use). Always built; its compiler-free controls are
  # always registered, like cpu_api.
  add_executable(gcrun tools/gcrun.c)
  target_link_libraries(gcrun PRIVATE GameCubicle::gamecubicle)
  set_target_properties(gcrun PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(gcrun PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME runner_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/runner_controls.py" "$<TARGET_FILE:gcrun>")
  set_tests_properties(runner_controls PROPERTIES TIMEOUT 30)
  add_test(NAME devkit_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/devkit_controls.py" "$<TARGET_FILE:gcrun>")
  set_tests_properties(devkit_controls PROPERTIES TIMEOUT 60)
  # platform_api: the kit's platform layer on the committed frame guest and its planted-tear variant (public API
  # only). Its five emulated runs took 24.2 s under ASan/UBSan on a busy host.
  add_executable(platform_api tests/platform_api.c)
  target_link_libraries(platform_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(platform_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(platform_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME platform_api COMMAND platform_api
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/platform/frames.dol"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/platform/frames-tear.dol"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/platform/expected.tsv")
  set_tests_properties(platform_api PROPERTIES TIMEOUT 60)
  # anarch_api: the committed Anarch image against the frames of its host build (public API only). The native build
  # runs the whole tape of 4350 frames: 169 to 225 s wall on one thread, about 135 s of CPU. The ASan/UBSan build
  # replays only the first 300 frames of the first segment: 22 s. Measured on a busy macOS arm64 host. The gate requires
  # the full run in the native lane.
  # The full run replays the segments on two threads and starts first: it is the longest test of the native lane.
  find_package(Threads REQUIRED)
  add_executable(anarch_api tests/anarch_api.c)
  target_link_libraries(anarch_api PRIVATE GameCubicle::gamecubicle Threads::Threads)
  set_target_properties(anarch_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(anarch_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  set(ANARCH_LANE_ARGS "")
  set(ANARCH_TIMEOUT 600)
  set(ANARCH_PROCESSORS 2)
  if(GAMECUBICLE_SANITIZERS)
    set(ANARCH_LANE_ARGS --prefix 300)
    set(ANARCH_TIMEOUT 120)
    set(ANARCH_PROCESSORS 1)
  endif()
  add_test(NAME anarch_api COMMAND anarch_api
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/anarch/anarch.dol"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/anarch/anarch-slow.dol"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/anarch/tape.txt"
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/anarch/expected.tsv"
    ${ANARCH_LANE_ARGS})
  set_tests_properties(anarch_api PROPERTIES TIMEOUT ${ANARCH_TIMEOUT} PROCESSORS ${ANARCH_PROCESSORS} COST 1000)
  add_test(NAME stage_timings_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/stage_timings_controls.py")
  set_tests_properties(stage_timings_controls PROPERTIES TIMEOUT 30)
  add_test(NAME workload_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/workload_controls.py")
  set_tests_properties(workload_controls PROPERTIES TIMEOUT 30)
  add_test(NAME fpu_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/fpu_controls.py")
  set_tests_properties(fpu_controls PROPERTIES TIMEOUT 30)
  # fpu_oracle_controls (stage 49r): the compiler-free model, checker and sweep-generator controls drive the public
  # CLIs only. Measured 1.48 to 1.53 s over three runs on one macOS arm64 host (2026-12-21); the timeout is
  # max(10 s, four times the measured runtime), which is the 10 s floor. Python is not instrumented, so the sanitizer
  # lane keeps the same bound.
  add_test(NAME fpu_oracle_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/fpu_oracle_controls.py")
  set_tests_properties(fpu_oracle_controls PROPERTIES TIMEOUT 10)
  # fpu_workload_controls (stage 51p): the compiler-free workload rights and execution record control reads
  # committed files only (no build, no fetch, no network). Measured 0.07 to 0.10 s over three runs on one
  # macOS arm64 host (2026-12-22); the timeout is max(10 s, four times the measured runtime), which is the
  # 10 s floor. Python is not instrumented, so the sanitizer lane keeps the same bound.
  add_test(NAME fpu_workload_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/fpu_workload_controls.py")
  set_tests_properties(fpu_workload_controls PROPERTIES TIMEOUT 10)
  add_test(NAME fpu_render_controls COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/fpu_render_controls.py")
  set_tests_properties(fpu_render_controls PROPERTIES TIMEOUT 10)
  # int_delivery_api (stage 19d): the delivery rules (EE gate, SRR0, entry masks, zero cost, level re-entry, storm bound, terminal
  # state, sticky faults, vector content fault), same wiring as int_api. The marker file tests/int_delivery_api.c turns on stage
  # 19d of the canonical gate.
  # About 0.03 s normally and 0.50 to 0.51 s under ASan/UBSan, three runs each (one macOS arm64 machine, 2026-12-02); the
  # timeout is max(10 s, four times the measured sanitizer runtime), which is the 10 s floor.
  add_executable(int_delivery_api tests/int_delivery_api.c)
  target_include_directories(int_delivery_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_delivery_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_delivery_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_delivery_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_delivery_api COMMAND int_delivery_api)
  set_tests_properties(int_delivery_api PROPERTIES TIMEOUT 10)
  # int_split_api (stage 19s): split invariance of delivery (cuts at the VI-boundary-reaching instruction, the EE-enable
  # instruction and the rfi, one-instruction and random partitions, the wrong-split control, the storm bound), same wiring as
  # int_api. The marker file tests/int_split_api.c turns on stage 19s of the canonical gate.
  # About 0.05 s normally and 0.95 to 0.98 s under ASan/UBSan, three runs each (one macOS arm64 machine, 2026-12-02, load
  # average about 5 on that host while measuring); the timeout is max(10 s, four times the measured sanitizer runtime), which
  # is the 10 s floor.
  add_executable(int_split_api tests/int_split_api.c)
  target_include_directories(int_split_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_split_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_split_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_split_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_split_api COMMAND int_split_api)
  set_tests_properties(int_split_api PROPERTIES TIMEOUT 10)
  # int_dec_api (stage 19c): the decrementer against the oracle (reset value, closed-form readings, deadline edges, latch that a
  # write does not cancel, sign-bit refusal, clock-seam rebase, external-first priority, stall across epochs, DEC-word
  # neighbour refusals and the DEC-deadline partition cases), same wiring as int_api. The marker file tests/int_dec_api.c turns
  # on stage 19c of the canonical gate.
  # About 0.04 s normally and 0.80 to 0.90 s under ASan/UBSan, three runs each (one macOS arm64 machine, 2026-12-02, load average
  # about 7.5 on that host while measuring); the timeout is max(10 s, ceil(4 x the largest measured sanitizer runtime of 0.90 s)),
  # which is the 10 s floor.
  add_executable(int_dec_api tests/int_dec_api.c)
  target_include_directories(int_dec_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_dec_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_dec_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_dec_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_dec_api COMMAND int_dec_api)
  set_tests_properties(int_dec_api PROPERTIES TIMEOUT 10)
  # int_lifecycle_api (stage 19l): reset, load, failed-operation hashes, pads kept, allocation counts, five-profile allocation
  # failure, seeded interrupt-state fuzz and seam absence. The marker file tests/int_lifecycle_api.c turns on stage 19l of the
  # canonical gate. GC_PUBLIC_HEADER_PATH lets the seam-absence case read the public header text.
  # About 0.04 s normally and 0.26 to 0.27 s under ASan/UBSan, three runs each (one macOS arm64 machine, 2026-12-02, load average
  # about 3.5 while measuring); the timeout is max(10 s, four times the measured sanitizer runtime), which is the 10 s floor.
  add_executable(int_lifecycle_api tests/int_lifecycle_api.c)
  target_include_directories(int_lifecycle_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_lifecycle_api PRIVATE gamecubicle_alloc_test)
  target_compile_definitions(int_lifecycle_api PRIVATE GC_PUBLIC_HEADER_PATH="${CMAKE_CURRENT_SOURCE_DIR}/include/gamecubicle/gamecubicle.h")
  set_target_properties(int_lifecycle_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_lifecycle_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_lifecycle_api COMMAND int_lifecycle_api)
  set_tests_properties(int_lifecycle_api PROPERTIES TIMEOUT 10)
  # int_lines_api (stage 20l): PI cause and mask, the VI and SI lines, level re-entry, the VI 0x6C register, device-line split
  # invariance at nominal and reprogrammed timing (about 2.7 million guest instructions in the reprogrammed scenario, run again for
  # the one-instruction, 17, 4096, 4095, 1000 and seeded random partitions), the wrong-split control and the label table. The marker
  # file tests/int_lines_api.c turns on stage 20l of the canonical gate.
  # About 0.18 s normally and 0.95 to 0.96 s under ASan/UBSan, three runs each, taken after the cold rebuild that this CMake edit
  # forced (one macOS arm64 machine, 2026-12-02, load average about 6.4 while measuring); the timeout is max(10 s, ceil(4 x the
  # largest measured sanitizer runtime of 0.96 s)) = 10 s, the floor. The one-instruction partition of the reprogrammed scenario
  # (about 2.7 million calls with an inspector read each) is the dominant cost and is not reduced: coverage is kept whole.
  add_executable(int_lines_api tests/int_lines_api.c)
  target_include_directories(int_lines_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_lines_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_lines_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_lines_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_lines_api COMMAND int_lines_api)
  set_tests_properties(int_lines_api PROPERTIES TIMEOUT 10)
  # int_state_api (stage 20n): the public interrupt inspector gc_read_interrupt_state: the frozen 56-byte layout, the refusal order
  # and postconditions, every field against the oracle, both counters, and three named consumers (an idle-versus-storm classifier, a
  # refusal observer and a partition comparer). The marker file tests/int_state_api.c turns on stage 20n of the canonical gate.
  # About 0.08 to 0.09 s normally and 0.37 s under ASan/UBSan, three runs each, taken after the cold rebuild that this CMake edit
  # forced (one macOS arm64 machine, 2026-12-02, load average about 11 while measuring); the timeout is max(10 s, ceil(4 x the
  # largest measured sanitizer runtime of 0.37 s)) = 10 s, the floor. The partition runs of the consumers case dominate and are kept whole.
  add_executable(int_state_api tests/int_state_api.c)
  target_include_directories(int_state_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(int_state_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(int_state_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(int_state_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME int_state_api COMMAND int_state_api)
  set_tests_properties(int_state_api PROPERTIES TIMEOUT 10)
  # irq_unit_api (stage 21u): seventeen hand-assembled unit controls for the exception semantics (EE gating, vectors, SRR0 and SRR1,
  # rfi alignment, level re-entry, the decrementer edge, the PI mask, priority, reset state, split invariance, two retire-budget hang
  # guards and the legacy-profile refusal), every expected value an oracle-tagged literal. The marker file tests/irq_unit_api.c turns
  # on stage 21u of the canonical gate. The timeout is a safety net only (the guards stop at the retire budget); it is the 10 s floor,
  # well above the measured runtimes recorded in the plan summary.
  add_executable(irq_unit_api tests/irq_unit_api.c)
  target_include_directories(irq_unit_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(irq_unit_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(irq_unit_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(irq_unit_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME irq_unit_api COMMAND irq_unit_api)
  set_tests_properties(irq_unit_api PROPERTIES TIMEOUT 10)
  set_tests_properties(native_api PROPERTIES TIMEOUT 10)
  # si_guest_api (stage 18g): the admitted compiled SI guest against the literal tape.
  # The product and its header are generated offline from fixtures/si by build_si.py; the test links the public library only.
  add_custom_command(OUTPUT "${GUEST_DIR}/si.elf" "${GUEST_DIR}/si_fixture.h"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_si.py"
      --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
    DEPENDS tools/build_si.py tools/probe_si.py fixtures/si/fixture.elf fixtures/si/admission.json
      fixtures/si/si_guest.c fixtures/si/start.s fixtures/si/link.ld
      fixtures/si/recipe.json fixtures/si/oracle.json fixtures/si-probe/probe-report.json
      fixtures/si-probe/gate-decision.md VERBATIM)
  add_executable(si_guest_api tests/si_guest_api.c "${GUEST_DIR}/si_fixture.h")
  target_include_directories(si_guest_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(si_guest_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(si_guest_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(si_guest_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME si_guest_api COMMAND si_guest_api)
  # About 0.8 s normally and 2.3 to 3.4 s under ASan/UBSan (2.275 to 2.326 s at host load average about 5 to 9, 2.56 to 3.40 s
  # at load average 8 to 35; one macOS arm64 machine, 2026-12-02); the timeout is max(10 s, ceil(4 x the largest measured
  # sanitizer runtime of 3.40 s)) = 14 s.
  set_tests_properties(si_guest_api PROPERTIES TIMEOUT 14)
  # irq_guest_api (stage 21g): the revised ISR guest against the v0.6 literals; an integration smoke, not delivery proof.
  # The stage marker fixtures/irq/admission.json has landed with the pin line 21g: the canonical lanes build and run this block
  # and the ctest entry below is active. The scratch route remains for local proof of a changed guest
  # before a new admission: GC_IRQ_SCRATCH_DIR names a directory holding irq.elf and irq_fixture.h from build_irq.py --scratch
  # (it is consulted only while the marker is absent, and no ctest entry is created on that route). Every dependency path carries the source-directory prefix
  # because the canonical preflight reads the whole CMake text, guards or not, and needs each unprefixed path to exist.
  set(GC_IRQ_SCRATCH_DIR "" CACHE PATH "Scratch directory with irq.elf and irq_fixture.h for local proof before the stage marker")
  set(IRQ_MARKER "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/admission.json")
  if(EXISTS "${IRQ_MARKER}")
    add_custom_command(OUTPUT "${GUEST_DIR}/irq.elf" "${GUEST_DIR}/irq_fixture.h"
      COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_irq.py"
        --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
      DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/build_irq.py ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/fixture.elf
        ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/admission.json ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/guest.c
        ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/start.s ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/link.ld
        ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/recipe.json ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq/oracle.json
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/probe_irq.py ${CMAKE_CURRENT_SOURCE_DIR}/tools/build_surface.py
        ${CMAKE_CURRENT_SOURCE_DIR}/tools/irq_reference.py
        ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq-probe/gate-decision.json ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq-probe/guest.c
        ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq-probe/link.ld ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq-probe/probe-report.json
        ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq-probe/probe.elf ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/irq-probe/start.s VERBATIM)
    set(IRQ_GUEST_HEADER "${GUEST_DIR}/irq_fixture.h")
    set(IRQ_GUEST_INCLUDE "${GUEST_DIR}")
  elseif(GC_IRQ_SCRATCH_DIR AND EXISTS "${GC_IRQ_SCRATCH_DIR}/irq_fixture.h")
    set(IRQ_GUEST_HEADER "${GC_IRQ_SCRATCH_DIR}/irq_fixture.h")
    set(IRQ_GUEST_INCLUDE "${GC_IRQ_SCRATCH_DIR}")
  endif()
  if(IRQ_GUEST_HEADER)
    add_executable(irq_guest_api tests/irq_guest_api.c "${IRQ_GUEST_HEADER}" "${GUEST_DIR}/si_fixture.h")
    target_include_directories(irq_guest_api PRIVATE "${IRQ_GUEST_INCLUDE}" "${GUEST_DIR}")
    target_link_libraries(irq_guest_api PRIVATE GameCubicle::gamecubicle)
    set_target_properties(irq_guest_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
    target_compile_options(irq_guest_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
    if(EXISTS "${IRQ_MARKER}")
      add_test(NAME irq_guest_api COMMAND irq_guest_api)
      # About 1.7 s normally and 4.7 to 9.8 s under ASan/UBSan (the consumer route 0.6 s) in the Release configuration of the canonical lanes (one macOS arm64
      # machine, 2026-12-03; the guest is run seven times in one process, the one-instruction partition included); the timeout
      # is max(10 s, ceil(4 x the largest measured sanitizer runtime of 9.83 s)) = 40 s.
      set_tests_properties(irq_guest_api PROPERTIES TIMEOUT 40)
    endif()
  endif()
  add_test(NAME compiled_controls COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/compiled_controls.py")
  set_tests_properties(compiled_controls PROPERTIES TIMEOUT 20)
  add_test(NAME deck_archive_controls COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/deck_archive_controls.py")
  set_tests_properties(deck_archive_controls PROPERTIES TIMEOUT 30)
  add_test(NAME deck_core_observe_controls COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/deck_core_observe_controls.py")
  set_tests_properties(deck_core_observe_controls PROPERTIES TIMEOUT 30)
  add_test(NAME deck_core_oracle COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tools/deck_core_observe.py" --check-oracle)
  set_tests_properties(deck_core_oracle PROPERTIES TIMEOUT 30)
  add_test(NAME game_admission COMMAND "${Python3_EXECUTABLE}" -I
      "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_game.py" --offline-suite)
  set_tests_properties(game_admission PROPERTIES TIMEOUT 15)
  add_custom_command(OUTPUT "${GUEST_DIR}/game_replay_fixture.h"
    COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tools/materialize_game_replay.py"
      --out-header "${GUEST_DIR}/game_replay_fixture.h"
    DEPENDS tools/materialize_game_replay.py tools/game_inputs.py tools/game_reference.py
      tools/game_history.py fixtures/game-history.json fixtures/game-history-planning-migration.json
      fixtures/game/fixture.elf fixtures/game/admission.json
      fixtures/game-oracle/contract.json fixtures/game-oracle/tape.json
      fixtures/game-oracle/oracle.json fixtures/game-oracle/freeze.json
      docs/homebrew-audio-profile.md docs/homebrew-si-profile.md include/gamecubicle/gamecubicle.h
      src/vi.h src/si.h src/ai.h src/audio_ring.h src/machine.c
    VERBATIM)
  add_executable(game_guest_api tests/game_guest_api.c "${GUEST_DIR}/game_replay_fixture.h")
  target_include_directories(game_guest_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(game_guest_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(game_guest_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(game_guest_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME game_guest_api COMMAND game_guest_api)
  # Isolated Release ASan/UBSan CTest took 0.165 s (four times rounds to 1 s; use the 5 s floor).
  # Standalone canonical controls retain their independent 10-second process bound.
  set_tests_properties(game_guest_api PROPERTIES TIMEOUT 5)
  add_custom_command(OUTPUT "${GUEST_DIR}/game_dol_fixture.h"
    COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tools/materialize_game_replay.py"
      --out-dol-header "${GUEST_DIR}/game_dol_fixture.h"
    DEPENDS tools/materialize_game_replay.py tools/game_inputs.py tools/game_reference.py
      tools/game_history.py fixtures/game-history.json fixtures/game-history-planning-migration.json
      fixtures/game/fixture.dol fixtures/game/dol-admission.json fixtures/game/dol-map.json
      fixtures/game/dol-oracle.json fixtures/game-oracle/contract.json fixtures/game-oracle/tape.json
      fixtures/game-oracle/oracle.json fixtures/game-oracle/freeze.json
    VERBATIM)
  add_executable(game_dol_api tests/game_dol_api.c "${GUEST_DIR}/game_dol_fixture.h")
  target_include_directories(game_dol_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(game_dol_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(game_dol_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(game_dol_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME game_dol_api COMMAND game_dol_api)
  set_tests_properties(game_dol_api PROPERTIES TIMEOUT 90)
  add_custom_command(OUTPUT "${GUEST_DIR}/gx_fixture_generated.h"
    COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tools/check_game_gx.py" --stage-preflight
    COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tools/check_game_gx.py"
      --out-header "${GUEST_DIR}/gx_fixture_generated.h"
    DEPENDS tools/check_game_gx.py tools/game_gx_reference.py tools/game_gx_stage_reference.py tools/probe_game_gx.py tools/build_game_gx.py
      tools/build_game.py tools/build_game_dol.py tools/check_game_dol_admission.py tools/game_reference.py
      tools/game_inputs.py tools/game_history.py fixtures/game-history.json fixtures/game-history-planning-migration.json
      fixtures/game-gx/admission.json fixtures/game-gx/contract.json fixtures/game-gx/freeze.json
      fixtures/game-gx-stage/freeze.json fixtures/game-gx-stage/oracle.json
      fixtures/game-gx/oracle.json fixtures/game-gx/fixture.dol fixtures/game-gx/fixture.elf
      fixtures/game-gx/map.json fixtures/game-gx/static-report.json fixtures/game-gx/producer-receipt.json
      fixtures/game-gx/guest.c fixtures/game-gx/recipe.json fixtures/game-gx/rights.json
      fixtures/game/admission.json fixtures/game/dol-admission.json fixtures/game/recipe.json
      fixtures/game-oracle/contract.json fixtures/game-oracle/tape.json fixtures/game-oracle/freeze.json
      fixtures/game-probe/start.s fixtures/game-probe/link.ld fixtures/game-probe/probe-report.json
    VERBATIM)
  add_executable(gx_api tests/gx_api.c "${GUEST_DIR}/gx_fixture_generated.h")
  target_compile_definitions(gx_api PRIVATE GC_TEST_ALLOCATIONS=1)
  target_include_directories(gx_api PRIVATE "${GUEST_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/src")
  target_link_libraries(gx_api PRIVATE gamecubicle_alloc_test)
  set_target_properties(gx_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(gx_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME gx_api COMMAND gx_api)
  set_tests_properties(gx_api PROPERTIES TIMEOUT 30)
  add_custom_command(OUTPUT "${GUEST_DIR}/game-expectations.bin"
    COMMAND "${Python3_EXECUTABLE}" -I "${CMAKE_CURRENT_SOURCE_DIR}/tools/materialize_game_replay.py"
      --out-expectations "${GUEST_DIR}/game-expectations.bin"
    DEPENDS tools/materialize_game_replay.py tools/game_inputs.py tools/game_reference.py
      tools/game_history.py fixtures/game-history.json fixtures/game-history-planning-migration.json
      fixtures/game/fixture.elf fixtures/game/admission.json
      fixtures/game-oracle/contract.json fixtures/game-oracle/tape.json
      fixtures/game-oracle/oracle.json fixtures/game-oracle/freeze.json
      docs/homebrew-audio-profile.md docs/homebrew-si-profile.md include/gamecubicle/gamecubicle.h
      src/vi.h src/si.h src/ai.h src/audio_ring.h src/machine.c
    VERBATIM)
  add_custom_target(game_output_expectations DEPENDS "${GUEST_DIR}/game-expectations.bin")
  add_executable(game_output_api tests/game_output_api.c consumer/game_replay.c consumer/game_replay.h)
  add_dependencies(game_output_api game_output_expectations)
  target_include_directories(game_output_api PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/consumer")
  target_link_libraries(game_output_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(game_output_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(game_output_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME game_output_api COMMAND game_output_api
    "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/game/fixture.elf" "${GUEST_DIR}/game-expectations.bin")
  # Isolated Release ASan/UBSan CTest took 0.19 s (ceil of four times is 1 s, below the 5 s floor).
  # Standalone controls retain their independent 10-second process bound.
  set_tests_properties(game_output_api PROPERTIES TIMEOUT 5)
  add_test(NAME harness_controls COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/harness_controls.py")
  set_tests_properties(harness_controls PROPERTIES TIMEOUT 10)
  if(GAMECUBICLE_SANITIZERS)
    if(NOT CMAKE_C_COMPILER_ID MATCHES "Clang|GNU")
      message(FATAL_ERROR "Sanitizers unavailable for this compiler; instrumentation is not qualified")
    endif()
    foreach(target gamecubicle native_api homebrew_api gamecubicle_alloc_test allocation_api si_api si_transfer_api compiled_api surface_api forms_api time_mmio_api video_api pad_api si_guest_api int_api ai_api ai_device_api audio_api int_forms_api int_delivery_api int_split_api int_dec_api int_lifecycle_api int_lines_api int_state_api irq_unit_api game_guest_api game_dol_api gx_api game_output_api cpu_api cpu_sweep_api cpu_fuzz_api fpu_api fpu_render_api paired_state paired_vectors paired_sweep paired_replay relay save_state gcrun platform_api anarch_api)
      target_compile_options(${target} PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
    endforeach()
    target_link_options(native_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(homebrew_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(compiled_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(surface_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(forms_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(time_mmio_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(video_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(allocation_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(si_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(si_transfer_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(pad_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(si_guest_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(game_guest_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(game_dol_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(gx_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(game_output_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(ai_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(ai_device_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(audio_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    if(TARGET audio_guest_api)
      target_compile_options(audio_guest_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
      target_link_options(audio_guest_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    endif()
    target_link_options(int_forms_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(cpu_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(cpu_sweep_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(cpu_fuzz_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(fpu_render_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(paired_state PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(paired_vectors PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(paired_sweep PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(save_state PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(relay PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(paired_replay PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(fpu_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(gcrun PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(platform_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(anarch_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_delivery_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_split_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_dec_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_lifecycle_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_lines_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(int_state_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(irq_unit_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    if(TARGET irq_guest_api)
      target_compile_options(irq_guest_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
      target_link_options(irq_guest_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
    endif()
  endif()
endif()

# The per-test TIMEOUT values were measured on a fast development host and are a safety net, not a
# budget. Slower hosts (for example hosted CI runners under ASan/UBSan) set GC_TEST_TIMEOUT_SCALE, a
# positive integer of at most two digits read from the environment at configure time, which multiplies
# safety-net timeouts. The gate checks the exact enrolled replay limits for the four tests below.
# Unset or invalid leaves every timeout unchanged.
if(DEFINED ENV{GC_TEST_TIMEOUT_SCALE} AND "$ENV{GC_TEST_TIMEOUT_SCALE}" MATCHES "^[1-9][0-9]?$")
  get_property(_gc_scaled_tests DIRECTORY PROPERTY TESTS)
  list(REMOVE_ITEM _gc_scaled_tests game_guest_api game_output_api game_dol_api gx_api)
  foreach(_gc_test IN LISTS _gc_scaled_tests)
    get_test_property(${_gc_test} TIMEOUT _gc_timeout)
    if(_gc_timeout)
      math(EXPR _gc_timeout "${_gc_timeout} * $ENV{GC_TEST_TIMEOUT_SCALE}")
      set_tests_properties(${_gc_test} PROPERTIES TIMEOUT ${_gc_timeout})
    endif()
  endforeach()
endif()
