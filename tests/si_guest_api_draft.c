/* Native evidence of the input-driven compiled SI guest (stage 18g draft test): the admitted guest runs once per process
 * on the homebrew-si-1 profile against a literal tape of host pad stores, applied at their exact guest-time ticks, and
 * the tests compare every raw byte of every latched field and every rumble record with expectations built from the
 * oracle's tagged literals. Ten cases, four exit-42 controls and a split-invariance case that repeats the run under
 * four call schedules without rebuilding the guest. Everything here is spec-derived, hardware-unverified: this proves
 * rule-following by a project-defined guest, not hardware accuracy.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and
 * an id, with one tag per id. tools/si_reference.py derives every tagged value, the tape, the block draws, the rumble
 * records and the digests from the guest's header comment algorithm and the SI poll rules, never from a guest run or
 * emulator bytes. When a derived value and a literal disagree, find which one is wrong from the rules; do not edit
 * either side to match the other. The check
 *
 *     python3 -I tools/si_reference.py --check tests/si_guest_api.c
 *
 * must print SI_REF_PASS with every id and the one word row present.
 *
 * The guest's drawing rule, written here once and applied to the tagged draws: for the frame f and the port p the
 * block is 8 words wide and 8 buffer rows tall at row_offset[group] + column, buffer B for odd frames and A for even
 * frames, the palette word repeated; a latched field shows buffer rows parity, parity + 2, and so on. Time: an
 * instruction that starts at model tick T observes every device event at or before T, K = 3 ticks per retired
 * instruction, so a set at tick T is applied after exactly T / 3 instructions have retired. A set made between two
 * calls is atomic in guest time and is seen only by the polls that follow it.
 *
 * Only the public interface is used: gc_create_homebrew_ex, gc_advance, gc_read_guest_time, gc_set_pad_port,
 * gc_read_pad_output, gc_query_video, gc_read_video, gc_read_memory and gc_reset. The compiled guest bytes come from
 * the generated header (build_si.py --generate), whose product is bound to the admission by the build.
 */
#include "gamecubicle/gamecubicle.h"
#include "si_fixture.h"
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))

static unsigned checks;
static const char *active = "si_guest_api";

/* Layout facts of the admitted product (linker script and loader), not spec facts of the oracle. */
#define INPUT_ADDR UINT32_C(0x80004000)
#define MAILBOX_ADDR UINT32_C(0x80008000)
#define TRACE_BASE UINT32_C(0x80002000)
#define MAILBOX_WORDS 20u
#define INPUT_WORDS 65u
#define TEXT_BYTES 1428u
#define PRODUCT_BYTES 2556u
#define PRODUCT_SHA256 "8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8"
#define CAPABILITIES 7735u
#define TICKS_PER_INSTRUCTION 3u
#define FNV_BASIS UINT64_C(0xcbf29ce484222325)
#define FNV_PRIME UINT64_C(0x100000001b3)
#define TAPE_COUNT 28u
#define PORTS GC_PAD_PORTS

/* Oracle facts of the guest run. */
#define POLL_WORD UINT32_C(0x00F602F0) /* ref:guest_poll_word */
#define ARM_WORD UINT32_C(0x00400300) /* ref:guest_arm_word */
#define GUEST_ENTRY UINT32_C(0x80003100) /* ref:guest_entry */
#define XFB_A_ADDR UINT32_C(0x80100000) /* ref:guest_xfb_a */
#define XFB_B_ADDR UINT32_C(0x81000000) /* ref:guest_xfb_b */
#define ROW_WORDS ((uint32_t)320 /* ref:guest_row_words */)
#define GROUP_WORDS ((uint32_t)2560 /* ref:guest_group_words */)
#define FIELD_TICKS ((uint64_t)8108100 /* ref:guest_field_ticks */)
#define HALFLINE_TICKS ((uint64_t)15444 /* ref:guest_halfline_ticks */)
#define FRAMES ((unsigned)8 /* ref:guest_frames */)
#define WAITS ((unsigned)9 /* ref:guest_waits */)
#define FIELDS ((unsigned)19 /* ref:guest_fields */)
#define TOTAL_BYTES ((uint64_t)5836800 /* ref:guest_bytes */)
#define FIELD_BYTES ((size_t)307200 /* ref:guest_field_bytes */)
#define FNV_TOTAL UINT64_C(0x015C5382976E4725) /* ref:guest_fnv1a64 */
#define FNV_RUMBLE_TOTAL UINT64_C(0x1C7EB80BD0D93265) /* ref:guest_rumble_fnv1a64 */
#define ARM_ROW_WORDS ((unsigned)26 /* ref:guest_arm_poll_words */)
#define ARM_SEG0_WORDS ((unsigned)25 /* ref:guest_arm_poll_seg0_words */)
#define ARM_SIPOLL UINT32_C(0x00F602F0) /* ref:guest_arm_poll_sipoll */
#define ARM_OUTBUF0 UINT32_C(0x00400300) /* ref:guest_arm_poll_outbuf0 */
#define ARM_OUTBUF3 UINT32_C(0x00400300) /* ref:guest_arm_poll_outbuf3 */
#define MAILBOX_FRAMES ((uint32_t)8 /* ref:guest_mailbox_frames */)
#define RESET_FIRST_SERIAL ((unsigned)3 /* ref:guest_reset_first_serial */)
#define PART_NOMINAL_BUDGET ((uint32_t)4096 /* ref:guest_partition_nominal_budget */)
#define PART_NOMINAL_CALLS ((uint64_t)12541 /* ref:guest_partition_nominal_calls */)
#define PART_FINE_BUDGET ((uint32_t)17 /* ref:guest_partition_fine_budget */)
#define PART_FINE_CALLS ((uint64_t)3020669 /* ref:guest_partition_fine_calls */)
#define PART_MIXED_BUDGET ((uint32_t)4096 /* ref:guest_partition_mixed_budget */)
#define PART_MIXED_CALLS ((uint64_t)25198 /* ref:guest_partition_mixed_calls */)
#define PART_MIXED_SEED UINT32_C(0x2F6B1D93) /* ref:guest_partition_mixed_seed */
#define PART_WRONG_BUDGET ((uint32_t)4096 /* ref:guest_partition_wrong_budget */)
#define PART_WRONG_CALLS ((uint64_t)12540 /* ref:guest_partition_wrong_calls */)
#define WRONG_SET_PORT ((uint32_t)2 /* ref:guest_wrong_set_port */)
#define WRONG_SET_TICK ((uint64_t)113235405 /* ref:guest_wrong_set_tick */)
#define WRONG_LANDING_TICK ((uint64_t)113246208 /* ref:guest_wrong_landing_tick */)
#define WRONG_CHANGED_PORT ((uint32_t)2 /* ref:guest_wrong_changed_port */)
#define WRONG_FIRST_SERIAL_BYTES ((unsigned)17 /* ref:guest_wrong_first_serial_bytes */)
#define WRONG_FIRST_SERIAL_RUMBLE ((unsigned)15 /* ref:guest_wrong_first_serial_rumble */)

#define ROW_BYTES (4u * ROW_WORDS)
#define FIELD_ROWS ((unsigned)(FIELD_BYTES / ROW_BYTES))
#define END_RETIRED (FIELDS * FIELD_TICKS / TICKS_PER_INSTRUCTION)

/* The 32 palette words (port n owns 8n..8n+7: indexes 0..3 plain, 4..7 bright) and the row-group offsets in words. */
static const uint32_t palette[32] = {
    UINT32_C(0x306030A0) /* ref:guest_palette_00 */, UINT32_C(0x606060A0) /* ref:guest_palette_01 */,
    UINT32_C(0x906090A0) /* ref:guest_palette_02 */, UINT32_C(0xC060C0A0) /* ref:guest_palette_03 */,
    UINT32_C(0x406040A0) /* ref:guest_palette_04 */, UINT32_C(0x706070A0) /* ref:guest_palette_05 */,
    UINT32_C(0xA060A0A0) /* ref:guest_palette_06 */, UINT32_C(0xD060D0A0) /* ref:guest_palette_07 */,
    UINT32_C(0x30A03060) /* ref:guest_palette_08 */, UINT32_C(0x60A06060) /* ref:guest_palette_09 */,
    UINT32_C(0x90A09060) /* ref:guest_palette_10 */, UINT32_C(0xC0A0C060) /* ref:guest_palette_11 */,
    UINT32_C(0x40A04060) /* ref:guest_palette_12 */, UINT32_C(0x70A07060) /* ref:guest_palette_13 */,
    UINT32_C(0xA0A0A060) /* ref:guest_palette_14 */, UINT32_C(0xD0A0D060) /* ref:guest_palette_15 */,
    UINT32_C(0x30503050) /* ref:guest_palette_16 */, UINT32_C(0x60506050) /* ref:guest_palette_17 */,
    UINT32_C(0x90509050) /* ref:guest_palette_18 */, UINT32_C(0xC050C050) /* ref:guest_palette_19 */,
    UINT32_C(0x40504050) /* ref:guest_palette_20 */, UINT32_C(0x70507050) /* ref:guest_palette_21 */,
    UINT32_C(0xA050A050) /* ref:guest_palette_22 */, UINT32_C(0xD050D050) /* ref:guest_palette_23 */,
    UINT32_C(0x30B030B0) /* ref:guest_palette_24 */, UINT32_C(0x60B060B0) /* ref:guest_palette_25 */,
    UINT32_C(0x90B090B0) /* ref:guest_palette_26 */, UINT32_C(0xC0B0C0B0) /* ref:guest_palette_27 */,
    UINT32_C(0x40B040B0) /* ref:guest_palette_28 */, UINT32_C(0x70B070B0) /* ref:guest_palette_29 */,
    UINT32_C(0xA0B0A0B0) /* ref:guest_palette_30 */, UINT32_C(0xD0B0D0B0) /* ref:guest_palette_31 */,
};
static const uint32_t row_offset[32] = {
    0 /* ref:guest_row_offset_00 */, 2560 /* ref:guest_row_offset_01 */, 5120 /* ref:guest_row_offset_02 */, 7680 /* ref:guest_row_offset_03 */,
    10240 /* ref:guest_row_offset_04 */, 12800 /* ref:guest_row_offset_05 */, 15360 /* ref:guest_row_offset_06 */, 17920 /* ref:guest_row_offset_07 */,
    20480 /* ref:guest_row_offset_08 */, 23040 /* ref:guest_row_offset_09 */, 25600 /* ref:guest_row_offset_10 */, 28160 /* ref:guest_row_offset_11 */,
    30720 /* ref:guest_row_offset_12 */, 33280 /* ref:guest_row_offset_13 */, 35840 /* ref:guest_row_offset_14 */, 38400 /* ref:guest_row_offset_15 */,
    40960 /* ref:guest_row_offset_16 */, 43520 /* ref:guest_row_offset_17 */, 46080 /* ref:guest_row_offset_18 */, 48640 /* ref:guest_row_offset_19 */,
    51200 /* ref:guest_row_offset_20 */, 53760 /* ref:guest_row_offset_21 */, 56320 /* ref:guest_row_offset_22 */, 58880 /* ref:guest_row_offset_23 */,
    61440 /* ref:guest_row_offset_24 */, 64000 /* ref:guest_row_offset_25 */, 66560 /* ref:guest_row_offset_26 */, 69120 /* ref:guest_row_offset_27 */,
    71680 /* ref:guest_row_offset_28 */, 74240 /* ref:guest_row_offset_29 */, 76800 /* ref:guest_row_offset_30 */, 79360 /* ref:guest_row_offset_31 */,
};
/* The block column origin of each port's band, in words. */
static const uint32_t band_origin[4] = {
    0 /* ref:guest_band_0 */, 80 /* ref:guest_band_1 */, 160 /* ref:guest_band_2 */, 240 /* ref:guest_band_3 */,
};

/* The literal tape: tick, port, device (1 standard, 0 none), buttons, then the WIRE bytes of the sticks (signed value
 * plus 128), then the triggers. A none set carries zeros. */
struct tape_entry { uint64_t tick; uint32_t port, device, buttons, sx, sy, cx, cy, tl, tr; };
static const struct tape_entry tape[TAPE_COUNT] = {
    { 9652500 /* ref:guest_tape_00_tick */, 0 /* ref:guest_tape_00_port */, 1 /* ref:guest_tape_00_device */, UINT32_C(0x00000000) /* ref:guest_tape_00_buttons */, 128 /* ref:guest_tape_00_sx */, 128 /* ref:guest_tape_00_sy */, 128 /* ref:guest_tape_00_cx */, 128 /* ref:guest_tape_00_cy */, 0 /* ref:guest_tape_00_tl */, 0 /* ref:guest_tape_00_tr */ },
    { 9652500 /* ref:guest_tape_01_tick */, 1 /* ref:guest_tape_01_port */, 1 /* ref:guest_tape_01_device */, UINT32_C(0x00000000) /* ref:guest_tape_01_buttons */, 128 /* ref:guest_tape_01_sx */, 128 /* ref:guest_tape_01_sy */, 128 /* ref:guest_tape_01_cx */, 128 /* ref:guest_tape_01_cy */, 0 /* ref:guest_tape_01_tl */, 0 /* ref:guest_tape_01_tr */ },
    { 9652500 /* ref:guest_tape_02_tick */, 2 /* ref:guest_tape_02_port */, 1 /* ref:guest_tape_02_device */, UINT32_C(0x00000000) /* ref:guest_tape_02_buttons */, 128 /* ref:guest_tape_02_sx */, 128 /* ref:guest_tape_02_sy */, 128 /* ref:guest_tape_02_cx */, 128 /* ref:guest_tape_02_cy */, 0 /* ref:guest_tape_02_tl */, 0 /* ref:guest_tape_02_tr */ },
    { 9652500 /* ref:guest_tape_03_tick */, 3 /* ref:guest_tape_03_port */, 1 /* ref:guest_tape_03_device */, UINT32_C(0x00000000) /* ref:guest_tape_03_buttons */, 128 /* ref:guest_tape_03_sx */, 128 /* ref:guest_tape_03_sy */, 128 /* ref:guest_tape_03_cx */, 128 /* ref:guest_tape_03_cy */, 0 /* ref:guest_tape_03_tl */, 0 /* ref:guest_tape_03_tr */ },
    { 25868700 /* ref:guest_tape_04_tick */, 0 /* ref:guest_tape_04_port */, 1 /* ref:guest_tape_04_device */, UINT32_C(0x00000100) /* ref:guest_tape_04_buttons */, 0 /* ref:guest_tape_04_sx */, 0 /* ref:guest_tape_04_sy */, 128 /* ref:guest_tape_04_cx */, 128 /* ref:guest_tape_04_cy */, 0 /* ref:guest_tape_04_tl */, 0 /* ref:guest_tape_04_tr */ },
    { 25868700 /* ref:guest_tape_05_tick */, 1 /* ref:guest_tape_05_port */, 1 /* ref:guest_tape_05_device */, UINT32_C(0x00000200) /* ref:guest_tape_05_buttons */, 0 /* ref:guest_tape_05_sx */, 255 /* ref:guest_tape_05_sy */, 128 /* ref:guest_tape_05_cx */, 128 /* ref:guest_tape_05_cy */, 0 /* ref:guest_tape_05_tl */, 0 /* ref:guest_tape_05_tr */ },
    { 25868700 /* ref:guest_tape_06_tick */, 2 /* ref:guest_tape_06_port */, 1 /* ref:guest_tape_06_device */, UINT32_C(0x00000300) /* ref:guest_tape_06_buttons */, 255 /* ref:guest_tape_06_sx */, 0 /* ref:guest_tape_06_sy */, 128 /* ref:guest_tape_06_cx */, 128 /* ref:guest_tape_06_cy */, 0 /* ref:guest_tape_06_tl */, 0 /* ref:guest_tape_06_tr */ },
    { 25868700 /* ref:guest_tape_07_tick */, 3 /* ref:guest_tape_07_port */, 1 /* ref:guest_tape_07_device */, UINT32_C(0x00000000) /* ref:guest_tape_07_buttons */, 255 /* ref:guest_tape_07_sx */, 255 /* ref:guest_tape_07_sy */, 128 /* ref:guest_tape_07_cx */, 128 /* ref:guest_tape_07_cy */, 0 /* ref:guest_tape_07_tl */, 0 /* ref:guest_tape_07_tr */ },
    { 42084900 /* ref:guest_tape_08_tick */, 0 /* ref:guest_tape_08_port */, 1 /* ref:guest_tape_08_device */, UINT32_C(0x00000000) /* ref:guest_tape_08_buttons */, 64 /* ref:guest_tape_08_sx */, 192 /* ref:guest_tape_08_sy */, 128 /* ref:guest_tape_08_cx */, 128 /* ref:guest_tape_08_cy */, 0 /* ref:guest_tape_08_tl */, 128 /* ref:guest_tape_08_tr */ },
    { 42084900 /* ref:guest_tape_09_tick */, 1 /* ref:guest_tape_09_port */, 1 /* ref:guest_tape_09_device */, UINT32_C(0x00000000) /* ref:guest_tape_09_buttons */, 192 /* ref:guest_tape_09_sx */, 64 /* ref:guest_tape_09_sy */, 128 /* ref:guest_tape_09_cx */, 128 /* ref:guest_tape_09_cy */, 128 /* ref:guest_tape_09_tl */, 0 /* ref:guest_tape_09_tr */ },
    { 42084900 /* ref:guest_tape_10_tick */, 2 /* ref:guest_tape_10_port */, 1 /* ref:guest_tape_10_device */, UINT32_C(0x00000060) /* ref:guest_tape_10_buttons */, 128 /* ref:guest_tape_10_sx */, 128 /* ref:guest_tape_10_sy */, 128 /* ref:guest_tape_10_cx */, 128 /* ref:guest_tape_10_cy */, 0 /* ref:guest_tape_10_tl */, 0 /* ref:guest_tape_10_tr */ },
    { 42084900 /* ref:guest_tape_11_tick */, 3 /* ref:guest_tape_11_port */, 1 /* ref:guest_tape_11_device */, UINT32_C(0x00000000) /* ref:guest_tape_11_buttons */, 160 /* ref:guest_tape_11_sx */, 96 /* ref:guest_tape_11_sy */, 128 /* ref:guest_tape_11_cx */, 128 /* ref:guest_tape_11_cy */, 127 /* ref:guest_tape_11_tl */, 127 /* ref:guest_tape_11_tr */ },
    { 58301100 /* ref:guest_tape_12_tick */, 0 /* ref:guest_tape_12_port */, 1 /* ref:guest_tape_12_device */, UINT32_C(0x00001F7F) /* ref:guest_tape_12_buttons */, 255 /* ref:guest_tape_12_sx */, 0 /* ref:guest_tape_12_sy */, 128 /* ref:guest_tape_12_cx */, 128 /* ref:guest_tape_12_cy */, 0 /* ref:guest_tape_12_tl */, 0 /* ref:guest_tape_12_tr */ },
    { 58301100 /* ref:guest_tape_13_tick */, 1 /* ref:guest_tape_13_port */, 1 /* ref:guest_tape_13_device */, UINT32_C(0x00000100) /* ref:guest_tape_13_buttons */, 127 /* ref:guest_tape_13_sx */, 129 /* ref:guest_tape_13_sy */, 128 /* ref:guest_tape_13_cx */, 128 /* ref:guest_tape_13_cy */, 0 /* ref:guest_tape_13_tl */, 0 /* ref:guest_tape_13_tr */ },
    { 58301100 /* ref:guest_tape_14_tick */, 2 /* ref:guest_tape_14_port */, 1 /* ref:guest_tape_14_device */, UINT32_C(0x00000200) /* ref:guest_tape_14_buttons */, 129 /* ref:guest_tape_14_sx */, 127 /* ref:guest_tape_14_sy */, 128 /* ref:guest_tape_14_cx */, 128 /* ref:guest_tape_14_cy */, 0 /* ref:guest_tape_14_tl */, 0 /* ref:guest_tape_14_tr */ },
    { 58301100 /* ref:guest_tape_15_tick */, 3 /* ref:guest_tape_15_port */, 1 /* ref:guest_tape_15_device */, UINT32_C(0x00001C00) /* ref:guest_tape_15_buttons */, 1 /* ref:guest_tape_15_sx */, 254 /* ref:guest_tape_15_sy */, 128 /* ref:guest_tape_15_cx */, 128 /* ref:guest_tape_15_cy */, 0 /* ref:guest_tape_15_tl */, 0 /* ref:guest_tape_15_tr */ },
    { 74517300 /* ref:guest_tape_16_tick */, 0 /* ref:guest_tape_16_port */, 1 /* ref:guest_tape_16_device */, UINT32_C(0x00000104) /* ref:guest_tape_16_buttons */, 32 /* ref:guest_tape_16_sx */, 224 /* ref:guest_tape_16_sy */, 64 /* ref:guest_tape_16_cx */, 160 /* ref:guest_tape_16_cy */, 16 /* ref:guest_tape_16_tl */, 32 /* ref:guest_tape_16_tr */ },
    { 74517300 /* ref:guest_tape_17_tick */, 1 /* ref:guest_tape_17_port */, 1 /* ref:guest_tape_17_device */, UINT32_C(0x00000208) /* ref:guest_tape_17_buttons */, 224 /* ref:guest_tape_17_sx */, 32 /* ref:guest_tape_17_sy */, 192 /* ref:guest_tape_17_cx */, 96 /* ref:guest_tape_17_cy */, 48 /* ref:guest_tape_17_tl */, 192 /* ref:guest_tape_17_tr */ },
    { 74517300 /* ref:guest_tape_18_tick */, 2 /* ref:guest_tape_18_port */, 1 /* ref:guest_tape_18_device */, UINT32_C(0x00000610) /* ref:guest_tape_18_buttons */, 144 /* ref:guest_tape_18_sx */, 176 /* ref:guest_tape_18_sy */, 136 /* ref:guest_tape_18_cx */, 120 /* ref:guest_tape_18_cy */, 160 /* ref:guest_tape_18_tl */, 64 /* ref:guest_tape_18_tr */ },
    { 74517300 /* ref:guest_tape_19_tick */, 3 /* ref:guest_tape_19_port */, 1 /* ref:guest_tape_19_device */, UINT32_C(0x00001301) /* ref:guest_tape_19_buttons */, 112 /* ref:guest_tape_19_sx */, 80 /* ref:guest_tape_19_sy */, 248 /* ref:guest_tape_19_cx */, 8 /* ref:guest_tape_19_cy */, 255 /* ref:guest_tape_19_tl */, 255 /* ref:guest_tape_19_tr */ },
    { 90733500 /* ref:guest_tape_20_tick */, 0 /* ref:guest_tape_20_port */, 1 /* ref:guest_tape_20_device */, UINT32_C(0x00000400) /* ref:guest_tape_20_buttons */, 240 /* ref:guest_tape_20_sx */, 240 /* ref:guest_tape_20_sy */, 128 /* ref:guest_tape_20_cx */, 128 /* ref:guest_tape_20_cy */, 0 /* ref:guest_tape_20_tl */, 128 /* ref:guest_tape_20_tr */ },
    { 90733500 /* ref:guest_tape_21_tick */, 1 /* ref:guest_tape_21_port */, 1 /* ref:guest_tape_21_device */, UINT32_C(0x00000300) /* ref:guest_tape_21_buttons */, 96 /* ref:guest_tape_21_sx */, 160 /* ref:guest_tape_21_sy */, 128 /* ref:guest_tape_21_cx */, 128 /* ref:guest_tape_21_cy */, 128 /* ref:guest_tape_21_tl */, 0 /* ref:guest_tape_21_tr */ },
    { 90733500 /* ref:guest_tape_22_tick */, 2 /* ref:guest_tape_22_port */, 1 /* ref:guest_tape_22_device */, UINT32_C(0x00000001) /* ref:guest_tape_22_buttons */, 136 /* ref:guest_tape_22_sx */, 120 /* ref:guest_tape_22_sy */, 128 /* ref:guest_tape_22_cx */, 128 /* ref:guest_tape_22_cy */, 0 /* ref:guest_tape_22_tl */, 0 /* ref:guest_tape_22_tr */ },
    { 90733500 /* ref:guest_tape_23_tick */, 3 /* ref:guest_tape_23_port */, 0 /* ref:guest_tape_23_device */, UINT32_C(0x00000000) /* ref:guest_tape_23_buttons */, 0 /* ref:guest_tape_23_sx */, 0 /* ref:guest_tape_23_sy */, 0 /* ref:guest_tape_23_cx */, 0 /* ref:guest_tape_23_cy */, 0 /* ref:guest_tape_23_tl */, 0 /* ref:guest_tape_23_tr */ },
    { 106949700 /* ref:guest_tape_24_tick */, 0 /* ref:guest_tape_24_port */, 1 /* ref:guest_tape_24_device */, UINT32_C(0x00000000) /* ref:guest_tape_24_buttons */, 0 /* ref:guest_tape_24_sx */, 255 /* ref:guest_tape_24_sy */, 128 /* ref:guest_tape_24_cx */, 128 /* ref:guest_tape_24_cy */, 0 /* ref:guest_tape_24_tl */, 0 /* ref:guest_tape_24_tr */ },
    { 106949700 /* ref:guest_tape_25_tick */, 1 /* ref:guest_tape_25_port */, 1 /* ref:guest_tape_25_device */, UINT32_C(0x00000200) /* ref:guest_tape_25_buttons */, 255 /* ref:guest_tape_25_sx */, 255 /* ref:guest_tape_25_sy */, 128 /* ref:guest_tape_25_cx */, 128 /* ref:guest_tape_25_cy */, 0 /* ref:guest_tape_25_tl */, 128 /* ref:guest_tape_25_tr */ },
    { 113235405 /* ref:guest_tape_26_tick */, 2 /* ref:guest_tape_26_port */, 1 /* ref:guest_tape_26_device */, UINT32_C(0x00000100) /* ref:guest_tape_26_buttons */, 0 /* ref:guest_tape_26_sx */, 0 /* ref:guest_tape_26_sy */, 128 /* ref:guest_tape_26_cx */, 128 /* ref:guest_tape_26_cy */, 255 /* ref:guest_tape_26_tl */, 127 /* ref:guest_tape_26_tr */ },
    { 123165900 /* ref:guest_tape_27_tick */, 3 /* ref:guest_tape_27_port */, 1 /* ref:guest_tape_27_device */, UINT32_C(0x00000001) /* ref:guest_tape_27_buttons */, 128 /* ref:guest_tape_27_sx */, 128 /* ref:guest_tape_27_sy */, 128 /* ref:guest_tape_27_cx */, 128 /* ref:guest_tape_27_cy */, 0 /* ref:guest_tape_27_tl */, 0 /* ref:guest_tape_27_tr */ },
};

/* The block each frame and port draws: the column in words, the row group and the palette word. */
struct draw { uint32_t column, group, word; };
static const struct draw draws[8][4] = {
    { /* frame 1 */
        { 0 /* ref:guest_draw_1_0_column */, 0 /* ref:guest_draw_1_0_group */, UINT32_C(0x306030A0) /* ref:guest_draw_1_0_word */ },
        { 80 /* ref:guest_draw_1_1_column */, 0 /* ref:guest_draw_1_1_group */, UINT32_C(0x30A03060) /* ref:guest_draw_1_1_word */ },
        { 160 /* ref:guest_draw_1_2_column */, 0 /* ref:guest_draw_1_2_group */, UINT32_C(0x30503050) /* ref:guest_draw_1_2_word */ },
        { 240 /* ref:guest_draw_1_3_column */, 0 /* ref:guest_draw_1_3_group */, UINT32_C(0x30B030B0) /* ref:guest_draw_1_3_word */ },
    },
    { /* frame 2 */
        { 32 /* ref:guest_draw_2_0_column */, 16 /* ref:guest_draw_2_0_group */, UINT32_C(0x306030A0) /* ref:guest_draw_2_0_word */ },
        { 112 /* ref:guest_draw_2_1_column */, 16 /* ref:guest_draw_2_1_group */, UINT32_C(0x30A03060) /* ref:guest_draw_2_1_word */ },
        { 192 /* ref:guest_draw_2_2_column */, 16 /* ref:guest_draw_2_2_group */, UINT32_C(0x30503050) /* ref:guest_draw_2_2_word */ },
        { 272 /* ref:guest_draw_2_3_column */, 16 /* ref:guest_draw_2_3_group */, UINT32_C(0x30B030B0) /* ref:guest_draw_2_3_word */ },
    },
    { /* frame 3 */
        { 0 /* ref:guest_draw_3_0_column */, 0 /* ref:guest_draw_3_0_group */, UINT32_C(0x606060A0) /* ref:guest_draw_3_0_word */ },
        { 80 /* ref:guest_draw_3_1_column */, 31 /* ref:guest_draw_3_1_group */, UINT32_C(0x90A09060) /* ref:guest_draw_3_1_word */ },
        { 223 /* ref:guest_draw_3_2_column */, 0 /* ref:guest_draw_3_2_group */, UINT32_C(0xC050C050) /* ref:guest_draw_3_2_word */ },
        { 303 /* ref:guest_draw_3_3_column */, 31 /* ref:guest_draw_3_3_group */, UINT32_C(0x30B030B0) /* ref:guest_draw_3_3_word */ },
    },
    { /* frame 4 */
        { 16 /* ref:guest_draw_4_0_column */, 24 /* ref:guest_draw_4_0_group */, UINT32_C(0x406040A0) /* ref:guest_draw_4_0_word */ },
        { 128 /* ref:guest_draw_4_1_column */, 8 /* ref:guest_draw_4_1_group */, UINT32_C(0x30A03060) /* ref:guest_draw_4_1_word */ },
        { 192 /* ref:guest_draw_4_2_column */, 16 /* ref:guest_draw_4_2_group */, UINT32_C(0x30503050) /* ref:guest_draw_4_2_word */ },
        { 280 /* ref:guest_draw_4_3_column */, 12 /* ref:guest_draw_4_3_group */, UINT32_C(0x30B030B0) /* ref:guest_draw_4_3_word */ },
    },
    { /* frame 5 */
        { 63 /* ref:guest_draw_5_0_column */, 0 /* ref:guest_draw_5_0_group */, UINT32_C(0xC060C0A0) /* ref:guest_draw_5_0_word */ },
        { 111 /* ref:guest_draw_5_1_column */, 16 /* ref:guest_draw_5_1_group */, UINT32_C(0x60A06060) /* ref:guest_draw_5_1_word */ },
        { 192 /* ref:guest_draw_5_2_column */, 15 /* ref:guest_draw_5_2_group */, UINT32_C(0x90509050) /* ref:guest_draw_5_2_word */ },
        { 240 /* ref:guest_draw_5_3_column */, 31 /* ref:guest_draw_5_3_group */, UINT32_C(0x30B030B0) /* ref:guest_draw_5_3_word */ },
    },
    { /* frame 6 */
        { 8 /* ref:guest_draw_6_0_column */, 28 /* ref:guest_draw_6_0_group */, UINT32_C(0x606060A0) /* ref:guest_draw_6_0_word */ },
        { 136 /* ref:guest_draw_6_1_column */, 4 /* ref:guest_draw_6_1_group */, UINT32_C(0xA0A0A060) /* ref:guest_draw_6_1_word */ },
        { 196 /* ref:guest_draw_6_2_column */, 22 /* ref:guest_draw_6_2_group */, UINT32_C(0x90509050) /* ref:guest_draw_6_2_word */ },
        { 268 /* ref:guest_draw_6_3_column */, 10 /* ref:guest_draw_6_3_group */, UINT32_C(0xD0B0D0B0) /* ref:guest_draw_6_3_word */ },
    },
    { /* frame 7 */
        { 60 /* ref:guest_draw_7_0_column */, 30 /* ref:guest_draw_7_0_group */, UINT32_C(0x406040A0) /* ref:guest_draw_7_0_word */ },
        { 104 /* ref:guest_draw_7_1_column */, 20 /* ref:guest_draw_7_1_group */, UINT32_C(0xC0A0C060) /* ref:guest_draw_7_1_word */ },
        { 194 /* ref:guest_draw_7_2_column */, 15 /* ref:guest_draw_7_2_group */, UINT32_C(0x30503050) /* ref:guest_draw_7_2_word */ },
        { 268 /* ref:guest_draw_7_3_column */, 10 /* ref:guest_draw_7_3_group */, UINT32_C(0xD0B0D0B0) /* ref:guest_draw_7_3_word */ },
    },
    { /* frame 8 */
        { 0 /* ref:guest_draw_8_0_column */, 31 /* ref:guest_draw_8_0_group */, UINT32_C(0x306030A0) /* ref:guest_draw_8_0_word */ },
        { 143 /* ref:guest_draw_8_1_column */, 31 /* ref:guest_draw_8_1_group */, UINT32_C(0xA0A0A060) /* ref:guest_draw_8_1_word */ },
        { 160 /* ref:guest_draw_8_2_column */, 0 /* ref:guest_draw_8_2_group */, UINT32_C(0x60506050) /* ref:guest_draw_8_2_word */ },
        { 268 /* ref:guest_draw_8_3_column */, 10 /* ref:guest_draw_8_3_group */, UINT32_C(0xD0B0D0B0) /* ref:guest_draw_8_3_word */ },
    },
};

/* The rumble record each latched field (serial 1..19) shows for each port. */
struct rumble_rec { uint32_t motor, generation; uint64_t change_tick; };
static const struct rumble_rec rumble_table[19][4] = {
    { /* serial 1 */
        { 0 /* ref:guest_rumble_01_0_motor */, 0 /* ref:guest_rumble_01_0_generation */, 0 /* ref:guest_rumble_01_0_change_tick */ },
        { 0 /* ref:guest_rumble_01_1_motor */, 0 /* ref:guest_rumble_01_1_generation */, 0 /* ref:guest_rumble_01_1_change_tick */ },
        { 0 /* ref:guest_rumble_01_2_motor */, 0 /* ref:guest_rumble_01_2_generation */, 0 /* ref:guest_rumble_01_2_change_tick */ },
        { 0 /* ref:guest_rumble_01_3_motor */, 0 /* ref:guest_rumble_01_3_generation */, 0 /* ref:guest_rumble_01_3_change_tick */ },
    },
    { /* serial 2 */
        { 0 /* ref:guest_rumble_02_0_motor */, 0 /* ref:guest_rumble_02_0_generation */, 0 /* ref:guest_rumble_02_0_change_tick */ },
        { 0 /* ref:guest_rumble_02_1_motor */, 0 /* ref:guest_rumble_02_1_generation */, 0 /* ref:guest_rumble_02_1_change_tick */ },
        { 0 /* ref:guest_rumble_02_2_motor */, 0 /* ref:guest_rumble_02_2_generation */, 0 /* ref:guest_rumble_02_2_change_tick */ },
        { 0 /* ref:guest_rumble_02_3_motor */, 0 /* ref:guest_rumble_02_3_generation */, 0 /* ref:guest_rumble_02_3_change_tick */ },
    },
    { /* serial 3 */
        { 0 /* ref:guest_rumble_03_0_motor */, 0 /* ref:guest_rumble_03_0_generation */, 0 /* ref:guest_rumble_03_0_change_tick */ },
        { 0 /* ref:guest_rumble_03_1_motor */, 0 /* ref:guest_rumble_03_1_generation */, 0 /* ref:guest_rumble_03_1_change_tick */ },
        { 0 /* ref:guest_rumble_03_2_motor */, 0 /* ref:guest_rumble_03_2_generation */, 0 /* ref:guest_rumble_03_2_change_tick */ },
        { 0 /* ref:guest_rumble_03_3_motor */, 0 /* ref:guest_rumble_03_3_generation */, 0 /* ref:guest_rumble_03_3_change_tick */ },
    },
    { /* serial 4 */
        { 0 /* ref:guest_rumble_04_0_motor */, 0 /* ref:guest_rumble_04_0_generation */, 0 /* ref:guest_rumble_04_0_change_tick */ },
        { 0 /* ref:guest_rumble_04_1_motor */, 0 /* ref:guest_rumble_04_1_generation */, 0 /* ref:guest_rumble_04_1_change_tick */ },
        { 0 /* ref:guest_rumble_04_2_motor */, 0 /* ref:guest_rumble_04_2_generation */, 0 /* ref:guest_rumble_04_2_change_tick */ },
        { 0 /* ref:guest_rumble_04_3_motor */, 0 /* ref:guest_rumble_04_3_generation */, 0 /* ref:guest_rumble_04_3_change_tick */ },
    },
    { /* serial 5 */
        { 0 /* ref:guest_rumble_05_0_motor */, 0 /* ref:guest_rumble_05_0_generation */, 0 /* ref:guest_rumble_05_0_change_tick */ },
        { 0 /* ref:guest_rumble_05_1_motor */, 0 /* ref:guest_rumble_05_1_generation */, 0 /* ref:guest_rumble_05_1_change_tick */ },
        { 0 /* ref:guest_rumble_05_2_motor */, 0 /* ref:guest_rumble_05_2_generation */, 0 /* ref:guest_rumble_05_2_change_tick */ },
        { 0 /* ref:guest_rumble_05_3_motor */, 0 /* ref:guest_rumble_05_3_generation */, 0 /* ref:guest_rumble_05_3_change_tick */ },
    },
    { /* serial 6 */
        { 0 /* ref:guest_rumble_06_0_motor */, 0 /* ref:guest_rumble_06_0_generation */, 0 /* ref:guest_rumble_06_0_change_tick */ },
        { 0 /* ref:guest_rumble_06_1_motor */, 0 /* ref:guest_rumble_06_1_generation */, 0 /* ref:guest_rumble_06_1_change_tick */ },
        { 0 /* ref:guest_rumble_06_2_motor */, 0 /* ref:guest_rumble_06_2_generation */, 0 /* ref:guest_rumble_06_2_change_tick */ },
        { 0 /* ref:guest_rumble_06_3_motor */, 0 /* ref:guest_rumble_06_3_generation */, 0 /* ref:guest_rumble_06_3_change_tick */ },
    },
    { /* serial 7 */
        { 1 /* ref:guest_rumble_07_0_motor */, 1 /* ref:guest_rumble_07_0_generation */, 48880260 /* ref:guest_rumble_07_0_change_tick */ },
        { 2 /* ref:guest_rumble_07_1_motor */, 1 /* ref:guest_rumble_07_1_generation */, 48880260 /* ref:guest_rumble_07_1_change_tick */ },
        { 0 /* ref:guest_rumble_07_2_motor */, 0 /* ref:guest_rumble_07_2_generation */, 0 /* ref:guest_rumble_07_2_change_tick */ },
        { 0 /* ref:guest_rumble_07_3_motor */, 0 /* ref:guest_rumble_07_3_generation */, 0 /* ref:guest_rumble_07_3_change_tick */ },
    },
    { /* serial 8 */
        { 1 /* ref:guest_rumble_08_0_motor */, 1 /* ref:guest_rumble_08_0_generation */, 48880260 /* ref:guest_rumble_08_0_change_tick */ },
        { 2 /* ref:guest_rumble_08_1_motor */, 1 /* ref:guest_rumble_08_1_generation */, 48880260 /* ref:guest_rumble_08_1_change_tick */ },
        { 0 /* ref:guest_rumble_08_2_motor */, 0 /* ref:guest_rumble_08_2_generation */, 0 /* ref:guest_rumble_08_2_change_tick */ },
        { 0 /* ref:guest_rumble_08_3_motor */, 0 /* ref:guest_rumble_08_3_generation */, 0 /* ref:guest_rumble_08_3_change_tick */ },
    },
    { /* serial 9 */
        { 0 /* ref:guest_rumble_09_0_motor */, 2 /* ref:guest_rumble_09_0_generation */, 65096460 /* ref:guest_rumble_09_0_change_tick */ },
        { 0 /* ref:guest_rumble_09_1_motor */, 2 /* ref:guest_rumble_09_1_generation */, 65096460 /* ref:guest_rumble_09_1_change_tick */ },
        { 0 /* ref:guest_rumble_09_2_motor */, 0 /* ref:guest_rumble_09_2_generation */, 0 /* ref:guest_rumble_09_2_change_tick */ },
        { 0 /* ref:guest_rumble_09_3_motor */, 0 /* ref:guest_rumble_09_3_generation */, 0 /* ref:guest_rumble_09_3_change_tick */ },
    },
    { /* serial 10 */
        { 0 /* ref:guest_rumble_10_0_motor */, 2 /* ref:guest_rumble_10_0_generation */, 65096460 /* ref:guest_rumble_10_0_change_tick */ },
        { 0 /* ref:guest_rumble_10_1_motor */, 2 /* ref:guest_rumble_10_1_generation */, 65096460 /* ref:guest_rumble_10_1_change_tick */ },
        { 0 /* ref:guest_rumble_10_2_motor */, 0 /* ref:guest_rumble_10_2_generation */, 0 /* ref:guest_rumble_10_2_change_tick */ },
        { 0 /* ref:guest_rumble_10_3_motor */, 0 /* ref:guest_rumble_10_3_generation */, 0 /* ref:guest_rumble_10_3_change_tick */ },
    },
    { /* serial 11 */
        { 0 /* ref:guest_rumble_11_0_motor */, 2 /* ref:guest_rumble_11_0_generation */, 65096460 /* ref:guest_rumble_11_0_change_tick */ },
        { 1 /* ref:guest_rumble_11_1_motor */, 3 /* ref:guest_rumble_11_1_generation */, 81312660 /* ref:guest_rumble_11_1_change_tick */ },
        { 2 /* ref:guest_rumble_11_2_motor */, 1 /* ref:guest_rumble_11_2_generation */, 81312660 /* ref:guest_rumble_11_2_change_tick */ },
        { 1 /* ref:guest_rumble_11_3_motor */, 1 /* ref:guest_rumble_11_3_generation */, 81312660 /* ref:guest_rumble_11_3_change_tick */ },
    },
    { /* serial 12 */
        { 0 /* ref:guest_rumble_12_0_motor */, 2 /* ref:guest_rumble_12_0_generation */, 65096460 /* ref:guest_rumble_12_0_change_tick */ },
        { 1 /* ref:guest_rumble_12_1_motor */, 3 /* ref:guest_rumble_12_1_generation */, 81312660 /* ref:guest_rumble_12_1_change_tick */ },
        { 2 /* ref:guest_rumble_12_2_motor */, 1 /* ref:guest_rumble_12_2_generation */, 81312660 /* ref:guest_rumble_12_2_change_tick */ },
        { 0 /* ref:guest_rumble_12_3_motor */, 2 /* ref:guest_rumble_12_3_generation */, 90733500 /* ref:guest_rumble_12_3_change_tick */ },
    },
    { /* serial 13 */
        { 1 /* ref:guest_rumble_13_0_motor */, 3 /* ref:guest_rumble_13_0_generation */, 97528860 /* ref:guest_rumble_13_0_change_tick */ },
        { 2 /* ref:guest_rumble_13_1_motor */, 4 /* ref:guest_rumble_13_1_generation */, 97528860 /* ref:guest_rumble_13_1_change_tick */ },
        { 0 /* ref:guest_rumble_13_2_motor */, 2 /* ref:guest_rumble_13_2_generation */, 97528860 /* ref:guest_rumble_13_2_change_tick */ },
        { 0 /* ref:guest_rumble_13_3_motor */, 2 /* ref:guest_rumble_13_3_generation */, 90733500 /* ref:guest_rumble_13_3_change_tick */ },
    },
    { /* serial 14 */
        { 1 /* ref:guest_rumble_14_0_motor */, 3 /* ref:guest_rumble_14_0_generation */, 97528860 /* ref:guest_rumble_14_0_change_tick */ },
        { 2 /* ref:guest_rumble_14_1_motor */, 4 /* ref:guest_rumble_14_1_generation */, 97528860 /* ref:guest_rumble_14_1_change_tick */ },
        { 0 /* ref:guest_rumble_14_2_motor */, 2 /* ref:guest_rumble_14_2_generation */, 97528860 /* ref:guest_rumble_14_2_change_tick */ },
        { 0 /* ref:guest_rumble_14_3_motor */, 2 /* ref:guest_rumble_14_3_generation */, 90733500 /* ref:guest_rumble_14_3_change_tick */ },
    },
    { /* serial 15 */
        { 0 /* ref:guest_rumble_15_0_motor */, 4 /* ref:guest_rumble_15_0_generation */, 113745060 /* ref:guest_rumble_15_0_change_tick */ },
        { 1 /* ref:guest_rumble_15_1_motor */, 5 /* ref:guest_rumble_15_1_generation */, 113745060 /* ref:guest_rumble_15_1_change_tick */ },
        { 2 /* ref:guest_rumble_15_2_motor */, 3 /* ref:guest_rumble_15_2_generation */, 113745060 /* ref:guest_rumble_15_2_change_tick */ },
        { 0 /* ref:guest_rumble_15_3_motor */, 2 /* ref:guest_rumble_15_3_generation */, 90733500 /* ref:guest_rumble_15_3_change_tick */ },
    },
    { /* serial 16 */
        { 0 /* ref:guest_rumble_16_0_motor */, 4 /* ref:guest_rumble_16_0_generation */, 113745060 /* ref:guest_rumble_16_0_change_tick */ },
        { 1 /* ref:guest_rumble_16_1_motor */, 5 /* ref:guest_rumble_16_1_generation */, 113745060 /* ref:guest_rumble_16_1_change_tick */ },
        { 2 /* ref:guest_rumble_16_2_motor */, 3 /* ref:guest_rumble_16_2_generation */, 113745060 /* ref:guest_rumble_16_2_change_tick */ },
        { 1 /* ref:guest_rumble_16_3_motor */, 3 /* ref:guest_rumble_16_3_generation */, 129451608 /* ref:guest_rumble_16_3_change_tick */ },
    },
    { /* serial 17 */
        { 0 /* ref:guest_rumble_17_0_motor */, 4 /* ref:guest_rumble_17_0_generation */, 113745060 /* ref:guest_rumble_17_0_change_tick */ },
        { 1 /* ref:guest_rumble_17_1_motor */, 5 /* ref:guest_rumble_17_1_generation */, 113745060 /* ref:guest_rumble_17_1_change_tick */ },
        { 2 /* ref:guest_rumble_17_2_motor */, 3 /* ref:guest_rumble_17_2_generation */, 113745060 /* ref:guest_rumble_17_2_change_tick */ },
        { 1 /* ref:guest_rumble_17_3_motor */, 3 /* ref:guest_rumble_17_3_generation */, 129451608 /* ref:guest_rumble_17_3_change_tick */ },
    },
    { /* serial 18 */
        { 0 /* ref:guest_rumble_18_0_motor */, 4 /* ref:guest_rumble_18_0_generation */, 113745060 /* ref:guest_rumble_18_0_change_tick */ },
        { 1 /* ref:guest_rumble_18_1_motor */, 5 /* ref:guest_rumble_18_1_generation */, 113745060 /* ref:guest_rumble_18_1_change_tick */ },
        { 2 /* ref:guest_rumble_18_2_motor */, 3 /* ref:guest_rumble_18_2_generation */, 113745060 /* ref:guest_rumble_18_2_change_tick */ },
        { 1 /* ref:guest_rumble_18_3_motor */, 3 /* ref:guest_rumble_18_3_generation */, 129451608 /* ref:guest_rumble_18_3_change_tick */ },
    },
    { /* serial 19 */
        { 0 /* ref:guest_rumble_19_0_motor */, 4 /* ref:guest_rumble_19_0_generation */, 113745060 /* ref:guest_rumble_19_0_change_tick */ },
        { 0 /* ref:guest_rumble_19_1_motor */, 6 /* ref:guest_rumble_19_1_generation */, 146177460 /* ref:guest_rumble_19_1_change_tick */ },
        { 0 /* ref:guest_rumble_19_2_motor */, 4 /* ref:guest_rumble_19_2_generation */, 146177460 /* ref:guest_rumble_19_2_change_tick */ },
        { 0 /* ref:guest_rumble_19_3_motor */, 4 /* ref:guest_rumble_19_3_generation */, 146177460 /* ref:guest_rumble_19_3_change_tick */ },
    },
};

/* The buffer shown at each latched serial (0 = A, 1 = B) and the bodies completed at its latch. */
static const uint32_t displayed[19] = {
    0 /* ref:guest_displayed_01 */, 0 /* ref:guest_displayed_02 */, 1 /* ref:guest_displayed_03 */, 1 /* ref:guest_displayed_04 */, 0 /* ref:guest_displayed_05 */,
    0 /* ref:guest_displayed_06 */, 1 /* ref:guest_displayed_07 */, 1 /* ref:guest_displayed_08 */, 0 /* ref:guest_displayed_09 */, 0 /* ref:guest_displayed_10 */,
    1 /* ref:guest_displayed_11 */, 1 /* ref:guest_displayed_12 */, 0 /* ref:guest_displayed_13 */, 0 /* ref:guest_displayed_14 */, 1 /* ref:guest_displayed_15 */,
    1 /* ref:guest_displayed_16 */, 0 /* ref:guest_displayed_17 */, 0 /* ref:guest_displayed_18 */, 0 /* ref:guest_displayed_19 */,
};
static const uint32_t completed[19] = {
    1 /* ref:guest_completed_01 */, 1 /* ref:guest_completed_02 */, 2 /* ref:guest_completed_03 */, 2 /* ref:guest_completed_04 */, 3 /* ref:guest_completed_05 */,
    3 /* ref:guest_completed_06 */, 4 /* ref:guest_completed_07 */, 4 /* ref:guest_completed_08 */, 5 /* ref:guest_completed_09 */, 5 /* ref:guest_completed_10 */,
    6 /* ref:guest_completed_11 */, 6 /* ref:guest_completed_12 */, 7 /* ref:guest_completed_13 */, 7 /* ref:guest_completed_14 */, 8 /* ref:guest_completed_15 */,
    8 /* ref:guest_completed_16 */, 8 /* ref:guest_completed_17 */, 8 /* ref:guest_completed_18 */, 8 /* ref:guest_completed_19 */,
};
/* Samples each port counted in its mailbox row after the whole run. */
static const uint32_t mailbox_samples[4] = {
    7 /* ref:guest_mailbox_samples_0 */, 7 /* ref:guest_mailbox_samples_1 */, 7 /* ref:guest_mailbox_samples_2 */, 6 /* ref:guest_mailbox_samples_3 */,
};

/* After a reset the guest reruns from tick 0 against the kept pads and no new store. */
static const struct draw reset_draws[4] = {
    { 0 /* ref:guest_reset_draw_0_column */, 31 /* ref:guest_reset_draw_0_group */, UINT32_C(0x306030A0) /* ref:guest_reset_draw_0_word */ },
    { 143 /* ref:guest_reset_draw_1_column */, 31 /* ref:guest_reset_draw_1_group */, UINT32_C(0xA0A0A060) /* ref:guest_reset_draw_1_word */ },
    { 160 /* ref:guest_reset_draw_2_column */, 0 /* ref:guest_reset_draw_2_group */, UINT32_C(0x60506050) /* ref:guest_reset_draw_2_word */ },
    { 272 /* ref:guest_reset_draw_3_column */, 16 /* ref:guest_reset_draw_3_group */, UINT32_C(0x30B030B0) /* ref:guest_reset_draw_3_word */ },
};
static const struct rumble_rec reset_steady[4] = {
    { 0 /* ref:guest_reset_0_steady_motor */, 0 /* ref:guest_reset_0_steady_generation */, 0 /* ref:guest_reset_0_steady_change_tick */ },
    { 1 /* ref:guest_reset_1_steady_motor */, 1 /* ref:guest_reset_1_steady_generation */, 16447860 /* ref:guest_reset_1_steady_change_tick */ },
    { 2 /* ref:guest_reset_2_steady_motor */, 1 /* ref:guest_reset_2_steady_generation */, 16447860 /* ref:guest_reset_2_steady_change_tick */ },
    { 0 /* ref:guest_reset_3_steady_motor */, 0 /* ref:guest_reset_3_steady_generation */, 0 /* ref:guest_reset_3_steady_change_tick */ },
};
static const struct rumble_rec reset_final[4] = {
    { 0 /* ref:guest_reset_0_final_motor */, 0 /* ref:guest_reset_0_final_generation */, 0 /* ref:guest_reset_0_final_change_tick */ },
    { 0 /* ref:guest_reset_1_final_motor */, 2 /* ref:guest_reset_1_final_generation */, 146177460 /* ref:guest_reset_1_final_change_tick */ },
    { 0 /* ref:guest_reset_2_final_motor */, 2 /* ref:guest_reset_2_final_generation */, 146177460 /* ref:guest_reset_2_final_change_tick */ },
    { 0 /* ref:guest_reset_3_final_motor */, 0 /* ref:guest_reset_3_final_generation */, 0 /* ref:guest_reset_3_final_change_tick */ },
};
static const uint32_t reset_samples[4] = {
    7 /* ref:guest_reset_samples_0 */, 7 /* ref:guest_reset_samples_1 */, 7 /* ref:guest_reset_samples_2 */, 7 /* ref:guest_reset_samples_3 */,
};

/* The oracle's word row: the guest's arming sequence (four output-buffer stores, the poll register store, three reads
 * stored to the trace area), executed as a small program. */
static const struct { const char *name; uint32_t words[26]; } arm_rows[] = {
    { "guest_arm_poll", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800040, 0x60840300, 0x90830000, 0x3C800040, 0x60840300, 0x9083000C, 0x3C800040, 0x60840300, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x608402F0, 0x90830030, 0x80A30030, 0x90A60000, 0x80A30000, 0x90A60004, 0x80A30024, 0x90A60008, 0x48000000 } },
};

/* Which tape tuple each frame's sample comes from, per port (-1: no sample yet, the kept words are zero). Frame 7 on
 * port 3 is the pending-response body and frame 8 on port 3 the no-device body: both keep the words of frame 6. The
 * shape follows the tape's set placement, one visible state per body 2..8. */
static const int frame_source[8][4] = {
    { -1, -1, -1, -1 },
    {  0,  1,  2,  3 },
    {  4,  5,  6,  7 },
    {  8,  9, 10, 11 },
    { 12, 13, 14, 15 },
    { 16, 17, 18, 19 },
    { 20, 21, 22, 19 },
    { 24, 25, 26, 19 },
};

/* ---- helpers --------------------------------------------------------------------------------------------- */

static void put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t get32(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}
static uint64_t fnv_bytes(uint64_t h, const uint8_t *p, size_t n) {
    for (size_t i = 0; i < n; ++i) h = (h ^ p[i]) * FNV_PRIME;
    return h;
}
static uint32_t xorshift32(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return *s = x;
}
static int8_t signed_of_wire(uint32_t wire) { return (int8_t)((int)wire - 128); }

/* SHA-256 of the product, for the identity check of the compiled guest bytes. */
static uint32_t rotr32(uint32_t x, unsigned n) { return (x >> n) | (x << (32u - n)); }
static void sha256(const uint8_t *data, size_t size, uint8_t out[32]) {
    static const uint32_t k[64] = {
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2 };
    uint32_t h[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
    uint8_t block[128];
    const size_t blocks = (size + 9u + 63u) / 64u;
    for (size_t b = 0; b < blocks; ++b) {
        memset(block, 0, 64);
        for (size_t i = 0; i < 64u; ++i) {
            const size_t at = b * 64u + i;
            if (at < size) block[i] = data[at];
            else if (at == size) block[i] = 0x80;
        }
        if (b + 1u == blocks) {
            const uint64_t bits = (uint64_t)size * 8u;
            for (unsigned i = 0; i < 8u; ++i) block[56u + i] = (uint8_t)(bits >> (56u - 8u * i));
        }
        uint32_t w[64];
        for (unsigned i = 0; i < 16u; ++i) w[i] = get32(block + 4u * i);
        for (unsigned i = 16; i < 64u; ++i) {
            const uint32_t s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const uint32_t s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = h[0], bb = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (unsigned i = 0; i < 64u; ++i) {
            const uint32_t t1 = hh + (rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25)) + ((e & f) ^ (~e & g)) + k[i] + w[i];
            const uint32_t t2 = (rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22)) + ((a & bb) ^ (a & c) ^ (bb & c));
            hh = g; g = f; f = e; e = d + t1; d = c; c = bb; bb = a; a = t1 + t2;
        }
        h[0] += a; h[1] += bb; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    for (unsigned i = 0; i < 8u; ++i) put32(out + 4u * i, h[i]);
}

/* The words a standard pad's poll delivers for a tape tuple (mode 3): the high word carries the first button byte in
 * bits 29:24, the second (a constant top bit and the low button bits) in 23:16 and the two stick wire bytes; the low
 * word the two C-stick bytes and the two trigger bytes. Bits 31:30 are status flags and are not pad data. */
static uint32_t wire_high(const struct tape_entry *e) {
    return (((e->buttons >> 8) & 0x1Fu) << 24) | ((0x80u | (e->buttons & 0x7Fu)) << 16) | (e->sx << 8) | e->sy;
}
static uint32_t wire_low(const struct tape_entry *e) {
    return (e->cx << 24) | (e->cy << 16) | (e->tl << 8) | e->tr;
}

/* The block the guest draws for a pair of kept words (the guest's rule: band origin plus bits 15:10 of the high word,
 * the row group from bits 7:3, the palette word from bits 25:24 of the high word, bright when bit 7 of the low word is
 * set). */
static struct draw draw_of_words(unsigned port, uint32_t high, uint32_t low) {
    struct draw d;
    d.column = band_origin[port] + ((high >> 10) & 0x3Fu);
    d.group = (high >> 3) & 0x1Fu;
    d.word = palette[8u * port + ((low & 0x80u) ? 4u : 0u) + ((high >> 24) & 3u)];
    return d;
}

/* ---- the expected latched fields ---------------------------------------------------------------------------- */

static uint8_t expected_field[19][307200];
static uint64_t expected_digest[19];
static int expected_ready;

static void paint(uint8_t *buffer, const struct draw *d) {
    for (unsigned line = 0; line < 8u; ++line) {
        const size_t start = (size_t)row_offset[d->group] + (size_t)line * ROW_WORDS + d->column;
        for (unsigned column = 0; column < 8u; ++column) put32(buffer + 4u * (start + column), d->word);
    }
}

static void build_expected(void) {
    static uint8_t buffers[2][2u * 307200u];
    unsigned next_frame = 1;
    memset(buffers, 0, sizeof(buffers));
    for (unsigned serial = 1; serial <= FIELDS; ++serial) {
        while (next_frame <= FRAMES && next_frame <= completed[serial - 1u]) {
            for (unsigned port = 0; port < PORTS; ++port) paint(buffers[next_frame % 2u], &draws[next_frame - 1u][port]);
            ++next_frame;
        }
        const unsigned parity = (serial - 1u) % 2u;
        const uint8_t *buffer = buffers[displayed[serial - 1u]];
        for (unsigned row = 0; row < FIELD_ROWS; ++row)
            memcpy(expected_field[serial - 1u] + (size_t)row * ROW_BYTES, buffer + (size_t)(2u * row + parity) * ROW_BYTES, ROW_BYTES);
        expected_digest[serial - 1u] = fnv_bytes(FNV_BASIS, expected_field[serial - 1u], FIELD_BYTES);
    }
    expected_ready = 1;
}

/* ---- one run of the guest against the tape ------------------------------------------------------------------- */

enum { POLICY_NOMINAL, POLICY_FINE, POLICY_MIXED, POLICY_WRONG };

struct record {
    uint8_t *pixels;                 /* FIELDS latched fields back to back, or NULL when only digests are kept */
    unsigned fields;                 /* fields latched and read */
    uint64_t digest[19];             /* FNV-1a-64 of each latched field */
    uint64_t latch_tick[19];
    gc_pad_output rumble[19][4];     /* each port's record read when its field was first seen latched */
    uint32_t mailbox[20];
    uint64_t calls, retired;
    uint64_t landing;                /* guest ticks when the one uncut set was applied, 0 when none */
};

struct drive {
    gc_machine *m;
    unsigned policy;
    int tape_on, swap;
    uint32_t rng;
    uint64_t retired, calls;
    unsigned next, seen;
    struct record *rec;
    uint8_t scratch[307200];
};

static int is_late_set(unsigned index) {
    return tape[index].port == WRONG_SET_PORT && tape[index].tick == WRONG_SET_TICK;
}

/* Apply one tape tuple through the public call; swap exchanges the two triggers and the two trigger clicks. */
static int apply_tuple(gc_machine *m, const struct tape_entry *e, int swap) {
    gc_pad_port p;
    memset(&p, 0, sizeof(p));
    p.struct_size = (uint32_t)sizeof(p);
    p.device = e->device ? GC_PAD_STANDARD : GC_PAD_NONE;
    if (e->device) {
        uint32_t buttons = e->buttons, tl = e->tl, tr = e->tr;
        if (swap) {
            const uint32_t t = tl;
            tl = tr; tr = t;
            buttons = (buttons & ~(GC_PAD_L_CLICK | GC_PAD_R_CLICK))
                    | ((e->buttons & GC_PAD_L_CLICK) ? GC_PAD_R_CLICK : 0u) | ((e->buttons & GC_PAD_R_CLICK) ? GC_PAD_L_CLICK : 0u);
        }
        p.buttons = buttons;
        p.stick_x = signed_of_wire(e->sx); p.stick_y = signed_of_wire(e->sy);
        p.c_x = signed_of_wire(e->cx); p.c_y = signed_of_wire(e->cy);
        p.trigger_l = (uint8_t)tl; p.trigger_r = (uint8_t)tr;
    }
    CHECK(gc_set_pad_port(m, e->port, &p) == GC_OK);
    return 0;
}

static int read_mailbox(gc_machine *m, uint32_t out[MAILBOX_WORDS]) {
    uint8_t raw[4u * MAILBOX_WORDS];
    CHECK(gc_read_memory(m, MAILBOX_ADDR, raw, sizeof(raw)) == GC_OK);
    for (unsigned i = 0; i < MAILBOX_WORDS; ++i) out[i] = get32(raw + 4u * i);
    return 0;
}

/* After a call: when a new field has latched, read it (its serials come one at a time, none skipped) and every port's
 * rumble record. A call of at most 4096 instructions is far shorter than the distance from a field end to the next
 * poll or set, so the record read here is the record at the latch. */
static int observe(struct drive *d) {
    gc_video_info info, again;
    memset(&info, 0, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    const gc_status status = gc_query_video(d->m, &info);
    if (status == GC_NO_FRAME) return 0;
    CHECK(status == GC_OK);
    if (info.field_serial == d->seen) return 0;
    CHECK(d->seen < FIELDS && info.field_serial == (uint64_t)d->seen + 1u);
    CHECK(info.flags == 0 && info.format == GC_VIDEO_YUYV422 && info.width == 2u * ROW_WORDS && info.height == FIELD_ROWS);
    CHECK(info.stride_bytes == ROW_BYTES && info.required_bytes == FIELD_BYTES);
    CHECK(info.parity == d->seen % 2u && info.latch_tick == FIELD_TICKS * info.field_serial);
    uint8_t *into = d->rec->pixels ? d->rec->pixels + (size_t)d->seen * FIELD_BYTES : d->scratch;
    memset(&again, 0, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    CHECK(gc_read_video(d->m, &again, into, FIELD_BYTES) == GC_OK && memcmp(&again, &info, sizeof(info)) == 0);
    d->rec->digest[d->seen] = fnv_bytes(FNV_BASIS, into, FIELD_BYTES);
    d->rec->latch_tick[d->seen] = info.latch_tick;
    for (uint32_t port = 0; port < PORTS; ++port) {
        gc_pad_output out;
        memset(&out, 0, sizeof(out));
        out.struct_size = (uint32_t)sizeof(out);
        CHECK(gc_read_pad_output(d->m, port, &out) == GC_OK);
        d->rec->rumble[d->seen][port] = out;
    }
    ++d->seen;
    ++d->rec->fields;
    return 0;
}

static uint32_t draw_budget(struct drive *d) {
    switch (d->policy) {
    case POLICY_NOMINAL: return PART_NOMINAL_BUDGET;
    case POLICY_FINE: return PART_FINE_BUDGET;
    case POLICY_WRONG: return PART_WRONG_BUDGET;
    default: return 1u + xorshift32(&d->rng) % PART_MIXED_BUDGET;
    }
}

/* Retire END_RETIRED instructions in calls of the policy's budget, each trimmed to the next cut, applying every tape
 * tuple after exactly its tick / 3 instructions. The wrong policy leaves the one late set uncut: it is applied after
 * the call that contains its tick. Every call must retire what it was given. */
static int drive_run(struct drive *d) {
    while (d->retired < END_RETIRED) {
        while (d->tape_on && d->next < TAPE_COUNT && tape[d->next].tick / TICKS_PER_INSTRUCTION <= d->retired) {
            const struct tape_entry *e = &tape[d->next];
            gc_guest_time now;
            memset(&now, 0, sizeof(now));
            now.struct_size = (uint32_t)sizeof(now);
            CHECK(gc_read_guest_time(d->m, &now) == GC_OK && now.ticks_per_retired == TICKS_PER_INSTRUCTION);
            CHECK(now.ticks == d->retired * TICKS_PER_INSTRUCTION);
            if (d->policy == POLICY_WRONG && is_late_set(d->next)) {
                CHECK(now.ticks > e->tick);
                d->rec->landing = now.ticks;
            } else {
                CHECK(now.ticks == e->tick);
            }
            RUN(apply_tuple(d->m, e, d->swap));
            ++d->next;
        }
        uint64_t limit = END_RETIRED;
        if (d->tape_on) {
            for (unsigned i = d->next; i < TAPE_COUNT; ++i) {
                if (d->policy == POLICY_WRONG && is_late_set(i)) continue;
                if (tape[i].tick / TICKS_PER_INSTRUCTION < limit) limit = tape[i].tick / TICKS_PER_INSTRUCTION;
                break;
            }
        }
        CHECK(limit > d->retired);
        uint64_t n = draw_budget(d);
        if (n > limit - d->retired) n = limit - d->retired;
        gc_progress progress;
        memset(&progress, 0, sizeof(progress));
        CHECK(gc_advance(d->m, (uint32_t)n, &progress) == GC_OK && progress.retired == n && progress.stop == GC_BUDGET_EXHAUSTED);
        d->retired += n;
        ++d->calls;
        RUN(observe(d));
    }
    RUN(read_mailbox(d->m, d->rec->mailbox));
    d->rec->calls = d->calls;
    d->rec->retired = d->retired;
    CHECK(d->rec->fields == FIELDS && d->seen == FIELDS);
    return 0;
}

static int record_init(struct record *rec, int keep_pixels) {
    memset(rec, 0, sizeof(*rec));
    if (keep_pixels) {
        rec->pixels = malloc(TOTAL_BYTES);
        CHECK(rec->pixels != NULL);
    }
    return 0;
}
static void record_free(struct record *rec) {
    free(rec->pixels);
    rec->pixels = NULL;
}

static int create_guest(gc_machine **m) {
    const gc_create_options options = { sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_ELF };
    CHECK(gc_create_homebrew_ex(&options, si_fixture, sizeof(si_fixture), m) == GC_OK);
    return 0;
}

/* One whole run under a call schedule; with a reset record the machine is reset after the run and replayed from tick 0
 * with no further store, so only the pads kept across the reset drive the second pass. */
static int run_tape(unsigned policy, int swap, struct record *rec, struct record *after_reset) {
    struct drive *d = calloc(1, sizeof(*d));
    CHECK(d != NULL);
    d->policy = policy; d->tape_on = 1; d->swap = swap; d->rng = PART_MIXED_SEED; d->rec = rec;
    RUN(create_guest(&d->m));
    RUN(drive_run(d));
    if (after_reset) {
        gc_video_info info;
        gc_guest_time now;
        memset(&info, 0, sizeof(info));
        info.struct_size = (uint32_t)sizeof(info);
        memset(&now, 0, sizeof(now));
        now.struct_size = (uint32_t)sizeof(now);
        CHECK(gc_reset(d->m) == GC_OK);
        CHECK(gc_query_video(d->m, &info) == GC_NO_FRAME);
        CHECK(gc_read_guest_time(d->m, &now) == GC_OK && now.ticks == 0);
        d->tape_on = 0; d->policy = POLICY_NOMINAL; d->retired = 0; d->calls = 0; d->next = 0; d->seen = 0;
        d->rec = after_reset;
        RUN(drive_run(d));
    }
    gc_destroy(d->m);
    free(d);
    return 0;
}

static struct record shared, shared_reset;
static int shared_ready;
static int ensure_shared(void) {
    if (shared_ready) return 0;
    if (!expected_ready) build_expected();
    RUN(record_init(&shared, 1));
    RUN(record_init(&shared_reset, 1));
    RUN(run_tape(POLICY_NOMINAL, 0, &shared, &shared_reset));
    shared_ready = 1;
    return 0;
}

static struct record swapped;
static int swapped_ready;
static int ensure_swapped(void) {
    if (swapped_ready) return 0;
    RUN(record_init(&swapped, 0));
    RUN(run_tape(POLICY_NOMINAL, 1, &swapped, NULL));
    swapped_ready = 1;
    return 0;
}

/* ---- comparisons --------------------------------------------------------------------------------------------- */

/* Every raw byte of the listed latched serials against the expectation built from the tags, and the field's digest. */
static int compare_fields(const struct record *r, const unsigned *serials, unsigned count) {
    for (unsigned i = 0; i < count; ++i) {
        const unsigned s = serials[i];
        CHECK(s >= 1 && s <= FIELDS);
        CHECK(r->latch_tick[s - 1u] == FIELD_TICKS * s);
        CHECK(memcmp(r->pixels + (size_t)(s - 1u) * FIELD_BYTES, expected_field[s - 1u], FIELD_BYTES) == 0);
        CHECK(r->digest[s - 1u] == expected_digest[s - 1u]);
    }
    return 0;
}

/* The mailbox counters after the whole run: the frame count, no timeout and each port's sample count. */
static int check_counters(const struct record *r) {
    CHECK(r->mailbox[0] == MAILBOX_FRAMES && r->mailbox[1] == 0);
    for (unsigned port = 0; port < PORTS; ++port) CHECK(r->mailbox[6u + 4u * port] == mailbox_samples[port]);
    return 0;
}

/* The tagged draws of a frame against the guest's rule applied to the words its source tuple delivers. */
static int check_frame_draws(unsigned frame) {
    for (unsigned port = 0; port < PORTS; ++port) {
        const int source = frame_source[frame - 1u][port];
        uint32_t high = 0, low = 0;
        if (source >= 0) {
            CHECK(tape[source].port == port && tape[source].device == 1);
            high = wire_high(&tape[source]); low = wire_low(&tape[source]);
        }
        const struct draw d = draw_of_words(port, high, low);
        CHECK(draws[frame - 1u][port].column == d.column && draws[frame - 1u][port].group == d.group);
        CHECK(draws[frame - 1u][port].word == d.word);
    }
    return 0;
}

/* The serials that show the frames of a case and the case's frames, then the field bytes and counters. */
static int tape_case(const unsigned *frames, unsigned nframes, const unsigned *serials, unsigned nserials) {
    RUN(ensure_shared());
    for (unsigned i = 0; i < nframes; ++i) RUN(check_frame_draws(frames[i]));
    RUN(compare_fields(&shared, serials, nserials));
    RUN(check_counters(&shared));
    return 0;
}

/* ---- the ten cases ------------------------------------------------------------------------------------------- */

static size_t dol_image(const uint32_t *words, size_t count, uint8_t *bytes) {
    memset(bytes, 0, 256 + 4 * count);
    for (size_t i = 0; i < count; ++i) put32(bytes + 256 + 4 * i, words[i]);
    put32(bytes, 256); put32(bytes + 0x48, GUEST_ENTRY); put32(bytes + 0x90, (uint32_t)count * 4);
    put32(bytes + 0xe0, GUEST_ENTRY);
    return 256 + count * 4;
}

static int si_guest_layout(void) {
    uint8_t digest[32], hex[65];
    uint8_t raw[4u * INPUT_WORDS], text[TEXT_BYTES], zeros[4u * MAILBOX_WORDS];
    gc_machine *m = NULL;
    gc_profile_info profile;
    uint32_t caps = 0;
    uint8_t *xfb = malloc(FIELD_BYTES * 2u);
    CHECK(xfb != NULL);
    /* The product identity: size, digest, ELF header and the three loadable segments. */
    CHECK(sizeof(si_fixture) == PRODUCT_BYTES);
    sha256(si_fixture, sizeof(si_fixture), digest);
    for (unsigned i = 0; i < 32u; ++i) snprintf((char *)hex + 2u * i, 3, "%02x", digest[i]);
    CHECK(strcmp((const char *)hex, PRODUCT_SHA256) == 0);
    CHECK(si_fixture[0] == 0x7F && si_fixture[1] == 'E' && si_fixture[2] == 'L' && si_fixture[3] == 'F');
    CHECK(si_fixture[4] == 1 && si_fixture[5] == 2);                             /* ELF32, big endian */
    CHECK(get32(si_fixture + 0x18) == GUEST_ENTRY);
    CHECK(((si_fixture[0x2c] << 8) | si_fixture[0x2d]) == 3);                    /* three program headers */
    {
        const uint8_t *ph = si_fixture + get32(si_fixture + 0x1c);
        const uint32_t vaddr[3] = { GUEST_ENTRY, INPUT_ADDR, MAILBOX_ADDR };
        const uint32_t filesz[3] = { TEXT_BYTES, 4u * INPUT_WORDS, 0u };
        const uint32_t memsz[3] = { TEXT_BYTES, 4u * INPUT_WORDS, 80u };
        const uint32_t flags[3] = { 5u, 6u, 6u };                                /* r-x, rw-, rw- */
        for (unsigned i = 0; i < 3u; ++i) {
            CHECK(get32(ph + 32u * i) == 1u);                                    /* PT_LOAD */
            CHECK(get32(ph + 32u * i + 8u) == vaddr[i] && get32(ph + 32u * i + 12u) == vaddr[i]);
            CHECK(get32(ph + 32u * i + 16u) == filesz[i] && get32(ph + 32u * i + 20u) == memsz[i]);
            CHECK(get32(ph + 32u * i + 24u) == flags[i]);
        }
    }
    /* The machine: profile, capabilities, the loaded segments, zero mailbox and zero buffers before the run. */
    RUN(create_guest(&m));
    memset(&profile, 0, sizeof(profile));
    CHECK(gc_query_profile(m, &profile) == GC_OK && profile.id == GC_PROFILE_HOMEBREW_SI && strcmp(profile.name, "homebrew-si-1") == 0);
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == CAPABILITIES);
    CHECK(caps == (GC_CAP_DIRECT_ENTRY | GC_CAP_BOUNDED_ADVANCE | GC_CAP_INSPECTION | GC_CAP_INPUT | GC_CAP_VIDEO |
                   GC_CAP_DOL_LOAD | GC_CAP_ELF_LOAD | GC_CAP_GUEST_TIME | GC_CAP_MMIO));
    CHECK(gc_read_memory(m, GUEST_ENTRY, text, sizeof(text)) == GC_OK && memcmp(text, si_fixture + 148, sizeof(text)) == 0);
    CHECK(gc_read_memory(m, INPUT_ADDR, raw, sizeof(raw)) == GC_OK);
    for (unsigned i = 0; i < 32u; ++i) {
        CHECK(get32(raw + 4u * i) == palette[i]);
        CHECK(get32(raw + 4u * (32u + i)) == row_offset[i]);
    }
    CHECK(get32(raw + 4u * 64u) == ARM_WORD);
    memset(zeros, 0, sizeof(zeros));
    memset(raw, 0xA5, sizeof(zeros));
    CHECK(gc_read_memory(m, MAILBOX_ADDR, raw, sizeof(zeros)) == GC_OK && memcmp(raw, zeros, sizeof(zeros)) == 0);
    CHECK(gc_read_memory(m, XFB_A_ADDR, xfb, FIELD_BYTES * 2u) == GC_OK);
    for (size_t i = 0; i < FIELD_BYTES * 2u; ++i) CHECK(xfb[i] == 0);
    CHECK(gc_read_memory(m, XFB_B_ADDR, xfb, FIELD_BYTES * 2u) == GC_OK);
    for (size_t i = 0; i < FIELD_BYTES * 2u; ++i) CHECK(xfb[i] == 0);
    gc_destroy(m);
    free(xfb);
    /* The oracle's arming row as a program: four output stores, the poll register store and three trace reads. */
    {
        uint8_t image[256 + 4u * 26u];
        uint8_t trace[12];
        gc_progress progress;
        const gc_create_options options = { sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_DOL };
        CHECK(COUNT(arm_rows[0].words) == ARM_ROW_WORDS && ARM_SIPOLL == POLL_WORD && ARM_OUTBUF0 == ARM_WORD && ARM_OUTBUF3 == ARM_WORD);
        const size_t size = dol_image(arm_rows[0].words, ARM_ROW_WORDS, image);
        m = NULL;
        CHECK(gc_create_homebrew_ex(&options, image, size, &m) == GC_OK);
        memset(&progress, 0, sizeof(progress));
        CHECK(gc_advance(m, ARM_SEG0_WORDS, &progress) == GC_OK && progress.retired == ARM_SEG0_WORDS && progress.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_memory(m, TRACE_BASE, trace, sizeof(trace)) == GC_OK);
        CHECK(get32(trace) == ARM_SIPOLL && get32(trace + 4) == ARM_OUTBUF0 && get32(trace + 8) == ARM_OUTBUF3);
        gc_destroy(m);
    }
    return 0;
}

static int si_guest_tape_neutral(void) {
    static const unsigned frames[] = { 1, 2 }, serials[] = { 1, 2, 3, 4, 5, 6 };
    /* Before any frame the guest has no sample, and the neutral state S2 is all four ports at the origin. */
    for (unsigned port = 0; port < PORTS; ++port) CHECK(tape[port].port == port && tape[port].device == 1 && tape[port].buttons == 0);
    return tape_case(frames, COUNT(frames), serials, COUNT(serials));
}
static int si_guest_tape_corners(void) {
    static const unsigned frames[] = { 3 }, serials[] = { 7, 8 };
    return tape_case(frames, COUNT(frames), serials, COUNT(serials));
}
static int si_guest_tape_trigger_click(void) {
    static const unsigned frames[] = { 4 }, serials[] = { 9, 10 };
    /* Analog 0x80 with the click clear, analog 0 with both clicks set, and the 0x7F boundary. */
    CHECK((tape[8].tr & 0x80u) && !(tape[8].buttons & GC_PAD_R_CLICK));
    CHECK((tape[9].tl & 0x80u) && !(tape[9].buttons & GC_PAD_L_CLICK));
    CHECK(tape[10].tl == 0 && tape[10].tr == 0 && (tape[10].buttons & (GC_PAD_L_CLICK | GC_PAD_R_CLICK)) == (GC_PAD_L_CLICK | GC_PAD_R_CLICK));
    CHECK(tape[11].tl == 127 && tape[11].tr == 127);
    return tape_case(frames, COUNT(frames), serials, COUNT(serials));
}
static int si_guest_tape_buttons(void) {
    static const unsigned frames[] = { 5 }, serials[] = { 11, 12 };
    CHECK(tape[12].buttons == GC_PAD_BUTTON_MASK);
    return tape_case(frames, COUNT(frames), serials, COUNT(serials));
}
static int si_guest_tape_four_ports(void) {
    static const unsigned frames[] = { 6 }, serials[] = { 13, 14 };
    RUN(tape_case(frames, COUNT(frames), serials, COUNT(serials)));
    /* The kept words of each port after the run are the words of the last tuple that port was sampled from. */
    for (unsigned port = 0; port < PORTS; ++port) {
        const struct tape_entry *e = &tape[frame_source[7][port]];
        CHECK((shared.mailbox[4u + 4u * port] & UINT32_C(0x3FFFFFFF)) == wire_high(e));
        CHECK(shared.mailbox[5u + 4u * port] == wire_low(e));
    }
    return 0;
}
static int si_guest_tape_disconnect(void) {
    static const unsigned frames[] = { 7, 8 }, serials[] = { 15, 16, 17, 18, 19 };
    /* Port 3 is set to no device and held, then reattached after the last body. */
    CHECK(tape[23].port == 3 && tape[23].device == 0 && tape[23].tick == tape[20].tick);
    CHECK(tape[27].port == 3 && tape[27].device == 1 && tape[27].tick > tape[26].tick);
    CHECK(mailbox_samples[3] + 1u == mailbox_samples[0]);
    return tape_case(frames, COUNT(frames), serials, COUNT(serials));
}

/* The rumble record of every port at every latched field, including the stop a no-device store forces and the stale
 * command a reattached pad delivers; then the reset replay against the kept pads. */
static int rumble_equal(const gc_pad_output *o, const struct rumble_rec *e) {
    return o->motor == e->motor && o->generation == e->generation && o->change_tick == e->change_tick;
}
static int si_guest_rumble(void) {
    uint64_t h = FNV_BASIS;
    RUN(ensure_shared());
    for (unsigned s = 0; s < FIELDS; ++s) {
        for (unsigned port = 0; port < PORTS; ++port) {
            const gc_pad_output *o = &shared.rumble[s][port];
            CHECK(o->struct_size == sizeof(*o) && o->reserved == 0 && o->motor <= GC_PAD_MOTOR_BRAKE);
            CHECK(rumble_equal(o, &rumble_table[s][port]));
            const uint8_t bytes[5] = { (uint8_t)o->motor, (uint8_t)o->generation, (uint8_t)(o->generation >> 8),
                                       (uint8_t)(o->generation >> 16), (uint8_t)(o->generation >> 24) };
            h = fnv_bytes(h, bytes, sizeof(bytes));
        }
    }
    CHECK(h == FNV_RUMBLE_TOTAL);
    /* The no-device store at tick 90733500 stopped port 3 at that tick, and the reattached pad's stale command arrived
     * at a later poll: the generation rose by one on each change. */
    CHECK(tape[23].tick == 90733500 && rumble_table[11][3].change_tick == tape[23].tick && rumble_table[11][3].motor == GC_PAD_MOTOR_STOP);
    CHECK(rumble_table[14][3].change_tick == tape[23].tick && rumble_table[15][3].change_tick > tape[27].tick);
    CHECK(rumble_table[15][3].generation == rumble_table[14][3].generation + 1u && rumble_table[15][3].motor == GC_PAD_MOTOR_RUMBLE);
    /* Reset: the guest reruns from tick 0 against the kept pads, so the draws of frames 2..8 repeat per port and the
     * rumble first moves at the tagged serial, holds, then stops. */
    CHECK(shared_reset.fields == FIELDS);
    for (unsigned s = 1; s <= FIELDS; ++s) {
        for (unsigned port = 0; port < PORTS; ++port) {
            const gc_pad_output *o = &shared_reset.rumble[s - 1u][port];
            if (s < RESET_FIRST_SERIAL) {
                CHECK(o->motor == 0 && o->generation == 0 && o->change_tick == 0);
            } else if (s < FIELDS) {
                CHECK(rumble_equal(o, &reset_steady[port]));
            } else {
                CHECK(rumble_equal(o, &reset_final[port]));
            }
        }
    }
    CHECK(shared_reset.mailbox[0] == MAILBOX_FRAMES && shared_reset.mailbox[1] == 0);
    for (unsigned port = 0; port < PORTS; ++port) CHECK(shared_reset.mailbox[6u + 4u * port] == reset_samples[port]);
    {
        /* Frames 2, 4, 6 and 8 draw into A: the last field shows the four reset blocks, and the first field of buffer B
         * (frame 1, no sample yet) is the same as in the first run. */
        static uint8_t buffer[2u * 307200u];
        const unsigned parity = (FIELDS - 1u) % 2u;
        memset(buffer, 0, sizeof(buffer));
        for (unsigned port = 0; port < PORTS; ++port) paint(buffer, &reset_draws[port]);
        CHECK(displayed[FIELDS - 1u] == 0 && completed[FIELDS - 1u] == FRAMES);
        for (unsigned row = 0; row < FIELD_ROWS; ++row)
            CHECK(memcmp(shared_reset.pixels + (size_t)(FIELDS - 1u) * FIELD_BYTES + (size_t)row * ROW_BYTES,
                         buffer + (size_t)(2u * row + parity) * ROW_BYTES, ROW_BYTES) == 0);
        CHECK(memcmp(shared_reset.pixels + 2u * FIELD_BYTES, shared.pixels + 2u * FIELD_BYTES, 2u * FIELD_BYTES) == 0);
    }
    return 0;
}

/* The four schedules of the oracle give identical per-field digests, rumble records and mailbox words. */
static int same_results(const struct record *a, const struct record *b) {
    CHECK(a->fields == FIELDS && b->fields == FIELDS);
    for (unsigned s = 0; s < FIELDS; ++s) {
        CHECK(a->digest[s] == b->digest[s] && a->latch_tick[s] == b->latch_tick[s]);
        for (unsigned port = 0; port < PORTS; ++port) {
            CHECK(a->rumble[s][port].motor == b->rumble[s][port].motor);
            CHECK(a->rumble[s][port].generation == b->rumble[s][port].generation);
            CHECK(a->rumble[s][port].change_tick == b->rumble[s][port].change_tick);
        }
    }
    CHECK(memcmp(a->mailbox, b->mailbox, sizeof(a->mailbox)) == 0);
    return 0;
}

static int si_guest_split_invariance(void) {
    static struct record fine, mixed, wrong;
    uint64_t total = FNV_BASIS;
    RUN(ensure_shared());
    CHECK(shared.calls == PART_NOMINAL_CALLS && shared.retired == END_RETIRED);
    RUN(record_init(&fine, 0));
    RUN(record_init(&mixed, 0));
    RUN(record_init(&wrong, 1));
    RUN(run_tape(POLICY_FINE, 0, &fine, NULL));
    RUN(run_tape(POLICY_MIXED, 0, &mixed, NULL));
    RUN(run_tape(POLICY_WRONG, 0, &wrong, NULL));
    CHECK(fine.calls == PART_FINE_CALLS && mixed.calls == PART_MIXED_CALLS && wrong.calls == PART_WRONG_CALLS);
    RUN(same_results(&shared, &fine));
    RUN(same_results(&shared, &mixed));
    for (unsigned s = 0; s < FIELDS; ++s) total = fnv_bytes(total, shared.pixels + (size_t)s * FIELD_BYTES, FIELD_BYTES);
    CHECK(total == FNV_TOTAL && FIELDS * FIELD_BYTES == TOTAL_BYTES && WAITS == FRAMES + 1u);
    /* The wrong split moves one set across a poll: only that port's rumble and blocks change, from the tagged serials. */
    /* The uncut set lands at the end of the call that contains its tick, after the poll that follows it by one instruction
     * and within one call of its tick. The oracle's tagged landing tick (the end of a 4096-instruction call grid counted
     * from tick 0) lies in the same window; this run restarts its calls at every cut, as the tagged call counts do, so its
     * landing tick is earlier than the tagged one and is not asserted equal to it. */
    CHECK(wrong.landing % TICKS_PER_INSTRUCTION == 0 && wrong.landing > WRONG_SET_TICK + TICKS_PER_INSTRUCTION);
    CHECK(wrong.landing - WRONG_SET_TICK <= PART_WRONG_BUDGET * TICKS_PER_INSTRUCTION);
    CHECK(WRONG_LANDING_TICK > WRONG_SET_TICK + TICKS_PER_INSTRUCTION && WRONG_LANDING_TICK - WRONG_SET_TICK <= PART_WRONG_BUDGET * TICKS_PER_INSTRUCTION);
    CHECK(WRONG_SET_TICK + TICKS_PER_INSTRUCTION - (WRONG_SET_TICK / FIELD_TICKS) * FIELD_TICKS == (15u + 2u * ((POLL_WORD >> 16) & 0xFFu)) * HALFLINE_TICKS);
    {
        unsigned first_bytes = 0, first_rumble = 0;
        for (unsigned s = 1; s <= FIELDS; ++s) {
            if (!first_bytes && wrong.digest[s - 1u] != shared.digest[s - 1u]) first_bytes = s;
            for (unsigned port = 0; port < PORTS; ++port) {
                const int same = wrong.rumble[s - 1u][port].motor == shared.rumble[s - 1u][port].motor
                              && wrong.rumble[s - 1u][port].generation == shared.rumble[s - 1u][port].generation
                              && wrong.rumble[s - 1u][port].change_tick == shared.rumble[s - 1u][port].change_tick;
                if (!first_rumble && !same) first_rumble = s;
                if (!same) CHECK(port == WRONG_CHANGED_PORT);
            }
        }
        CHECK(first_bytes == WRONG_FIRST_SERIAL_BYTES && first_rumble == WRONG_FIRST_SERIAL_RUMBLE);
        for (size_t i = 0; i < TOTAL_BYTES; ++i) {
            if (wrong.pixels[i] == shared.pixels[i]) continue;
            const unsigned column = (unsigned)((i % FIELD_BYTES) % ROW_BYTES / 4u);
            unsigned port = 0;
            while (port + 1u < PORTS && column >= band_origin[port + 1u]) ++port;
            CHECK(port == WRONG_CHANGED_PORT);
        }
    }
    record_free(&wrong);
    return 0;
}

/* ---- the four planted-error controls ---------------------------------------------------------------------- */

struct mismatch { int found; char line[200]; };

/* Plant one wrong expected byte in the first field that has a drawn block and compare every byte. */
static int control_wrong_byte(int plant, struct mismatch *r) {
    unsigned serial = 0;
    size_t plant_at = 0;
    RUN(ensure_shared());
    for (unsigned s = 1; s <= FIELDS && !serial; ++s)
        for (size_t i = 0; i < FIELD_BYTES; ++i)
            if (expected_field[s - 1u][i]) { serial = s; plant_at = i; break; }
    CHECK(serial != 0);
    r->found = 0;
    for (size_t i = 0; i < FIELD_BYTES && !r->found; ++i) {
        const unsigned want = (plant && i == plant_at) ? (unsigned)expected_field[serial - 1u][i] + 1u : expected_field[serial - 1u][i];
        const unsigned seen = shared.pixels[(size_t)(serial - 1u) * FIELD_BYTES + i];
        if (seen != want) {
            r->found = 1;
            snprintf(r->line, sizeof(r->line), "EXPECTED_SI_GUEST_WRONG_BYTE field=%u offset=%zu observed=%u expected=%u", serial, i, seen, want);
        }
    }
    return 0;
}

/* Compare the rumble of port 1 as expected with the rumble observed on port 0 (or on port 1 when not planted). */
static int control_wrong_port(int plant, struct mismatch *r) {
    RUN(ensure_shared());
    r->found = 0;
    for (unsigned s = 1; s <= FIELDS && !r->found; ++s) {
        const struct rumble_rec *e = &rumble_table[s - 1u][1];
        const gc_pad_output *o = &shared.rumble[s - 1u][plant ? 0u : 1u];
        if (o->motor != e->motor || o->generation != e->generation || o->change_tick != e->change_tick) {
            r->found = 1;
            snprintf(r->line, sizeof(r->line), "EXPECTED_SI_GUEST_WRONG_PORT field=%u observed_port=%u expected_port=1 observed=%u expected=%u",
                     s, plant ? 0u : 1u, o->motor, e->motor);
        }
    }
    return 0;
}

/* Rerun the tape with the triggers and clicks of every tuple swapped (or not) and compare the rumble records. */
static int control_swap_trigger_click(int plant, struct mismatch *r) {
    RUN(ensure_shared());
    if (plant) RUN(ensure_swapped());
    const struct record *run = plant ? &swapped : &shared;
    r->found = 0;
    for (unsigned s = 1; s <= FIELDS && !r->found; ++s)
        for (unsigned port = 0; port < PORTS && !r->found; ++port) {
            const gc_pad_output *o = &run->rumble[s - 1u][port];
            if (!rumble_equal(o, &rumble_table[s - 1u][port])) {
                r->found = 1;
                snprintf(r->line, sizeof(r->line), "EXPECTED_SI_GUEST_SWAP_TRIGGER_CLICK field=%u port=%u observed=%u expected=%u",
                         s, port, o->motor, rumble_table[s - 1u][port].motor);
            }
        }
    return 0;
}

static uint32_t swap32(uint32_t v) {
    return (v << 24) | ((v & 0xFF00u) << 8) | ((v >> 8) & 0xFF00u) | (v >> 24);
}
/* Byte-swap one input word of the expectation (port 0, low word) and compare the kept word read from the mailbox. */
static int control_swap_word(int plant, struct mismatch *r) {
    RUN(ensure_shared());
    const struct tape_entry *e = &tape[frame_source[7][0]];
    const uint32_t want = plant ? swap32(wire_low(e)) : wire_low(e);
    const uint32_t seen = shared.mailbox[5];
    r->found = 0;
    if (seen != want) {
        r->found = 1;
        snprintf(r->line, sizeof(r->line), "EXPECTED_SI_GUEST_SWAP_WORD port=0 word=low observed=%08X expected=%08X", seen, want);
    }
    return 0;
}

typedef int (*control_fn)(int plant, struct mismatch *r);
static const struct { const char *option, *marker; control_fn run; } controls[4] = {
    { "--wrong-byte", "EXPECTED_SI_GUEST_WRONG_BYTE ", control_wrong_byte },
    { "--wrong-port", "EXPECTED_SI_GUEST_WRONG_PORT ", control_wrong_port },
    { "--swap-trigger-click", "EXPECTED_SI_GUEST_SWAP_TRIGGER_CLICK ", control_swap_trigger_click },
    { "--swap-word", "EXPECTED_SI_GUEST_SWAP_WORD ", control_swap_word },
};

/* Each planted wrong expectation is detected in process, and the same comparison without the plant finds nothing. */
static int si_guest_controls(void) {
    for (unsigned i = 0; i < COUNT(controls); ++i) {
        struct mismatch planted, clean;
        memset(&planted, 0, sizeof(planted));
        memset(&clean, 0, sizeof(clean));
        RUN(controls[i].run(1, &planted));
        RUN(controls[i].run(0, &clean));
        CHECK(planted.found == 1 && strncmp(planted.line, controls[i].marker, strlen(controls[i].marker)) == 0);
        CHECK(clean.found == 0);
    }
    return 0;
}

static int control_mode(unsigned which) {
    struct mismatch r;
    memset(&r, 0, sizeof(r));
    active = controls[which].option;
    if (controls[which].run(1, &r)) return 1;
    if (!r.found) return 1;
    fprintf(stderr, "%s\n", r.line);
    return 42;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"si_guest_layout", si_guest_layout},
        {"si_guest_tape_neutral", si_guest_tape_neutral},
        {"si_guest_tape_corners", si_guest_tape_corners},
        {"si_guest_tape_trigger_click", si_guest_tape_trigger_click},
        {"si_guest_tape_buttons", si_guest_tape_buttons},
        {"si_guest_tape_four_ports", si_guest_tape_four_ports},
        {"si_guest_tape_disconnect", si_guest_tape_disconnect},
        {"si_guest_rumble", si_guest_rumble},
        {"si_guest_split_invariance", si_guest_split_invariance},
        {"si_guest_controls", si_guest_controls},
    };
    if (argc == 2) {
        for (unsigned i = 0; i < COUNT(controls); ++i)
            if (strcmp(argv[1], controls[i].option) == 0) return control_mode(i);
    }
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    int failed = 0;
    for (size_t i = 0; i < COUNT(tests); ++i) {
        active = tests[i].name; checks = 0;
        const int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    record_free(&shared);
    record_free(&shared_reset);
    return failed;
}
