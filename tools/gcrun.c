/* gcrun: load an ELF or DOL, run it on homebrew-cpu-1 or homebrew-fpu-1 in bounded slices and print a stable report.
 *
 *   usage: gcrun <elf-or-dol> [--max-instructions N] [--profile 8|7]
 *
 * Report (stdout, one key=value per line, fields in this order, format gcrun-1):
 *   format outcome stop pc refused_word retired xer result_status result_check0..3 log_length log_hex
 * A load rejection prints only format, outcome=load_rejected and status.
 *
 * Exit codes: 0 completed with result status 0; 13 completed with nonzero result status; 10 refused;
 *             11 faulted; 12 bound exceeded; 2 usage; 3 content rejected by the loader or unreadable.
 *
 * Completion is the result-block magic (devkit/include/gc_result.h), never a stop code. The runner uses the
 * public API only and writes no register or memory. */
#include <gamecubicle/gamecubicle.h>
#include "../devkit/include/gc_result.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DEFAULT_BOUND UINT64_C(200000000)
#define HARD_MAX_BOUND UINT64_C(1000000000)

static const char *status_name(gc_status s) {
    switch (s) {
    case GC_OK: return "GC_OK";
    case GC_INVALID_ARGUMENT: return "GC_INVALID_ARGUMENT";
    case GC_OUT_OF_MEMORY: return "GC_OUT_OF_MEMORY";
    case GC_UNSUPPORTED_CAPABILITY: return "GC_UNSUPPORTED_CAPABILITY";
    case GC_MALFORMED_CONTENT: return "GC_MALFORMED_CONTENT";
    case GC_UNSUPPORTED_CONTENT: return "GC_UNSUPPORTED_CONTENT";
    case GC_BUFFER_TOO_SMALL: return "GC_BUFFER_TOO_SMALL";
    case GC_NO_FRAME: return "GC_NO_FRAME";
    }
    return "GC_STATUS_UNKNOWN";
}

static const char *stop_name(gc_stop s) {
    switch (s) {
    case GC_BUDGET_EXHAUSTED: return "GC_BUDGET_EXHAUSTED";
    case GC_COMPLETE: return "GC_COMPLETE";
    case GC_UNSUPPORTED: return "GC_UNSUPPORTED";
    case GC_FETCH_FAULT: return "GC_FETCH_FAULT";
    case GC_MEMORY_FAULT: return "GC_MEMORY_FAULT";
    case GC_CLOCK_EXHAUSTED: return "GC_CLOCK_EXHAUSTED";
    }
    return "GC_STOP_UNKNOWN";
}

static int usage(void) {
    fputs("usage: gcrun <elf-or-dol> [--max-instructions N] [--profile 8|7]"
          "  (1 <= N <= 1000000000, default 200000000; profile 8 = homebrew-fpu-1, 7 = homebrew-cpu-1, default 7)\n",
          stderr);
    return 2;
}

/* Exactly "8" (homebrew-fpu-1) or "7" (homebrew-cpu-1); anything else is a usage error. */
static int parse_profile(const char *s, gc_profile_id *out) {
    if (strcmp(s, "8") == 0) { *out = GC_PROFILE_HOMEBREW_FPU; return 1; }
    if (strcmp(s, "7") == 0) { *out = GC_PROFILE_HOMEBREW_CPU; return 1; }
    return 0;
}

/* Digits only, no sign, no space, 1 to 10 digits, value 1..HARD_MAX_BOUND. */
static int parse_bound(const char *s, uint64_t *out) {
    uint64_t v = 0;
    size_t n = strlen(s);
    if (n == 0 || n > 10) return 0;
    for (size_t i = 0; i < n; ++i) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (uint64_t)(s[i] - '0');
    }
    if (v == 0 || v > HARD_MAX_BOUND) return 0;
    *out = v;
    return 1;
}

static int load_rejected(const char *name) {
    printf("format=gcrun-1\noutcome=load_rejected\nstatus=%s\n", name);
    return 3;
}

static uint32_t be32(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

int main(int argc, char **argv) {
    const char *path = NULL;
    uint64_t bound = DEFAULT_BOUND;
    int bound_seen = 0;
    gc_profile_id profile = GC_PROFILE_HOMEBREW_CPU;
    int profile_seen = 0;
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--max-instructions") == 0) {
            if (bound_seen || i + 1 >= argc || !parse_bound(argv[i + 1], &bound)) return usage();
            bound_seen = 1;
            ++i;
        } else if (strcmp(argv[i], "--profile") == 0) {
            if (profile_seen || i + 1 >= argc || !parse_profile(argv[i + 1], &profile)) return usage();
            profile_seen = 1;
            ++i;
        } else if (argv[i][0] == '-' || path) {
            return usage();
        } else {
            path = argv[i];
        }
    }
    if (!path) return usage();

    FILE *f = fopen(path, "rb");
    if (!f) return load_rejected("file_unreadable");
    /* One byte past the loader limit, so an oversize file reaches the loader and is refused by it. */
    size_t cap = (size_t)GC_MAX_CONTENT_SIZE + 1u;
    uint8_t *content = malloc(cap);
    if (!content) { fclose(f); return load_rejected("file_unreadable"); }
    size_t size = fread(content, 1, cap, f);
    int read_error = ferror(f);
    fclose(f);
    if (read_error) { free(content); return load_rejected("file_unreadable"); }

    gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    if (size >= 4 && content[0] == 0x7f && content[1] == 'E' && content[2] == 'L' && content[3] == 'F')
        options.format = GC_CONTENT_ELF;
    gc_machine *m = NULL;
    gc_status st = gc_create_homebrew_ex(&options, content, size, &m);
    free(content);
    if (st != GC_OK) return load_rejected(status_name(st));

    uint64_t retired = 0, remaining = bound;
    gc_progress p = {GC_BUDGET_EXHAUSTED, 0, 0, 0};
    uint8_t head[GC_RESULT_LOG_OFFSET];
    int completed = 0;
    for (;;) {
        uint32_t slice = remaining > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)remaining;
        if (gc_advance(m, slice, &p) != GC_OK) { gc_destroy(m); return load_rejected("advance_failed"); }
        retired += p.retired;
        remaining -= slice;
        if (gc_read_memory(m, GC_RESULT_ADDRESS, head, sizeof head) != GC_OK) { gc_destroy(m); return load_rejected("result_unreadable"); }
        if (be32(head) == GC_RESULT_MAGIC) completed = 1;
        if (p.stop != GC_BUDGET_EXHAUSTED || completed || remaining == 0) break;
    }

    gc_fixed_point_registers xr = {0};
    if (gc_read_fixed_point_registers(m, &xr) != GC_OK) { gc_destroy(m); return load_rejected("registers_unreadable"); }

    const char *outcome;
    int code;
    uint32_t status = be32(head + GC_RESULT_STATUS_OFFSET);
    if (p.stop == GC_UNSUPPORTED) { outcome = "refused"; code = 10; }
    else if (p.stop == GC_FETCH_FAULT || p.stop == GC_MEMORY_FAULT) { outcome = "faulted"; code = 11; }
    else if (completed) {
        outcome = status == 0 ? "completed" : "guest_failed";
        code = status == 0 ? 0 : 13;
    } else { outcome = "bound_exceeded"; code = 12; }

    uint32_t log_length = be32(head + GC_RESULT_LOG_LENGTH_OFFSET);
    uint32_t log_shown = log_length > GC_RESULT_LOG_BYTES ? GC_RESULT_LOG_BYTES : log_length;
    printf("format=gcrun-1\noutcome=%s\nstop=%s\npc=0x%08x\nrefused_word=0x%08x\nretired=%llu\nxer=0x%08x\n",
           outcome, stop_name(p.stop), (unsigned)p.pc, (unsigned)p.instruction, (unsigned long long)retired,
           (unsigned)xr.xer);
    printf("result_status=0x%08x\n", (unsigned)status);
    for (unsigned i = 0; i < GC_RESULT_CHECK_COUNT; ++i)
        printf("result_check%u=0x%08x\n", i, (unsigned)be32(head + GC_RESULT_CHECK_OFFSET + 4u * i));
    printf("log_length=%u\nlog_hex=", (unsigned)log_length);
    if (log_shown) {
        uint8_t *log = malloc(log_shown);
        if (!log || gc_read_memory(m, GC_RESULT_ADDRESS + GC_RESULT_LOG_OFFSET, log, log_shown) != GC_OK) {
            free(log);
            gc_destroy(m);
            return load_rejected("result_unreadable");
        }
        for (uint32_t i = 0; i < log_shown; ++i) printf("%02x", log[i]);
        free(log);
    }
    printf("\n");
    gc_destroy(m);
    return code;
}
