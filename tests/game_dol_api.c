/* Exact admitted Phase 29 DOL: direct-entry, source boot and XFB tracer. */
#include "gamecubicle/gamecubicle.h"
#include "game_dol_fixture.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { RAM_CHUNK = 65536 };
static const uint64_t BOOT_RETIRED = UINT64_C(2702700);
static const uint32_t BOOT_TICKS_PER_RETIRED = 3u;

static int fail(const char *name, const char *detail) {
    fprintf(stderr, "DOL_API_FAIL case=%s detail=%s\n", name, detail);
    return 1;
}

static int inspect_entry(gc_machine *machine, uint64_t audio_generation, int report) {
    gc_registers regs;
    gc_control_registers control;
    gc_count_registers count;
    gc_guest_time time = {.struct_size = sizeof(time)};
    if (gc_read_registers(machine, &regs) != GC_OK || regs.pc != UINT32_C(0x80003100) || regs.cr != 0)
        return fail("entry.registers", "pc_or_cr");
    for (size_t i = 0; i < 32; ++i) if (regs.gpr[i] != 0) return fail("entry.registers", "gpr_nonzero");
    if (gc_read_control_registers(machine, &control) != GC_OK || control.lr != 0 ||
        gc_read_count_registers(machine, &count) != GC_OK || count.ctr != 0)
        return fail("entry.registers", "lr_or_ctr_nonzero");
    if (gc_read_guest_time(machine, &time) != GC_OK || time.ticks != 0 || time.timebase != 0 ||
        time.ticks_per_retired != BOOT_TICKS_PER_RETIRED)
        return fail("entry.time", "not_zero_or_unexpected_model");
    unsigned char buffer[RAM_CHUNK];
    for (uint32_t offset = 0; offset < GC_HOMEBREW_RAM_SIZE; offset += sizeof(buffer)) {
        size_t length = GC_HOMEBREW_RAM_SIZE - offset;
        if (length > sizeof(buffer)) length = sizeof(buffer);
        if (gc_read_memory(machine, GC_HOMEBREW_RAM_BASE + offset, buffer, length) != GC_OK)
            return fail("entry.ram", "read_refused");
        for (size_t i = 0; i < length; ++i) {
            uint32_t address = GC_HOMEBREW_RAM_BASE + offset + (uint32_t)i;
            unsigned char expected = 0;
            for (size_t section = 0; section < 2; ++section) {
                uint32_t base = game_dol_sections[section].address;
                if (address >= base && address - base < game_dol_sections[section].size) {
                    expected = game_dol[game_dol_sections[section].offset + address - base];
                    break;
                }
            }
            if (address >= GAME_DOL_BSS_ADDRESS && address - GAME_DOL_BSS_ADDRESS < GAME_DOL_BSS_SIZE)
                expected = 0;
            if (buffer[i] != expected) return fail("entry.ram", "image_extent_mismatch");
        }
    }
    gc_video_info video = {.struct_size = sizeof(video)};
    if (gc_query_video(machine, &video) != GC_NO_FRAME) return fail("entry.video", "unexpected_frame");
    gc_audio_info audio = {.struct_size = sizeof(audio)};
    if (gc_query_audio(machine, &audio) != GC_OK || audio.generation != audio_generation || audio.end_serial != 0)
        return fail("entry.audio", "not_empty_expected_generation");
    if (audio.refused_blocks != 0) return fail("entry.audio", "refusal_count_nonzero");
    if (report) printf("DOL_API_ENTRY_PASS profile=5 ticks=0 sections=2 bss=1320 ram=25165824 generation=%" PRIu64 "\n",
                       audio_generation);
    return 0;
}

struct service_expectation {
    uint32_t pc, instruction, address, value;
    uint8_t width, store;
    const char *name;
};

static const struct service_expectation startup_services[] = {
    {UINT32_C(0x80003108), UINT32_C(0xb0835030), UINT32_C(0xcc005030), 0x0001, 2, 1, "dsp_address_high"},
    {UINT32_C(0x80003110), UINT32_C(0xb0835032), UINT32_C(0xcc005032), 0x1400, 2, 1, "dsp_address_low"},
    {UINT32_C(0x80003118), UINT32_C(0xb0835036), UINT32_C(0xcc005036), 0x8001, 2, 1, "dsp_dma_enable"},
    {UINT32_C(0x80003ab0), UINT32_C(0x935b13f6), UINT32_C(0xcc006400), 0x400300, 4, 1, "si_outbuf"},
    {UINT32_C(0x80003ab8), UINT32_C(0x907b1426), UINT32_C(0xcc006430), 0x200080, 4, 1, "si_poll"},
    {UINT32_C(0x80003ac0), UINT32_C(0xb07bcff6), UINT32_C(0xcc002000), 0x00c0, 2, 1, "vi_first_register"},
    {UINT32_C(0x80003884), UINT32_C(0x95070004), UINT32_C(0x80011000), 0x10801080, 4, 1, "first_xfb_word"},
    {UINT32_C(0x80003b6c), UINT32_C(0xa07b0000), UINT32_C(0xcc00500a), 0, 2, 0, "first_dsp_status"},
    {UINT32_C(0x80003b78), UINT32_C(0xb29b0000), UINT32_C(0xcc00500a), 0x000c, 2, 1, "dsp_status_ack"},
    {UINT32_C(0x80003bcc), UINT32_C(0x807b142e), UINT32_C(0xcc006438), 0, 4, 0, "first_si_status"}
};

static uint32_t be32(const unsigned char bytes[4]) {
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16) |
           ((uint32_t)bytes[2] << 8) | bytes[3];
}

static int trace_startup(gc_machine *machine, uint64_t audio_generation) {
    const uint64_t cutoff = GAME_DOL_FIRST_CAPTURE_TICK + UINT64_C(9000);
    size_t next_service = 0;
    uint32_t observed_dsp_status = 0;
    uint32_t observed_si_status = UINT32_MAX;
    int saw_dsp_status = 0;
    while (1) {
        gc_guest_time time = {.struct_size = sizeof(time)};
        gc_registers before;
        if (gc_read_guest_time(machine, &time) != GC_OK || gc_read_registers(machine, &before) != GC_OK)
            return fail("startup.inspect", "public_inspection_refused");
        if (time.ticks >= cutoff) break;
        if (next_service == 8 && before.pc == startup_services[9].pc) {
            if (observed_dsp_status & UINT32_C(8))
                return fail("startup.dsp_ack", "status_set_but_ack_skipped");
            ++next_service; /* The source acknowledges only when DSPCSR reports the status bit. */
        }
        unsigned char instruction_bytes[4];
        if (gc_read_memory(machine, before.pc, instruction_bytes, sizeof(instruction_bytes)) != GC_OK)
            return fail("startup.instruction", "fetch_inspection_refused");
        uint32_t instruction = be32(instruction_bytes);
        if (next_service < sizeof(startup_services) / sizeof(startup_services[0]) &&
            before.pc == startup_services[next_service].pc) {
            const struct service_expectation *expected = &startup_services[next_service];
            uint32_t primary = instruction >> 26;
            uint32_t rs = (instruction >> 21) & 31u;
            uint32_t ra = (instruction >> 16) & 31u;
            int32_t displacement = (int16_t)(instruction & 0xffffu);
            uint32_t address = (ra == 0 ? 0 : before.gpr[ra]) + (uint32_t)displacement;
            uint32_t store_width = (primary == 44u ? 2u : (primary == 36u || primary == 37u ? 4u : 0u));
            uint32_t load_width = (primary == 40u ? 2u : (primary == 32u ? 4u : 0u));
            if (instruction != expected->instruction || address != expected->address ||
                (expected->store && (store_width != expected->width ||
                                     (expected->width == 2 ? before.gpr[rs] & 0xffffu : before.gpr[rs]) != expected->value)) ||
                (!expected->store && load_width != expected->width)) {
                fprintf(stderr, "DOL_API_FAIL case=startup.service name=%s pc=%08x instruction=%08x address=%08x value=%08x\n",
                        expected->name, before.pc, instruction, address, before.gpr[rs]);
                return 1;
            }
        }
        gc_progress progress = {0};
        gc_status status = gc_advance(machine, 1, &progress);
        if (status != GC_OK || progress.retired != 1 || progress.stop != GC_BUDGET_EXHAUSTED) {
            fprintf(stderr, "DOL_API_FAIL case=startup.first_contact pc=%08x instruction=%08x status=%u stop=%u retired=%u tick=%" PRIu64 "\n",
                    before.pc, instruction, (unsigned)status, (unsigned)progress.stop, progress.retired, time.ticks);
            return 1;
        }
        if (next_service < sizeof(startup_services) / sizeof(startup_services[0]) &&
            before.pc == startup_services[next_service].pc) {
            const struct service_expectation *expected = &startup_services[next_service];
            if (strcmp(expected->name, "first_xfb_word") == 0) {
                unsigned char pixel[4];
                if (gc_read_memory(machine, expected->address, pixel, sizeof(pixel)) != GC_OK ||
                    be32(pixel) != expected->value) return fail("startup.xfb_effect", "first_word_not_written");
            }
            if (strcmp(expected->name, "first_dsp_status") == 0) {
                gc_registers after;
                if (gc_read_registers(machine, &after) != GC_OK) return fail("startup.dsp_status", "register_read_refused");
                observed_dsp_status = after.gpr[(expected->instruction >> 21) & 31u];
                if ((observed_dsp_status & ~UINT32_C(8)) != UINT32_C(4))
                    return fail("startup.dsp_status", "unexpected_status_fields");
                saw_dsp_status = 1;
            }
            if (strcmp(expected->name, "first_si_status") == 0) {
                gc_registers after;
                if (gc_read_registers(machine, &after) != GC_OK) return fail("startup.si_status", "register_read_refused");
                observed_si_status = after.gpr[(expected->instruction >> 21) & 31u];
                if (observed_si_status != 0) return fail("startup.si_status", "reset_sisr_not_zero");
            }
            if (strcmp(expected->name, "dsp_status_ack") == 0 && !saw_dsp_status)
                return fail("startup.dsp_ack", "ack_without_status_read");
            ++next_service;
        }
    }
    if (next_service < 7) return fail("startup.services", "startup_store_missing_before_bound");
    if (!saw_dsp_status) return fail("startup.dsp_status", "first_poll_not_observed_before_bound");
    gc_audio_info audio = {.struct_size = sizeof(audio)};
    if (gc_query_audio(machine, &audio) != GC_OK || audio.generation != audio_generation ||
        audio.refused_blocks != 0 || audio.end_serial != GAME_DOL_FIRST_AUDIO_END_SERIAL)
        return fail("startup.audio", "capture_or_refusal_count_mismatch");
    int16_t samples[2] = {INT16_MIN, INT16_MIN};
    gc_audio_cursor cursor = {.generation = audio.generation, .serial = 0};
    gc_audio_read_info read = {.struct_size = sizeof(read)};
    if (gc_read_audio(machine, cursor, &read, samples, 1) != GC_OK || read.frames_read != 1 ||
        read.source_kind != GAME_DOL_FIRST_AUDIO_SOURCE || read.first_frame_tick != GAME_DOL_FIRST_PCM_TICK ||
        read.rate_numerator != UINT32_C(486000000) || read.ticks_per_frame != UINT32_C(10116))
        { fprintf(stderr, "DOL_API_FAIL case=startup.audio detail=first_pcm_metadata_mismatch frames=%u source=%u tick=%" PRIu64 " rate=%u period=%u serial=%" PRIu64 " end=%" PRIu64 "\n",
                  read.frames_read, read.source_kind, read.first_frame_tick, read.rate_numerator,
                  read.ticks_per_frame, read.first_frame_serial, audio.end_serial); return 1; }
    printf("DOL_API_STARTUP_PASS services=%zu dsp_status=%08x si_status=%08x capture_tick=%" PRIu64
           " pcm_tick=%" PRIu64 " source=PCM refused=0\n",
           next_service, observed_dsp_status, observed_si_status,
           (uint64_t)GAME_DOL_FIRST_CAPTURE_TICK, read.first_frame_tick);
    return 0;
}

static int run_boot(gc_machine *machine, int wrong_score) {
    uint32_t expected[10];
    memcpy(expected, game_dol_boot_mailbox, sizeof(expected));
    if (wrong_score) expected[9] = 1;
    gc_guest_time before = {.struct_size = sizeof(before)};
    if (gc_read_guest_time(machine, &before) != GC_OK || before.ticks > GAME_DOL_BOOT_TICK ||
        before.ticks_per_retired == 0 ||
        (GAME_DOL_BOOT_TICK - before.ticks) % before.ticks_per_retired != 0)
        return fail("boot.time", "unaligned_boot_target");
    uint64_t remaining = (GAME_DOL_BOOT_TICK - before.ticks) / before.ticks_per_retired;
    if (remaining + before.ticks / before.ticks_per_retired != BOOT_RETIRED)
        return fail("boot.bound", "retirement_total_mismatch");
    while (remaining != 0) {
        uint32_t request = remaining > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)remaining;
        gc_progress progress = {0};
        if (gc_advance(machine, request, &progress) != GC_OK || progress.retired != request ||
            progress.stop != GC_BUDGET_EXHAUSTED) {
            fprintf(stderr, "DOL_API_FAIL case=boot.advance tick-target=%" PRIu64 " retired=%u stop=%u pc=%08x instruction=%08x\n",
                    (uint64_t)GAME_DOL_BOOT_TICK, progress.retired, (unsigned)progress.stop, progress.pc, progress.instruction);
            return 1;
        }
        remaining -= request;
    }
    gc_guest_time time = {.struct_size = sizeof(time)};
    if (gc_read_guest_time(machine, &time) != GC_OK || time.ticks != GAME_DOL_BOOT_TICK)
        return fail("boot.time", "wrong_tick");
    unsigned char mailbox[40];
    if (gc_read_memory(machine, UINT32_C(0x80011500), mailbox, sizeof(mailbox)) != GC_OK)
        return fail("boot.mailbox", "read_refused");
    for (size_t i = 0; i < 10; ++i) {
        uint32_t observed = ((uint32_t)mailbox[4*i] << 24) | ((uint32_t)mailbox[4*i+1] << 16) |
                           ((uint32_t)mailbox[4*i+2] << 8) | mailbox[4*i+3];
        if (observed != expected[i]) {
            if (wrong_score && i == 9 && observed == 0 && expected[i] == 1) {
                printf("EXPECTED_DOL_WRONG_RESULT checkpoint=boot word=score observed=0 expected=1\n");
                return 42;
            }
            fprintf(stderr, "DOL_API_FAIL case=boot.mailbox word=%s observed=%" PRIu32 " expected=%" PRIu32 "\n",
                    game_dol_word_names[i], observed, expected[i]);
            return 1;
        }
    }
    unsigned char pixels[GAME_DOL_BOOT_FIELD_BYTES];
    gc_video_info video = {.struct_size = sizeof(video)};
    if (gc_read_video(machine, &video, pixels, sizeof(pixels)) != GC_OK ||
        video.flags != 0 || video.format != GC_VIDEO_YUYV422 || video.width != 32 || video.height != 12 ||
        video.stride_bytes != 64 || video.required_bytes != sizeof(pixels) || video.parity != 0 ||
        video.field_serial != 1 || video.latch_tick != GAME_DOL_BOOT_TICK ||
        memcmp(pixels, game_dol_boot_xfb, sizeof(pixels)) != 0)
        return fail("boot.software_xfb", "metadata_or_bytes_mismatch");
    printf("DOL_API_BOOT_PASS tick=8108100 retired=%" PRIu64 " mailbox=10 software_xfb=768\n",
           (uint64_t)GAME_DOL_BOOT_TICK / BOOT_TICKS_PER_RETIRED);
    return 0;
}

enum { SMALL_PARTS = 5, REPLAY_CALL_LIMIT = 10000 };
static const uint32_t small_parts[SMALL_PARTS] = {137u, 509u, 83u, 1021u, 2047u};
static const uint64_t FIRST_POLL_OFFSET = UINT64_C(231660);
static const uint64_t POLL_SERVICE_TICKS = UINT64_C(9000);
static const uint32_t EXPECTED_SI_HIGH[4] = {
    UINT32_C(0x01804080), UINT32_C(0x00804080),
    UINT32_C(0x01806080), UINT32_C(0x00806080)
};
static const uint32_t EXPECTED_SI_LOW = UINT32_C(0x80800000);

static int read_time(gc_machine *machine, gc_guest_time *time) {
    memset(time, 0, sizeof(*time));
    time->struct_size = sizeof(*time);
    return gc_read_guest_time(machine, time) == GC_OK && time->ticks_per_retired == BOOT_TICKS_PER_RETIRED;
}

static int read_mailbox(gc_machine *machine, uint32_t words[10]) {
    unsigned char bytes[40];
    if (gc_read_memory(machine, UINT32_C(0x80011500), bytes, sizeof(bytes)) != GC_OK) return 0;
    for (size_t i = 0; i < 10; ++i) words[i] = be32(bytes + 4 * i);
    return 1;
}

static int advance_partition(gc_machine *machine, uint64_t target, int small,
                             uint64_t *retired, uint32_t *calls) {
    gc_guest_time now;
    if (!read_time(machine, &now) || target < now.ticks || target % BOOT_TICKS_PER_RETIRED != 0 ||
        now.ticks % BOOT_TICKS_PER_RETIRED != 0) {
        fprintf(stderr, "DOL_API_FAIL case=replay.target tick=%" PRIu64 "\n", target);
        return 0;
    }
    uint64_t remaining = (target - now.ticks) / BOOT_TICKS_PER_RETIRED;
    unsigned part = 0;
    while (remaining != 0) {
        if (*calls >= REPLAY_CALL_LIMIT || *retired + remaining > UINT64_C(3691116))
            return fail("replay.bound", "call_or_retirement_limit");
        uint32_t request = remaining > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)remaining;
        if (small && request > small_parts[part++ % SMALL_PARTS])
            request = small_parts[(part - 1u) % SMALL_PARTS];
        gc_progress progress = {0};
        uint64_t before = now.ticks;
        gc_status status = gc_advance(machine, request, &progress);
        ++*calls;
        if (status == GC_OK && progress.retired == 0) {
            fprintf(stderr, "DOL_API_FAIL case=replay.no_progress requested=%u tick=%" PRIu64 "\n", request, before);
            return 0;
        }
        if (status != GC_OK || progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != request) {
            fprintf(stderr, "DOL_API_FAIL case=replay.advance_failure status=%u stop=%u requested=%u retired=%u tick=%" PRIu64 "\n",
                    (unsigned)status, (unsigned)progress.stop, request, progress.retired, before);
            return 0;
        }
        *retired += request;
        remaining -= request;
        if (!read_time(machine, &now) || now.ticks != before + (uint64_t)request * BOOT_TICKS_PER_RETIRED)
            return fail("replay.advance", "time_mismatch");
    }
    return now.ticks == target || (read_time(machine, &now) && now.ticks == target);
}

static int checkpoint_matches(gc_machine *machine, size_t index) {
    const struct game_dol_checkpoint *expected = &game_dol_checkpoints[index];
    uint32_t words[10];
    gc_guest_time time;
    if (!read_time(machine, &time) || time.ticks != expected->tick || !read_mailbox(machine, words))
        return fail("replay.checkpoint", "time_or_mailbox_read");
    for (size_t i = 0; i < 10; ++i) if (words[i] != expected->words[i]) {
        fprintf(stderr, "DOL_API_FAIL case=replay.checkpoint name=%s field=%s tick=%" PRIu64
                        " observed=%08" PRIx32 " expected=%08" PRIx32 "\n",
                expected->name, game_dol_word_names[i], time.ticks, words[i], expected->words[i]);
        return 0;
    }
    unsigned char pixels[768];
    gc_video_info video = {.struct_size = sizeof(video)};
    if (gc_read_video(machine, &video, pixels, sizeof(pixels)) != GC_OK || video.flags != 0 ||
        video.format != GC_VIDEO_YUYV422 || video.width != expected->width ||
        video.height != expected->height || video.stride_bytes != expected->stride_bytes ||
        video.required_bytes != expected->required_bytes || video.parity != expected->parity ||
        video.field_serial != expected->serial || video.latch_tick != expected->tick ||
        memcmp(pixels, expected->field, sizeof(pixels)) != 0) {
        fprintf(stderr, "DOL_API_FAIL case=replay.checkpoint name=%s field=video tick=%" PRIu64 "\n",
                expected->name, time.ticks);
        return 0;
    }
    gc_pad_output output = {.struct_size = sizeof(output)};
    if (gc_read_pad_output(machine, 0, &output) != GC_OK || output.motor != expected->motor ||
        output.generation != expected->generation || output.reserved != 0 ||
        output.change_tick != expected->change_tick)
        return fail("replay.checkpoint", "pad_output_mismatch");
    return 1;
}

static int observe_si_reads(gc_machine *machine, size_t event_index, uint64_t poll_tick,
                            uint64_t *retired, uint32_t *calls) {
    int high_seen = 0, low_seen = 0;
    for (uint64_t elapsed = 0; elapsed <= POLL_SERVICE_TICKS; elapsed += BOOT_TICKS_PER_RETIRED) {
        gc_registers regs;
        gc_guest_time time;
        if (gc_read_registers(machine, &regs) != GC_OK || !read_time(machine, &time))
            return fail("replay.si", "inspection_refused");
        if (regs.pc == UINT32_C(0x80003bf8) || regs.pc == UINT32_C(0x80003bfc)) {
            unsigned char bytes[4];
            if (gc_read_memory(machine, regs.pc, bytes, sizeof(bytes)) != GC_OK)
                return fail("replay.si", "guest_instruction_read");
            uint32_t instruction = be32(bytes);
            uint32_t target = regs.pc == UINT32_C(0x80003bf8) ? 4u : 5u;
            if ((instruction >> 26) != 32u || ((instruction >> 21) & 31u) != target)
                return fail("replay.si", "unexpected_guest_load");
            gc_progress progress = {0};
            if (*calls >= REPLAY_CALL_LIMIT || *retired >= UINT64_C(3691116))
                return fail("replay.bound", "observation_call_or_retirement_limit");
            if (gc_advance(machine, 1, &progress) != GC_OK || progress.retired != 1 ||
                progress.stop != GC_BUDGET_EXHAUSTED || gc_read_registers(machine, &regs) != GC_OK)
                return fail("replay.si", "guest_load_step_failed");
            ++*retired; ++*calls;
            uint32_t expected = target == 4u ? EXPECTED_SI_HIGH[event_index] : EXPECTED_SI_LOW;
            if (regs.gpr[target] != expected) {
                fprintf(stderr, "DOL_API_FAIL case=replay.si field=%s tick=%" PRIu64
                                " observed=%08" PRIx32 " expected=%08" PRIx32 "\n",
                        target == 4u ? "INBUFH" : "INBUFL", time.ticks,
                        regs.gpr[target], expected);
                return 0;
            }
            if (target == 4u) high_seen = 1; else low_seen = 1;
        } else {
            if (time.ticks >= poll_tick + POLL_SERVICE_TICKS) break;
            gc_progress progress = {0};
            if (*calls >= REPLAY_CALL_LIMIT || *retired >= UINT64_C(3691116))
                return fail("replay.bound", "service_call_or_retirement_limit");
            gc_status status = gc_advance(machine, 1, &progress);
            if (status == GC_OK && progress.retired == 0)
                return fail("replay.si", "service_no_progress");
            if (status != GC_OK || progress.retired != 1 || progress.stop != GC_BUDGET_EXHAUSTED)
                return fail("replay.si", "service_advance_failure");
            ++*retired; ++*calls;
        }
        if (high_seen && low_seen) return 1;
    }
    return fail("replay.si", "guest_reads_outside_service_window");
}

static int replay_dol(int small) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    gc_machine *machine = NULL;
    uint64_t retired = 0;
    uint32_t calls = 0;
    if (gc_create_homebrew_ex(&options, game_dol, GAME_DOL_SIZE, &machine) != GC_OK || machine == NULL)
        return fail("replay.create", "exact_dol_rejected");
    int ok = 0;
    if (!advance_partition(machine, game_dol_checkpoints[0].tick, small, &retired, &calls) ||
        !checkpoint_matches(machine, 0)) goto done;
    for (size_t i = 0; i < 4; ++i) {
        const struct game_dol_event *event = &game_dol_events[i];
        if (!advance_partition(machine, event->tick, small, &retired, &calls)) goto done;
        gc_guest_time before, after;
        if (!read_time(machine, &before) || before.ticks != event->tick) goto done;
        gc_pad_port pad = {.struct_size = sizeof(pad), .device = GC_PAD_STANDARD,
                           .buttons = event->a_pressed ? GC_PAD_A : 0,
                           .stick_x = (int8_t)event->stick_x};
        if (gc_set_pad_port(machine, 0, &pad) != GC_OK || !read_time(machine, &after) ||
            after.ticks != before.ticks) { fail("replay.event", "set_failed_or_consumed_time"); goto done; }
        const uint64_t poll = game_dol_checkpoints[i].tick + FIRST_POLL_OFFSET;
        if (!advance_partition(machine, poll, small, &retired, &calls)) goto done;
        uint32_t words[10];
        if (!read_mailbox(machine, words) || words[1] != i) {
            fprintf(stderr, "DOL_API_FAIL case=replay.poll name=%s field=sample_count tick=%" PRIu64 "\n",
                    game_dol_checkpoints[i].name, poll); goto done;
        }
        if (!observe_si_reads(machine, i, poll, &retired, &calls) ||
            !advance_partition(machine, poll + POLL_SERVICE_TICKS, small, &retired, &calls) ||
            !read_mailbox(machine, words) || words[1] != i + 1u ||
            !advance_partition(machine, game_dol_checkpoints[i + 1u].tick, small, &retired, &calls) ||
            !checkpoint_matches(machine, i + 1u)) goto done;
    }
    if (retired != UINT64_C(3691116) || calls > REPLAY_CALL_LIMIT) {
        fail("replay.bound", "final_retirement_or_call_count"); goto done;
    }
    printf("DOL_API_REPLAY_PASS partition=%s checkpoints=5 samples=4 retired=%" PRIu64 " calls=%u\n",
           small ? "small" : "large", retired, calls);
    ok = 1;
done:
    gc_destroy(machine);
    return ok;
}

static int wrong_bound_control(void) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    const uint64_t target = game_dol_checkpoints[4].tick;
    const uint64_t shorter_bound = target - BOOT_TICKS_PER_RETIRED;
    gc_machine *machine = NULL;
    gc_registers before_regs, after_regs;
    gc_control_registers before_control, after_control;
    gc_count_registers before_count, after_count;
    gc_guest_time before_time, after_time;
    if (gc_create_homebrew_ex(&options, game_dol, GAME_DOL_SIZE, &machine) != GC_OK || machine == NULL)
        return fail("wrong_bound.create", "rejected");
    uint64_t retired = 0; uint32_t calls = 0;
    int valid = advance_partition(machine, shorter_bound, 0, &retired, &calls) &&
        gc_read_registers(machine, &before_regs) == GC_OK && read_time(machine, &before_time) &&
        gc_read_control_registers(machine, &before_control) == GC_OK &&
        gc_read_count_registers(machine, &before_count) == GC_OK &&
        before_time.ticks == shorter_bound && target == shorter_bound + BOOT_TICKS_PER_RETIRED;
    /* The harness cap rejects the next one-instruction request before calling the machine. */
    if (valid && target > shorter_bound) {
        valid = gc_read_registers(machine, &after_regs) == GC_OK && read_time(machine, &after_time) &&
                gc_read_control_registers(machine, &after_control) == GC_OK &&
                gc_read_count_registers(machine, &after_count) == GC_OK && after_time.ticks == before_time.ticks &&
                before_regs.cr == after_regs.cr && before_regs.pc == after_regs.pc &&
                before_control.lr == after_control.lr && before_count.ctr == after_count.ctr;
        for (size_t i = 0; valid && i < 32; ++i) valid = before_regs.gpr[i] == after_regs.gpr[i];
    } else valid = 0;
    gc_destroy(machine);
    if (!valid) return fail("wrong_bound", "cap_control_did_not_preserve_state");
    puts("EXPECTED_DOL_WRONG_BOUND checkpoint=return_one tick=11073348");
    return 42;
}

static int same_state(gc_machine *left, gc_machine *right) {
#define STATE_DIFF(label) do { fprintf(stderr, "DOL_API_STATE_DIFF field=%s\n", label); return 0; } while (0)
    gc_registers lr, rr;
    gc_control_registers lc, rc;
    gc_count_registers ln, rn;
    gc_guest_time lt, rt;
    if (gc_read_registers(left, &lr) != GC_OK || gc_read_registers(right, &rr) != GC_OK ||
        gc_read_control_registers(left, &lc) != GC_OK || gc_read_control_registers(right, &rc) != GC_OK ||
        gc_read_count_registers(left, &ln) != GC_OK || gc_read_count_registers(right, &rn) != GC_OK ||
        !read_time(left, &lt) || !read_time(right, &rt)) STATE_DIFF("inspector_refusal");
    for (size_t i = 0; i < 32; ++i) if (lr.gpr[i] != rr.gpr[i]) STATE_DIFF("gpr");
    if (lr.cr != rr.cr || lr.pc != rr.pc || lc.lr != rc.lr || ln.ctr != rn.ctr ||
        lt.ticks != rt.ticks || lt.timebase != rt.timebase || lt.model_version != rt.model_version ||
        lt.ticks_per_second != rt.ticks_per_second || lt.ticks_per_retired != rt.ticks_per_retired) STATE_DIFF("registers_or_time");

    unsigned char lram[RAM_CHUNK], rram[RAM_CHUNK];
    for (uint32_t offset = 0; offset < GC_HOMEBREW_RAM_SIZE; offset += sizeof(lram)) {
        size_t length = GC_HOMEBREW_RAM_SIZE - offset;
        if (length > sizeof(lram)) length = sizeof(lram);
        if (gc_read_memory(left, GC_HOMEBREW_RAM_BASE + offset, lram, length) != GC_OK ||
            gc_read_memory(right, GC_HOMEBREW_RAM_BASE + offset, rram, length) != GC_OK ||
            memcmp(lram, rram, length) != 0) STATE_DIFF("ram");
    }

    gc_video_info lv = {.struct_size = sizeof(lv)}, rv = {.struct_size = sizeof(rv)};
    gc_status lvs = gc_query_video(left, &lv), rvs = gc_query_video(right, &rv);
    if (lvs != rvs) STATE_DIFF("video_status");
    if (lvs == GC_OK) {
        if (lv.flags != rv.flags || lv.format != rv.format || lv.width != rv.width ||
            lv.height != rv.height || lv.stride_bytes != rv.stride_bytes ||
            lv.required_bytes != rv.required_bytes || lv.parity != rv.parity ||
            lv.field_serial != rv.field_serial || lv.latch_tick != rv.latch_tick) STATE_DIFF("video_metadata");
        unsigned char lpixels[768], rpixels[768];
        if (lv.required_bytes > sizeof(lpixels) ||
            gc_read_video(left, &lv, lpixels, sizeof(lpixels)) != GC_OK ||
            gc_read_video(right, &rv, rpixels, sizeof(rpixels)) != GC_OK ||
            memcmp(lpixels, rpixels, lv.required_bytes) != 0) STATE_DIFF("video_bytes");
    } else if (lvs != GC_NO_FRAME) STATE_DIFF("video_status");

    gc_audio_info la = {.struct_size = sizeof(la)}, ra = {.struct_size = sizeof(ra)};
    if (gc_query_audio(left, &la) != GC_OK || gc_query_audio(right, &ra) != GC_OK ||
        la.capacity_frames != ra.capacity_frames || la.generation != ra.generation ||
        la.oldest_serial != ra.oldest_serial || la.end_serial != ra.end_serial ||
        la.refused_blocks != ra.refused_blocks) STATE_DIFF("audio_metadata");
    int16_t lsamples[128], rsamples[128];
    gc_audio_cursor cursor = {la.generation, la.oldest_serial};
    for (unsigned chunks = 0; cursor.serial < la.end_serial && chunks < 2048; ++chunks) {
        gc_audio_read_info lread = {.struct_size = sizeof(lread)}, rread = {.struct_size = sizeof(rread)};
        if (gc_read_audio(left, cursor, &lread, lsamples, 64) != GC_OK ||
            gc_read_audio(right, cursor, &rread, rsamples, 64) != GC_OK ||
            lread.frames_read == 0 || lread.frames_read != rread.frames_read ||
            lread.source_kind != rread.source_kind || lread.rate_numerator != rread.rate_numerator ||
            lread.ticks_per_frame != rread.ticks_per_frame ||
            lread.first_frame_serial != rread.first_frame_serial ||
            lread.first_frame_tick != rread.first_frame_tick || lread.next_serial != rread.next_serial ||
            lread.lost_frames != rread.lost_frames ||
            memcmp(lsamples, rsamples, (size_t)lread.frames_read * 2 * sizeof(int16_t)) != 0)
            STATE_DIFF("audio_samples");
        cursor.serial = lread.next_serial;
    }
    if (cursor.serial != la.end_serial) STATE_DIFF("audio_cursor");
    for (uint32_t port = 0; port < GC_PAD_PORTS; ++port) {
        gc_pad_output lo = {.struct_size = sizeof(lo)}, ro = {.struct_size = sizeof(ro)};
        if (gc_read_pad_output(left, port, &lo) != GC_OK || gc_read_pad_output(right, port, &ro) != GC_OK ||
            lo.motor != ro.motor || lo.generation != ro.generation || lo.reserved != ro.reserved ||
            lo.change_tick != ro.change_tick) STATE_DIFF("pad_output");
    }
    gc_interrupt_state li = {.struct_size = sizeof(li)}, ri = {.struct_size = sizeof(ri)};
    if (gc_read_interrupt_state(left, &li) != GC_OK || gc_read_interrupt_state(right, &ri) != GC_OK ||
        li.flags != ri.flags || li.msr != ri.msr || li.srr0 != ri.srr0 || li.srr1 != ri.srr1 ||
        li.dec != ri.dec || li.pi_intsr != ri.pi_intsr || li.pi_intmr != ri.pi_intmr ||
        li.pending != ri.pending || li.reserved != ri.reserved ||
        li.taken_external != ri.taken_external || li.taken_decrementer != ri.taken_decrementer) STATE_DIFF("interrupt_state");
#undef STATE_DIFF
    return 1;
}

static int prepare_start_checkpoint(gc_machine *machine) {
    uint64_t retired = 0; uint32_t calls = 0;
    if (!advance_partition(machine, game_dol_checkpoints[0].tick, 0, &retired, &calls) ||
        !checkpoint_matches(machine, 0) ||
        !advance_partition(machine, game_dol_events[0].tick, 0, &retired, &calls)) return 0;
    gc_pad_port pad = {.struct_size = sizeof(pad), .device = GC_PAD_STANDARD,
                       .buttons = GC_PAD_A, .stick_x = (int8_t)game_dol_events[0].stick_x};
    if (gc_set_pad_port(machine, 0, &pad) != GC_OK ||
        !advance_partition(machine, game_dol_checkpoints[0].tick + FIRST_POLL_OFFSET, 0,
                           &retired, &calls)) return 0;
    uint32_t words[10];
    if (!read_mailbox(machine, words) || words[1] != 0 ||
        !observe_si_reads(machine, 0, game_dol_checkpoints[0].tick + FIRST_POLL_OFFSET,
                          &retired, &calls) ||
        !advance_partition(machine, game_dol_checkpoints[0].tick + FIRST_POLL_OFFSET + POLL_SERVICE_TICKS,
                           0, &retired, &calls) || !read_mailbox(machine, words) || words[1] != 1 ||
        !advance_partition(machine, game_dol_checkpoints[1].tick, 0, &retired, &calls) ||
        !checkpoint_matches(machine, 1)) return 0;
    return 1;
}

static int malformed_dol_controls(void) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    gc_machine *target = NULL, *reference = NULL;
    unsigned preserved = 0;
    const char *where = "create";
    if (gc_create_homebrew_ex(&options, game_dol, GAME_DOL_SIZE, &target) != GC_OK ||
        gc_create_homebrew_ex(&options, game_dol, GAME_DOL_SIZE, &reference) != GC_OK) goto bad;
    where = "prepare_start";
    if (!prepare_start_checkpoint(target) || !prepare_start_checkpoint(reference)) goto bad;
    where = "initial_state_compare";
    if (!same_state(target, reference)) goto bad;
    where = "replace";
    for (unsigned which = 0; which < 3; ++which) {
        unsigned char malformed[GAME_DOL_SIZE];
        memcpy(malformed, game_dol, sizeof(malformed));
        size_t length = sizeof(malformed);
        if (which == 0) length -= 1;
        else if (which == 1) {
            if (be32(game_dol + 0xd8) != UINT32_C(0x80011000) || be32(game_dol + 0xdc) != 1320u)
                goto bad;
            malformed[0xd8] = 0x80; malformed[0xd9] = 0x00;
            malformed[0xda] = 0x31; malformed[0xdb] = 0x00;
        } else {
            malformed[0xe0] = 0x80; malformed[0xe1] = 0x01;
            malformed[0xe2] = 0x10; malformed[0xe3] = 0x00;
        }
        gc_machine *caller_sentinel = target;
        gc_status created = gc_create_homebrew_ex(&options, malformed, length, &caller_sentinel);
        gc_status replaced = gc_load_homebrew(target, GC_CONTENT_DOL, malformed, length);
        if (created != GC_MALFORMED_CONTENT || caller_sentinel != target ||
            replaced != GC_MALFORMED_CONTENT || !same_state(target, reference)) {
            fprintf(stderr, "DOL_API_FAIL case=malformed index=%u create=%u replace=%u sentinel=%u same=%u\n",
                    which, (unsigned)created, (unsigned)replaced, caller_sentinel == target,
                    same_state(target, reference)); goto bad;
        }
        ++preserved;
        where = "reset";
        gc_audio_info before_reset = {.struct_size = sizeof(before_reset)};
        if (gc_query_audio(target, &before_reset) != GC_OK) goto bad;
        if (gc_reset(target) != GC_OK || gc_reset(reference) != GC_OK || !same_state(target, reference)) goto bad;
        gc_audio_info reset_audio = {.struct_size = sizeof(reset_audio)};
        if (gc_query_audio(target, &reset_audio) != GC_OK ||
            reset_audio.generation != before_reset.generation + 1u ||
            inspect_entry(target, reset_audio.generation, 0) != 0 ||
            !prepare_start_checkpoint(target) || !prepare_start_checkpoint(reference) ||
            !same_state(target, reference)) goto bad;
        where = "replace";
    }
    if (preserved != 3) goto bad;
    where = "valid_replacement";
    gc_audio_info before_replace = {.struct_size = sizeof(before_replace)};
    if (gc_query_audio(target, &before_replace) != GC_OK) goto bad;
    if (gc_load_homebrew(target, GC_CONTENT_DOL, game_dol, GAME_DOL_SIZE) != GC_OK ||
        gc_load_homebrew(reference, GC_CONTENT_DOL, game_dol, GAME_DOL_SIZE) != GC_OK ||
        !same_state(target, reference)) goto bad;
    gc_profile_info profile = {0};
    if (gc_query_profile(target, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_AUDIO ||
        strcmp(profile.name, GC_HOMEBREW_AUDIO_PROFILE) != 0) goto bad;
    gc_audio_info audio = {.struct_size = sizeof(audio)};
    if (gc_query_audio(target, &audio) != GC_OK || audio.generation != before_replace.generation + 1u ||
        inspect_entry(target, audio.generation, 0) != 0) goto bad;
    gc_destroy(target); gc_destroy(reference);
    puts("EXPECTED_DOL_MALFORMED cases=3 preserved=1");
    return 0;
bad:
    gc_destroy(target); gc_destroy(reference);
    fprintf(stderr, "DOL_API_FAIL case=malformed stage=%s\n", where);
    return fail("malformed", "create_replace_or_reset_postcondition");
}

static int sticky_fault_case(const unsigned char *image, uint32_t expected_word,
                             gc_stop expected_stop, uint32_t expected_retired) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    gc_machine *target = NULL, *baseline = NULL;
    gc_progress progress = {0};
    int ok = 0;
    if (gc_create_homebrew_ex(&options, image, GAME_DOL_SIZE, &target) != GC_OK ||
        gc_create_homebrew_ex(&options, image, GAME_DOL_SIZE, &baseline) != GC_OK) goto done;
    if (expected_retired == 0) {
        gc_registers before, after;
        gc_guest_time before_time, after_time;
        unsigned char instruction[4];
        if (gc_read_registers(target, &before) != GC_OK || before.pc != UINT32_C(0x80003100) ||
            !read_time(target, &before_time) ||
            gc_read_memory(target, before.pc, instruction, sizeof(instruction)) != GC_OK || be32(instruction) != 0 ||
            gc_advance(target, 1, &progress) != GC_OK || progress.stop != expected_stop ||
            progress.retired != 0 || progress.pc != UINT32_C(0x80003100) || progress.instruction != 0 ||
            gc_read_registers(target, &after) != GC_OK || before.pc != after.pc || before.cr != after.cr ||
            !read_time(target, &after_time) || before_time.ticks != after_time.ticks ||
            !same_state(target, baseline)) goto done;
    } else {
        if (gc_advance(baseline, 2, &progress) != GC_OK || progress.stop != GC_BUDGET_EXHAUSTED ||
            progress.retired != 2 || progress.pc != UINT32_C(0x80003108) ||
            gc_advance(target, 3, &progress) != GC_OK || progress.stop != expected_stop ||
            progress.retired != expected_retired || progress.pc != UINT32_C(0x80003108) ||
            progress.instruction != expected_word || !same_state(target, baseline)) goto done;
    }
    gc_progress zero = {GC_CLOCK_EXHAUSTED, UINT32_C(0xaaaa), UINT32_C(0xbbbbbbbb), UINT32_C(0xcccccccc)};
    if (gc_advance(target, 0, &zero) != GC_OK || zero.stop != GC_BUDGET_EXHAUSTED || zero.retired != 0 ||
        zero.pc != progress.pc || zero.instruction != 0 || !same_state(target, baseline)) goto done;
    gc_progress invalid = {GC_CLOCK_EXHAUSTED, UINT32_C(0x12345678), UINT32_C(0x87654321), UINT32_C(0xabcdef01)};
    if (gc_advance(target, GC_MAX_BUDGET + 1u, &invalid) != GC_INVALID_ARGUMENT ||
        invalid.stop != GC_CLOCK_EXHAUSTED || invalid.retired != UINT32_C(0x12345678) ||
        invalid.pc != UINT32_C(0x87654321) || invalid.instruction != UINT32_C(0xabcdef01) ||
        !same_state(target, baseline)) goto done;
    gc_progress sticky = {0};
    if (gc_advance(target, 4, &sticky) != GC_OK || sticky.stop != expected_stop || sticky.retired != 0 ||
        sticky.pc != progress.pc || sticky.instruction != expected_word || !same_state(target, baseline) ||
        gc_reset(target) != GC_OK) goto done;
    unsigned char reset_instruction[4];
    uint32_t inspect_address = expected_retired == 0 ? UINT32_C(0x80003100) : UINT32_C(0x80003108);
    if (gc_read_memory(target, inspect_address, reset_instruction, sizeof(reset_instruction)) != GC_OK ||
        be32(reset_instruction) != expected_word) goto done;
    gc_guest_time reset_time;
    gc_registers reset_regs;
    if (!read_time(target, &reset_time) || reset_time.ticks != 0 ||
        gc_read_registers(target, &reset_regs) != GC_OK || reset_regs.pc != UINT32_C(0x80003100)) goto done;
    ok = 1;
done:
    gc_destroy(target); gc_destroy(baseline);
    return ok;
}

static int unsupported_form_control(void) {
    unsigned char image[GAME_DOL_SIZE];
    memcpy(image, game_dol, sizeof(image));
    if (be32(game_dol + 0x100) != UINT32_C(0x3c60cc00))
        return fail("unsupported.form", "mutation_anchor_mismatch");
    memset(image + 0x100, 0, 4);
    if (!sticky_fault_case(image, 0, GC_UNSUPPORTED, 0))
        return fail("unsupported.form", "fault_or_sticky_state_mismatch");
    puts("EXPECTED_DOL_UNSUPPORTED_FORM pc=80003100 retired=0 sticky=1");
    return 0;
}

static int unsupported_service_control(void) {
    static const uint32_t mutations[3] = {
        UINT32_C(0xb0835034), UINT32_C(0xb0835031), UINT32_C(0x90835030)
    };
    if (be32(game_dol + 0x108) != UINT32_C(0xb0835030))
        return fail("unsupported.service", "mutation_anchor_mismatch");
    for (size_t i = 0; i < 3; ++i) {
        unsigned char image[GAME_DOL_SIZE];
        memcpy(image, game_dol, sizeof(image));
        uint32_t word = mutations[i];
        image[0x108] = (unsigned char)(word >> 24); image[0x109] = (unsigned char)(word >> 16);
        image[0x10a] = (unsigned char)(word >> 8); image[0x10b] = (unsigned char)word;
        if (!sticky_fault_case(image, word, GC_MEMORY_FAULT, 2))
            return fail("unsupported.service", "fault_prefix_or_sticky_state_mismatch");
    }
    puts("EXPECTED_DOL_UNSUPPORTED_SERVICE pc=80003108 retired=2 cases=3 sticky=1");
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--malformed-dol") == 0)
        return malformed_dol_controls() == 0 ? 42 : 1;
    if (argc == 2 && strcmp(argv[1], "--unsupported-form") == 0)
        return unsupported_form_control() == 0 ? 42 : 1;
    if (argc == 2 && strcmp(argv[1], "--unsupported-service") == 0)
        return unsupported_service_control() == 0 ? 42 : 1;
    int wrong_score = argc == 2 && strcmp(argv[1], "--wrong-score") == 0;
    int wrong_bound = argc == 2 && strcmp(argv[1], "--wrong-bound") == 0;
    if (argc > 2 || (argc == 2 && !wrong_score && !wrong_bound)) return fail("arguments", "unknown_argument");
    if (wrong_bound) return wrong_bound_control();
    gc_create_options options = {.struct_size = sizeof(options), .profile = GC_PROFILE_HOMEBREW_AUDIO,
                                 .format = GC_CONTENT_DOL};
    unsigned char caller_image[GAME_DOL_SIZE];
    memcpy(caller_image, game_dol, sizeof(caller_image));
    gc_machine *machine = NULL;
    if (gc_create_homebrew_ex(&options, caller_image, sizeof(caller_image), &machine) != GC_OK || machine == NULL)
        return fail("create", "exact_dol_rejected");
    memset(caller_image, 0, sizeof(caller_image));
    gc_profile_info profile = {0};
    uint32_t capabilities = 0;
    if (gc_query_profile(machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_AUDIO ||
        strcmp(profile.name, GC_HOMEBREW_AUDIO_PROFILE) != 0 ||
        gc_query_capabilities(machine, &capabilities) != GC_OK ||
        (capabilities & (GC_CAP_DIRECT_ENTRY | GC_CAP_GUEST_TIME | GC_CAP_VIDEO | GC_CAP_INPUT | GC_CAP_AUDIO)) !=
            (GC_CAP_DIRECT_ENTRY | GC_CAP_GUEST_TIME | GC_CAP_VIDEO | GC_CAP_INPUT | GC_CAP_AUDIO)) {
        gc_destroy(machine);
        return fail("profile", "profile_5_or_required_capabilities_missing");
    }
    int result = inspect_entry(machine, 1, 1);
    if (!result) result = trace_startup(machine, 1);
    if (!result) result = run_boot(machine, wrong_score);
    if (!result && !wrong_score) {
        if (gc_reset(machine) != GC_OK) result = fail("reset", "refused");
        if (!result) result = inspect_entry(machine, 2, 1);
        if (!result) result = trace_startup(machine, 2);
        if (!result) result = run_boot(machine, 0);
        if (!result) puts("DOL_API_RESET_PASS owned_image=1 generation=2 reboot=1");
    }
    gc_destroy(machine);
    if (!result && !wrong_score && (!replay_dol(0) || !replay_dol(1) ||
                                    malformed_dol_controls() != 0 ||
                                    unsupported_form_control() != 0 ||
                                    unsupported_service_control() != 0)) return 1;
    return result;
}
