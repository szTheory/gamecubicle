#ifndef GAMECUBICLE_GAMECUBICLE_H
#define GAMECUBICLE_GAMECUBICLE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define GC_PROFILE "synthetic-integer-1"
#define GC_RAM_BASE UINT32_C(0x10000)
#define GC_RAM_SIZE UINT32_C(4096)
#define GC_COMPLETION_PC UINT32_C(0x10034)
#define GC_MAX_BUDGET UINT32_C(4096)

typedef struct gc_machine gc_machine;
typedef enum gc_status {
    GC_OK, GC_INVALID_ARGUMENT, GC_OUT_OF_MEMORY, GC_UNSUPPORTED_CAPABILITY,
    GC_MALFORMED_CONTENT, GC_UNSUPPORTED_CONTENT,
    GC_BUFFER_TOO_SMALL, /* 6: gc_read_video only; the buffer cannot hold the latched frame */
    GC_NO_FRAME          /* 7: gc_query_video/gc_read_video with no field end since create, reset or a
                          * successful image replacement */
} gc_status;
#define GC_HOMEBREW_PROFILE "homebrew-flat-mem1-1"
#define GC_HOMEBREW_VI_PROFILE "homebrew-vi-1"
#define GC_HOMEBREW_SI_PROFILE "homebrew-si-1"
#define GC_HOMEBREW_RAM_BASE UINT32_C(0x80000000)
#define GC_HOMEBREW_RAM_SIZE UINT32_C(0x01800000)
#define GC_MAX_CONTENT_SIZE UINT32_C(0x02000000)
#define GC_CAP_DOL_LOAD UINT32_C(512)
#define GC_CAP_ELF_LOAD UINT32_C(1024)
typedef enum gc_content_format { GC_CONTENT_DOL, GC_CONTENT_ELF } gc_content_format;
typedef enum gc_profile_id {
    GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI, GC_PROFILE_HOMEBREW_SI
} gc_profile_id;
/* Options for gc_create_homebrew_ex. The caller sets struct_size to
 * sizeof(gc_create_options); flags must be zero. */
typedef struct gc_create_options {
    size_t struct_size;
    uint32_t flags;
    gc_profile_id profile;
    gc_content_format format;
} gc_create_options;
typedef struct gc_profile_info {
    gc_profile_id id;
    const char *name; /* Static immutable identifier, valid for program lifetime. */
    uint32_t ram_base, ram_size;
} gc_profile_info;
#define GC_CAP_DIRECT_ENTRY UINT32_C(1)
#define GC_CAP_BOUNDED_ADVANCE UINT32_C(2)
#define GC_CAP_INSPECTION UINT32_C(4)
#define GC_CAP_BOOT UINT32_C(8)
#define GC_CAP_INPUT UINT32_C(16)
#define GC_CAP_VIDEO UINT32_C(32)
#define GC_CAP_AUDIO UINT32_C(64)
#define GC_CAP_MEDIA UINT32_C(128)
#define GC_CAP_SNAPSHOT UINT32_C(256)
#define GC_CAP_GUEST_TIME UINT32_C(2048)
#define GC_CAP_MMIO UINT32_C(4096)
typedef enum gc_stop {
    GC_BUDGET_EXHAUSTED, GC_COMPLETE, GC_UNSUPPORTED, GC_FETCH_FAULT, GC_MEMORY_FAULT
} gc_stop;
typedef struct gc_registers {
    uint32_t gpr[32];
    uint32_t cr;
    uint32_t pc;
} gc_registers;
/* Additive inspector: gc_registers retains its original size and layout.
 * LR is zero at creation/reset in both profiles. Only measured homebrew
 * call/return/SPR8 forms modify it; no general SPR or ABI support is implied. */
typedef struct gc_control_registers { uint32_t lr; } gc_control_registers;
/* Additive inspector; existing register/control layouts remain unchanged. */
typedef struct gc_count_registers { uint32_t ctr; } gc_count_registers;
typedef struct gc_progress {
    gc_stop stop;
    uint32_t retired;
    uint32_t pc;
    uint32_t instruction; /* Faulting word; zero for completion/budget/fetch fault. */
} gc_progress;

/* All calls are synchronous. The caller serializes access to each machine and
 * provides valid, accessible, non-overlapping host buffers. This is no sandbox.
 * create copies 4..4096 word-multiple bytes into fixed RAM at GC_RAM_BASE.
 * On error, caller output parameters and machine state are unchanged (the one carve-out is
 * gc_read_video returning GC_BUFFER_TOO_SMALL, which fills *info and writes no pixel; see below).
 * reset requires a live machine, zeroes RAM/registers, restores owned image and
 * entry PC, and clears terminal state without allocating. destroy(NULL) is safe.
 */
gc_status gc_create(const uint8_t *image, size_t size, gc_machine **out);
/* Synthetic-only load validates before mutation, copies replacement content,
 * then resets. Refusal preserves registers, RAM, terminal state and reset image.
 * No allocation is required after creation. */
gc_status gc_load(gc_machine *machine, const uint8_t *image, size_t size);
gc_status gc_reset(gc_machine *machine);
void gc_destroy(gc_machine *machine);

/* Explicit project-defined flat direct entry; no firmware/console boot is done.
 * Copies validated content. Zero GPR/CR/LR/CTR and RAM, then loaded sections and file PC.
 * Replacement requires a homebrew instance; gc_load remains synthetic-only.
 * All failures preserve caller outputs, live state and future reset content.
 * At most 32 MiB input and 24 MiB mapped payload; DOL has 18 section slots.
 * Oversized declared input is refused before reading content. Otherwise the
 * complete supplied span must be accessible. ELF supports only the documented
 * static ELF32 BE PowerPC program-header subset (at most 32 headers).
 * Reset uses owned content without allocating. Calls retain the synchronous,
 * valid-accessible-buffer and caller-serialization obligations above. */
gc_status gc_create_homebrew(gc_content_format format, const uint8_t *content,
                             size_t size, gc_machine **out);
/* Options form of gc_create_homebrew that also selects the profile.
 * A NULL options or out, options->struct_size < sizeof(gc_create_options), nonzero
 * flags, or a profile other than GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI or
 * GC_PROFILE_HOMEBREW_SI (the synthetic profile and unknown values included) returns
 * GC_INVALID_ARGUMENT before any allocation. A larger struct_size is accepted and the trailing bytes are ignored.
 * Then the content statuses of gc_create_homebrew apply. Every failure leaves *out
 * untouched. GC_PROFILE_HOMEBREW behaves exactly like gc_create_homebrew;
 * GC_PROFILE_HOMEBREW_VI ("homebrew-vi-1", GC_HOMEBREW_VI_PROFILE) adds a model
 * clock, cached/uncached/hardware address windows, a VI register file, a field-end latch
 * of the programmed picture and the raw frame API (gc_query_video, gc_read_video).
 * GC_PROFILE_HOMEBREW_SI ("homebrew-si-1", GC_HOMEBREW_SI_PROFILE) has everything homebrew-vi-1
 * has and adds the INPUT capability and a serial-interface (SI) register file at 0xCC006400
 * reachable with aligned 32-bit accesses only; it is spec-derived, hardware-unverified,
 * and has no SI interrupt delivery.
 * gc_load_homebrew accepts all three homebrew profiles and keeps the machine's profile. */
gc_status gc_create_homebrew_ex(const gc_create_options *options, const uint8_t *content,
                                size_t size, gc_machine **out);
gc_status gc_load_homebrew(gc_machine *machine, gc_content_format format,
                           const uint8_t *content, size_t size);
gc_status gc_query_profile(const gc_machine *machine, gc_profile_info *out);

/* Availability negotiation only: no boot/device/media operation is performed.
 * Synthetic returns DIRECT_ENTRY|BOUNDED_ADVANCE|INSPECTION; homebrew adds DOL/ELF_LOAD;
 * homebrew-vi-1 adds GUEST_TIME|MMIO|VIDEO; homebrew-si-1 adds INPUT. Capabilities are static per profile.
 * Empty requirements succeed;
 * any unavailable or unknown bit returns GC_UNSUPPORTED_CAPABILITY unchanged.
 * NULL machine/output is invalid and preserves caller output. */
gc_status gc_query_capabilities(const gc_machine *machine, uint32_t *out);
gc_status gc_require_capabilities(const gc_machine *machine, uint32_t required);

/* Work units are retired instructions, never cycles. budget > GC_MAX_BUDGET
 * is refused unchanged. Zero always reports exhaustion/zero work, no mutation.
 * Positive calls return sticky completion/faults with zero extra work until reset.
 * Completion wins when reached on the last permitted instruction. Only whole
 * successful instructions retire; a fault preserves that instruction's destination
 * and PC, while earlier successful instructions in the call remain committed.
 */
gc_status gc_advance(gc_machine *machine, uint32_t budget, gc_progress *out);

/* Inspectors copy state without executing guest reads or side effects. Memory
 * ranges must be inside RAM; a zero-length read permits a NULL buffer and the
 * one-past RAM address. Invalid ranges/arguments preserve output and state (again with the
 * single gc_read_video GC_BUFFER_TOO_SMALL carve-out documented at its declaration).
 * Machine lifetime ends at destroy; pointers to internal storage are never exposed.
 */
gc_status gc_read_registers(const gc_machine *machine, gc_registers *out);
gc_status gc_read_control_registers(const gc_machine *machine, gc_control_registers *out);
gc_status gc_read_count_registers(const gc_machine *machine, gc_count_registers *out);
/* Additive inspector for the homebrew-vi-1 model clock; v1 layout is 32 bytes.
 * homebrew-vi-1 adds a deterministic model clock. Ticks advance by a fixed amount per retired
 * instruction (ticks_per_retired, versioned by model_version); they are never hardware cycles and
 * imply no timing accuracy or compute margin. gc_read_guest_time returns GC_UNSUPPORTED_CAPABILITY
 * (output untouched) unless GC_CAP_GUEST_TIME is reported. The caller sets struct_size first.
 * ticks is ticks_per_retired times the instructions retired since reset or replacement;
 * timebase is ticks / 12. model_version changes whenever the mapping from retired
 * instructions to ticks changes. NULL arguments or struct_size < sizeof(gc_guest_time)
 * return GC_INVALID_ARGUMENT with the output untouched; success writes the whole struct. */
typedef struct gc_guest_time {
    uint32_t struct_size;
    uint32_t ticks_per_second;
    uint32_t ticks_per_retired;
    uint32_t model_version;
    uint64_t ticks;
    uint64_t timebase;
} gc_guest_time;
gc_status gc_read_guest_time(const gc_machine *machine, gc_guest_time *out);

/* Raw latched-field video of homebrew-vi-1 (GC_CAP_VIDEO). A frame is one latched field, not a
 * woven frame: at every field end the machine copies the picture the guest has programmed into a
 * buffer it owns, and gc_read_video copies that buffer out as raw YUYV 4:2:2 (bytes Y0 Cb Y1 Cr,
 * two samples per four bytes) with no color conversion. Weaving the two parities, converting to RGB
 * and writing files are host policy.
 * The latch is a field-end snapshot, not tear-accurate: guest writes after the field end never alter
 * a latched frame. Which registers decide the picture, and every rule beyond the cited register
 * layouts (including that the page-offset flag of the top-left base governs both fields), is
 * project-defined and hardware-unverified.
 *
 * field_serial counts the fields completed since create, reset or a successful replacement, so the
 * first latch is 1; consumers re-baseline after a reset or load. latch_tick is the model tick of
 * the field-end boundary itself, not the clock at the call; model ticks are never hardware cycles.
 * struct_size must equal sizeof(gc_video_info) exactly (growth is a new struct or function).
 *
 * Both calls validate in this order: NULL machine or info returns GC_INVALID_ARGUMENT; an absent
 * capability returns GC_UNSUPPORTED_CAPABILITY before info->struct_size is read; a struct_size other
 * than sizeof(gc_video_info) returns GC_INVALID_ARGUMENT; no field end since create, reset or a
 * successful replacement returns GC_NO_FRAME. gc_read_video then refuses cap != 0 with a NULL
 * buffer (GC_INVALID_ARGUMENT; NULL with cap 0 is legal) and cap < required_bytes
 * (GC_BUFFER_TOO_SMALL). Both are const: they never advance or change the machine.
 * GC_OK writes *info from both calls and exactly required_bytes bytes from gc_read_video;
 * GC_BUFFER_TOO_SMALL writes *info only, so a caller can size its buffer, and no pixel; every other
 * status leaves all outputs untouched.
 *
 * A frame the registers cannot describe (display disabled, an unsupported mode, a size outside
 * 720 x 576, or a base or extent outside RAM) is reported with GC_OK and GC_VIDEO_BLANK, never as
 * an error. A blank frame that failed the mode or size checks has width, height, stride_bytes and
 * required_bytes of 0; one that failed only the address or extent check reports its geometry. The
 * zero bytes of a blank frame are not black (black is Y 16, Cb and Cr 128): the flag, not the
 * bytes, marks it.
 *
 * Non-claims of this interface:
 * XFB scanout, not GX/EFB;
 * no calibrated color;
 * no hardware timing;
 * no interrupts, audio or PAL. */
#define GC_VIDEO_BLANK UINT32_C(1)   /* flags bit: no readable picture; other flag bits are reserved, always 0 */
#define GC_VIDEO_YUYV422 UINT32_C(1) /* format: packed bytes Y0 Cb Y1 Cr, two samples per four bytes */
typedef struct gc_video_info {
    uint32_t struct_size;    /* set by the caller to sizeof(gc_video_info) */
    uint32_t flags;
    uint32_t format;
    uint32_t width;
    uint32_t height;
    uint32_t stride_bytes;   /* packed row, width * 2; 0 for a zero-size blank */
    uint32_t required_bytes; /* stride_bytes * height */
    uint32_t parity;         /* 0 for the first field of a frame, 1 for the second */
    uint64_t field_serial;
    uint64_t latch_tick;
} gc_video_info;
gc_status gc_query_video(const gc_machine *machine, gc_video_info *info);
gc_status gc_read_video(const gc_machine *machine, gc_video_info *info, void *buf, size_t cap);
gc_status gc_read_memory(const gc_machine *machine, uint32_t address, void *out, size_t size);

#ifdef __cplusplus
}
#endif
#endif
