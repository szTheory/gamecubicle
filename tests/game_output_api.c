/* Native public-API output replay and exact negative controls. */
#include "game_replay.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

typedef struct test_case {
    const char *name;
    game_replay_mode mode;
    uint64_t retired;
} test_case;

static const test_case cases[] = {
    {"game_output_replay", GAME_REPLAY_FULL, UINT64_C(6162156)},
    {"game_output_malformed_elf", GAME_REPLAY_MALFORMED_ELF, 0u},
    {"game_output_short_budget", GAME_REPLAY_SHORT_BUDGET, 1u},
    {"game_output_no_progress", GAME_REPLAY_NO_PROGRESS, 0u},
    {"game_output_refusals", GAME_REPLAY_REFUSALS, UINT64_C(2702700)}
};

static int read_exact_file(const char *path, uint8_t *buffer, size_t capacity, size_t *size_out) {
    FILE *stream = fopen(path, "rb");
    if (stream == NULL) return 0;
    const size_t count = fread(buffer, 1u, capacity + 1u, stream);
    const int failed = ferror(stream);
    const int close_status = fclose(stream);
    if (failed || close_status != 0 || count > capacity) return 0;
    *size_out = count;
    return 1;
}

static int run_case(const test_case *test, const uint8_t *elf, size_t elf_size,
                    const uint8_t *expectations, size_t expectations_size,
                    game_replay_result *result) {
    uint8_t observed[GAME_REPLAY_OBSERVATION_SIZE];
    size_t observed_size = 0u;
    const game_replay_status status = game_replay_execute(
        elf, elf_size, expectations, expectations_size, test->mode, observed, sizeof(observed),
        &observed_size, result);
    if (status != GAME_REPLAY_PASS || result->checks == 0u || result->retired != test->retired ||
        (test->mode == GAME_REPLAY_FULL && observed_size != GAME_REPLAY_OBSERVATION_SIZE) ||
        (test->mode != GAME_REPLAY_FULL && observed_size != 0u)) {
        fprintf(stderr, "GAME_OUTPUT_HARNESS_FAIL case=%s status=%u checks=%" PRIu32
                        " retired=%" PRIu64 " observed=%zu reason=%s\n",
                test->name, (unsigned)status, result->checks, result->retired,
                observed_size, result->diagnostic);
        return 0;
    }
    return 1;
}

static int load_inputs(int argc, char **argv, uint8_t elf[GAME_REPLAY_ELF_SIZE + 1u], size_t *elf_size,
                       uint8_t expectations[GAME_REPLAY_EXPECTATIONS_SIZE + 1u], size_t *expectations_size) {
    if (argc < 3) return 0;
    if (!read_exact_file(argv[1], elf, GAME_REPLAY_ELF_SIZE, elf_size) ||
        !read_exact_file(argv[2], expectations, GAME_REPLAY_EXPECTATIONS_SIZE, expectations_size)) {
        fputs("GAME_OUTPUT_HARNESS_FAIL input-read\n", stderr);
        return 0;
    }
    if (*elf_size != GAME_REPLAY_ELF_SIZE || *expectations_size != GAME_REPLAY_EXPECTATIONS_SIZE) {
        fputs("GAME_OUTPUT_HARNESS_FAIL input-size\n", stderr);
        return 0;
    }
    return 1;
}

static int control_mode(const char *flag, game_replay_mode *mode, const char **marker,
                        uint64_t *expected_retired) {
    if (strcmp(flag, "--wrong-video") == 0) {
        *mode = GAME_REPLAY_WRONG_VIDEO;
        *marker = "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=boot byte=0";
        *expected_retired = UINT64_C(2702700);
        return 1;
    }
    if (strcmp(flag, "--wrong-audio") == 0) {
        *mode = GAME_REPLAY_WRONG_AUDIO;
        *marker = "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=left";
        *expected_retired = UINT64_C(2702700);
        return 1;
    }
    if (strcmp(flag, "--wrong-rumble") == 0) {
        *mode = GAME_REPLAY_WRONG_RUMBLE;
        *marker = "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=motor";
        *expected_retired = UINT64_C(5915052);
        return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    uint8_t elf[GAME_REPLAY_ELF_SIZE + 1u];
    uint8_t expectations[GAME_REPLAY_EXPECTATIONS_SIZE + 1u];
    size_t elf_size = 0u;
    size_t expectations_size = 0u;
    if (!load_inputs(argc, argv, elf, &elf_size, expectations, &expectations_size)) return 1;

    if (argc == 4) {
        game_replay_mode mode;
        const char *marker = NULL;
        uint64_t expected_retired = 0u;
        if (!control_mode(argv[3], &mode, &marker, &expected_retired)) {
            fputs("GAME_OUTPUT_HARNESS_FAIL unknown-option\n", stderr);
            return 2;
        }
        uint8_t observed[GAME_REPLAY_OBSERVATION_SIZE];
        size_t observed_size = 0u;
        game_replay_result result;
        const game_replay_status status = game_replay_execute(
            elf, elf_size, expectations, expectations_size, mode, observed, sizeof(observed),
            &observed_size, &result);
        if (status != GAME_REPLAY_EXPECTED_MISMATCH || result.retired != expected_retired ||
            observed_size != 0u || result.checks == 0u || strcmp(result.diagnostic, marker) != 0) {
            fprintf(stderr, "GAME_OUTPUT_HARNESS_FAIL control=%s status=%u retired=%" PRIu64
                            " reason=%s\n", argv[3], (unsigned)status, result.retired,
                    result.diagnostic);
            return 1;
        }
        fprintf(stderr, "%s\n", marker);
        return 42;
    }
    if (argc != 3) {
        fputs("GAME_OUTPUT_HARNESS_FAIL argument-count\n", stderr);
        return 2;
    }

    uint32_t checks[sizeof(cases) / sizeof(cases[0])];
    for (size_t index = 0; index < sizeof(cases) / sizeof(cases[0]); ++index) {
        game_replay_result result;
        if (!run_case(&cases[index], elf, elf_size, expectations, expectations_size, &result)) return 1;
        checks[index] = result.checks;
    }

    printf("{\"ndebug\":%s,\"cases\":[",
#ifdef NDEBUG
           "true"
#else
           "false"
#endif
    );
    for (size_t index = 0; index < sizeof(cases) / sizeof(cases[0]); ++index) {
        printf("%s{\"name\":\"%s\",\"checks\":%" PRIu32 ",\"retired\":%" PRIu64
               ",\"status\":\"passed\"}", index == 0u ? "" : ",", cases[index].name,
               checks[index], cases[index].retired);
    }
    fputs("]}\n", stdout);
    return 0;
}
