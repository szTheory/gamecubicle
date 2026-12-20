/* One public-API timing sample for the local Phase 25 audio workload. */
#if !defined(__APPLE__)
#define _POSIX_C_SOURCE 200809L
#endif
#include "gamecubicle/gamecubicle.h"

#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifndef AUDIO_BENCH_GUEST_TIME_READ
#define AUDIO_BENCH_GUEST_TIME_READ gc_read_guest_time
#endif

#if defined(__APPLE__) && defined(CLOCK_MONOTONIC_RAW)
#define AUDIO_CLOCK_ID CLOCK_MONOTONIC_RAW
#define AUDIO_CLOCK_NAME "CLOCK_MONOTONIC_RAW"
#elif defined(CLOCK_MONOTONIC)
#define AUDIO_CLOCK_ID CLOCK_MONOTONIC
#define AUDIO_CLOCK_NAME "CLOCK_MONOTONIC"
#elif defined(TIME_UTC)
#define AUDIO_CLOCK_NAME "timespec_get(TIME_UTC)"
#else
#error "no usable host clock for the benchmark"
#endif

#define ELF_CAP 4096u
#define WINDOW_SLICES 64u
#define SLICE_BUDGET 4096u
#define WINDOW_RETIRED (WINDOW_SLICES * SLICE_BUDGET)
#define EVENT_BASE UINT32_C(0x80000a20)
#define MAILBOX UINT32_C(0x80000a00)
#define EVENT_LIMIT 128u
#define PCM_LIMIT 512u

static uint32_t be32(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

static int now_ns(uint64_t *out) {
    struct timespec ts;
#ifdef AUDIO_CLOCK_ID
    if (clock_gettime(AUDIO_CLOCK_ID, &ts) != 0) return 0;
#else
    if (timespec_get(&ts, TIME_UTC) != TIME_UTC) return 0;
#endif
    *out = (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
    return 1;
}

static int read_image(const char *path, uint8_t *bytes, size_t *size) {
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    size_t n = fread(bytes, 1, ELF_CAP + 1u, f);
    int failed = ferror(f), ended = feof(f), closed = fclose(f);
    if (failed || closed || !ended || n < 52u || n > ELF_CAP) return 0;
    *size = n;
    return 1;
}

static int fail(gc_machine *machine, const char *why) {
    fprintf(stderr, "AUDIO_BENCH_DRIVER_ERROR %s\n", why);
    gc_destroy(machine);
    return 2;
}

int main(int argc, char **argv) {
    /* read_image probes one byte past the limit to reject oversized inputs. */
    uint8_t image[ELF_CAP + 1u], mailbox[28u + EVENT_LIMIT * 12u];
    int16_t samples[PCM_LIMIT * 2u];
    uint64_t slice_endpoint_ticks[WINDOW_SLICES];
    size_t image_size = 0, capacity;
    gc_machine *machine = NULL;
    gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF};
    gc_progress progress;
    gc_guest_time before = {.struct_size = sizeof(before)}, after = {.struct_size = sizeof(after)};
    gc_audio_info warm_audio = {.struct_size = sizeof(warm_audio)};
    gc_audio_info audio = {.struct_size = sizeof(audio)};
    gc_audio_read_info read = {.struct_size = sizeof(read)};
    gc_interrupt_state irq = {.struct_size = sizeof(irq)};
    gc_registers regs;
    uint32_t mode, expected_mode, external, ai, aid, rearm, ai_acks, aid_acks, event_count;
    uint64_t started = 0, finished = 0, duration;
    int untimed;
    FILE *pcm;

    if (argc != 4 && argc != 5) return fail(NULL, "usage: bench_audio MODE GUEST.ELF PCM.raw [--untimed]");
    untimed = argc == 5 && !strcmp(argv[4], "--untimed");
    if (argc == 5 && !untimed) return fail(NULL, "unknown option");
    if (strcmp(argv[1], "idle") && strcmp(argv[1], "running") && strcmp(argv[1], "event-heavy"))
        return fail(NULL, "unknown mode");
    expected_mode = !strcmp(argv[1], "idle") ? 0u : (!strcmp(argv[1], "running") ? 1u : 2u);
    if (!read_image(argv[2], image, &image_size)) return fail(NULL, "guest ELF read/size");
    if (gc_create_homebrew_ex(&options, image, image_size, &machine) != GC_OK)
        return fail(machine, "homebrew-audio creation");
    uint8_t first_isr[4];
    if (gc_read_memory(machine, UINT32_C(0x80003200), first_isr, sizeof(first_isr)) != GC_OK ||
        be32(first_isr) != UINT32_C(0x7d2c42e6))
        return fail(machine, "installed guest ISR bytes");
    if (gc_advance(machine, GC_MAX_BUDGET, &progress) != GC_OK ||
        progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != GC_MAX_BUDGET)
        return fail(machine, "untimed setup window");
    if (gc_read_registers(machine, &regs) != GC_OK || regs.pc != UINT32_C(0x800031fc))
        return fail(machine, "setup did not reach the bounded loop");
    if (AUDIO_BENCH_GUEST_TIME_READ(machine, &before) != GC_OK || before.ticks_per_retired != 3u ||
        before.model_version != 1u) return fail(machine, "guest clock identity");
    if (gc_query_audio(machine, &warm_audio) != GC_OK || warm_audio.generation != 1u)
        return fail(machine, "post-warmup audio cursor");

    if (!untimed && !now_ns(&started)) return fail(machine, "monotonic clock start");
    for (unsigned i = 0; i < WINDOW_SLICES; ++i) {
        gc_status advance_status = gc_advance(machine, SLICE_BUDGET, &progress);
        if (advance_status != GC_OK || progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != SLICE_BUDGET) {
            fprintf(stderr, "AUDIO_BENCH_SLICE index=%u status=%d stop=%d retired=%u pc=0x%08x instruction=0x%08x\n",
                    i, (int)advance_status, (int)progress.stop, progress.retired, progress.pc, progress.instruction);
            return fail(machine, "short or stopped public advance slice");
        }
        if (untimed) {
            gc_guest_time endpoint = {.struct_size = sizeof(endpoint)};
            if (AUDIO_BENCH_GUEST_TIME_READ(machine, &endpoint) != GC_OK)
                return fail(machine, "untimed slice guest clock observation");
            slice_endpoint_ticks[i] = endpoint.ticks;
        }
    }
    if (!untimed && (!now_ns(&finished) || finished <= started)) return fail(machine, "monotonic clock interval");
    duration = untimed ? 0 : finished - started;
    if (AUDIO_BENCH_GUEST_TIME_READ(machine, &after) != GC_OK ||
        after.ticks != before.ticks + (uint64_t)WINDOW_RETIRED * before.ticks_per_retired)
        return fail(machine, "fixed window tick endpoint");
    if (gc_read_memory(machine, MAILBOX, mailbox, sizeof(mailbox)) != GC_OK)
        return fail(machine, "mailbox read");
    mode = be32(mailbox); external = be32(mailbox + 4); ai = be32(mailbox + 8);
    rearm = be32(mailbox + 12); aid = be32(mailbox + 16);
    ai_acks = be32(mailbox + 20); aid_acks = be32(mailbox + 24); event_count = external;
    if (mode != expected_mode || event_count > EVENT_LIMIT || event_count != external)
        return fail(machine, "event inventory bounds");
    if (gc_query_audio(machine, &audio) != GC_OK || audio.refused_blocks != 0 ||
        audio.end_serial < warm_audio.end_serial || audio.end_serial > PCM_LIMIT)
        return fail(machine, "audio ring inventory");
    gc_audio_cursor cursor = {audio.generation, warm_audio.end_serial};
    capacity = (size_t)(audio.end_serial - warm_audio.end_serial);
    if (gc_read_audio(machine, cursor, &read, samples, capacity) != GC_OK ||
        read.frames_read != capacity || read.next_serial != audio.end_serial || read.lost_frames != 0)
        return fail(machine, "audio frame read");
    pcm = fopen(argv[3], "wb");
    if (!pcm) return fail(machine, "PCM output create");
    if (capacity && fwrite(samples, sizeof(samples[0]) * 2u, capacity, pcm) != capacity) {
        fclose(pcm); return fail(machine, "PCM output write");
    }
    if (fclose(pcm) != 0) return fail(machine, "PCM output close");
    if (gc_read_interrupt_state(machine, &irq) != GC_OK || irq.taken_external != external)
        return fail(machine, "interrupt observation");

    printf("{\"mode\":\"%s\",\"retired\":%u,\"warmup_retired\":%u,"
           "\"slices\":%u,\"slice_budget\":%u,\"slice_endpoint_source\":\"%s\","
           "\"slice_endpoint_ticks\":[",
           argv[1], WINDOW_RETIRED, GC_MAX_BUDGET, WINDOW_SLICES, SLICE_BUDGET,
           untimed ? "guest_time" : "derived");
    for (unsigned i = 1; i <= WINDOW_SLICES; ++i)
        printf("%s%" PRIu64, i == 1 ? "" : ",", untimed ? slice_endpoint_ticks[i - 1u] :
               before.ticks + (uint64_t)i * SLICE_BUDGET * before.ticks_per_retired);
    printf("],\"clock\":\"%s\",\"window_start_tick\":%" PRIu64 ",\"window_end_tick\":%" PRIu64
           ",\"duration_ns\":%" PRIu64 ",\"audio\":{\"generation\":%" PRIu64
           ",\"oldest_serial\":%" PRIu64 ",\"end_serial\":%" PRIu64
           ",\"frames_read\":%u,\"source_kind\":%u,\"rate_numerator\":%u,"
           "\"ticks_per_frame\":%u,\"first_frame_serial\":%" PRIu64
           ",\"first_frame_tick\":%" PRIu64 ",\"lost_frames\":%" PRIu64
           "},\"window_cursor_serial\":%" PRIu64 ",\"counters\":{\"external\":%u,\"ai_irq\":%u,\"aid_irq\":%u,"
           "\"dma_events\":%u,\"ai_events\":%u,\"aiit_rearms\":%u},"
           "\"acknowledgments\":{\"ai_cleared\":%u,\"aid_cleared\":%u},\"events\":[",
           AUDIO_CLOCK_NAME, before.ticks, after.ticks, duration, audio.generation, audio.oldest_serial,
           audio.end_serial, read.frames_read, read.source_kind, read.rate_numerator,
           read.ticks_per_frame, read.first_frame_serial, read.first_frame_tick,
           read.lost_frames, warm_audio.end_serial, external, ai, aid,
           read.source_kind == GC_AUDIO_SOURCE_PCM ? read.frames_read / 8u : 0u, ai, rearm, ai_acks, aid_acks);
    for (uint32_t i = 0; i < event_count; ++i) {
        uint8_t row[12];
        if (gc_read_memory(machine, EVENT_BASE + i * 12u, row, sizeof(row)) != GC_OK)
            return fail(machine, "event log read");
        printf("%s{\"cause\":%u,\"sample_count\":%u,\"tbl\":%u,\"tick\":%" PRIu64 "}",
               i ? "," : "", be32(row), be32(row + 4), be32(row + 8), (uint64_t)be32(row + 8) * 12u);
    }
    puts("]}");
    gc_destroy(machine);
    return 0;
}
