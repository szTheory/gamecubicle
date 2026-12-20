#ifndef GAMECUBICLE_PRIVATE_GAME_GX_REPLAY_H
#define GAMECUBICLE_PRIVATE_GAME_GX_REPLAY_H

#include <stddef.h>
#include <stdint.h>

enum {
    GAME_GX_DOL_SIZE = 4520,
    GAME_GX_EXPECTATION_SIZE = 11104,
    GAME_GX_OBSERVATION_SIZE = 10880
};

typedef enum gx_replay_status {
    GX_REPLAY_OK, GX_REPLAY_BAD_DOL, GX_REPLAY_BAD_EXPECTATION,
    GX_REPLAY_HOST_STATE, GX_REPLAY_GUEST_STOP, GX_REPLAY_MISMATCH
} gx_replay_status;

typedef struct gx_replay_result {
    const char *reason;
    const char *checkpoint;
    uint64_t retired;
} gx_replay_result;

/* Caller owns the exact DOL, replay data and output buffers. The driver owns
 * each machine and publishes observation bytes only after both checks pass. */
gx_replay_status game_gx_replay(const uint8_t *dol, size_t dol_size,
                                const uint8_t *expected, size_t expected_size,
                                uint8_t *observation, size_t capacity, gx_replay_result *result);

#endif
