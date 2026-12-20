/* Public-API replay of the exact admitted homebrew-audio-1 game at frozen guest ticks. */
#include "gamecubicle/gamecubicle.h"
#include "game_replay_fixture.h"
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define COUNT(array) (sizeof(array) / sizeof((array)[0]))

enum { CHECKPOINT_COUNT = 15, SAMPLE_COUNT = 14, MAILBOX_WORD_COUNT = 10 };
static const uint64_t TICKS_PER_RETIRED = UINT64_C(3);
static const uint64_t MAX_TOTAL_RETIRED = UINT64_C(6162156);
static const uint64_t FIRST_FIELD_TICK = UINT64_C(8108100);
static const uint64_t FIELD_STEP_TICKS = UINT64_C(741312);
static const uint64_t SET_OFFSET_TICKS = UINT64_C(30000);
static const uint64_t POLL_OFFSET_TICKS = UINT64_C(231660);
static const uint64_t SERVICE_WINDOW_TICKS = UINT64_C(9000);
static const uint32_t MAILBOX_ADDRESS = UINT32_C(0x80011500);
static const uint32_t GAME_ENTRY = UINT32_C(0x80003100);
static const size_t GAME_ENTRY_FILE_OFFSET = 0x94u;
static const uint8_t ORIGINAL_ENTRY_WORD[4] = {0x3c, 0x60, 0xcc, 0x00};
static const uint8_t UNSUPPORTED_ENTRY_WORD[4] = {0x00, 0x00, 0x00, 0x00};

static const char *active = "game_guest_replay";
static unsigned checks;
static uint64_t retired_total;

static int read_time(gc_machine *machine, gc_guest_time *time_out) {
    memset(time_out, 0, sizeof(*time_out));
    time_out->struct_size = (uint32_t)sizeof(*time_out);
    if (gc_read_guest_time(machine, time_out) != GC_OK ||
        time_out->ticks_per_retired != TICKS_PER_RETIRED) {
        fprintf(stderr, "%s: invalid guest time mapping\n", active);
        return 0;
    }
    return 1;
}

static int advance_to(gc_machine *machine, uint64_t target_tick) {
    gc_guest_time now;
    if (!read_time(machine, &now)) return 0;
    ++checks;
    if (target_tick < now.ticks || target_tick % TICKS_PER_RETIRED != 0 ||
        now.ticks % TICKS_PER_RETIRED != 0) {
        fprintf(stderr, "%s: backwards, unaligned, or out-of-tape target tick=%" PRIu64
                        " now=%" PRIu64 "\n", active, target_tick, now.ticks);
        return 0;
    }
    const uint64_t delta = target_tick - now.ticks;
    const uint64_t instructions = delta / TICKS_PER_RETIRED;
    if (instructions > MAX_TOTAL_RETIRED - retired_total) {
        fprintf(stderr, "%s: total retirement limit exceeded\n", active);
        return 0;
    }
    const uint64_t chunks = (instructions + GC_MAX_BUDGET - 1u) / GC_MAX_BUDGET;
    uint64_t remaining = instructions;
    for (uint64_t chunk = 0; chunk < chunks; ++chunk) {
        const uint32_t request = remaining > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)remaining;
        gc_progress progress;
        const uint64_t before = now.ticks;
        memset(&progress, 0, sizeof(progress));
        if (request == 0 || gc_advance(machine, request, &progress) != GC_OK ||
            progress.retired != request || progress.stop != GC_BUDGET_EXHAUSTED) {
            fprintf(stderr, "%s: advance failed target=%" PRIu64 " requested=%u retired=%u stop=%u pc=%08x\n",
                    active, target_tick, request, progress.retired, (unsigned)progress.stop, progress.pc);
            return 0;
        }
        retired_total += request;
        remaining -= request;
        if (!read_time(machine, &now) || now.ticks != before + (uint64_t)request * TICKS_PER_RETIRED) {
            fprintf(stderr, "%s: non-monotonic or inexact tick after target=%" PRIu64 "\n", active, target_tick);
            return 0;
        }
        ++checks;
    }
    ++checks;
    if (remaining != 0 || now.ticks != target_tick) {
        fprintf(stderr, "%s: failed exact target tick=%" PRIu64 " observed=%" PRIu64 "\n",
                active, target_tick, now.ticks);
        return 0;
    }
    return 1;
}

static int read_words(gc_machine *machine, uint32_t words[MAILBOX_WORD_COUNT]) {
    uint8_t bytes[MAILBOX_WORD_COUNT * 4u];
    if (gc_read_memory(machine, MAILBOX_ADDRESS, bytes, sizeof(bytes)) != GC_OK) {
        fprintf(stderr, "%s: mailbox read failed\n", active);
        return 0;
    }
    for (size_t i = 0; i < MAILBOX_WORD_COUNT; ++i) {
        const size_t offset = i * 4u;
        words[i] = ((uint32_t)bytes[offset] << 24) | ((uint32_t)bytes[offset + 1] << 16) |
                   ((uint32_t)bytes[offset + 2] << 8) | (uint32_t)bytes[offset + 3];
    }
    return 1;
}

static int compare_mailbox(gc_machine *machine, const struct game_checkpoint *checkpoint,
                           const uint32_t expected[MAILBOX_WORD_COUNT], int wrong_control) {
    uint32_t observed[MAILBOX_WORD_COUNT];
    if (!read_words(machine, observed)) return 0;
    gc_guest_time now;
    if (!read_time(machine, &now)) return 0;
    for (size_t i = 0; i < MAILBOX_WORD_COUNT; ++i) {
        ++checks;
        if (observed[i] != expected[i]) {
            if (wrong_control && strcmp(checkpoint->name, "boot") == 0 && i == 9u &&
                observed[i] == 0u && expected[i] == 1u) return 2;
            fprintf(stderr, "%s: checkpoint=%s word=%s[%zu] tick=%" PRIu64
                            " observed=%" PRIu32 " expected=%" PRIu32 "\n",
                    active, checkpoint->name, game_word_names[i], i, now.ticks, observed[i], expected[i]);
            return 0;
        }
    }
    return 1;
}

static uint16_t read_be16(const uint8_t *bytes) {
    return (uint16_t)(((uint16_t)bytes[0] << 8) | (uint16_t)bytes[1]);
}

static uint32_t read_be32(const uint8_t *bytes) {
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16) |
           ((uint32_t)bytes[2] << 8) | (uint32_t)bytes[3];
}

static int admitted_entry_layout_is_exact(void) {
    const uint8_t *elf = game_fixture;
    const size_t elf_size = GAME_FIXTURE_SIZE;
    const size_t elf_header_size = 52u;
    const size_t program_header_size = 32u;
    if (elf_size < elf_header_size || elf[0] != 0x7fu || elf[1] != 'E' || elf[2] != 'L' ||
        elf[3] != 'F' || elf[4] != 1u || elf[5] != 2u || elf[6] != 1u ||
        read_be16(elf + 16u) != 2u || read_be16(elf + 18u) != 20u ||
        read_be32(elf + 20u) != 1u || read_be32(elf + 24u) != GAME_ENTRY ||
        read_be16(elf + 40u) != elf_header_size ||
        read_be16(elf + 42u) != program_header_size) return 0;

    const uint32_t program_header_offset = read_be32(elf + 28u);
    const uint16_t program_header_count = read_be16(elf + 44u);
    if (program_header_offset < elf_header_size || program_header_offset > elf_size ||
        program_header_count == 0u ||
        (size_t)program_header_count > (elf_size - program_header_offset) / program_header_size) return 0;

    unsigned executable_entry_mappings = 0;
    for (uint16_t index = 0; index < program_header_count; ++index) {
        const size_t header_offset = (size_t)program_header_offset +
                                     (size_t)index * program_header_size;
        const uint8_t *header = elf + header_offset;
        if (read_be32(header) != 1u) continue; /* PT_LOAD */
        const uint32_t file_offset = read_be32(header + 4u);
        const uint32_t virtual_address = read_be32(header + 8u);
        const uint32_t file_size = read_be32(header + 16u);
        const uint32_t flags = read_be32(header + 24u);
        if (file_offset > elf_size || file_size > elf_size - file_offset) return 0;
        if ((flags & 1u) == 0u || GAME_ENTRY < virtual_address) continue; /* PF_X */
        const uint32_t entry_delta = GAME_ENTRY - virtual_address;
        if (entry_delta >= file_size || sizeof(ORIGINAL_ENTRY_WORD) > file_size - entry_delta) continue;
        const size_t mapped_offset = (size_t)file_offset + (size_t)entry_delta;
        if (mapped_offset != GAME_ENTRY_FILE_OFFSET ||
            memcmp(elf + mapped_offset, ORIGINAL_ENTRY_WORD, sizeof(ORIGINAL_ENTRY_WORD)) != 0) return 0;
        ++executable_entry_mappings;
    }
    return executable_entry_mappings == 1u;
}

static int check_sample_count(gc_machine *machine, uint32_t expected) {
    uint32_t words[MAILBOX_WORD_COUNT];
    if (!read_words(machine, words)) return 0;
    ++checks;
    if (words[1] != expected) {
        gc_guest_time now;
        (void)read_time(machine, &now);
        fprintf(stderr, "%s: SI sample progress expected=%" PRIu32 " observed=%" PRIu32
                        " tick=%" PRIu64 "\n", active, expected, words[1], now.ticks);
        return 0;
    }
    return 1;
}

static int set_sample(gc_machine *machine, const struct game_sample *sample, uint64_t tick) {
    gc_guest_time before, after;
    if (!read_time(machine, &before) || before.ticks != tick) {
        fprintf(stderr, "%s: sample %" PRIu32 " set at wrong tick\n", active, sample->index);
        return 0;
    }
    gc_pad_port pad;
    memset(&pad, 0, sizeof(pad));
    pad.struct_size = (uint32_t)sizeof(pad);
    pad.device = GC_PAD_STANDARD;
    pad.buttons = sample->a_pressed ? GC_PAD_A : 0;
    pad.stick_x = (int8_t)sample->stick_x;
    if (gc_set_pad_port(machine, 0, &pad) != GC_OK || !read_time(machine, &after) ||
        after.ticks != before.ticks) {
        fprintf(stderr, "%s: sample %" PRIu32 " failed or consumed guest time\n", active, sample->index);
        return 0;
    }
    checks += 2;
    return 1;
}

static int replay(int wrong_boot_mailbox) {
    gc_machine *machine = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF};
    gc_registers registers;
    gc_profile_info profile;
    gc_guest_time time;
    int ok = 0;
    int expected_control = 0;
    retired_total = 0;
    if (gc_create_homebrew_ex(&options, game_fixture, GAME_FIXTURE_SIZE, &machine) != GC_OK || machine == NULL) {
        fprintf(stderr, "%s: admitted ELF failed to load\n", active);
        goto done;
    }
    memset(&profile, 0, sizeof(profile));
    if (gc_query_profile(machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_AUDIO ||
        profile.name == NULL || strcmp(profile.name, GC_HOMEBREW_AUDIO_PROFILE) != 0) {
        fprintf(stderr, "%s: profile identity mismatch\n", active);
        goto done;
    }
    ++checks;
    memset(&registers, 0, sizeof(registers));
    if (gc_read_registers(machine, &registers) != GC_OK || registers.pc != UINT32_C(0x80003100)) {
        fprintf(stderr, "%s: entry PC mismatch\n", active);
        goto done;
    }
    ++checks;
    if (!read_time(machine, &time) || time.ticks != 0) {
        fprintf(stderr, "%s: initial guest tick mismatch\n", active);
        goto done;
    }
    ++checks;
    if (!advance_to(machine, FIRST_FIELD_TICK)) goto done;
    uint32_t boot_expected[MAILBOX_WORD_COUNT];
    memcpy(boot_expected, game_checkpoints[0].words, sizeof(boot_expected));
    if (wrong_boot_mailbox) boot_expected[9] = 1u;
    const int boot_result = compare_mailbox(machine, &game_checkpoints[0], boot_expected,
                                            wrong_boot_mailbox);
    if (boot_result == 2) {
        if (retired_total != FIRST_FIELD_TICK / TICKS_PER_RETIRED) {
            fprintf(stderr, "%s: wrong-mailbox control stopped after unexpected retirement=%" PRIu64 "\n",
                    active, retired_total);
            goto done;
        }
        expected_control = 1;
        goto done;
    }
    if (boot_result != 1) goto done;

    for (size_t index = 0; index < SAMPLE_COUNT; ++index) {
        const struct game_sample *sample = &game_samples[index];
        const uint64_t field_tick = FIRST_FIELD_TICK + (uint64_t)index * FIELD_STEP_TICKS;
        const uint64_t set_tick = field_tick + SET_OFFSET_TICKS;
        const uint64_t poll_tick = field_tick + POLL_OFFSET_TICKS;
        if (!advance_to(machine, set_tick) || !set_sample(machine, sample, set_tick) ||
            !advance_to(machine, poll_tick) || !check_sample_count(machine, (uint32_t)index) ||
            !advance_to(machine, poll_tick + SERVICE_WINDOW_TICKS) ||
            !check_sample_count(machine, (uint32_t)(index + 1u)) ||
            !advance_to(machine, FIRST_FIELD_TICK + (uint64_t)(index + 1u) * FIELD_STEP_TICKS) ||
            !compare_mailbox(machine, &game_checkpoints[index + 1u],
                             game_checkpoints[index + 1u].words, 0)) goto done;
    }
    if (retired_total != MAX_TOTAL_RETIRED || game_checkpoints[CHECKPOINT_COUNT - 1].tick != UINT64_C(18486468)) {
        fprintf(stderr, "%s: final bound/checkpoint mismatch\n", active);
        goto done;
    }
    ok = 1;
done:
    gc_destroy(machine);
    return expected_control ? 2 : ok;
}

static int same_registers(const gc_registers *a, const gc_registers *b) {
    for (size_t i = 0; i < COUNT(a->gpr); ++i)
        if (a->gpr[i] != b->gpr[i]) return 0;
    return a->cr == b->cr && a->pc == b->pc;
}

static int same_time(const gc_guest_time *a, const gc_guest_time *b) {
    return a->struct_size == b->struct_size && a->ticks_per_second == b->ticks_per_second &&
           a->ticks_per_retired == b->ticks_per_retired && a->model_version == b->model_version &&
           a->ticks == b->ticks && a->timebase == b->timebase;
}

static int unsupported_entry(void) {
    gc_machine *machine = NULL;
    uint8_t image[GAME_FIXTURE_SIZE];
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF};
    gc_registers before_registers, after_registers;
    gc_guest_time before_time, after_time;
    uint8_t before_mailbox[MAILBOX_WORD_COUNT * 4u], after_mailbox[MAILBOX_WORD_COUNT * 4u];
    uint8_t entry_bytes[4];
    const size_t offset = GAME_ENTRY_FILE_OFFSET;
    int ok = 0;

    ++checks;
    if (!admitted_entry_layout_is_exact() || GAME_FIXTURE_SIZE < offset + sizeof(entry_bytes) ||
        memcmp(game_fixture + offset, ORIGINAL_ENTRY_WORD, sizeof(entry_bytes)) != 0) {
        fprintf(stderr, "%s: admitted ELF entry word/offset mismatch\n", active);
        goto done;
    }
    memcpy(image, game_fixture, sizeof(image));
    memset(image + offset, 0, sizeof(entry_bytes));
    if (gc_create_homebrew_ex(&options, image, sizeof(image), &machine) != GC_OK || machine == NULL) {
        fprintf(stderr, "%s: private unsupported-form ELF failed to load\n", active);
        goto done;
    }
    if (gc_read_registers(machine, &before_registers) != GC_OK || before_registers.pc != GAME_ENTRY ||
        !read_time(machine, &before_time) || before_time.ticks != 0 ||
        gc_read_memory(machine, MAILBOX_ADDRESS, before_mailbox, sizeof(before_mailbox)) != GC_OK ||
        gc_read_memory(machine, GAME_ENTRY, entry_bytes, sizeof(entry_bytes)) != GC_OK ||
        memcmp(entry_bytes, UNSUPPORTED_ENTRY_WORD, sizeof(entry_bytes)) != 0) {
        fprintf(stderr, "%s: unsupported-form baseline mismatch\n", active);
        goto done;
    }
    checks += 4;
    for (unsigned call = 0; call < 2; ++call) {
        const uint32_t budget = call == 0 ? 1u : 4u;
        gc_progress progress;
        memset(&progress, 0, sizeof(progress));
        if (gc_advance(machine, budget, &progress) != GC_OK || progress.stop != GC_UNSUPPORTED ||
            progress.pc != GAME_ENTRY || progress.instruction != 0u || progress.retired != 0u ||
            gc_read_registers(machine, &after_registers) != GC_OK ||
            !same_registers(&before_registers, &after_registers) || !read_time(machine, &after_time) ||
            !same_time(&before_time, &after_time) ||
            gc_read_memory(machine, MAILBOX_ADDRESS, after_mailbox, sizeof(after_mailbox)) != GC_OK ||
            memcmp(before_mailbox, after_mailbox, sizeof(before_mailbox)) != 0 ||
            gc_read_memory(machine, GAME_ENTRY, entry_bytes, sizeof(entry_bytes)) != GC_OK ||
            memcmp(entry_bytes, UNSUPPORTED_ENTRY_WORD, sizeof(entry_bytes)) != 0) {
            fprintf(stderr, "%s: unsupported stop call %u was not sticky/side-effect-free\n", active, call + 1u);
            goto done;
        }
        checks += 8;
    }
    ok = 1;
done:
    gc_destroy(machine);
    return ok;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--wrong-mailbox") == 0) {
        active = "game_guest_wrong_mailbox";
        checks = 0;
        const int result = replay(1);
        if (result == 2) {
            fputs("EXPECTED_GAME_WRONG_MAILBOX checkpoint=boot word=score observed=0 expected=1\n", stderr);
            return 42;
        }
        return 1;
    }
    if (argc == 2 && strcmp(argv[1], "--unsupported-entry") == 0) {
        active = "game_guest_unsupported_entry_control";
        checks = 0;
        if (!unsupported_entry()) return 1;
        fputs("EXPECTED_GAME_UNSUPPORTED_ENTRY pc=80003100 instruction=00000000 retired=0 sticky=1\n", stderr);
        return 42;
    }
    if (argc != 1) return 2;
    active = "game_guest_replay";
    checks = 0;
    const int replay_checks = replay(0);
    if (replay_checks != 1 || checks == 0) return 1;
    const unsigned replay_case_checks = checks;
    const uint64_t replay_retired = retired_total;
    active = "game_guest_unsupported_entry";
    checks = 0;
    if (!unsupported_entry() || checks == 0) return 1;
    const unsigned unsupported_case_checks = checks;
    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"game_guest_replay\",\"checks\":%u,\"retired\":%" PRIu64 ",\"status\":\"passed\"},{\"name\":\"game_guest_unsupported_entry\",\"checks\":%u,\"retired\":0,\"status\":\"passed\"}]}\n",
#ifdef NDEBUG
           "true",
#else
           "false",
#endif
           replay_case_checks, replay_retired, unsupported_case_checks);
    return 0;
}
