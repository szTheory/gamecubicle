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
#define GC_HOMEBREW_INT_PROFILE "homebrew-int-1"
#define GC_HOMEBREW_AUDIO_PROFILE "homebrew-audio-1"
#define GC_HOMEBREW_GX_AUDIO_PROFILE "homebrew-gx-audio-1"
#define GC_HOMEBREW_CPU_PROFILE "homebrew-cpu-1"
#define GC_HOMEBREW_FPU_PROFILE "homebrew-fpu-1"
#define GC_HOMEBREW_PAIRED_PROFILE "homebrew-paired-1"
#define GC_HOMEBREW_RAM_BASE UINT32_C(0x80000000)
#define GC_HOMEBREW_RAM_SIZE UINT32_C(0x01800000)
#define GC_MAX_CONTENT_SIZE UINT32_C(0x02000000)
#define GC_CAP_DOL_LOAD UINT32_C(512)
#define GC_CAP_ELF_LOAD UINT32_C(1024)
typedef enum gc_content_format { GC_CONTENT_DOL, GC_CONTENT_ELF } gc_content_format;
typedef enum gc_profile_id {
    GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI, GC_PROFILE_HOMEBREW_SI,
    GC_PROFILE_HOMEBREW_INT, /* 4: homebrew-int-1 */
    GC_PROFILE_HOMEBREW_AUDIO, /* 5: homebrew-audio-1 */
    GC_PROFILE_HOMEBREW_GX_AUDIO, /* 6: homebrew-gx-audio-1 */
    GC_PROFILE_HOMEBREW_CPU, /* 7: homebrew-cpu-1 */
    GC_PROFILE_HOMEBREW_FPU, /* 8: homebrew-fpu-1 */
    GC_PROFILE_HOMEBREW_PAIRED /* 9: homebrew-paired-1 */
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
#define GC_CAP_INTERRUPT UINT32_C(8192)
#define GC_CAP_GX UINT32_C(16384)
#define GC_CAP_CPU UINT32_C(32768)
#define GC_CAP_FPU UINT32_C(65536)
#define GC_CAP_PAIRED UINT32_C(131072)
typedef enum gc_stop {
    GC_BUDGET_EXHAUSTED, GC_COMPLETE, GC_UNSUPPORTED, GC_FETCH_FAULT, GC_MEMORY_FAULT,
    GC_CLOCK_EXHAUSTED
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
/* Additive inspector for XER (SO, OV, CA, bits 16 to 23 and the byte count). Only the
 * homebrew-cpu-1 forms write it, so it reads zero on every earlier profile. */
typedef struct gc_fixed_point_registers { uint32_t xer; } gc_fixed_point_registers;
typedef struct gc_progress {
    gc_stop stop;
    uint32_t retired;
    uint32_t pc;
    uint32_t instruction; /* Faulting word when available, zero otherwise. */
} gc_progress;

/* All calls are synchronous. The caller serializes access to each machine and
 * provides valid, accessible, non-overlapping host buffers. This is no sandbox.
 * create copies 4..4096 word-multiple bytes into fixed RAM at GC_RAM_BASE.
 * On error, caller output parameters and machine state are unchanged (the one carve-out is
 * gc_read_video returning GC_BUFFER_TOO_SMALL, which fills *info and writes no pixel; see below).
 * reset requires a live machine, zeroes RAM/registers, restores owned image and
 * entry PC, and clears terminal state without allocating. For homebrew-audio-1,
 * reset also starts an empty successor audio generation. destroy(NULL) is safe.
 */
gc_status gc_create(const uint8_t *image, size_t size, gc_machine **out);
/* Synthetic-only load validates before mutation, copies replacement content,
 * then resets. Refusal preserves registers, RAM, terminal state and reset image.
 * No allocation is required after creation. */
gc_status gc_load(gc_machine *machine, const uint8_t *image, size_t size);
gc_status gc_reset(gc_machine *machine);

/* Manual state v1 for DOLs on homebrew-cpu-1 and homebrew-paired-1.
 * Use separate caller-owned storage. Size is constant. Save writes only
 * the required prefix. Restore requires exactly that size and the same
 * original DOL and profile. Success preserves current host pads and reset
 * content and invalidates old audio cursors. Refusal changes neither
 * machine nor output. States contain private guest RAM and executable code. */
gc_status gc_state_size(const gc_machine *machine, size_t *size);
gc_status gc_save_state(const gc_machine *machine, void *buffer, size_t capacity);
gc_status gc_restore_state(gc_machine *machine, const void *buffer, size_t size);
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
 * flags, or a profile other than GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
 * GC_PROFILE_HOMEBREW_SI, GC_PROFILE_HOMEBREW_INT, GC_PROFILE_HOMEBREW_AUDIO,
 * GC_PROFILE_HOMEBREW_GX_AUDIO, GC_PROFILE_HOMEBREW_CPU, GC_PROFILE_HOMEBREW_FPU or
 * GC_PROFILE_HOMEBREW_PAIRED returns
 * GC_INVALID_ARGUMENT before any allocation. A larger struct_size is accepted and the trailing bytes are ignored.
 * Then the content statuses of gc_create_homebrew apply. Every failure leaves *out
 * untouched. GC_PROFILE_HOMEBREW behaves exactly like gc_create_homebrew;
 * GC_PROFILE_HOMEBREW_VI ("homebrew-vi-1", GC_HOMEBREW_VI_PROFILE) adds a model
 * clock, cached/uncached/hardware address windows, a VI register file, a field-end latch
 * of the programmed picture and the raw frame API (gc_query_video, gc_read_video).
 * GC_PROFILE_HOMEBREW_SI ("homebrew-si-1", GC_HOMEBREW_SI_PROFILE) has everything homebrew-vi-1
 * has and adds the INPUT capability and a serial-interface (SI) register file at 0xCC006400
 * reachable with aligned 32-bit accesses only; it is spec-derived, hardware-unverified,
 * and has no SI interrupt delivery. Its polls are scheduled by the video-interface clock and the host drives
 * the four pads and reads the rumble output with gc_set_pad_port and gc_read_pad_output (see below).
 * GC_PROFILE_HOMEBREW_INT ("homebrew-int-1", GC_HOMEBREW_INT_PROFILE) has everything homebrew-si-1 has and adds
 * the INTERRUPT capability: a machine status register with save registers, the mtmsr and rfi forms and the
 * external exception, which vectors to 0x80000500 before the next instruction fetch while the status register's
 * external-enable bit is set, and the decrementer exception, which vectors to 0x80000900. The external line is the
 * level of the video-interface display interrupts (a status bit and its enable bit of DI0 to DI3) and of the
 * serial-interface status lines (a read-status or transfer-complete bit with its mask), passed through a processor-
 * interface mask register and cause register at 0xCC003004 and 0xCC003000 (aligned 32-bit accesses only); each level is
 * derived from the device state when it is looked at, so acknowledging at the source clears it. No other interrupt
 * source exists, and the test seam that raises the line directly is private. Every other fault stays a sticky
 * terminal stop. The profile is spec-derived and hardware-unverified. These interrupt facilities are available
 * on homebrew-int-1 and homebrew-audio-1. On these profiles, a 32-bit aligned data load or store
 * below 0x80000000 whose word lies inside RAM reaches the same RAM bytes as the cached address 0x80000000 plus that
 * address, whatever the machine status register's data-translation bit holds (label mem_phys_alias_data_words:
 * project-defined, hardware-unverified, supported by one source); halfword and byte accesses, misaligned words and
 * instruction fetches at those addresses still fault, and the other four profiles fault at low addresses as before.
 * GC_PROFILE_HOMEBREW_AUDIO ("homebrew-audio-1", GC_HOMEBREW_AUDIO_PROFILE) adds a project-defined,
 * hardware-unverified AI counter and DMA capture model and the GC_CAP_AUDIO pull interface below.
 * GC_PROFILE_HOMEBREW_GX_AUDIO ("homebrew-gx-audio-1", GC_HOMEBREW_GX_AUDIO_PROFILE) keeps
 * these capabilities and adds GC_CAP_GX. Its project-defined, hardware-unverified byte FIFO
 * accepts the bounded direct XY and flat opaque grayscale quad stream and a fixed 32-by-12
 * display copy. A complete copy writes guest RAM before VI can latch it at the same boundary.
 * gc_read_video retains its VI-latched XFB contract.
 * GC_PROFILE_HOMEBREW_CPU ("homebrew-cpu-1", GC_HOMEBREW_CPU_PROFILE) keeps these devices and
 * capabilities and adds GC_CAP_CPU: the integer arithmetic, logical, rotate, shift and compare forms, the CR
 * logical and move forms, the XER, LR and CTR moves, isync, tw and twi (a taken trap is refused) and every
 * BO, AA and LK form of the branches, and the single-register loads and stores (update, indexed and byte-reversed
 * forms), lmw, stmw and the cache forms dcbz, dcbf, dcbst, dcbt, dcbtst and icbi. It is spec-derived and
 * hardware-unverified. Every earlier profile refuses the words it adds, and keeps strict alignment. Memory policy
 * (project policy, not a hardware claim): a halfword or word access at any alignment succeeds when all of its bytes
 * lie in cached RAM or in the uncached alias; a range that straddles the end of either, wraps the address space or
 * touches the hardware window faults with nothing changed, and an aligned device access behaves as on
 * homebrew-gx-audio-1. Byte loads read RAM and the alias only. lmw and stmw need a word-aligned address and the
 * whole 4*(32-rD) byte range in RAM or the alias, checked before any register or byte changes; lmw with rA inside
 * the loaded range (or rD of 0) is refused; stmw of r31 alone is exactly stw and may reach a device. dcbz zeroes the
 * aligned 32-byte block holding the address, as one write, in RAM or the alias only; dcbf, dcbst and icbi need the
 * addressed byte mapped and change no data; dcbt and dcbtst change nothing and never fault. No cache, coherency or
 * lock model is claimed. Each retired instruction, lmw, stmw and dcbz included, costs the same ticks_per_retired. A
 * refused or faulting word changes no register, LR, CTR, XER, CR, PC, RAM or guest time and is reported in
 * gc_progress.instruction.
 * GC_PROFILE_HOMEBREW_FPU ("homebrew-fpu-1", GC_HOMEBREW_FPU_PROFILE) keeps these devices and capabilities and adds
 * GC_CAP_FPU: 32 64-bit floating-point registers and the floating-point status and control register, and the scalar
 * single-precision forms fadds, fsubs, fmuls, fdivs, the single FMA forms, fneg, fabs, fnabs, fmr, fsel, frsp, fctiw,
 * fctiwz, fcmpo, fcmpu, mffs, mtfsf, mtfsfi, mtfsb0, mtfsb1, mcrfs and the single loads and stores lfs, lfsu, lfsx,
 * lfsux, stfs, stfsu, stfsx and stfsux. It is spec-derived and hardware-unverified. Every earlier profile refuses the
 * words it adds. The single loads and stores accept cached RAM only; the uncached alias and the interrupt profile's
 * low physical alias fault with no mutation, a deliberate FPU-only narrowing of the integer word policy (the frozen
 * model's memory_window rule). Arithmetic is bit-exact against the frozen Phase-49 integer model: the core performs no host
 * floating-point arithmetic. A refused or faulting floating-point word changes no floating-point register, FPSCR, CR,
 * MSR, RAM or guest time. MSR[FP] is set at reset and preserved across external exception entry (a documented
 * deviation from the 750CL Table 4-7 entry-clear rule, so a handler can execute floating-point forms); a guest mtmsr
 * or rfi that would clear MSR[FP] is refused with no mutation. An enabled floating-point exception condition (FEX
 * set) refuses the instruction with no mutation, while the sticky status bits are recorded for non-enabled conditions;
 * once FEX is set, every later arithmetic, conversion and compare form refuses even when it raises no new condition,
 * and the FPSCR moves mffs, mtfsf, mtfsfi, mtfsb0, mtfsb1 and mcrfs still retire and may leave FEX set; NI is stored
 * but inert. The paired-single forms, fres, frsqrte and their estimate tables remain outside this profile.
 * The binary64 forms include fadd, fsub, fmul, fdiv, fmadd, fmsub, fnmadd, fnmsub, lfd, lfdu, lfdx, lfdux,
 * stfd, stfdu, stfdx, stfdux and stfiwx. Subject to the decoder restrictions, every binary64 arithmetic, load/store, move and conversion form listed above is admitted.
 * GC_PROFILE_HOMEBREW_PAIRED adds GC_CAP_PAIRED, restricted HID2 and GQR access and indexed
 * paired-single instructions. Its scalar view is PS0. See gc_read_paired_registers.
 * gc_load_homebrew accepts all nine homebrew profiles and keeps the machine's profile. A successful
 * audio-profile replacement also starts an empty successor audio generation. At generation UINT64_MAX,
 * gc_reset and gc_load_homebrew return GC_INVALID_ARGUMENT before changing the machine. */
gc_status gc_create_homebrew_ex(const gc_create_options *options, const uint8_t *content,
                                size_t size, gc_machine **out);
gc_status gc_load_homebrew(gc_machine *machine, gc_content_format format,
                           const uint8_t *content, size_t size);
gc_status gc_query_profile(const gc_machine *machine, gc_profile_info *out);

/* Availability negotiation only: no boot/device/media operation is performed.
 * Synthetic returns DIRECT_ENTRY|BOUNDED_ADVANCE|INSPECTION; homebrew adds DOL/ELF_LOAD;
 * homebrew-vi-1 adds GUEST_TIME|MMIO|VIDEO; homebrew-si-1 adds INPUT; homebrew-int-1 adds INTERRUPT;
 * homebrew-audio-1 adds AUDIO; homebrew-gx-audio-1 adds GX; homebrew-cpu-1 adds CPU; homebrew-fpu-1 adds FPU.
 * Capabilities
 * are static per profile.
 * Empty requirements succeed;
 * any unavailable or unknown bit returns GC_UNSUPPORTED_CAPABILITY unchanged.
 * NULL machine/output is invalid and preserves caller output. */
gc_status gc_query_capabilities(const gc_machine *machine, uint32_t *out);
gc_status gc_require_capabilities(const gc_machine *machine, uint32_t required);

/* Work units are retired instructions, never cycles. budget > GC_MAX_BUDGET
 * is refused unchanged. Zero always reports exhaustion/zero work, no mutation.
 * Positive calls return sticky stops with zero extra work until reset or replacement.
 * Completion wins when reached on the last permitted instruction. Only whole
 * successful instructions retire; a fault preserves that instruction's destination
 * and PC, while earlier successful instructions in the call remain committed.
 * GC_CLOCK_EXHAUSTED reports that the next retirement would exceed UINT64_MAX model
 * ticks. Events due at the last reachable tick are processed before reporting the
 * stop, including when the last retirement also uses the full budget. The clock
 * stays at the last reached tick and latched output remains readable.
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
gc_status gc_read_fixed_point_registers(const gc_machine *machine, gc_fixed_point_registers *out);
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
 * no interrupts on homebrew-vi-1 or earlier profiles, no audio or PAL. */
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

/* Project-defined, hardware-unverified raw audio of homebrew-audio-1 (GC_CAP_AUDIO).
 * The ring retains up to 16384 complete frames. A generation starts at serial 0; end_serial
 * is exclusive. Create starts at generation 1. Reset and successful replacement discard the
 * retained frames and invalidate earlier cursors. Terminal stops leave retained frames readable.
 *
 * Both const calls check NULL machine/info, capability, then exact struct_size. Read also checks
 * that samples is present for positive capacity_frames, the generation matches, and serial does
 * not exceed end_serial. Missing capability returns GC_UNSUPPORTED_CAPABILITY; other refusals
 * return GC_INVALID_ARGUMENT. Any refusal leaves all outputs untouched.
 *
 * Capacity is in complete frames: each frame is two host-native int16_t samples, interleaved
 * channel 0/left then channel 1/right. The caller provides room for that many pairs. A successful
 * read copies up to capacity_frames, stopping at a source, rate or time discontinuity, and leaves
 * the buffer tail untouched. The rate is 486000000 / ticks_per_frame, and first_frame_tick is the
 * returned frame's sample position in model ticks. Disabled, zero-length and invalid DMA emit
 * timed silence with their own source kinds; a PCM frame may also contain two zero samples.
 *
 * Each caller owns its cursor. A lagging cursor starts at oldest_serial in the same call, and
 * lost_frames reports the skipped count. Update serial to next_serial to continue. An empty
 * read (including capacity_frames == 0 with samples == NULL) still reports next_serial and
 * lost_frames, with zero frame count, first serial, first tick and rate, and source kind NONE.
 * Both calls retain the synchronous, serialized, accessible and non-overlapping buffer obligations. */
#define GC_AUDIO_SOURCE_NONE UINT32_C(0)
#define GC_AUDIO_SOURCE_PCM UINT32_C(1)
#define GC_AUDIO_SOURCE_DISABLED UINT32_C(2)
#define GC_AUDIO_SOURCE_ZERO_LENGTH UINT32_C(3)
#define GC_AUDIO_SOURCE_INVALID UINT32_C(4)
typedef struct gc_audio_cursor {
    uint64_t generation, serial;
} gc_audio_cursor;
typedef struct gc_audio_info {
    uint32_t struct_size, capacity_frames;
    uint64_t generation, oldest_serial, end_serial, refused_blocks;
} gc_audio_info;
typedef struct gc_audio_read_info {
    uint32_t struct_size, frames_read, source_kind, rate_numerator, ticks_per_frame, reserved;
    uint64_t first_frame_serial, first_frame_tick, next_serial, lost_frames;
} gc_audio_read_info;
gc_status gc_query_audio(const gc_machine *machine, gc_audio_info *info);
gc_status gc_read_audio(const gc_machine *machine, gc_audio_cursor cursor, gc_audio_read_info *info,
                        int16_t *samples, size_t capacity_frames);

/* Host pads and rumble of homebrew-si-1 (GC_CAP_INPUT). The host owns four standard-pad ports; the guest sees a
 * port's pad only when a poll or a transfer reads it (see the profile document), never at the call. Everything
 * below is spec-derived, hardware-unverified, and says nothing about a physical controller, its calibration or
 * its mapping, which stay host policy.
 *
 * gc_set_pad_port stores one port's pad. device is GC_PAD_NONE (no pad: a poll finds no responder) or
 * GC_PAD_STANDARD. buttons are the GC_PAD_* bits below, every other bit reserved and refused. stick_x, stick_y,
 * c_x and c_y are the signed offset from neutral (wire byte = value + 128); trigger_l and trigger_r are the analog
 * triggers 0..255, independent of GC_PAD_L_CLICK and GC_PAD_R_CLICK, the digital end-of-travel bits.
 * struct_size must equal sizeof(gc_pad_port) exactly; flags and reserved must be zero.
 *
 * Validation order, all failures with no change to the machine and no new status: NULL machine or pad returns
 * GC_INVALID_ARGUMENT; an absent GC_CAP_INPUT returns GC_UNSUPPORTED_CAPABILITY before pad->struct_size is read;
 * then GC_INVALID_ARGUMENT for a struct_size other than sizeof(gc_pad_port), port >= GC_PAD_PORTS, nonzero flags,
 * nonzero reserved, a device above GC_PAD_STANDARD, and buttons outside GC_PAD_BUTTON_MASK, in that order. A
 * valid set is one whole commit. Sets pass no guest time: any number between two gc_advance calls is atomic in
 * guest time, the latest set wins, and a set equal to the stored pad changes nothing. A set is legal after a
 * sticky stop and with no pending budget. GC_PAD_NONE stores a canonical empty pad (zero buttons, sticks and
 * triggers), and a NONE set on a port whose motor level is running or stop-hard stops it at once (see below).
 * Pads persist across gc_reset and a successful gc_load_homebrew; a replay starts from gc_create_homebrew_ex.
 *
 * gc_read_pad_output reports the rumble record of one port. It is const: it never changes the machine, is
 * idempotent, and is legal before any poll (all zero) and after a sticky stop. The level is the truth, the
 * generation is a loss detector (it rises by one on every level change, so a host that reads less often than the
 * guest toggles still sees that something changed), and change_tick is the model tick of the latest change, 0 when
 * none has happened since create or reset. There is no queue and no callback; a host rate-limits its own haptics
 * and stops them on any non-running status. The record changes only when a poll, or a transfer, delivers a
 * different level from a standard pad on an attached port, and when a NONE set stops a running level.
 * Refusal order: NULL machine or out returns GC_INVALID_ARGUMENT; an absent GC_CAP_INPUT returns
 * GC_UNSUPPORTED_CAPABILITY before out->struct_size is read; then GC_INVALID_ARGUMENT for a struct_size other
 * than sizeof(gc_pad_output) and for port >= GC_PAD_PORTS. Every refusal leaves *out untouched. On success the
 * whole struct is written, reserved as 0. */
#define GC_PAD_PORTS 4u
typedef enum gc_pad_device { GC_PAD_NONE = 0, GC_PAD_STANDARD = 1 } gc_pad_device;
/* The rumble level values of gc_pad_output.motor. */
typedef enum gc_pad_motor { GC_PAD_MOTOR_STOP = 0, GC_PAD_MOTOR_RUMBLE = 1, GC_PAD_MOTOR_BRAKE = 2 } gc_pad_motor;
#define GC_PAD_LEFT UINT32_C(0x0001)
#define GC_PAD_RIGHT UINT32_C(0x0002)
#define GC_PAD_DOWN UINT32_C(0x0004)
#define GC_PAD_UP UINT32_C(0x0008)
#define GC_PAD_Z UINT32_C(0x0010)
#define GC_PAD_R_CLICK UINT32_C(0x0020)
#define GC_PAD_L_CLICK UINT32_C(0x0040)
#define GC_PAD_A UINT32_C(0x0100)
#define GC_PAD_B UINT32_C(0x0200)
#define GC_PAD_X UINT32_C(0x0400)
#define GC_PAD_Y UINT32_C(0x0800)
#define GC_PAD_START UINT32_C(0x1000)
#define GC_PAD_BUTTON_MASK UINT32_C(0x1F7F)
typedef struct gc_pad_port {
    uint32_t struct_size;      /* set by the caller to sizeof(gc_pad_port), 24 */
    uint32_t flags;            /* must be 0 */
    uint32_t device;           /* gc_pad_device */
    uint32_t buttons;          /* GC_PAD_* bits within GC_PAD_BUTTON_MASK */
    int8_t stick_x, stick_y;   /* offset from neutral, wire byte = value + 128 */
    int8_t c_x, c_y;
    uint8_t trigger_l, trigger_r; /* analog 0..255 */
    uint16_t reserved;         /* must be 0 */
} gc_pad_port;
typedef struct gc_pad_output {
    uint32_t struct_size;      /* set by the caller to sizeof(gc_pad_output), 24 */
    /* motor is a gc_pad_motor: the normalized level (0 stop, 1 run, 2 stop-hard).
     * The field never carries a raw command byte:
     * guest byte 3 and any other value read as stop. */
    uint32_t motor;
    uint32_t generation;       /* +1 on every level change; wraps at 2^32 */
    uint32_t reserved;         /* written as 0 */
    uint64_t change_tick;      /* model tick of the latest change, 0 if none since create or reset */
} gc_pad_output;
gc_status gc_set_pad_port(gc_machine *machine, uint32_t port, const gc_pad_port *pad);
gc_status gc_read_pad_output(const gc_machine *machine, uint32_t port, gc_pad_output *out);

/* gc_read_interrupt_state reports the interrupt state of a machine with GC_CAP_INTERRUPT (homebrew-int-1) in one 56-byte struct. It
 * is const and read-only: it never changes the machine, executes no guest access, clears nothing, is idempotent, and is legal
 * before any run and after a sticky stop. There is no function that raises, drops or sets an interrupt line from the host, and
 * no stop value was added for interrupts: a guest that waits for an interrupt runs out its budget like any spin, and a vector
 * with no handler ends in the usual unsupported stop with the save registers telling the story here.
 * Fields: flags is written 0; msr, srr0 and srr1 are the machine status register and the two save registers; dec is the value
 * a decrementer read by the guest would return now (it changes as model time passes); pi_intsr is the processor-interface
 * cause value a guest load would read now, including the constant bit (derived from the device lines, so acknowledging at the
 * source changes it); pi_intmr is the stored mask; reserved is written 0; taken_external and taken_decrementer count the
 * exceptions taken since create, reset or a successful replacement. pending is a combination of the three bits below.
 * Layout, fixed and frozen: struct_size u32 at 0, flags u32 at 4, msr at 8, srr0 at 12, srr1 at 16, dec at 20, pi_intsr at
 * 24, pi_intmr at 28, pending at 32, reserved u32 at 36, taken_external u64 at 40, taken_decrementer u64 at 48; the size is 56.
 * Refusal order: NULL machine or out returns GC_INVALID_ARGUMENT; an absent GC_CAP_INTERRUPT returns GC_UNSUPPORTED_CAPABILITY
 * before out->struct_size is read; then GC_INVALID_ARGUMENT for a struct_size other than sizeof(gc_interrupt_state). The size is
 * exact (growth is a new struct or function). Every refusal leaves *out untouched. On success the whole struct is written. */
#define GC_INT_EXTERNAL_PENDING UINT32_C(1)    /* the external line is asserted, whatever the enable bit says */
#define GC_INT_DECREMENTER_PENDING UINT32_C(2) /* the decrementer request is latched as of now */
#define GC_INT_DELIVERABLE UINT32_C(4)         /* the external enable bit is set and a source is present: the next fetch vectors */
typedef struct gc_interrupt_state {
    uint32_t struct_size;      /* set by the caller to sizeof(gc_interrupt_state), 56 */
    uint32_t flags;            /* written as 0 */
    uint32_t msr, srr0, srr1;
    uint32_t dec;              /* as a guest read of the decrementer returns now */
    uint32_t pi_intsr;         /* the cause value a guest load returns now */
    uint32_t pi_intmr;         /* the stored mask */
    uint32_t pending;          /* GC_INT_* bits */
    uint32_t reserved;         /* written as 0 */
    uint64_t taken_external;
    uint64_t taken_decrementer;
} gc_interrupt_state;
gc_status gc_read_interrupt_state(const gc_machine *machine, gc_interrupt_state *out);

/* gc_read_float_registers reports the scalar floating-point state of a machine with GC_CAP_FPU (homebrew-fpu-1) in one
 * 264-byte struct. It is const and read-only: it never changes the machine, executes no guest access, is idempotent,
 * and is legal before any run and after a sticky stop. The 32 registers hold the full 64-bit register contents;
 * single results are exactly widened to binary64. On profile 9 these are the PS0 values.
 * gc_registers retains its original size and layout.
 * Layout, fixed and frozen: struct_size u32 at 0, fpscr u32 at 4, fpr u64[32] at 8; the size is 264.
 * Refusal order: NULL machine or out returns GC_INVALID_ARGUMENT; an absent GC_CAP_FPU returns GC_UNSUPPORTED_CAPABILITY
 * before out->struct_size is read; then GC_INVALID_ARGUMENT for a struct_size other than sizeof(gc_float_registers).
 * The size is exact (growth is a new struct or function). Every refusal leaves *out untouched. On success the whole
 * struct is written. */
typedef struct gc_float_registers {
    uint32_t struct_size;      /* set by the caller to sizeof(gc_float_registers), 264 */
    uint32_t fpscr;
    uint64_t fpr[32];
} gc_float_registers;
gc_status gc_read_float_registers(const gc_machine *machine, gc_float_registers *out);

/* Read profile 9 state, including after a stop. The fixed 560-byte layout has
 * four u32 fields at offsets 0, 4, 8, 12, then GQRs at 16 and two arrays of
 * widened single encodings at 48 and 304. Bit i of valid marks a usable pair.
 * Otherwise ps0[i] is scalar-only and ps1[i] is zero. Set struct_size to the
 * exact size. NULL arguments, absent capability and wrong size are checked
 * in that order, with the same refusal statuses as gc_read_float_registers.
 * Refusal leaves the output untouched. */
typedef struct gc_paired_registers {
    uint32_t struct_size, fpscr, hid2, valid;
    uint32_t gqr[8];
    uint64_t ps0[32], ps1[32];
} gc_paired_registers;
gc_status gc_read_paired_registers(const gc_machine *machine, gc_paired_registers *out);

gc_status gc_read_memory(const gc_machine *machine, uint32_t address, void *out, size_t size);

#ifdef __cplusplus
}
#endif
#endif
