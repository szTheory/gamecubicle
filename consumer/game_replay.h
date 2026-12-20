#ifndef GAMECUBICLE_PRIVATE_GAME_REPLAY_H
#define GAMECUBICLE_PRIVATE_GAME_REPLAY_H

#include <stddef.h>
#include <stdint.h>

enum {
    GAME_REPLAY_EXPECTATIONS_SIZE = 22176,
    GAME_REPLAY_OBSERVATION_SIZE = 21944,
    GAME_REPLAY_ELF_SIZE = 2488
};

typedef enum game_replay_mode {
    GAME_REPLAY_FULL,
    GAME_REPLAY_WRONG_VIDEO,
    GAME_REPLAY_WRONG_AUDIO,
    GAME_REPLAY_WRONG_RUMBLE,
    GAME_REPLAY_MALFORMED_ELF,
    GAME_REPLAY_SHORT_BUDGET,
    GAME_REPLAY_NO_PROGRESS,
    GAME_REPLAY_REFUSALS
} game_replay_mode;

typedef enum game_replay_status {
    GAME_REPLAY_PASS,
    GAME_REPLAY_EXPECTED_MISMATCH,
    GAME_REPLAY_FAILURE,
    GAME_REPLAY_BAD_INPUT
} game_replay_status;

typedef struct game_replay_result {
    uint32_t checks;
    uint64_t retired;
    char diagnostic[192];
} game_replay_result;

/* The driver owns every machine it creates. Paths and durable I/O remain with callers. */
game_replay_status game_replay_execute(const uint8_t *elf, size_t elf_size,
                                       const uint8_t *expectations, size_t expectations_size,
                                       game_replay_mode mode, uint8_t *observed,
                                       size_t observed_capacity, size_t *observed_size,
                                       game_replay_result *result);

#endif
