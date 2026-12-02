/* Phase 17 poll cases (draft, not yet a canonical test): VI-clocked polling of the standard pads on the
 * homebrew-si-1 profile. SIPOLL is read once at each field start, the first poll of a field is at half-line 15, the
 * interval is two half-lines per unit of X (X below 7 counts as 7), EN selects the ports, and every poll happens at a
 * VI half-line boundary tick, exactly once per instant, in port order.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through gc_create_homebrew_ex. The
 * guest rows come from the oracle; programs that extend a row (more reads, a store in the middle of a field) are
 * built here and start from the row words. The encoder macros follow the PowerPC field layouts and share nothing with
 * src/. The private seams (a host pad store, a state hash, a poll instant and the event counters) come from
 * src/test_si.h and exist only in the allocation-test variant of the library, which this test links.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and
 * an id, with one tag per id. tools/si_reference.py derives every tagged value and every guest row with its own timed
 * model of the VI beam and the SI poll rules, never from emulator output; it shares no code with src/ and never runs the
 * emulator. When a derived value and a literal disagree, find which one is wrong from the rules; do not edit either
 * side to match the other. The command lines
 *
 *     python3 -I tools/si_reference.py --check tests/pad_api_draft.c --as pad_api.c
 *     python3 -I tools/si_reference.py --self-test
 *
 * Until the whole group is enrolled the draft carries a subset, so the check reports only missing ids. Every rule here
 * is spec-derived, hardware-unverified; this proves rule-following, not hardware accuracy.
 *
 * Time: an instruction that starts at model tick T observes every device event at or before T; a poll at tick T uses the
 * host store as set before the call that ended at T. K = 3 model ticks per retired instruction, so tick T is reached
 * when T / 3 instructions have retired.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_si.h"
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)
#define TRACE_BASE UINT32_C(0x80002000)

static unsigned checks;
static const char *active = "pad_api";

/* Oracle facts of the poll schedule (nominal profile: 429 samples per half-line, 525 half-lines per field). */
#define PORTS ((uint32_t)4 /* ref:pad_ports */)
#define FIRST_HL ((uint64_t)15 /* ref:poll_first_halflines */)
#define TPH_NOM ((uint64_t)15444 /* ref:poll_tph_nominal */)
#define FIRST_TICKS_NOM ((uint64_t)231660 /* ref:poll_first_ticks_nominal */)
#define NOM_F0_POLLS ((uint64_t)0 /* ref:nom_f0_polls */)
#define NOM_FIELD_TICKS ((uint64_t)8108100 /* ref:nom_field_ticks */)
#define NOM_FIELD1 ((uint64_t)8108100 /* ref:nom_field1_tick */)
#define NOM_FIELD2 ((uint64_t)16216200 /* ref:nom_field2_tick */)
#define NOM_P1_TICK ((uint64_t)8339760 /* ref:nom_p1_tick */)
#define NOM_P2_TICK ((uint64_t)15938208 /* ref:nom_p2_tick */)
#define NOM_F2P1_TICK ((uint64_t)16447860 /* ref:nom_f2_p1_tick */)
#define NOM_F2P2_TICK ((uint64_t)24046308 /* ref:nom_f2_p2_tick */)
#define NOM_P1_R ((uint64_t)2779920 /* ref:nom_p1_retired */)
#define NOM_P2_R ((uint64_t)5312736 /* ref:nom_p2_retired */)
#define NOM_F2P1_R ((uint64_t)5482620 /* ref:nom_f2_p1_retired */)
#define NOM_F2P2_R ((uint64_t)8015436 /* ref:nom_f2_p2_retired */)
#define X8_STEP_HL ((uint64_t)16 /* ref:x8_step_halflines */)
#define X_MIN ((uint64_t)7 /* ref:poll_x_min */)
#define TPH_342 ((uint64_t)12312 /* ref:poll_tph_hlw342 */)
#define FIRST_TICKS_342 ((uint64_t)184680 /* ref:poll_first_ticks_hlw342 */)
#define REP_FIELD1 ((uint64_t)8108100 /* ref:rep_field1_tick */)
#define REP_FIELD2 ((uint64_t)14571900 /* ref:rep_field2_tick */)
#define REP_FIELD_TICKS ((uint64_t)6463800 /* ref:rep_field_ticks */)
#define REP_P1_TICK ((uint64_t)8292780 /* ref:rep_p1_tick */)
#define REP_P2_TICK ((uint64_t)14350284 /* ref:rep_p2_tick */)
#define REP_F2P1_TICK ((uint64_t)14756580 /* ref:rep_f2_p1_tick */)
#define REP_P1_R ((uint64_t)2764260 /* ref:rep_p1_retired */)
#define REP_P2_R ((uint64_t)4783428 /* ref:rep_p2_retired */)
#define HLW341_P1_TICK ((uint64_t)8339760 /* ref:hlw341_p1_tick */)
#define EN0_POLLS_F1 ((uint64_t)0 /* ref:en0_polls_f1 */)
#define LOCK_H_R ((uint64_t)2779920 /* ref:lock_probe_h_lock_retired */)
#define LOCK_SKIPS ((uint32_t)1 /* ref:lock_p2_locks */)
#define LOCK_L_R ((uint64_t)5312741 /* ref:lock_probe_l_lock_retired */)
#define TSTART_A_R ((uint64_t)11 /* ref:tstart_motor_tstart_a_retired */)
#define TSTART_B_R ((uint64_t)21 /* ref:tstart_motor_tstart_b_retired */)
#define TSTART_C_R ((uint64_t)31 /* ref:tstart_motor_tstart_c_retired */)

/* Register offsets and the retired counts of the oracle's own rows. */
#define OFF_INBUFH(ch) (12u * (ch) + 4u)
#define OFF_INBUFL(ch) (12u * (ch) + 8u)
#define OFF_SIPOLL 0x30u
#define OFF_SISR 0x38u
#define OFF_VI_HTR 0x06u /* the half-line width register of the VI block */
#define HLW_REPROG 342u /* a width in range: a shorter half-line (input) */

/* Instruction encoders: primary opcode in bits 0-5, the standard D layout and the XFX move to CTR. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define LWZ(rt, ra, d) OP_D(32, rt, ra, d)
#define STW(rs, ra, d) OP_D(36, rs, ra, d)
#define STH(rs, ra, d) OP_D(44, rs, ra, d)
#define MTCTR(rs) (UINT32_C(0x7C0903A6) | ((uint32_t)(rs) << 21))
#define BDNZ_SELF UINT32_C(0x42000000)
#define B_SELF UINT32_C(0x48000000)

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t get(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}

/* DOL image of literal words at ENTRY: header (256 bytes, one text section and the entry point) followed by the
 * words. The caller supplies a buffer of 256 + 4 * count bytes. */
static size_t dol_image(const uint32_t *words, size_t count, uint8_t *bytes) {
    memset(bytes, 0, 256 + 4 * count);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + count * 4;
}

#define MAX_IMAGE_WORDS 256u
static uint8_t image_bytes[256 + 4 * MAX_IMAGE_WORDS];

static int build_profile(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    if (!count || count > MAX_IMAGE_WORDS) return 0;
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, image_bytes, dol_image(words, count, image_bytes), out) == GC_OK;
}
static int build(const uint32_t *words, size_t count, gc_machine **out) {
    return build_profile(words, count, GC_PROFILE_HOMEBREW_SI, out);
}

/* The host pads as API-level values: sticks as the signed offset from neutral (two's complement byte), triggers as
 * 0..255, buttons as the 16-bit word. The wire byte of a stick is that value plus the bias. These are test inputs
 * (the expected words come from the oracle), written in the oracle's own terms. */
#define STICK_BIAS ((uint32_t)128 /* ref:pad_stick_bias */)
struct api_pad { uint32_t buttons, stick_x, stick_y, c_x, c_y, trigger_l, trigger_r; };
static const struct api_pad pads[4] = {
    { UINT32_C(0x00000101) /* ref:pad0_buttons */, UINT32_C(0x00000090) /* ref:pad0_stick_x */, UINT32_C(0x000000A0) /* ref:pad0_stick_y */, UINT32_C(0x000000B0) /* ref:pad0_c_x */, UINT32_C(0x000000C0) /* ref:pad0_c_y */, UINT32_C(0x00000050) /* ref:pad0_trigger_l */, UINT32_C(0x00000060) /* ref:pad0_trigger_r */ },
    { UINT32_C(0x00001F7F) /* ref:pad1_buttons */, UINT32_C(0x0000007F) /* ref:pad1_stick_x */, UINT32_C(0x00000080) /* ref:pad1_stick_y */, UINT32_C(0x000000FF) /* ref:pad1_c_x */, UINT32_C(0x00000001) /* ref:pad1_c_y */, UINT32_C(0x000000FF) /* ref:pad1_trigger_l */, UINT32_C(0x00000000) /* ref:pad1_trigger_r */ },
    { UINT32_C(0x00000040) /* ref:pad2_buttons */, UINT32_C(0x00000000) /* ref:pad2_stick_x */, UINT32_C(0x00000000) /* ref:pad2_stick_y */, UINT32_C(0x00000000) /* ref:pad2_c_x */, UINT32_C(0x00000000) /* ref:pad2_c_y */, UINT32_C(0x00000001) /* ref:pad2_trigger_l */, UINT32_C(0x000000FE) /* ref:pad2_trigger_r */ },
    { UINT32_C(0x00000A28) /* ref:pad3_buttons */, UINT32_C(0x00000081) /* ref:pad3_stick_x */, UINT32_C(0x0000007E) /* ref:pad3_stick_y */, UINT32_C(0x00000082) /* ref:pad3_c_x */, UINT32_C(0x0000007D) /* ref:pad3_c_y */, UINT32_C(0x00000003) /* ref:pad3_trigger_l */, UINT32_C(0x000000FC) /* ref:pad3_trigger_r */ },
};

/* Replacement stores: the one a sampling-rule case sets, and the one it sets too late to be seen. */
static const struct api_pad pad_alt = { UINT32_C(0x00001000) /* ref:alt_buttons */, UINT32_C(0x0000002A) /* ref:alt_stick_x */, UINT32_C(0x000000D5) /* ref:alt_stick_y */, UINT32_C(0x0000002C) /* ref:alt_c_x */, UINT32_C(0x000000D3) /* ref:alt_c_y */, UINT32_C(0x0000002E) /* ref:alt_trigger_l */, UINT32_C(0x0000002F) /* ref:alt_trigger_r */ };
static const struct api_pad pad_alt2 = { UINT32_C(0x00000200) /* ref:alt2_buttons */, UINT32_C(0x000000F9) /* ref:alt2_stick_x */, UINT32_C(0x00000007) /* ref:alt2_stick_y */, UINT32_C(0x000000F7) /* ref:alt2_c_x */, UINT32_C(0x00000009) /* ref:alt2_c_y */, UINT32_C(0x000000C8) /* ref:alt2_trigger_l */, UINT32_C(0x00000064) /* ref:alt2_trigger_r */ };

/* A stick value of the table above is a two's complement byte; the public field is the signed offset. */
static int8_t s8(uint32_t v) { return (int8_t)(v >= 128u ? (int)v - 256 : (int)v); }

static gc_pad_port port_of(const struct api_pad *pad) {
    gc_pad_port p;
    memset(&p, 0, sizeof(p));
    p.struct_size = (uint32_t)sizeof(p);
    p.device = GC_PAD_STANDARD;
    p.buttons = pad->buttons;
    p.stick_x = s8(pad->stick_x); p.stick_y = s8(pad->stick_y);
    p.c_x = s8(pad->c_x); p.c_y = s8(pad->c_y);
    p.trigger_l = (uint8_t)pad->trigger_l; p.trigger_r = (uint8_t)pad->trigger_r;
    return p;
}
static gc_pad_port none_port(void) {
    gc_pad_port p;
    memset(&p, 0, sizeof(p));
    p.struct_size = (uint32_t)sizeof(p);
    p.device = GC_PAD_NONE;
    return p;
}
/* Every host store of this test goes through the public call. */
static int set_api(gc_machine *m, unsigned port, const struct api_pad *pad) {
    const gc_pad_port p = port_of(pad);
    CHECK(gc_set_pad_port(m, port, &p) == GC_OK);
    return 0;
}
static int set_none(gc_machine *m, unsigned port) {
    const gc_pad_port p = none_port();
    CHECK(gc_set_pad_port(m, port, &p) == GC_OK);
    return 0;
}

/* The words a poll of the four pads puts in INBUFH and INBUFL, and SISR once every port has delivered. */
static const uint32_t pad_words[4][2] = {
    { UINT32_C(0x01811020) /* ref:pad0_inbufh */, UINT32_C(0x30405060) /* ref:pad0_inbufl */ },
    { UINT32_C(0x1FFFFF00) /* ref:pad1_inbufh */, UINT32_C(0x7F81FF00) /* ref:pad1_inbufl */ },
    { UINT32_C(0x00C08080) /* ref:pad2_inbufh */, UINT32_C(0x808001FE) /* ref:pad2_inbufl */ },
    { UINT32_C(0x0AA801FE) /* ref:pad3_inbufh */, UINT32_C(0x02FD03FC) /* ref:pad3_inbufl */ },
};
/* The words a poll delivers for the replacement pad of the sampling cases. */
static const uint32_t alt_words[2] = { UINT32_C(0x1080AA55) /* ref:alt_inbufh */, UINT32_C(0xAC532E2F) /* ref:alt_inbufl */ };
#define SISR_RDST_ALL UINT32_C(0x20202020) /* ref:sisr_rdst_all_after_p1 */

/* Guest rows of the oracle: the name, the words, the word count and the retired index of the SIPOLL store. */
struct row { const char *name; uint32_t words[40]; unsigned count, arm; };
static const struct row rows[] = {
    { "arm_nominal", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_nominal_words */, 20 /* ref:arm_nominal_arm_retired */ },
    { "arm_reprog", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800000, 0x60840156, 0xB0870006, 0x3C8000F6, 0x608402F0, 0x90830030, 0x48000000 },
      25 /* ref:arm_reprog_words */, 23 /* ref:arm_reprog_arm_retired */ },
    { "arm_hlw341", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800000, 0x60840155, 0xB0870006, 0x3C8000F6, 0x608402F0, 0x90830030, 0x48000000 },
      25 /* ref:arm_hlw341_words */, 23 /* ref:arm_hlw341_arm_retired */ },
    { "arm_short15", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800000, 0x60840000, 0xB0870000, 0x3C800000, 0x60840007, 0xB087000C, 0x3C800000, 0x60840008, 0xB087000E, 0x3C8000F6, 0x608402F0, 0x90830030, 0x48000000 },
      31 /* ref:arm_short15_words */, 29 /* ref:arm_short15_arm_retired */ },
    { "arm_short16", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800000, 0x60840000, 0xB0870000, 0x3C800000, 0x60840007, 0xB087000C, 0x3C800000, 0x60840009, 0xB087000E, 0x3C8000F6, 0x608402F0, 0x90830030, 0x48000000 },
      31 /* ref:arm_short16_words */, 29 /* ref:arm_short16_arm_retired */ },
    { "arm_x0", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800000, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_x0_words */, 20 /* ref:arm_x0_arm_retired */ },
    { "arm_x1", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800001, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_x1_words */, 20 /* ref:arm_x1_arm_retired */ },
    { "arm_x6", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800006, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_x6_words */, 20 /* ref:arm_x6_arm_retired */ },
    { "arm_x7", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800007, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_x7_words */, 20 /* ref:arm_x7_arm_retired */ },
    { "arm_x8", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800008, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_x8_words */, 20 /* ref:arm_x8_arm_retired */ },
    { "arm_x1023", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8003FF, 0x608402F0, 0x90830030, 0x48000000 },
      22 /* ref:arm_x1023_words */, 20 /* ref:arm_x1023_arm_retired */ },
    { "arm_en_none", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x60840200, 0x90830030, 0x48000000 },
      22 /* ref:arm_en_none_words */, 20 /* ref:arm_en_none_arm_retired */ },
    { "arm_en_p2", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x60840220, 0x90830030, 0x48000000 },
      22 /* ref:arm_en_p2_words */, 20 /* ref:arm_en_p2_arm_retired */ },
    { "arm_en_p03", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x60840290, 0x90830030, 0x48000000 },
      22 /* ref:arm_en_p03_words */, 20 /* ref:arm_en_p03_arm_retired */ },
    { "read_pair_p1", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x608402F0, 0x90830030, 0x3D00002A, 0x61086AF7, 0x7D0903A6, 0x42000000, 0x80A30008, 0x90A60000, 0x80A30004, 0x90A60004, 0x80A30008, 0x90A60008, 0x48000000 },
      32 /* ref:read_pair_p1_words */, 20 /* ref:read_pair_p1_arm_retired */ },
    { "lock_probe", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x608402F0, 0x90830030, 0x3D00002A, 0x61086AF8, 0x7D0903A6, 0x42000000, 0x80A30004, 0x90A60000, 0x3D000026, 0x6108A5D0, 0x7D0903A6, 0x42000000, 0x80A30008, 0x90A60004, 0x48000000 },
      34 /* ref:lock_probe_words */, 20 /* ref:lock_probe_arm_retired */ },
    { "tstart_motor", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C804003, 0x608401A5, 0x90830080, 0x3C808003, 0x60840801, 0x90830034, 0x80A30080, 0x90A60000, 0x80A30084, 0x90A60004, 0x3C804003, 0x608401A5, 0x90830080, 0x3C808003, 0x60840801, 0x90830034, 0x80A30080, 0x90A60008, 0x80A30084, 0x90A6000C, 0x3C804003, 0x608403A5, 0x90830080, 0x3C808003, 0x60840801, 0x90830034, 0x80A30080, 0x90A60010, 0x80A30084, 0x90A60014, 0x48000000 },
      37 /* ref:tstart_motor_words */, 0 },
    { "arm_split_b", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C800000, 0x60840156, 0xB0870006, 0x3C800000, 0x60840000, 0xB0870000, 0x3C800000, 0x60840007, 0xB087000C, 0x3C800000, 0x60840008, 0xB087000E, 0x3C8000F6, 0x608402F0, 0x90830030, 0x48000000 },
      34 /* ref:arm_split_b_words */, 32 /* ref:arm_split_b_arm_retired */ },
    { "motor_poll", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3CE0CC00, 0x60E72000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840302, 0x9083000C, 0x3C800040, 0x60840303, 0x90830018, 0x3C800040, 0x60840300, 0x90830024, 0x3C8000F6, 0x608402F0, 0x90830030, 0x3D000051, 0x6108112A, 0x7D0903A6, 0x42000000, 0x3C800040, 0x60840303, 0x90830000, 0x3D000002, 0x61089796, 0x7D0903A6, 0x42000000, 0x3C800040, 0x60840302, 0x90830000, 0x48000000 },
      36 /* ref:motor_poll_words */, 20 /* ref:motor_poll_arm_retired */ },
};
static const struct row *find_row(const char *name) {
    for (size_t i = 0; i < COUNT(rows); ++i)
        if (strcmp(rows[i].name, name) == 0) return &rows[i];
    return NULL;
}

/* A straight-line guest built from a row: the row words without the closing branch, then more steps. index is the
 * number of instructions retired before the next appended one, slots the trace words already used. */
struct prog { uint32_t w[160]; unsigned n; uint64_t index; unsigned slots; };

static void p_emit(struct prog *p, uint32_t word) {
    if (p->n >= COUNT(p->w)) abort();
    p->w[p->n++] = word;
    ++p->index;
}
static void p_from_row(struct prog *p, const struct row *r, uint64_t index, unsigned slots) {
    memset(p, 0, sizeof(*p));
    memcpy(p->w, r->words, 4u * (r->count - 1u));
    p->n = r->count - 1u;
    p->index = index;
    p->slots = slots;
}
static void p_store(struct prog *p, uint32_t offset, uint32_t value) {
    p_emit(p, LIS(4, value >> 16)); p_emit(p, ORI(4, 4, value & 0xffffu)); p_emit(p, STW(4, 3, offset));
}
static void p_hstore(struct prog *p, uint32_t offset, uint32_t value) {
    p_emit(p, LIS(4, 0)); p_emit(p, ORI(4, 4, value & 0xffffu)); p_emit(p, STH(4, 7, offset));
}
static void p_read(struct prog *p, uint32_t offset) {
    p_emit(p, LWZ(5, 3, offset)); p_emit(p, STW(5, 6, 4u * p->slots)); ++p->slots;
}
/* A counted delay (lis, ori, mtctr, bdnz: 3 + n retired) that makes the next appended instruction retire with the
 * index target. */
static int p_until(struct prog *p, uint64_t target) {
    CHECK(target >= p->index + 4u && target - p->index - 3u <= UINT32_MAX);
    const uint32_t n = (uint32_t)(target - p->index - 3u);
    p_emit(p, LIS(8, n >> 16)); p_emit(p, ORI(8, 8, n & 0xffffu)); p_emit(p, MTCTR(8));
    p_emit(p, BDNZ_SELF);
    p->index = target;
    return 0;
}
static void p_finish(struct prog *p) { p_emit(p, B_SELF); }

struct run { gc_machine *m; uint64_t retired; };

/* A machine over words with the four host pads stored at tick 0. */
static int start_words(const uint32_t *words, size_t count, struct run *r) {
    r->m = NULL; r->retired = 0;
    CHECK(build(words, count, &r->m));
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_api(r->m, port, &pads[port]));
    return 0;
}
static int start_row(const char *name, struct run *r) {
    const struct row *row = find_row(name);
    CHECK(row != NULL);
    return start_words(row->words, row->count, r);
}
static int start_prog(struct prog *p, struct run *r) {
    p_finish(p);
    return start_words(p->w, p->n, r);
}

/* Retire up to target instructions in calls of at most GC_MAX_BUDGET; every call must retire what it was given. */
static int run_to(struct run *r, uint64_t target) {
    CHECK(target >= r->retired);
    while (r->retired < target) {
        const uint64_t left = target - r->retired;
        const uint32_t n = left > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)left;
        gc_progress p;
        CHECK(gc_advance(r->m, n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
        r->retired += n;
    }
    return 0;
}

static int read_trace(gc_machine *m, unsigned slots, uint32_t *out) {
    uint8_t raw[4 * 64];
    CHECK(slots <= 64u && gc_read_memory(m, TRACE_BASE, raw, 4u * slots) == GC_OK);
    for (unsigned i = 0; i < slots; ++i) out[i] = get(raw + 4u * i);
    return 0;
}

/* Poll instants processed so far: one outcome per enabled port, whatever the outcome (delivered, no-response,
 * refused or skipped by the lock). */
static int instants(gc_machine *m, uint64_t *out) {
    uint32_t ev[5];
    CHECK(gc_test_si_events(m, ev) == 1);
    *out = (uint64_t)ev[0] + ev[1] + ev[2] + ev[3];
    return 0;
}

/* The exact-instant probe: from the current position, one instruction before the tick nothing has happened (no poll
 * instant and, inside one field, an unchanged state hash), and one instruction later exactly ports poll outcomes have
 * been added and the state changed. */
static int probe_poll(struct run *r, uint64_t tick, uint64_t ports, int same_field) {
    CHECK(tick % 3u == 0 && tick / 3u >= r->retired + 1u);
    const uint64_t at = tick / 3u;
    uint64_t n0, n1, n2;
    RUN(instants(r->m, &n0));
    const uint64_t h0 = gc_test_si_state_hash(r->m);
    RUN(run_to(r, at - 1u));
    RUN(instants(r->m, &n1));
    const uint64_t h1 = gc_test_si_state_hash(r->m);
    CHECK(n1 == n0);
    if (same_field) CHECK(h1 == h0);
    RUN(run_to(r, at));
    RUN(instants(r->m, &n2));
    CHECK(n2 == n1 + ports);
    CHECK(gc_test_si_state_hash(r->m) != h1);
    return 0;
}

/* ---- poll_schedule_nominal ---- */

/* The nominal arming guest stores SIPOLL and the four OUTBUF words in field 0. No poll in field 0, then the first and
 * second poll of fields 1 and 2 at the oracle ticks, each exactly at its instruction. */
static int nominal_instants(void) {
    const struct row *row = find_row("arm_nominal");
    struct run r;
    uint64_t n0, n1;
    CHECK(row != NULL);
    RUN(start_row("arm_nominal", &r));
    RUN(run_to(&r, row->arm + 1u));
    RUN(instants(r.m, &n0));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(instants(r.m, &n1));
    CHECK(n1 - n0 == NOM_F0_POLLS);
    CHECK(NOM_P1_TICK == NOM_FIELD1 + FIRST_TICKS_NOM && FIRST_TICKS_NOM == FIRST_HL * TPH_NOM);
    CHECK(NOM_FIELD1 == NOM_FIELD_TICKS && NOM_FIELD2 == 2u * NOM_FIELD_TICKS && NOM_F2P1_TICK == NOM_P1_TICK + NOM_FIELD_TICKS);
    CHECK(NOM_P1_TICK == 3u * NOM_P1_R && NOM_P2_TICK == 3u * NOM_P2_R);
    CHECK(NOM_F2P1_TICK == 3u * NOM_F2P1_R && NOM_F2P2_TICK == 3u * NOM_F2P2_R);
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 1));
    RUN(probe_poll(&r, NOM_F2P1_TICK, PORTS, 0));
    RUN(probe_poll(&r, NOM_F2P2_TICK, PORTS, 1));
    gc_destroy(r.m);
    return 0;
}

/* What a guest sees: the loads that read INBUF around the first poll, then the four ports after it. */
static int nominal_guest_words(void) {
    const struct row *arm = find_row("arm_nominal"), *pair = find_row("read_pair_p1");
    struct run r;
    uint32_t t[9];
    CHECK(arm != NULL && pair != NULL);
    /* The oracle row: an INBUFL read one instruction before the poll sees the empty buffer, an INBUFH read at the poll
     * instruction's end and the INBUFL after it see the delivered words. */
    RUN(start_row("read_pair_p1", &r));
    RUN(run_to(&r, (uint64_t)2779923 /* ref:read_pair_p1_l_at_retired */ + 2u));
    RUN(read_trace(r.m, 3, t));
    CHECK(t[0] == UINT32_C(0x00000000) /* ref:read_pair_p1_l_before */);
    CHECK(t[1] == UINT32_C(0x01811020) /* ref:read_pair_p1_h_at */);
    CHECK(t[2] == UINT32_C(0x30405060) /* ref:read_pair_p1_l_at */);
    gc_destroy(r.m);
    CHECK((uint64_t)2779919 /* ref:read_pair_p1_l_before_retired */ + 1u == NOM_P1_R);
    CHECK((uint64_t)2779921 /* ref:read_pair_p1_h_at_retired */ == NOM_P1_R + 1u);
    /* The same row rebuilt here, so the appended programs below start from verified encoders. */
    struct prog p;
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R - 1u));
    p_read(&p, OFF_INBUFL(0)); p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    p_finish(&p);
    CHECK(p.n == pair->count && memcmp(p.w, pair->words, 4u * p.n) == 0);
    /* All four ports after the first poll: SISR first (a read of it clears nothing), then the high and low words. */
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_SISR);
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end = p.index;
    const unsigned slots = p.slots;
    CHECK(slots == 9u);
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, slots, t));
    CHECK(t[0] == SISR_RDST_ALL);
    for (unsigned port = 0; port < PORTS; ++port) {
        CHECK(t[1 + 2 * port] == pad_words[port][0]);
        CHECK(t[2 + 2 * port] == pad_words[port][1]);
    }
    gc_destroy(r.m);
    return 0;
}

/* SIPOLL is latched at field start. A guest store inside field 1 reads back at once (X = 8 here) and leaves field 1's
 * second poll where it was; the new cadence starts with field 2: its first poll is unchanged and the next ones follow
 * 16 half-lines apart. */
#define X8_VALUE UINT32_C(0x000802F0)
static int nominal_midfield(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[1];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 1000u));
    p_store(&p, OFF_SIPOLL, X8_VALUE);
    p_read(&p, OFF_SIPOLL);
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 1, t));
    CHECK(t[0] == X8_VALUE);
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 1));
    RUN(probe_poll(&r, NOM_F2P1_TICK, PORTS, 0));
    for (uint64_t k = 1; k <= 2; ++k) RUN(probe_poll(&r, NOM_FIELD2 + (FIRST_HL + k * X8_STEP_HL) * TPH_NOM, PORTS, 1));
    gc_destroy(r.m);
    return 0;
}

/* Per-port EN: only the enabled ports are polled; the others keep INBUF, ERRSTAT bits and SISR untouched. */
struct en_case { const char *row; uint32_t events, sisr, p0h, p0l, p2h, p2l; };
static const struct en_case en_cases[] = {
    { "arm_en_p2", 1 /* ref:en_p2_rdst_events */, UINT32_C(0x00002000) /* ref:en_p2_sisr_after_p1 */, UINT32_C(0x00000000) /* ref:en_p2_port0_inbufh */, UINT32_C(0x00000000) /* ref:en_p2_port0_inbufl */,
      UINT32_C(0x00C08080) /* ref:en_p2_port2_inbufh */, UINT32_C(0x808001FE) /* ref:en_p2_port2_inbufl */ },
    { "arm_en_p03", 2 /* ref:en_p03_rdst_events */, UINT32_C(0x20000020) /* ref:en_p03_sisr_after_p1 */, UINT32_C(0x01811020) /* ref:en_p03_port0_inbufh */, UINT32_C(0x30405060) /* ref:en_p03_port0_inbufl */,
      UINT32_C(0x00000000) /* ref:en_p03_port2_inbufh */, UINT32_C(0x00000000) /* ref:en_p03_port2_inbufl */ },
};
static int nominal_en(void) {
    for (size_t i = 0; i < COUNT(en_cases); ++i) {
        const struct en_case *c = &en_cases[i];
        const struct row *row = find_row(c->row);
        struct run r;
        struct prog p;
        uint32_t t[5];
        CHECK(row != NULL);
        p_from_row(&p, row, row->count - 1u, 0);
        RUN(p_until(&p, NOM_P1_R + 4u));
        p_read(&p, OFF_SISR);
        p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
        p_read(&p, OFF_INBUFH(2)); p_read(&p, OFF_INBUFL(2));
        const uint64_t end = p.index;
        RUN(start_prog(&p, &r));
        RUN(run_to(&r, NOM_FIELD1 / 3u));
        RUN(probe_poll(&r, NOM_P1_TICK, c->events, 1));
        RUN(run_to(&r, end));
        RUN(read_trace(r.m, 5, t));
        CHECK(t[0] == c->sisr);
        CHECK(t[1] == c->p0h && t[2] == c->p0l);
        CHECK(t[3] == c->p2h && t[4] == c->p2l);
        gc_destroy(r.m);
    }
    return 0;
}

static int poll_schedule_nominal(void) {
    RUN(nominal_instants());
    RUN(nominal_guest_words());
    RUN(nominal_midfield());
    RUN(nominal_en());
    return 0;
}

/* ---- poll_schedule_reprogrammed ---- */

/* A half-line width of 342 written in field 0 (the oracle's row) latches at field 1: polls at the first half-line-15
 * instants of the shorter lines, in field 1 and field 2. An out-of-range width (341) latches the nominal width, so the
 * first poll is where the nominal schedule has it. */
static int reprogrammed_row(void) {
    const struct row *row = find_row("arm_reprog");
    struct run r;
    CHECK(row != NULL);
    CHECK(REP_FIELD1 == NOM_FIELD1 && REP_P1_TICK == REP_FIELD1 + FIRST_TICKS_342 && FIRST_TICKS_342 == FIRST_HL * TPH_342);
    CHECK(REP_P1_TICK == 3u * REP_P1_R && REP_P2_TICK == 3u * REP_P2_R);
    CHECK(REP_FIELD2 == REP_FIELD1 + REP_FIELD_TICKS && REP_F2P1_TICK == REP_FIELD2 + FIRST_TICKS_342);
    RUN(start_row("arm_reprog", &r));
    RUN(run_to(&r, row->arm + 1u));
    RUN(run_to(&r, REP_FIELD1 / 3u));
    RUN(probe_poll(&r, REP_P1_TICK, PORTS, 1));
    RUN(probe_poll(&r, REP_P2_TICK, PORTS, 1));
    RUN(probe_poll(&r, REP_F2P1_TICK, PORTS, 0));
    gc_destroy(r.m);
    row = find_row("arm_hlw341");
    CHECK(row != NULL && HLW341_P1_TICK == NOM_P1_TICK);
    RUN(start_row("arm_hlw341", &r));
    RUN(run_to(&r, row->arm + 1u));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, HLW341_P1_TICK, PORTS, 1));
    gc_destroy(r.m);
    return 0;
}

/* A width stored inside field 1 takes effect at the next field start: field 1 keeps its nominal polls, field 2 starts at
 * the nominal tick and runs on the shorter lines, so its first poll is early and its second follows the stored width. */
static int reprogrammed_midfield(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 1000u));
    p_hstore(&p, OFF_VI_HTR, HLW_REPROG);
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(run_to(&r, end));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 1));
    RUN(probe_poll(&r, NOM_FIELD2 + FIRST_TICKS_342, PORTS, 0));
    RUN(probe_poll(&r, NOM_FIELD2 + (REP_P2_TICK - REP_FIELD1), PORTS, 1));
    gc_destroy(r.m);
    return 0;
}

static int poll_schedule_reprogrammed(void) {
    RUN(reprogrammed_row());
    RUN(reprogrammed_midfield());
    return 0;
}

/* ---- poll_short_field_clamp ---- */

/* A field shorter than 16 half-lines never reaches the first poll: 15 half-lines poll nothing, 16 poll once at
 * half-line 15. The row shortens field 2 through the timing registers; field 1 (27 half-lines) polls once. */
struct short_case { const char *row; uint64_t f1_halflines, f1_polls, halflines, polls, field2, poll_tick; };
static const struct short_case short_cases[] = {
    { "arm_short15", 27 /* ref:short15_f1_halflines */, 1 /* ref:short15_f1_polls */, 15 /* ref:short15_halflines */, 0 /* ref:short15_polls */,
      8525088 /* ref:short15_field2_tick */, 0 /* ref:short15_poll_tick */ },
    { "arm_short16", 27 /* ref:short16_f1_halflines */, 1 /* ref:short16_f1_polls */, 16 /* ref:short16_halflines */, 1 /* ref:short16_polls */,
      8525088 /* ref:short16_field2_tick */, 8756748 /* ref:short16_poll_tick */ },
};
static int clamp_short_fields(void) {
    for (size_t i = 0; i < COUNT(short_cases); ++i) {
        const struct short_case *c = &short_cases[i];
        const struct row *row = find_row(c->row);
        struct run r;
        uint64_t n0, n1, n2;
        CHECK(row != NULL);
        CHECK(c->field2 == NOM_FIELD1 + c->f1_halflines * TPH_NOM);
        RUN(start_row(c->row, &r));
        RUN(run_to(&r, row->arm + 1u));
        RUN(run_to(&r, NOM_FIELD1 / 3u));
        RUN(instants(r.m, &n0));
        RUN(run_to(&r, c->field2 / 3u));
        RUN(instants(r.m, &n1));
        CHECK(n1 - n0 == c->f1_polls * PORTS);
        if (c->polls) {
            CHECK(c->poll_tick == c->field2 + FIRST_HL * TPH_NOM);
            RUN(probe_poll(&r, c->poll_tick, c->polls * PORTS, 1));
        } else {
            CHECK(c->poll_tick == 0);
        }
        RUN(run_to(&r, (c->field2 + c->halflines * TPH_NOM) / 3u));
        RUN(instants(r.m, &n2));
        CHECK(n2 - n1 == c->polls * PORTS);
        gc_destroy(r.m);
    }
    return 0;
}

/* The interval is two half-lines per unit of X with X below 7 counted as 7: X = 0, 1, 6 and 7 give the same schedule, X =
 * 8 a different one, and X = 1023 leaves a single poll in the field. Every poll instant of field 1 is probed. */
struct x_case { const char *row; uint64_t step_hl, polls, second_retired, second_ticks; int same_as_x7; };
static const struct x_case x_cases[] = {
    { "arm_x0", 14 /* ref:x0_step_halflines */, 37 /* ref:x0_polls_f1 */, 149292 /* ref:x0_second_retired */, 447876 /* ref:x0_second_ticks */, 1 /* ref:x0_same_as_x7 */ },
    { "arm_x1", 14 /* ref:x1_step_halflines */, 37 /* ref:x1_polls_f1 */, 149292 /* ref:x1_second_retired */, 447876 /* ref:x1_second_ticks */, 1 /* ref:x1_same_as_x7 */ },
    { "arm_x6", 14 /* ref:x6_step_halflines */, 37 /* ref:x6_polls_f1 */, 149292 /* ref:x6_second_retired */, 447876 /* ref:x6_second_ticks */, 1 /* ref:x6_same_as_x7 */ },
    { "arm_x7", 14 /* ref:x7_step_halflines */, 37 /* ref:x7_polls_f1 */, 149292 /* ref:x7_second_retired */, 447876 /* ref:x7_second_ticks */, -1 },
    { "arm_x8", X8_STEP_HL, 32 /* ref:x8_polls_f1 */, 159588 /* ref:x8_second_retired */, 478764 /* ref:x8_second_ticks */, -1 },
    { "arm_x1023", 2046 /* ref:x1023_step_halflines */, 1 /* ref:x1023_polls_f1 */, 0 /* ref:x1023_second_retired */, 0 /* ref:x1023_second_ticks */, -1 },
};
static int clamp_x(void) {
    const struct x_case *seven = &x_cases[3];
    for (size_t i = 0; i < COUNT(x_cases); ++i) {
        const struct x_case *c = &x_cases[i];
        const struct row *row = find_row(c->row);
        struct run r;
        uint64_t n0, n1;
        CHECK(row != NULL && c->polls >= 1u);
        if (c->same_as_x7 >= 0)
            CHECK((c->step_hl == seven->step_hl && c->polls == seven->polls &&
                   c->second_retired == seven->second_retired) == (c->same_as_x7 == 1));
        if (c->polls > 1u) {
            CHECK(c->second_ticks == (FIRST_HL + c->step_hl) * TPH_NOM);
            CHECK(c->second_retired == c->second_ticks / 3u);
        } else {
            CHECK(c->second_retired == 0 && c->second_ticks == 0);
        }
        RUN(start_row(c->row, &r));
        RUN(run_to(&r, row->arm + 1u));
        RUN(run_to(&r, NOM_FIELD1 / 3u));
        RUN(instants(r.m, &n0));
        for (uint64_t k = 0; k < c->polls; ++k) {
            const uint64_t tick = NOM_FIELD1 + (FIRST_HL + k * c->step_hl) * TPH_NOM;
            if (k == 1u) CHECK(tick - NOM_FIELD1 == c->second_ticks);
            RUN(probe_poll(&r, tick, PORTS, 1));
        }
        RUN(run_to(&r, NOM_FIELD2 / 3u));
        RUN(instants(r.m, &n1));
        CHECK(n1 - n0 == c->polls * PORTS);
        gc_destroy(r.m);
    }
    CHECK(x_cases[4].step_hl != seven->step_hl && x_cases[4].polls != seven->polls);
    CHECK(seven->step_hl == 2u * X_MIN && x_cases[0].step_hl == 2u * X_MIN); /* X below the minimum counts as the minimum */
    return 0;
}

/* EN = 0 polls nothing: no outcome in two fields and the whole SI state, the rumble record included, stays as it was
 * after the field start. */
static int clamp_en_none(void) {
    const struct row *row = find_row("arm_en_none");
    struct run r;
    uint64_t n0, n1;
    CHECK(row != NULL);
    RUN(start_row("arm_en_none", &r));
    RUN(run_to(&r, row->arm + 1u));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(instants(r.m, &n0));
    const uint64_t h0 = gc_test_si_state_hash(r.m);
    RUN(run_to(&r, NOM_F2P2_R + 10u));
    RUN(instants(r.m, &n1));
    CHECK(n1 - n0 == EN0_POLLS_F1);
    CHECK(gc_test_si_state_hash(r.m) == h0);
    gc_destroy(r.m);
    return 0;
}

static int poll_short_field_clamp(void) {
    RUN(clamp_short_fields());
    RUN(clamp_x());
    RUN(clamp_en_none());
    return 0;
}

/* ---- poll_sampling_rule ---- */

/* One rule: a poll at tick T samples the host store as set before the call that ended at T. A set one instruction
 * before T is seen by that poll; a set after the call that ended at T is seen by the next poll; INBUF holds the poll-time
 * words until the next poll whatever the host stores in between. The guest reads the words after each poll. */
struct smp_case { int offset; uint32_t p1[2], p2[2], idle[2]; };
static const struct smp_case smp_cases[] = {
    { -1, { UINT32_C(0x1080AA55) /* ref:smp_m3_p1_inbufh */, UINT32_C(0xAC532E2F) /* ref:smp_m3_p1_inbufl */ }, { UINT32_C(0x1080AA55) /* ref:smp_m3_p2_inbufh */, UINT32_C(0xAC532E2F) /* ref:smp_m3_p2_inbufl */ },
          { UINT32_C(0x1080AA55) /* ref:smp_m3_idle_inbufh */, UINT32_C(0xAC532E2F) /* ref:smp_m3_idle_inbufl */ } },
    { 0, { UINT32_C(0x01811020) /* ref:smp_0_p1_inbufh */, UINT32_C(0x30405060) /* ref:smp_0_p1_inbufl */ }, { UINT32_C(0x1080AA55) /* ref:smp_0_p2_inbufh */, UINT32_C(0xAC532E2F) /* ref:smp_0_p2_inbufl */ },
         { UINT32_C(0x01811020) /* ref:smp_0_idle_inbufh */, UINT32_C(0x30405060) /* ref:smp_0_idle_inbufl */ } },
    { 1, { UINT32_C(0x01811020) /* ref:smp_p3_p1_inbufh */, UINT32_C(0x30405060) /* ref:smp_p3_p1_inbufl */ }, { UINT32_C(0x1080AA55) /* ref:smp_p3_p2_inbufh */, UINT32_C(0xAC532E2F) /* ref:smp_p3_p2_inbufl */ },
         { UINT32_C(0x01811020) /* ref:smp_p3_idle_inbufh */, UINT32_C(0x30405060) /* ref:smp_p3_idle_inbufl */ } },
};
static int sampling_sets(void) {
    const struct row *arm = find_row("arm_nominal");
    CHECK(arm != NULL);
    for (size_t i = 0; i < COUNT(smp_cases); ++i) {
        const struct smp_case *c = &smp_cases[i];
        struct run r;
        struct prog p;
        uint32_t t[4];
        p_from_row(&p, arm, arm->count - 1u, 0);
        RUN(p_until(&p, NOM_P1_R + 4u));
        p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
        RUN(p_until(&p, NOM_P2_R + 4u));
        p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
        const uint64_t end = p.index;
        RUN(start_prog(&p, &r));
        RUN(run_to(&r, (uint64_t)((int64_t)NOM_P1_R + c->offset)));
        RUN(set_api(r.m, 0, &pad_alt));
        RUN(run_to(&r, end));
        RUN(read_trace(r.m, 4, t));
        CHECK(t[0] == c->p1[0] && t[1] == c->p1[1]);
        CHECK(t[0] == c->idle[0] && t[1] == c->idle[1]);
        CHECK(t[2] == c->p2[0] && t[3] == c->p2[1]);
        gc_destroy(r.m);
    }
    return 0;
}

/* The words the three TSTART transfers of the oracle's row read back (high word then low word of each). */
static const uint32_t tstart_words[6] = {
    UINT32_C(0x01811020) /* ref:tstart_motor_buf0_a */, UINT32_C(0x30405060) /* ref:tstart_motor_buf1_a */,
    UINT32_C(0x1080AA55) /* ref:tstart_motor_buf0_b */, UINT32_C(0xAC532E2F) /* ref:tstart_motor_buf1_b */,
    UINT32_C(0x1080AA55) /* ref:tstart_motor_buf0_c */, UINT32_C(0xAC532E2F) /* ref:tstart_motor_buf1_c */,
};
/* A TSTART transfer samples the store at the storing instruction: a set made at the start tick of the second store is
 * seen by it, a set made one instruction after the third store is not. */
/* The instructions that read the two buffer words of each transfer back (the retired index of each load; the store of
 * the word into the trace follows it). */
static const uint64_t tstart_load_r[3][2] = {
    { 12 /* ref:tstart_motor_buf0_a_retired */, 14 /* ref:tstart_motor_buf1_a_retired */ },
    { 22 /* ref:tstart_motor_buf0_b_retired */, 24 /* ref:tstart_motor_buf1_b_retired */ },
    { 32 /* ref:tstart_motor_buf0_c_retired */, 34 /* ref:tstart_motor_buf1_c_retired */ },
};
static int sampling_tstart(void) {
    const struct row *row = find_row("tstart_motor");
    struct run r;
    uint32_t t[6];
    CHECK(row != NULL);
    RUN(start_row("tstart_motor", &r));
    /* Each word reaches the trace two instructions after its load and not before. */
    RUN(run_to(&r, tstart_load_r[0][0] + 1u));
    RUN(read_trace(r.m, 6, t));
    CHECK(t[0] == 0u);
    RUN(run_to(&r, tstart_load_r[0][1] + 2u));
    RUN(read_trace(r.m, 6, t));
    CHECK(t[0] == tstart_words[0] && t[1] == tstart_words[1] && t[2] == 0u);
    RUN(run_to(&r, TSTART_B_R));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(run_to(&r, tstart_load_r[1][1] + 2u));
    RUN(read_trace(r.m, 6, t));
    CHECK(t[2] == tstart_words[2] && t[3] == tstart_words[3] && t[4] == 0u);
    RUN(run_to(&r, TSTART_C_R + 1u));
    RUN(set_api(r.m, 0, &pad_alt2));
    CHECK(TSTART_C_R + 1u == tstart_load_r[2][0]); /* the set lands right before the third transfer is read back */
    RUN(run_to(&r, tstart_load_r[2][1] + 2u));
    CHECK(tstart_load_r[2][1] + 2u == row->count - 1u);
    RUN(read_trace(r.m, 6, t));
    CHECK(memcmp(t, tstart_words, sizeof(t)) == 0);
    CHECK(TSTART_A_R < TSTART_B_R && TSTART_B_R < TSTART_C_R);
    gc_destroy(r.m);
    return 0;
}

/* A poll during the INBUFH lock is skipped (the lock counter rises), the buffer keeps the old words, and the next poll
 * instant delivers the then-current store: the guest reads the high word at the first poll, the host stores a new pad
 * after it, the second poll finds the lock, the low word read releases it, and the next field's first poll delivers the
 * new words with RDST set again. */
static int sampling_lock(void) {
    const struct row *row = find_row("lock_probe");
    struct run r;
    struct prog p;
    uint32_t t[5], ev[5];
    CHECK(row != NULL);
    CHECK(LOCK_H_R == NOM_P1_R && LOCK_L_R == NOM_P2_R + 5u);
    p_from_row(&p, row, LOCK_L_R + 2u, 2);
    RUN(p_until(&p, NOM_F2P1_R + 4u));
    p_read(&p, OFF_SISR); p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_P1_R + 100u));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(run_to(&r, NOM_P2_R));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[2] == LOCK_SKIPS);
    RUN(probe_poll(&r, NOM_F2P1_TICK, PORTS, 0));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[2] == (uint32_t)1 /* ref:lock_f2p1_locks */);
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 5, t));
    CHECK(t[0] == UINT32_C(0x01811020) /* ref:lock_probe_h_lock */ && t[1] == UINT32_C(0x30405060) /* ref:lock_probe_l_lock */);
    CHECK(((t[2] >> 29) & 1u) == (uint32_t)1 /* ref:lock_f2p1_rdst0 */);
    CHECK(t[3] == UINT32_C(0x1080AA55) /* ref:lock_f2p1_inbufh */ && t[4] == UINT32_C(0xAC532E2F) /* ref:lock_f2p1_inbufl */);
    gc_destroy(r.m);
    return 0;
}

/* A poll skipped by the lock still moves the schedule on. With X = 7 the first poll delivers, the guest reads the high
 * word (lock), the second poll is skipped, the guest reads the low word (release) and the third poll delivers again,
 * so the skipped instant did not stall the poll interval. */
static int sampling_lock_retry(void) {
    const struct row *row = find_row("arm_x7");
    struct run r;
    struct prog p;
    uint32_t t[2], ev[5];
    CHECK(row != NULL);
    const uint64_t step = x_cases[3].step_hl;
    const uint64_t k1_tick = NOM_FIELD1 + (FIRST_HL + step) * TPH_NOM;
    const uint64_t k2_tick = NOM_FIELD1 + (FIRST_HL + 2u * step) * TPH_NOM;
    p_from_row(&p, row, row->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R));
    p_read(&p, OFF_INBUFH(0));
    RUN(p_until(&p, k1_tick / 3u + 5u));
    p_read(&p, OFF_INBUFL(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(run_to(&r, k1_tick / 3u));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[2] == LOCK_SKIPS);
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 2, t));
    CHECK(t[0] == pad_words[0][0] && t[1] == pad_words[0][1]);
    RUN(probe_poll(&r, k2_tick, PORTS, 1));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[2] == LOCK_SKIPS);
    gc_destroy(r.m);
    return 0;
}

/* What the skipped poll leaves: after the second poll of field 1 the buffer still holds the first poll's words, the
 * high word read at the first poll cleared the data-ready bit of port 0, and a read of the high word again keeps the
 * lock. The low word read then releases it. */
#define LOCK_P2_RDST0 ((uint32_t)0 /* ref:lock_p2_rdst0 */)
static int sampling_lock_state(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[4], ev[5];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R));
    p_read(&p, OFF_INBUFH(0));
    RUN(p_until(&p, NOM_P2_R + 2u));
    p_read(&p, OFF_SISR); p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, end));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[2] == LOCK_SKIPS);
    RUN(read_trace(r.m, 4, t));
    CHECK(t[0] == pad_words[0][0] && t[0] == UINT32_C(0x01811020) /* ref:lock_p2_inbufh */);
    CHECK(((t[1] >> 29) & 1u) == LOCK_P2_RDST0);
    CHECK(t[2] == pad_words[0][0] && t[3] == UINT32_C(0x30405060) /* ref:lock_p2_inbufl */);
    gc_destroy(r.m);
    return 0;
}

static int poll_sampling_rule(void) {
    RUN(sampling_sets());
    RUN(sampling_tstart());
    RUN(sampling_lock());
    RUN(sampling_lock_state());
    RUN(sampling_lock_retry());
    return 0;
}

/* ---- pad_set_contract ---- */

/* Words the guest reads after the first poll with the given host pads (NULL is a NONE port): SISR, then INBUFH and
 * INBUFL of the four ports. The pads are stored through the public call at tick 0, over the default four. */
static int guest_pairs(const struct api_pad *const set[4], uint32_t t[9], uint32_t ev[5]) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_SISR);
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end = p.index;
    CHECK(p.slots == 9u);
    RUN(start_prog(&p, &r));
    for (unsigned port = 0; port < PORTS; ++port) {
        if (set[port]) RUN(set_api(r.m, port, set[port]));
        else RUN(set_none(r.m, port));
    }
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 9, t));
    CHECK(gc_test_si_events(r.m, ev) == 1);
    gc_destroy(r.m);
    return 0;
}

/* Struct sizes, offsets, macro values and enum values equal the oracle's. */
static int contract_layout(void) {
    CHECK(sizeof(gc_pad_port) == (size_t)24 /* ref:pad_port_size */);
    CHECK(sizeof(gc_pad_output) == (size_t)24 /* ref:pad_output_size */);
    CHECK(offsetof(gc_pad_port, struct_size) == (size_t)0 /* ref:pad_off_struct_size */);
    CHECK(offsetof(gc_pad_port, flags) == (size_t)4 /* ref:pad_off_flags */);
    CHECK(offsetof(gc_pad_port, device) == (size_t)8 /* ref:pad_off_device */);
    CHECK(offsetof(gc_pad_port, buttons) == (size_t)12 /* ref:pad_off_buttons */);
    CHECK(offsetof(gc_pad_port, stick_x) == (size_t)16 /* ref:pad_off_stick_x */);
    CHECK(offsetof(gc_pad_port, stick_y) == (size_t)17 /* ref:pad_off_stick_y */);
    CHECK(offsetof(gc_pad_port, c_x) == (size_t)18 /* ref:pad_off_c_x */);
    CHECK(offsetof(gc_pad_port, c_y) == (size_t)19 /* ref:pad_off_c_y */);
    CHECK(offsetof(gc_pad_port, trigger_l) == (size_t)20 /* ref:pad_off_trigger_l */);
    CHECK(offsetof(gc_pad_port, trigger_r) == (size_t)21 /* ref:pad_off_trigger_r */);
    CHECK(offsetof(gc_pad_port, reserved) == (size_t)22 /* ref:pad_off_reserved */);
    CHECK(offsetof(gc_pad_output, struct_size) == (size_t)0 /* ref:pad_out_off_struct_size */);
    CHECK(offsetof(gc_pad_output, motor) == (size_t)4 /* ref:pad_out_off_motor */);
    CHECK(offsetof(gc_pad_output, generation) == (size_t)8 /* ref:pad_out_off_generation */);
    CHECK(offsetof(gc_pad_output, reserved) == (size_t)12 /* ref:pad_out_off_reserved */);
    CHECK(offsetof(gc_pad_output, change_tick) == (size_t)16 /* ref:pad_out_off_change_tick */);
    CHECK(GC_PAD_PORTS == PORTS);
    CHECK(GC_PAD_LEFT == UINT32_C(0x00000001) /* ref:pad_btn_left */);
    CHECK(GC_PAD_RIGHT == UINT32_C(0x00000002) /* ref:pad_btn_right */);
    CHECK(GC_PAD_DOWN == UINT32_C(0x00000004) /* ref:pad_btn_down */);
    CHECK(GC_PAD_UP == UINT32_C(0x00000008) /* ref:pad_btn_up */);
    CHECK(GC_PAD_Z == UINT32_C(0x00000010) /* ref:pad_btn_z */);
    CHECK(GC_PAD_R_CLICK == UINT32_C(0x00000020) /* ref:pad_btn_r_click */);
    CHECK(GC_PAD_L_CLICK == UINT32_C(0x00000040) /* ref:pad_btn_l_click */);
    CHECK(GC_PAD_A == UINT32_C(0x00000100) /* ref:pad_btn_a */);
    CHECK(GC_PAD_B == UINT32_C(0x00000200) /* ref:pad_btn_b */);
    CHECK(GC_PAD_X == UINT32_C(0x00000400) /* ref:pad_btn_x */);
    CHECK(GC_PAD_Y == UINT32_C(0x00000800) /* ref:pad_btn_y */);
    CHECK(GC_PAD_START == UINT32_C(0x00001000) /* ref:pad_btn_start */);
    CHECK(GC_PAD_BUTTON_MASK == UINT32_C(0x00001F7F) /* ref:pad_button_mask */);
    CHECK((uint32_t)GC_PAD_NONE == (uint32_t)0 /* ref:pad_device_none */);
    CHECK((uint32_t)GC_PAD_STANDARD == (uint32_t)1 /* ref:pad_device_standard */);
    CHECK((uint32_t)GC_PAD_MOTOR_STOP == (uint32_t)0 /* ref:pad_motor_stop */);
    CHECK((uint32_t)GC_PAD_MOTOR_RUMBLE == (uint32_t)1 /* ref:pad_motor_run */);
    CHECK((uint32_t)GC_PAD_MOTOR_BRAKE == (uint32_t)2 /* ref:pad_motor_brake */);
    return 0;
}

/* The wire byte of a stick is the signed value plus the bias; triggers pass through unchanged. One poll, four ports,
 * every stick of a port at one signed value; the two stick bytes of each word sit in the low half of INBUFH (sticks)
 * and the high half of INBUFL (c-sticks). */
struct wire_case { int value; uint32_t wire; };
static const struct wire_case wire_cases[4] = {
    { -128, UINT32_C(0x00000000) /* ref:wire_of_m128 */ }, { -1, UINT32_C(0x0000007F) /* ref:wire_of_m1 */ },
    { 0, UINT32_C(0x00000080) /* ref:wire_of_0 */ }, { 127, UINT32_C(0x000000FF) /* ref:wire_of_127 */ },
};
static int contract_wire(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[9];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_SISR);
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    for (unsigned port = 0; port < PORTS; ++port) {
        gc_pad_port pad = none_port();
        pad.device = GC_PAD_STANDARD;
        pad.stick_x = pad.stick_y = pad.c_x = pad.c_y = (int8_t)wire_cases[port].value;
        CHECK(gc_set_pad_port(r.m, port, &pad) == GC_OK);
        CHECK((uint32_t)(wire_cases[port].value + (int)STICK_BIAS) == wire_cases[port].wire);
    }
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 9, t));
    for (unsigned port = 0; port < PORTS; ++port) {
        const uint32_t w = wire_cases[port].wire, both = (w << 8) | w;
        CHECK((t[1 + 2 * port] & UINT32_C(0xFFFF)) == both);
        CHECK((t[2 + 2 * port] >> 16) == both);
    }
    gc_destroy(r.m);
    /* The word position of the four sticks: pad one of the table (all four wire bytes differ). */
    const struct api_pad *one[4] = { &pads[0], &pads[1], &pads[2], &pads[3] };
    uint32_t ev[5];
    RUN(guest_pairs(one, t, ev));
    CHECK((((t[3] & UINT32_C(0xFFFF)) << 16) | (t[4] >> 16)) == UINT32_C(0xFF007F81) /* ref:pad_wire_sticks_pad1 */);
    return 0;
}

/* The analog triggers are independent of the two click bits: all four combinations of clicks and extreme triggers come
 * back as the stored trigger bytes, and the click bits come back as the stored click bits. */
static int contract_triggers(void) {
    static const struct api_pad combo[4] = {
        { 0, 0, 0, 0, 0, 255, 255 },
        { GC_PAD_L_CLICK | GC_PAD_R_CLICK, 0, 0, 0, 0, 0, 0 },
        { GC_PAD_R_CLICK, 0, 0, 0, 0, 255, 0 },
        { GC_PAD_L_CLICK | GC_PAD_R_CLICK, 0, 0, 0, 0, 255, 255 },
    };
    const struct api_pad *set[4] = { &combo[0], &combo[1], &combo[2], &combo[3] };
    uint32_t t[9], ev[5];
    RUN(guest_pairs(set, t, ev));
    for (unsigned port = 0; port < PORTS; ++port) {
        const uint32_t clicks = GC_PAD_L_CLICK | GC_PAD_R_CLICK;
        CHECK((t[2 + 2 * port] & UINT32_C(0xFFFF)) == ((combo[port].trigger_l << 8) | combo[port].trigger_r));
        CHECK(((t[1 + 2 * port] >> 16) & clicks) == (combo[port].buttons & clicks));
    }
    return 0;
}

/* NONE and STANDARD. Four NONE ports give four no-response outcomes and the empty buffer; a STANDARD set after a NONE
 * set, and the latest of several sets, decides the words. */
static int contract_devices(void) {
    uint32_t t[9], ev[5];
    const struct api_pad *none[4] = { NULL, NULL, NULL, NULL };
    RUN(guest_pairs(none, t, ev));
    CHECK(ev[0] == (uint32_t)4 /* ref:nopad_norep_events */ && ev[3] == (uint32_t)0 /* ref:nopad_rdst_events */);
    CHECK(t[0] == UINT32_C(0x08080808) /* ref:nopad_sisr_after_p1 */);
    CHECK(t[1] == UINT32_C(0xC0000000) /* ref:nopad_p0_inbufh */ && t[2] == UINT32_C(0x00000000) /* ref:nopad_p0_inbufl */);
    const struct api_pad *std[4] = { &pads[0], &pads[1], &pads[2], &pads[3] };
    RUN(guest_pairs(std, t, ev));
    CHECK(ev[0] == 0u && ev[3] == PORTS && t[0] == SISR_RDST_ALL);
    for (unsigned port = 0; port < PORTS; ++port) CHECK(t[1 + 2 * port] == pad_words[port][0] && t[2 + 2 * port] == pad_words[port][1]);
    return 0;
}

/* Latest set wins: NONE, then a pad, then another pad, then the first again, all before one poll. Same-value and
 * NONE-canonical sets leave the hash alone, and the public setter and the private seam store the same state. */
static int contract_latest(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[2];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(set_none(r.m, 0));
    RUN(set_api(r.m, 0, &pad_alt2));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 2, t));
    CHECK(t[0] == alt_words[0] && t[1] == alt_words[1]);
    gc_destroy(r.m);
    RUN(start_prog(&p, &r));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(set_none(r.m, 0));
    RUN(set_api(r.m, 0, &pads[0]));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 2, t));
    CHECK(t[0] == pad_words[0][0] && t[1] == pad_words[0][1]);
    /* The same value again changes nothing. */
    const uint64_t h = gc_test_si_state_hash(r.m);
    RUN(set_api(r.m, 0, &pads[0]));
    CHECK(gc_test_si_state_hash(r.m) == h);
    RUN(set_api(r.m, 0, &pad_alt));
    CHECK(gc_test_si_state_hash(r.m) != h);
    gc_destroy(r.m);
    /* NONE is one state: a machine that had a pad set and then NONE has the hash of a machine that never had one, and
     * the private seam stores what the public setter does. */
    gc_machine *a, *b, *c;
    const uint32_t idle[2] = { B_SELF, B_SELF };
    CHECK(build(idle, 2, &a) && build(idle, 2, &b) && build(idle, 2, &c));
    const uint64_t fresh = gc_test_si_state_hash(a);
    RUN(set_api(a, 1, &pads[1]));
    CHECK(gc_test_si_state_hash(a) != fresh);
    RUN(set_none(a, 1));
    CHECK(gc_test_si_state_hash(a) == fresh);
    RUN(set_api(a, 2, &pads[2]));
    RUN(set_api(b, 2, &pads[2]));
    CHECK(gc_test_si_state_hash(a) == gc_test_si_state_hash(b));
    const gc_pad_port q = port_of(&pads[3]);
    const uint8_t axes[6] = { (uint8_t)(q.stick_x + 128), (uint8_t)(q.stick_y + 128), (uint8_t)(q.c_x + 128),
                              (uint8_t)(q.c_y + 128), q.trigger_l, q.trigger_r };
    CHECK(gc_set_pad_port(a, 3, &q) == GC_OK);
    CHECK(gc_test_si_set_pad(c, 3, 1, q.buttons, axes) == 1 && gc_test_si_set_pad(c, 2, 1, pads[2].buttons,
          (const uint8_t[6]){ (uint8_t)(s8(pads[2].stick_x) + 128), (uint8_t)(s8(pads[2].stick_y) + 128),
                              (uint8_t)(s8(pads[2].c_x) + 128), (uint8_t)(s8(pads[2].c_y) + 128),
                              (uint8_t)pads[2].trigger_l, (uint8_t)pads[2].trigger_r }) == 1);
    CHECK(gc_test_si_state_hash(a) == gc_test_si_state_hash(c));
    gc_destroy(a); gc_destroy(b); gc_destroy(c);
    return 0;
}

/* Four sets between two calls pass no guest time, and a set is legal with no pending budget and after a sticky stop. */
static int contract_atomic(void) {
    const uint32_t idle[2] = { B_SELF, B_SELF };
    gc_machine *m;
    gc_guest_time t0, t1;
    gc_registers g0, g1;
    gc_progress pr;
    CHECK(build(idle, 2, &m));
    CHECK(gc_advance(m, 100, &pr) == GC_OK && pr.retired == 100u);
    t0.struct_size = (uint32_t)sizeof(t0); t1.struct_size = (uint32_t)sizeof(t1);
    CHECK(gc_read_guest_time(m, &t0) == GC_OK && gc_read_registers(m, &g0) == GC_OK);
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_api(m, port, &pads[port]));
    CHECK(gc_read_guest_time(m, &t1) == GC_OK && gc_read_registers(m, &g1) == GC_OK);
    CHECK(t0.ticks == t1.ticks && memcmp(&g0, &g1, sizeof(g0)) == 0);
    gc_destroy(m);
    /* A faulting guest: the stop is sticky and sets are still legal. */
    const uint32_t bad[2] = { 0, B_SELF };
    CHECK(build(bad, 2, &m));
    CHECK(gc_advance(m, 10, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED);
    CHECK(gc_advance(m, 10, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0u);
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_api(m, port, &pads[port]));
    RUN(set_none(m, 2));
    CHECK(gc_advance(m, 0, &pr) == GC_OK && pr.retired == 0u);
    RUN(set_api(m, 2, &pad_alt));
    gc_destroy(m);
    return 0;
}

/* A manual TSTART after a set returns the new bytes, and INBUF holds the poll-time words until the next poll whatever
 * the host stores in between. */
static int contract_visibility(void) {
    const struct row *row = find_row("tstart_motor");
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[6], u[4];
    CHECK(row != NULL && arm != NULL);
    RUN(start_row("tstart_motor", &r));
    RUN(run_to(&r, TSTART_A_R + 1u));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(run_to(&r, row->count - 1u));
    RUN(read_trace(r.m, 6, t));
    CHECK(memcmp(t, tstart_words, sizeof(t)) == 0);
    gc_destroy(r.m);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    RUN(p_until(&p, NOM_P1_R + 60u));
    p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_P1_R + 20u));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 4, u));
    CHECK(u[0] == pad_words[0][0] && u[1] == pad_words[0][1] && u[2] == pad_words[0][0] && u[3] == pad_words[0][1]);
    gc_destroy(r.m);
    return 0;
}

static int pad_set_contract(void) {
    RUN(contract_layout());
    RUN(contract_wire());
    RUN(contract_triggers());
    RUN(contract_devices());
    RUN(contract_latest());
    RUN(contract_atomic());
    RUN(contract_visibility());
    return 0;
}

/* ---- pad_set_refusals ---- */

enum { PROF_SYN, PROF_FLAT, PROF_VI, PROF_SI, PROF_COUNT };

/* One machine of each profile over an idle guest, built from the same two-word program. */
static int make_profile(int kind, gc_machine **out) {
    static const uint32_t idle[2] = { B_SELF, B_SELF };
    if (kind == PROF_SYN) {
        uint8_t image[8];
        put(image, B_SELF); put(image + 4, B_SELF);
        CHECK(gc_create(image, sizeof(image), out) == GC_OK);
        return 0;
    }
    const gc_profile_id id = kind == PROF_FLAT ? GC_PROFILE_HOMEBREW : kind == PROF_VI ? GC_PROFILE_HOMEBREW_VI : GC_PROFILE_HOMEBREW_SI;
    CHECK(build_profile(idle, 2, id, out));
    return 0;
}

/* What a refused call must leave alone: the SI state hash (0 on a profile without the input capability), the guest-time
 * ticks where the profile has them, the registers and a window of RAM. */
struct snap { uint64_t hash, ticks; gc_registers regs; uint8_t ram[64]; };
static int take(const gc_machine *m, struct snap *s) {
    gc_profile_info info;
    memset(s, 0, sizeof(*s));
    CHECK(gc_query_profile(m, &info) == GC_OK);
    s->hash = gc_test_si_state_hash(m);
    if (gc_require_capabilities(m, GC_CAP_GUEST_TIME) == GC_OK) {
        gc_guest_time t;
        t.struct_size = (uint32_t)sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        s->ticks = t.ticks;
    }
    CHECK(gc_read_registers(m, &s->regs) == GC_OK);
    CHECK(gc_read_memory(m, info.ram_base, s->ram, sizeof(s->ram)) == GC_OK);
    return 0;
}
static int same_snap(const struct snap *a, const struct snap *b) {
    return a->hash == b->hash && a->ticks == b->ticks && memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 &&
           memcmp(a->ram, b->ram, sizeof(a->ram)) == 0;
}

static unsigned set_rows;
static int refuse_set(gc_machine *m, uint32_t port, const gc_pad_port *pad, gc_status want) {
    struct snap a, b;
    RUN(take(m, &a));
    CHECK(gc_set_pad_port(m, port, pad) == want);
    RUN(take(m, &b));
    CHECK(same_snap(&a, &b));
    ++set_rows;
    return 0;
}

enum { F_SIZE, F_PORT, F_FLAGS, F_RESERVED, F_DEVICE, F_BUTTONS };
struct bad_field { int field; uint32_t value; };
static const struct bad_field bad_fields[] = {
    { F_SIZE, 0 }, { F_SIZE, 23 }, { F_SIZE, 25 }, { F_SIZE, 48 }, { F_SIZE, UINT32_MAX },
    { F_PORT, 4 }, { F_PORT, 5 }, { F_PORT, UINT32_MAX },
    { F_FLAGS, 1 }, { F_FLAGS, UINT32_C(0x80000000) },
    { F_RESERVED, 1 }, { F_RESERVED, 0xFFFF },
    { F_DEVICE, 2 }, { F_DEVICE, UINT32_MAX },
    { F_BUTTONS, 0x0080 }, { F_BUTTONS, 0x2000 }, { F_BUTTONS, 0x4000 }, { F_BUTTONS, 0x8000 }, { F_BUTTONS, 0x10000 },
    { F_BUTTONS, UINT32_C(0x80000000) }, { F_BUTTONS, UINT32_C(0x00011F7F) }, { F_BUTTONS, UINT32_MAX },
};

static void apply_bad(gc_pad_port *p, uint32_t *port, const struct bad_field *b) {
    switch (b->field) {
    case F_SIZE: p->struct_size = b->value; break;
    case F_PORT: *port = b->value; break;
    case F_FLAGS: p->flags = b->value; break;
    case F_RESERVED: p->reserved = (uint16_t)b->value; break;
    case F_DEVICE: p->device = b->value; break;
    default: p->buttons = b->value; break;
    }
}

/* Profiles without the input capability refuse with the capability status whatever the struct holds, and before it is
 * read: a struct of garbage bytes gets the same answer as a good one. NULL arguments come first. */
static int refusals_capability(void) {
    gc_pad_port junk, good = port_of(&pad_alt);
    memset(&junk, 0xA5, sizeof(junk));
    for (int kind = PROF_SYN; kind < PROF_SI; ++kind) {
        gc_machine *m;
        RUN(make_profile(kind, &m));
        RUN(refuse_set(m, 0, &junk, GC_UNSUPPORTED_CAPABILITY));
        RUN(refuse_set(m, 99, &junk, GC_UNSUPPORTED_CAPABILITY));
        RUN(refuse_set(m, 0, &good, GC_UNSUPPORTED_CAPABILITY));
        RUN(refuse_set(m, UINT32_MAX, &good, GC_UNSUPPORTED_CAPABILITY));
        RUN(refuse_set(m, 0, NULL, GC_INVALID_ARGUMENT));
        gc_destroy(m);
    }
    return 0;
}

static int pad_set_refusals(void) {
    gc_machine *m;
    gc_pad_port good = port_of(&pad_alt);
    set_rows = 0;
    RUN(refusals_capability());
    RUN(make_profile(PROF_SI, &m));
    /* NULL machine and NULL pad on the input profile. */
    CHECK(gc_set_pad_port(NULL, 0, &good) == GC_INVALID_ARGUMENT);
    CHECK(gc_set_pad_port(NULL, 0, NULL) == GC_INVALID_ARGUMENT);
    set_rows += 2u;
    RUN(refuse_set(m, 0, NULL, GC_INVALID_ARGUMENT));
    /* The hash is not a constant: a valid set changes it, so every unchanged comparison below can fail. */
    const uint64_t fresh = gc_test_si_state_hash(m);
    CHECK(fresh != 0);
    RUN(set_api(m, 0, &pad_alt2));
    CHECK(gc_test_si_state_hash(m) != fresh);
    /* Each bad field alone, then the same call with only that field made good. Ports and good pads rotate so that each
     * good set differs from the stored one. */
    for (size_t i = 0; i < COUNT(bad_fields); ++i) {
        const uint32_t port = (uint32_t)(i % 4u);
        good = port_of(((i / 4u) & 1u) ? &pad_alt2 : &pad_alt);
        gc_pad_port bad = good;
        uint32_t bad_port = port;
        apply_bad(&bad, &bad_port, &bad_fields[i]);
        RUN(refuse_set(m, bad_port, &bad, GC_INVALID_ARGUMENT));
        const uint64_t before = gc_test_si_state_hash(m);
        CHECK(gc_set_pad_port(m, port, &good) == GC_OK);
        CHECK(gc_test_si_state_hash(m) != before);
    }
    CHECK(set_rows == 40u); /* 15 capability rows, 3 NULL rows, 22 bad-field rows */
    gc_destroy(m);
    return 0;
}

/* ---- pad_port_isolation ---- */

/* Rumble records of the first poll of the nominal arming guest: the four ports have four different commands. */
struct trip { uint32_t level, generation; uint64_t tick; };
static const struct trip trip_p1[4] = {
    { 1 /* ref:rumble_poll_p1_port0_level */, 1 /* ref:rumble_poll_p1_port0_generation */, (uint64_t)8339760 /* ref:rumble_poll_p1_port0_change_tick */ },
    { 2 /* ref:rumble_poll_p1_port1_level */, 1 /* ref:rumble_poll_p1_port1_generation */, (uint64_t)8339760 /* ref:rumble_poll_p1_port1_change_tick */ },
    { 0 /* ref:rumble_poll_p1_port2_level */, 0 /* ref:rumble_poll_p1_port2_generation */, (uint64_t)0 /* ref:rumble_poll_p1_port2_change_tick */ },
    { 0 /* ref:rumble_poll_p1_port3_level */, 0 /* ref:rumble_poll_p1_port3_generation */, (uint64_t)0 /* ref:rumble_poll_p1_port3_change_tick */ },
};
/* Port 0 at the second poll of field 1: the same command again, so no change. */
static const struct trip trip_p2_port0 = { 1 /* ref:rumble_poll_p2_port0_level */, 1 /* ref:rumble_poll_p2_port0_generation */,
                                           (uint64_t)8339760 /* ref:rumble_poll_p2_port0_change_tick */ };

/* Read one port's record through the public call from a poisoned struct. */
static int read_out(const gc_machine *m, uint32_t port, gc_pad_output *o) {
    memset(o, 0xA5, sizeof(*o));
    o->struct_size = (uint32_t)sizeof(*o);
    CHECK(gc_read_pad_output(m, port, o) == GC_OK);
    CHECK(o->struct_size == (uint32_t)sizeof(*o) && o->reserved == 0);
    return 0;
}
static int expect_trip(const gc_machine *m, uint32_t port, const struct trip *t) {
    gc_pad_output o;
    RUN(read_out(m, port, &o));
    CHECK(o.motor == t->level && o.generation == t->generation && o.change_tick == t->tick);
    return 0;
}
static int out_equal(const gc_pad_output *a, const gc_pad_output *b) {
    return a->struct_size == b->struct_size && a->motor == b->motor && a->generation == b->generation &&
           a->reserved == b->reserved && a->change_tick == b->change_tick;
}

/* Four different stores and four different motor commands at one poll instant: each port's words and rumble record are
 * its own. A set on port 0 changes only port 0's words at the next poll and leaves every record where it was; a NONE
 * set on port 1 changes only port 1's record. */
static int pad_port_isolation(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[16];
    gc_pad_output before[4], after[4];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end1 = p.index;
    RUN(p_until(&p, NOM_P2_R + 4u));
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end2 = p.index;
    CHECK(p.slots == 16u);
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(run_to(&r, end1));
    RUN(read_trace(r.m, 8, t));
    for (unsigned port = 0; port < PORTS; ++port) {
        CHECK(t[2 * port] == pad_words[port][0] && t[2 * port + 1] == pad_words[port][1]);
        RUN(expect_trip(r.m, port, &trip_p1[port]));
        RUN(read_out(r.m, port, &before[port]));
    }
    RUN(run_to(&r, NOM_P1_R + 100u));
    RUN(set_api(r.m, 0, &pad_alt));
    for (unsigned port = 0; port < PORTS; ++port) {
        RUN(read_out(r.m, port, &after[port]));
        CHECK(out_equal(&before[port], &after[port])); /* a set alone changes no record */
    }
    RUN(run_to(&r, end2));
    RUN(read_trace(r.m, 16, t));
    CHECK(t[8] == alt_words[0] && t[9] == alt_words[1]);
    for (unsigned port = 1; port < PORTS; ++port) CHECK(t[8 + 2 * port] == pad_words[port][0] && t[9 + 2 * port] == pad_words[port][1]);
    RUN(expect_trip(r.m, 0, &trip_p2_port0));
    for (unsigned port = 1; port < PORTS; ++port) RUN(expect_trip(r.m, port, &trip_p1[port]));
    /* NONE on port 1 stops its stop-hard level at the set tick; the other three records stay. */
    const uint64_t set_at = r.retired;
    gc_pad_output one;
    for (unsigned port = 0; port < PORTS; ++port) RUN(read_out(r.m, port, &before[port]));
    RUN(set_none(r.m, 1));
    RUN(read_out(r.m, 1, &one));
    CHECK(one.motor == 0u && one.generation == before[1].generation + 1u && one.change_tick == 3u * set_at);
    for (unsigned port = 0; port < PORTS; ++port) {
        RUN(read_out(r.m, port, &after[port]));
        if (port != 1u) CHECK(out_equal(&before[port], &after[port]));
    }
    gc_destroy(r.m);
    return 0;
}

/* ---- pad_output_motor ---- */

#define M3_R ((uint64_t)5312836 /* ref:motor_poll_m3_retired */)
#define M2_R ((uint64_t)5482720 /* ref:motor_poll_m2_retired */)
#define OFF_OUTBUF(ch) (12u * (ch))

/* Port 0 after the first poll of field 2 (byte 3 stored after the second poll: stop) and after the second one (stop-hard). */
static const struct trip trip_f2p1_port0 = { 0 /* ref:rumble_poll_f2p1_port0_level */, 2 /* ref:rumble_poll_f2p1_port0_generation */,
                                             (uint64_t)16447860 /* ref:rumble_poll_f2p1_port0_change_tick */ };
static const struct trip trip_f2p2_port0 = { 2 /* ref:rumble_poll_f2p2_port0_level */, 3 /* ref:rumble_poll_f2p2_port0_generation */,
                                             (uint64_t)24046308 /* ref:rumble_poll_f2p2_port0_change_tick */ };
/* TSTART: the change tick is the storing instruction's start tick; the same level again changes nothing; byte 3 stops. */
static const struct trip trip_ts[3] = {
    { 1 /* ref:rumble_tstart_a_level */, 1 /* ref:rumble_tstart_a_generation */, (uint64_t)33 /* ref:rumble_tstart_a_change_tick */ },
    { 1 /* ref:rumble_tstart_b_level */, 1 /* ref:rumble_tstart_b_generation */, (uint64_t)33 /* ref:rumble_tstart_b_change_tick */ },
    { 0 /* ref:rumble_tstart_c_level */, 2 /* ref:rumble_tstart_c_generation */, (uint64_t)93 /* ref:rumble_tstart_c_change_tick */ },
};
/* A NONE set stops a running level at the set tick; a second NONE set at stop changes nothing. */
static const struct trip trip_none[3] = {
    { 1 /* ref:rumble_none_before_level */, 1 /* ref:rumble_none_before_generation */, (uint64_t)8339760 /* ref:rumble_none_before_change_tick */ },
    { 0 /* ref:rumble_none_none1_level */, 2 /* ref:rumble_none_none1_generation */, (uint64_t)8340060 /* ref:rumble_none_none1_change_tick */ },
    { 0 /* ref:rumble_none_none2_level */, 2 /* ref:rumble_none_none2_generation */, (uint64_t)8340060 /* ref:rumble_none_none2_change_tick */ },
};
/* Other command words keep the level run of the first poll: command 0x41, then a refused mode. unrun counts refusals. */
static const struct trip trip_other[3] = {
    { 1 /* ref:rumble_other_p1_level */, 1 /* ref:rumble_other_p1_generation */, (uint64_t)8339760 /* ref:rumble_other_p1_change_tick */ },
    { 1 /* ref:rumble_other_p2_level */, 1 /* ref:rumble_other_p2_generation */, (uint64_t)8339760 /* ref:rumble_other_p2_change_tick */ },
    { 1 /* ref:rumble_other_f2p1_level */, 1 /* ref:rumble_other_f2p1_generation */, (uint64_t)8339760 /* ref:rumble_other_f2p1_change_tick */ },
};
static const uint32_t other_unrun[3] = { 0 /* ref:rumble_other_p1_unrun */, 1 /* ref:rumble_other_p2_unrun */, 2 /* ref:rumble_other_f2p1_unrun */ };
/* Reset and an EN-clear run: level 0, generation 0, change tick 0. */
static const struct trip trip_reset = { 0 /* ref:life_reset_level */, 0 /* ref:life_reset_generation */, (uint64_t)0 /* ref:life_reset_change_tick */ };
static const struct trip trip_en0 = { 0 /* ref:en0_motor_level */, 0 /* ref:en0_motor_generation */, (uint64_t)0 /* ref:en0_motor_change_tick */ };

static int expect_zero(const gc_machine *m) {
    for (uint32_t port = 0; port < PORTS; ++port) {
        gc_pad_output o;
        RUN(read_out(m, port, &o));
        CHECK(o.motor == 0u && o.generation == 0u && o.change_tick == 0u);
    }
    return 0;
}

/* Through polls: a run, the same level again (no change), a store of byte 3 that changes nothing until the next poll,
 * then stop (generation 2), then stop-hard (generation 3). */
static int motor_via_poll(void) {
    const struct row *row = find_row("motor_poll");
    struct run r;
    gc_pad_output a, b;
    CHECK(row != NULL);
    RUN(start_row("motor_poll", &r));
    RUN(expect_zero(r.m));
    RUN(run_to(&r, row->arm + 1u));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(expect_zero(r.m));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    for (uint32_t port = 0; port < PORTS; ++port) RUN(expect_trip(r.m, port, &trip_p1[port]));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 1));
    RUN(expect_trip(r.m, 0, &trip_p2_port0));
    for (uint32_t port = 1; port < PORTS; ++port) RUN(expect_trip(r.m, port, &trip_p1[port]));
    RUN(run_to(&r, M3_R + 1u)); /* byte 3 is stored: the record waits for the next poll */
    RUN(expect_trip(r.m, 0, &trip_p2_port0));
    RUN(probe_poll(&r, NOM_F2P1_TICK, PORTS, 0));
    RUN(expect_trip(r.m, 0, &trip_f2p1_port0));
    for (uint32_t port = 1; port < PORTS; ++port) RUN(expect_trip(r.m, port, &trip_p1[port]));
    RUN(run_to(&r, M2_R + 1u));
    RUN(expect_trip(r.m, 0, &trip_f2p1_port0));
    RUN(probe_poll(&r, NOM_F2P2_TICK, PORTS, 1));
    RUN(expect_trip(r.m, 0, &trip_f2p2_port0));
    RUN(read_out(r.m, 0, &a));
    RUN(read_out(r.m, 0, &b));
    CHECK(out_equal(&a, &b));
    gc_destroy(r.m);
    return 0;
}

/* Through TSTART: the change tick is the storing instruction's own tick, and nothing changes before it. */
static int motor_via_tstart(void) {
    static const uint64_t at[3] = { TSTART_A_R, TSTART_B_R, TSTART_C_R };
    struct run r;
    RUN(start_row("tstart_motor", &r));
    RUN(expect_zero(r.m));
    for (unsigned i = 0; i < 3; ++i) {
        RUN(run_to(&r, at[i]));
        if (i == 0) RUN(expect_zero(r.m));
        else RUN(expect_trip(r.m, 0, &trip_ts[i - 1]));
        RUN(run_to(&r, at[i] + 1u));
        RUN(expect_trip(r.m, 0, &trip_ts[i]));
    }
    for (uint32_t port = 1; port < PORTS; ++port) {
        gc_pad_output o;
        RUN(read_out(r.m, port, &o));
        CHECK(o.motor == 0u && o.generation == 0u && o.change_tick == 0u);
    }
    gc_destroy(r.m);
    return 0;
}

/* Other command words leave the record: command 0x41, a refused mode, and command 0x00 with mode 3 and motor 1. The
 * refusals are counted, so the polls did read the words. */
static int motor_other_words(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t ev[5], unrun_before;
    gc_pad_output f2p1, f2p2;
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 98u));
    p_store(&p, OFF_OUTBUF(0), UINT32_C(0x00410301));
    RUN(p_until(&p, NOM_P2_R + 98u));
    p_store(&p, OFF_OUTBUF(0), UINT32_C(0x00400201));
    RUN(p_until(&p, NOM_F2P1_R + 98u));
    p_store(&p, OFF_OUTBUF(0), UINT32_C(0x00000301));
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[1] == other_unrun[0]);
    RUN(expect_trip(r.m, 0, &trip_other[0]));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 0));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[1] == other_unrun[1]);
    RUN(expect_trip(r.m, 0, &trip_other[1]));
    RUN(probe_poll(&r, NOM_F2P1_TICK, PORTS, 0));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[1] == other_unrun[2]);
    RUN(expect_trip(r.m, 0, &trip_other[2]));
    RUN(read_out(r.m, 0, &f2p1));
    unrun_before = ev[1];
    RUN(probe_poll(&r, NOM_F2P2_TICK, PORTS, 0));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[1] == unrun_before + 1u);
    RUN(read_out(r.m, 0, &f2p2));
    CHECK(out_equal(&f2p1, &f2p2));
    gc_destroy(r.m);
    return 0;
}

/* A NONE set stops a running level at the set tick (generation + 1); a second NONE set at stop changes nothing; the
 * other ports stay; the NONE port is not polled for a response, so the record stays through the next poll. */
static int motor_none_set(void) {
    struct run r;
    gc_pad_output o[4], later[4];
    RUN(start_row("arm_nominal", &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(expect_trip(r.m, 0, &trip_none[0]));
    RUN(run_to(&r, NOM_P1_R + 100u));
    for (uint32_t port = 0; port < PORTS; ++port) RUN(read_out(r.m, port, &o[port]));
    RUN(set_none(r.m, 0));
    RUN(expect_trip(r.m, 0, &trip_none[1]));
    for (uint32_t port = 1; port < PORTS; ++port) {
        RUN(read_out(r.m, port, &later[port]));
        CHECK(out_equal(&o[port], &later[port]));
    }
    RUN(run_to(&r, NOM_P1_R + 200u));
    RUN(set_none(r.m, 0));
    RUN(expect_trip(r.m, 0, &trip_none[2]));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 0)); /* port 0 finds no responder; its record stays */
    RUN(expect_trip(r.m, 0, &trip_none[2]));
    gc_destroy(r.m);
    /* A machine whose ports are all NONE from the start: the polls change no record. */
    RUN(start_row("arm_nominal", &r));
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_none(r.m, port));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(expect_zero(r.m));
    gc_destroy(r.m);
    return 0;
}

/* A cleared EN bit leaves the record of a port whose command would change it; EN = 0 leaves all of them through two
 * fields. */
static int motor_en_clear(void) {
    struct run r;
    gc_pad_output o[PORTS];
    RUN(start_row("arm_en_p03", &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    for (uint32_t port = 0; port < PORTS; ++port) RUN(read_out(r.m, port, &o[port]));
    RUN(probe_poll(&r, NOM_P1_TICK, 2u, 1));
    RUN(expect_trip(r.m, 0, &trip_p1[0]));  /* enabled, run */
    for (uint32_t port = 1; port < PORTS; ++port) {
        gc_pad_output now;
        RUN(read_out(r.m, port, &now));
        CHECK(out_equal(&o[port], &now));   /* port 1 is stop-hard by its command but not enabled */
    }
    gc_destroy(r.m);
    RUN(start_row("arm_en_none", &r));
    RUN(run_to(&r, NOM_F2P2_R + 10u));
    RUN(expect_trip(r.m, 0, &trip_en0));
    RUN(expect_zero(r.m));
    gc_destroy(r.m);
    return 0;
}

/* A locked port keeps its record: the guest reads INBUFH (lock) after the first poll and stores byte 3, the second poll
 * skips the port, and after the low-word read the next poll delivers the stop. */
static int motor_lock(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t ev[5];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R));
    p_read(&p, OFF_INBUFH(0));
    RUN(p_until(&p, NOM_P1_R + 100u));
    p_store(&p, OFF_OUTBUF(0), UINT32_C(0x00400303));
    RUN(p_until(&p, NOM_P2_R + 5u));
    p_read(&p, OFF_INBUFL(0));
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1));
    RUN(expect_trip(r.m, 0, &trip_p1[0]));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 0));
    CHECK(gc_test_si_events(r.m, ev) == 1 && ev[2] == LOCK_SKIPS);
    RUN(expect_trip(r.m, 0, &trip_p1[0]));
    RUN(probe_poll(&r, NOM_F2P1_TICK, PORTS, 0));
    RUN(expect_trip(r.m, 0, &trip_f2p1_port0));
    gc_destroy(r.m);
    return 0;
}

/* A sticky fault keeps the last level, and a later advance neither changes it nor polls. Reset gives level 0,
 * generation 0 and change tick 0 on every port. */
static int motor_fault_reset(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    gc_progress pr;
    gc_pad_output a, b;
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_emit(&p, 0); /* an instruction word that is not defined: the stop is sticky */
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, NOM_P1_R + 4u));
    CHECK(gc_advance(r.m, 10, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED);
    for (uint32_t port = 0; port < PORTS; ++port) RUN(expect_trip(r.m, port, &trip_p1[port]));
    RUN(read_out(r.m, 0, &a));
    CHECK(gc_advance(r.m, 10, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0u);
    RUN(read_out(r.m, 0, &b));
    CHECK(out_equal(&a, &b));
    RUN(set_api(r.m, 0, &pad_alt)); /* sets and reads stay legal */
    RUN(expect_trip(r.m, 0, &trip_p1[0]));
    CHECK(gc_reset(r.m) == GC_OK);
    RUN(expect_trip(r.m, 0, &trip_reset));
    RUN(expect_zero(r.m));
    gc_destroy(r.m);
    return 0;
}

static int pad_output_motor(void) {
    RUN(motor_via_poll());
    RUN(motor_via_tstart());
    RUN(motor_other_words());
    RUN(motor_none_set());
    RUN(motor_en_clear());
    RUN(motor_lock());
    RUN(motor_fault_reset());
    return 0;
}

/* ---- pad_output_refusals ---- */

static unsigned read_rows;
static int refuse_read(const gc_machine *m, uint32_t port, gc_pad_output *out, gc_status want) {
    struct snap a, b;
    uint8_t saved[sizeof(gc_pad_output)];
    RUN(take(m, &a));
    if (out) memcpy(saved, out, sizeof(saved));
    CHECK(gc_read_pad_output(m, port, out) == want);
    RUN(take(m, &b));
    CHECK(same_snap(&a, &b));
    if (out) CHECK(memcmp(saved, out, sizeof(saved)) == 0);
    ++read_rows;
    return 0;
}

/* The read matrix: a poisoned out is never touched by a refusal. Profiles without the input capability answer with the
 * capability status whatever struct_size holds. */
static int pad_output_refusals(void) {
    gc_machine *m;
    gc_pad_output o;
    read_rows = 0;
    for (int kind = PROF_SYN; kind < PROF_SI; ++kind) {
        RUN(make_profile(kind, &m));
        memset(&o, 0xA5, sizeof(o));
        RUN(refuse_read(m, 0, &o, GC_UNSUPPORTED_CAPABILITY));   /* garbage struct_size */
        RUN(refuse_read(m, 99, &o, GC_UNSUPPORTED_CAPABILITY));
        o.struct_size = (uint32_t)sizeof(o);
        RUN(refuse_read(m, 0, &o, GC_UNSUPPORTED_CAPABILITY));
        RUN(refuse_read(m, UINT32_MAX, &o, GC_UNSUPPORTED_CAPABILITY));
        RUN(refuse_read(m, 0, NULL, GC_INVALID_ARGUMENT));
        gc_destroy(m);
    }
    RUN(make_profile(PROF_SI, &m));
    memset(&o, 0xA5, sizeof(o));
    o.struct_size = (uint32_t)sizeof(o);
    CHECK(gc_read_pad_output(NULL, 0, &o) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_pad_output(NULL, 0, NULL) == GC_INVALID_ARGUMENT);
    read_rows += 2u;
    RUN(refuse_read(m, 0, NULL, GC_INVALID_ARGUMENT));
    static const uint32_t bad_sizes[] = { 0, 23, 25, 48, UINT32_MAX };
    for (size_t i = 0; i < COUNT(bad_sizes); ++i) {
        memset(&o, 0xA5, sizeof(o));
        o.struct_size = bad_sizes[i];
        RUN(refuse_read(m, (uint32_t)(i % 4u), &o, GC_INVALID_ARGUMENT));
    }
    static const uint32_t bad_ports[] = { 4, 5, UINT32_MAX };
    for (size_t i = 0; i < COUNT(bad_ports); ++i) {
        memset(&o, 0xA5, sizeof(o));
        o.struct_size = (uint32_t)sizeof(o);
        RUN(refuse_read(m, bad_ports[i], &o, GC_INVALID_ARGUMENT));
    }
    CHECK(read_rows == 26u); /* 15 capability rows, 3 NULL rows, 5 size rows, 3 port rows */
    /* Reads are legal before any poll (all zero), idempotent, and leave the machine alone. */
    struct snap s0, s1;
    RUN(take(m, &s0));
    RUN(expect_zero(m));
    RUN(expect_zero(m));
    RUN(take(m, &s1));
    CHECK(same_snap(&s0, &s1));
    gc_destroy(m);
    return 0;
}

/* ---- pad_lifecycle ---- */

/* Private allocation-test hooks of the library variant (their header refuses to compile without the allocation macro,
 * so the three prototypes are repeated here). */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);

/* SISR and the INBUFH word of port 0 right after a reset or a create: nothing delivered, nothing latched. */
#define LIFE_SISR UINT32_C(0x00000000) /* ref:life_reset_sisr */
#define LIFE_INBUFH UINT32_C(0x00000000) /* ref:life_reset_inbufh */
/* The words of the lifecycle guest: SISR and the pair of port 0 (slots 0 to 2, the state a reset leaves; the low word
 * read releases the lock the high word read takes), the arming of the nominal row, then after the first poll INBUFH of
 * port 0 (it locks the pair and nothing releases it), SISR and the pair of port 1 (slots 3 to 6). Slots 5 and 6 show
 * which pad port 1 held when the poll ran. */
#define LIFE_SLOTS 7u
static int life_prog(struct prog *p) {
    const struct row *arm = find_row("arm_nominal");
    CHECK(arm != NULL);
    memset(p, 0, sizeof(*p));
    for (unsigned i = 0; i < 6u; ++i) p_emit(p, arm->words[i]);
    p_read(p, OFF_SISR); p_read(p, OFF_INBUFH(0)); p_read(p, OFF_INBUFL(0));
    for (unsigned i = 6u; i + 1u < arm->count; ++i) p_emit(p, arm->words[i]);
    RUN(p_until(p, NOM_P1_R + 4u));
    p_read(p, OFF_INBUFH(0)); p_read(p, OFF_SISR); p_read(p, OFF_INBUFH(1)); p_read(p, OFF_INBUFL(1));
    CHECK(p->slots == LIFE_SLOTS);
    p_finish(p);
    return 0;
}
#define LIFE_RUN_END (NOM_P1_R + 100u)

/* The host stores of the lifecycle cases: the four pads, then a replacement on port 1. */
static int life_stores(gc_machine *m) {
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_api(m, port, &pads[port]));
    RUN(set_api(m, 1, &pad_alt));
    return 0;
}
static int life_start(const struct prog *p, struct run *r) {
    r->m = NULL; r->retired = 0;
    CHECK(build(p->w, p->n, &r->m));
    return life_stores(r->m);
}

/* Everything an observer can see of the SI side: the state hash, the five counters and the four rumble records. */
static int same_si(const gc_machine *a, const gc_machine *b) {
    uint32_t ea[5], eb[5];
    CHECK(gc_test_si_state_hash(a) == gc_test_si_state_hash(b));
    CHECK(gc_test_si_events(a, ea) == 1 && gc_test_si_events(b, eb) == 1 && memcmp(ea, eb, sizeof(ea)) == 0);
    for (uint32_t port = 0; port < PORTS; ++port) {
        gc_pad_output x, y;
        RUN(read_out(a, port, &x));
        RUN(read_out(b, port, &y));
        CHECK(out_equal(&x, &y));
    }
    return 0;
}
static int events_zero(const gc_machine *m) {
    uint32_t ev[5];
    CHECK(gc_test_si_events(m, ev) == 1);
    for (unsigned i = 0; i < 5u; ++i) CHECK(ev[i] == 0u);
    return 0;
}

/* A created machine has four NONE ports: a guest that reads every port after the first poll sees what an explicit NONE
 * store gives, a no-response outcome on each port and no rumble record. */
static int life_create_none(void) {
    const struct row *arm = find_row("arm_nominal");
    struct prog p;
    struct run r;
    uint32_t t[9], u[9], ev[5], ew[5];
    const struct api_pad *none[4] = { NULL, NULL, NULL, NULL };
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_SISR);
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end = p.index;
    p_finish(&p);
    r.m = NULL; r.retired = 0;
    CHECK(build(p.w, p.n, &r.m)); /* no store call at all */
    RUN(expect_zero(r.m));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 9, t));
    CHECK(gc_test_si_events(r.m, ev) == 1);
    RUN(expect_zero(r.m));
    gc_destroy(r.m);
    RUN(guest_pairs(none, u, ew));
    CHECK(memcmp(t, u, sizeof(t)) == 0 && memcmp(ev, ew, sizeof(ev)) == 0);
    CHECK(ev[0] == PORTS && ev[3] == 0u); /* four no-response outcomes, nothing delivered */
    return 0;
}

/* A reset and a successful gc_load_homebrew keep the four host pads and clear INBUF, SISR, the lock, the poll latch and
 * the rumble records: the state hash equals that of a fresh machine given the same pads, the guest reads the cleared
 * registers, and the same program then runs to the same words and records. */
static int life_reset_or_load(int use_load) {
    struct prog p;
    struct run a, b;
    uint32_t ta[LIFE_SLOTS], tb[LIFE_SLOTS], t0[3];
    RUN(life_prog(&p));
    RUN(life_start(&p, &a));
    RUN(life_start(&p, &b));
    const uint64_t fresh = gc_test_si_state_hash(b.m);
    CHECK(fresh != 0 && gc_test_si_state_hash(a.m) == fresh);
    RUN(run_to(&a, LIFE_RUN_END));
    RUN(read_trace(a.m, LIFE_SLOTS, ta));
    /* Before the reset the registers held data: the delivered words, a lock, a rumble record, an SISR bit. */
    CHECK(ta[0] == LIFE_SISR && ta[1] == LIFE_INBUFH);
    CHECK(ta[3] == pad_words[0][0] && ta[4] != LIFE_SISR && ta[5] == alt_words[0] && ta[6] == alt_words[1]);
    RUN(expect_trip(a.m, 0, &trip_p1[0]));
    CHECK(gc_test_si_state_hash(a.m) != fresh);
    RUN(set_api(a.m, 2, &pad_alt2));
    RUN(set_api(b.m, 2, &pad_alt2));
    if (use_load) {
        const size_t size = dol_image(p.w, p.n, image_bytes);
        CHECK(gc_load_homebrew(a.m, GC_CONTENT_DOL, image_bytes, size) == GC_OK);
    } else {
        CHECK(gc_reset(a.m) == GC_OK);
    }
    a.retired = 0;
    CHECK(gc_test_si_state_hash(a.m) == gc_test_si_state_hash(b.m));
    RUN(expect_zero(a.m));
    RUN(events_zero(a.m));
    RUN(same_si(a.m, b.m));
    /* The guest reads the cleared registers, not the old data. */
    RUN(run_to(&a, 12u));
    RUN(run_to(&b, 12u));
    RUN(read_trace(a.m, 3, t0));
    CHECK(t0[0] == LIFE_SISR && t0[1] == LIFE_INBUFH);
    RUN(read_trace(b.m, 3, ta));
    CHECK(memcmp(t0, ta, sizeof(t0)) == 0);
    /* Same program, same pads: same words, same records, same hash. The pads survived (port 1 holds its replacement, so
     * the delivered pair is the replacement's). */
    RUN(run_to(&a, LIFE_RUN_END));
    RUN(run_to(&b, LIFE_RUN_END));
    RUN(read_trace(a.m, LIFE_SLOTS, ta));
    RUN(read_trace(b.m, LIFE_SLOTS, tb));
    CHECK(memcmp(ta, tb, sizeof(ta)) == 0);
    CHECK(ta[3] == pad_words[0][0] && ta[5] == alt_words[0] && ta[6] == alt_words[1]);
    RUN(expect_trip(a.m, 0, &trip_p1[0]));
    RUN(same_si(a.m, b.m));
    gc_destroy(a.m);
    gc_destroy(b.m);
    return 0;
}

/* A load of a different program keeps the pads too: the SI state is that of a fresh machine with the same pads. */
static int life_load_other_program(void) {
    static const uint32_t idle[2] = { B_SELF, B_SELF };
    struct prog p;
    struct run a;
    gc_machine *fresh = NULL;
    RUN(life_prog(&p));
    RUN(life_start(&p, &a));
    RUN(run_to(&a, LIFE_RUN_END));
    CHECK(build(idle, 2, &fresh));
    RUN(life_stores(fresh));
    RUN(set_api(a.m, 3, &pad_alt2));
    RUN(set_api(fresh, 3, &pad_alt2));
    const size_t size = dol_image(idle, 2, image_bytes);
    CHECK(gc_load_homebrew(a.m, GC_CONTENT_DOL, image_bytes, size) == GC_OK);
    RUN(same_si(a.m, fresh));
    RUN(expect_zero(a.m));
    gc_destroy(a.m);
    gc_destroy(fresh);
    return 0;
}

/* A reset in the middle of a field drops the poll that was pending: the beam restarts at field 0, no poll happens
 * before the re-armed field 1 instant, and from there the schedule is a fresh machine's. */
static int life_reset_midfield(void) {
    struct prog p;
    struct run a, b;
    uint64_t n;
    RUN(life_prog(&p));
    RUN(life_start(&p, &a));
    RUN(life_start(&p, &b));
    RUN(run_to(&a, NOM_P1_R + 1000u)); /* after the first poll of field 1, before the second */
    RUN(instants(a.m, &n));
    CHECK(n == PORTS);
    CHECK(gc_reset(a.m) == GC_OK);
    a.retired = 0;
    RUN(instants(a.m, &n));
    CHECK(n == 0u);
    RUN(run_to(&a, NOM_FIELD1 / 3u));
    RUN(run_to(&b, NOM_FIELD1 / 3u));
    RUN(instants(a.m, &n));
    CHECK(n == NOM_F0_POLLS); /* no poll in the new field 0, whatever the old schedule held */
    RUN(same_si(a.m, b.m));
    RUN(probe_poll(&a, NOM_P1_TICK, PORTS, 1));
    RUN(probe_poll(&b, NOM_P1_TICK, PORTS, 1));
    RUN(same_si(a.m, b.m));
    RUN(probe_poll(&a, NOM_P2_TICK, PORTS, 0)); /* the guest's own reads change the lock and SISR between the polls */
    RUN(probe_poll(&b, NOM_P2_TICK, PORTS, 0));
    RUN(same_si(a.m, b.m));
    gc_destroy(a.m);
    gc_destroy(b.m);
    return 0;
}

/* Failed loads and gc_load on this profile change nothing: the SI state, the guest time, registers and RAM stay, and the
 * program keeps running exactly like an untouched twin. */
static int life_failed_ops(void) {
    struct prog p;
    struct run a, b;
    struct snap s0, s1;
    uint8_t good[256 + 4 * MAX_IMAGE_WORDS], junk[8] = { 0 };
    RUN(life_prog(&p));
    RUN(life_start(&p, &a));
    RUN(life_start(&p, &b));
    RUN(run_to(&a, NOM_P1_R + 50u));
    RUN(run_to(&b, NOM_P1_R + 50u));
    const size_t size = dol_image(p.w, p.n, good);
    RUN(take(a.m, &s0));
    CHECK(gc_load_homebrew(a.m, GC_CONTENT_DOL, NULL, size) == GC_INVALID_ARGUMENT);
    CHECK(gc_load_homebrew(NULL, GC_CONTENT_DOL, good, size) == GC_INVALID_ARGUMENT);
    CHECK(gc_load_homebrew(a.m, GC_CONTENT_DOL, junk, sizeof(junk)) == GC_MALFORMED_CONTENT);
    CHECK(gc_load_homebrew(a.m, GC_CONTENT_DOL, good, 0) == GC_MALFORMED_CONTENT);
    CHECK(gc_load_homebrew(a.m, GC_CONTENT_DOL, good, (size_t)GC_MAX_CONTENT_SIZE + 1u) == GC_MALFORMED_CONTENT); /* oversize */
    CHECK(gc_load_homebrew(a.m, GC_CONTENT_ELF, good, size) == GC_MALFORMED_CONTENT); /* wrong format */
    CHECK(gc_load_homebrew(a.m, (gc_content_format)7, good, size) == GC_UNSUPPORTED_CONTENT);
    CHECK(gc_load(a.m, (const uint8_t *)p.w, 8u) == GC_UNSUPPORTED_CONTENT); /* gc_load is synthetic-only */
    CHECK(gc_load(a.m, NULL, 8u) == GC_INVALID_ARGUMENT);
    RUN(take(a.m, &s1));
    CHECK(same_snap(&s0, &s1));
    RUN(same_si(a.m, b.m));
    RUN(run_to(&a, LIFE_RUN_END + 400u));
    RUN(run_to(&b, LIFE_RUN_END + 400u));
    RUN(take(a.m, &s0));
    RUN(take(b.m, &s1));
    CHECK(same_snap(&s0, &s1));
    RUN(same_si(a.m, b.m));
    gc_destroy(a.m);
    gc_destroy(b.m);
    return 0;
}

/* Two machines share nothing: stores, runs and a reset of one leave the other's state, words and records where they
 * were. */
static int life_two_machines(void) {
    static const unsigned rot[4] = { 2, 3, 0, 1 };
    const struct row *arm = find_row("arm_nominal");
    struct run x, y;
    struct prog p;
    uint32_t t[9], u[9];
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_SISR);
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end = p.index;
    RUN(start_prog(&p, &x));
    y.m = NULL; y.retired = 0;
    CHECK(build(p.w, p.n, &y.m));
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_api(y.m, port, &pads[rot[port]]));
    CHECK(gc_test_si_state_hash(x.m) != gc_test_si_state_hash(y.m));
    RUN(run_to(&x, NOM_P1_R + 2u));
    const uint64_t hy = gc_test_si_state_hash(y.m);
    gc_pad_output oy[4], oz[4];
    for (uint32_t port = 0; port < PORTS; ++port) RUN(read_out(y.m, port, &oy[port]));
    CHECK(gc_reset(x.m) == GC_OK); x.retired = 0;
    RUN(set_none(x.m, 0));
    RUN(set_api(x.m, 1, &pad_alt));
    CHECK(gc_test_si_state_hash(y.m) == hy);
    for (uint32_t port = 0; port < PORTS; ++port) { RUN(read_out(y.m, port, &oz[port])); CHECK(out_equal(&oy[port], &oz[port])); }
    RUN(run_to(&y, end));
    RUN(read_trace(y.m, 9, u));
    CHECK(u[0] == SISR_RDST_ALL);
    for (unsigned port = 0; port < PORTS; ++port) {
        CHECK(u[1 + 2 * port] == pad_words[rot[port]][0] && u[2 + 2 * port] == pad_words[rot[port]][1]);
    }
    RUN(run_to(&x, end));
    RUN(read_trace(x.m, 9, t));
    CHECK((t[1] & UINT32_C(0xC0000000)) == UINT32_C(0xC0000000) && t[2] == 0u); /* port 0 was stored NONE: no responder */
    CHECK(t[3] == alt_words[0] && t[4] == alt_words[1]);
    gc_destroy(x.m);
    gc_destroy(y.m);
    return 0;
}

static int pad_lifecycle(void) {
    RUN(life_create_none());
    RUN(life_reset_or_load(0));
    RUN(life_reset_or_load(1));
    RUN(life_load_other_program());
    RUN(life_reset_midfield());
    RUN(life_failed_ops());
    RUN(life_two_machines());
    return 0;
}

/* ---- pad_alloc_counts ---- */

/* The pad API and the poll schedule allocate nothing after create: create makes the same four attempts as Phase 16 and
 * leaves the same outstanding count as the video profile, and every set, read, advance across a poll, reset and refusal
 * leaves both counts where they were. A failure at each of the four attempts leaves no machine and nothing outstanding. */
static int pad_alloc_counts(void) {
    const struct row *arm = find_row("arm_nominal");
    gc_machine *m = NULL, *vi = NULL;
    uint32_t ev[5];
    CHECK(arm != NULL);
    const size_t base = gc_test_alloc_outstanding();
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(build_profile(arm->words, arm->count, GC_PROFILE_HOMEBREW_VI, &vi));
    CHECK(gc_test_alloc_attempts() == 4u);
    const size_t outstanding_vi = gc_test_alloc_outstanding();
    gc_destroy(vi);
    CHECK(gc_test_alloc_outstanding() == base);
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(build(arm->words, arm->count, &m));
    CHECK(gc_test_alloc_attempts() == 4u); /* the same four attempts as homebrew-vi-1 */
    const size_t outstanding = gc_test_alloc_outstanding();
    CHECK(outstanding == outstanding_vi);
    for (unsigned port = 0; port < PORTS; ++port) RUN(set_api(m, port, &pads[port]));
    RUN(set_none(m, 2));
    RUN(set_api(m, 2, &pad_alt));
    gc_pad_output o;
    for (uint32_t port = 0; port < PORTS; ++port) RUN(read_out(m, port, &o));
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding);
    struct run r = { m, 0 };
    RUN(run_to(&r, NOM_FIELD1 / 3u));
    RUN(probe_poll(&r, NOM_P1_TICK, PORTS, 1)); /* the advance crosses a poll */
    RUN(set_api(m, 0, &pad_alt2));
    RUN(probe_poll(&r, NOM_P2_TICK, PORTS, 1));
    CHECK(gc_test_si_events(m, ev) == 1 && ev[3] == 2u * PORTS);
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding);
    /* Every refusal: set and read with a bad struct, port, field and a NULL argument. */
    gc_pad_port bad = port_of(&pad_alt);
    bad.struct_size = 23u;
    CHECK(gc_set_pad_port(m, 0, &bad) == GC_INVALID_ARGUMENT);
    bad = port_of(&pad_alt); bad.device = 2u;
    CHECK(gc_set_pad_port(m, 0, &bad) == GC_INVALID_ARGUMENT);
    bad = port_of(&pad_alt);
    CHECK(gc_set_pad_port(m, 4, &bad) == GC_INVALID_ARGUMENT);
    CHECK(gc_set_pad_port(m, 0, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_set_pad_port(NULL, 0, &bad) == GC_INVALID_ARGUMENT);
    memset(&o, 0, sizeof(o));
    CHECK(gc_read_pad_output(m, 0, &o) == GC_INVALID_ARGUMENT); /* struct_size 0 */
    o.struct_size = (uint32_t)sizeof(o);
    CHECK(gc_read_pad_output(m, 4, &o) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_pad_output(m, 0, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_pad_output(NULL, 0, &o) == GC_INVALID_ARGUMENT);
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding);
    CHECK(gc_reset(m) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding);
    r.retired = 0;
    RUN(run_to(&r, NOM_FIELD1 / 3u + 10u));
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding);
    gc_destroy(m);
    CHECK(gc_test_alloc_outstanding() == base);
    /* A failure at each of the four attempts leaves no output and nothing outstanding. */
    for (unsigned at = 1; at <= 4u; ++at) {
        m = NULL;
        CHECK(gc_test_alloc_fail_at(at) == 1);
        CHECK(!build(arm->words, arm->count, &m) && m == NULL);
        CHECK(gc_test_alloc_outstanding() == base);
    }
    CHECK(gc_test_alloc_fail_at(0) == 1);
    return 0;
}

/* ---- poll_split_invariance ---- */

/* Split invariance: what a guest and a host can observe depends on guest ticks and on the ticks of the host's sets, never
 * on how the host cut its advance calls. Two scenarios, each a literal schedule of host sets (a tick, a port and a pad or
 * NONE; sets on both sides of a poll tick, exactly at one and one instruction before and after one): a, the nominal
 * timing over three polled fields (two polls per field), and b, the half-line width reprogrammed to 342 in field 0, a
 * field of 27 half-lines and a short field of 15 in turn (one poll in each odd field). Four partitions: every call 1
 * instruction, 17, 4096, and the seeded draws 1 + d % 4096, each trimmed to the next set instruction index, so every
 * partition contains the set ticks and a call is cut exactly where a set is applied. Set ticks are built from oracle tick
 * literals and the oracle's field geometry (27 and 15 half-lines of the reprogrammed width); the calls, the end state
 * and a digest of every poll checkpoint pin the schedule to the oracle. */
#define SPLIT_SEED UINT32_C(0x2F6B1D93) /* ref:pad_split_seed */
#define SPLIT_DRAWS ((unsigned)64 /* ref:pad_partition_draws */)
#define PARTITION_DIGEST UINT64_C(0xD3E0ED8267A87FFB) /* ref:pad_partition_digest */
#define FNV_BASIS UINT64_C(0xcbf29ce484222325)
#define FNV_PRIME UINT64_C(0x00000100000001b3)

static uint64_t fnv_u32(uint64_t h, uint32_t v) {
    for (unsigned i = 0; i < 4u; ++i) h = (h ^ (uint8_t)(v >> (8u * i))) * FNV_PRIME;
    return h;
}
static uint32_t xorshift32(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return *s = x;
}

struct sset { uint64_t tick; unsigned port; const struct api_pad *pad; }; /* a NULL pad is a NONE store */
struct split_port { uint32_t h, l, level, generation; uint64_t tick; };
struct split_tags {
    uint64_t end, polls, cuts, digest, calls[4]; /* calls: budget 1, 17, 4096 and the seeded partition */
    struct split_port port[4];
    uint32_t sisr, ev[5];
};
static const struct split_tags split_a_tags = {
    10810800 /* ref:split_a_end_retired */, 6 /* ref:split_a_polls */, 6 /* ref:split_a_cuts */,
    UINT64_C(0x3C48F36CC2514FF1) /* ref:split_a_checkpoint_digest */,
    { 10810800 /* ref:split_a_calls_b1 */, 635934 /* ref:split_a_calls_b17 */, 2643 /* ref:split_a_calls_b4096 */, 5317 /* ref:split_a_calls_seeded */ },
    {
        { UINT32_C(0x01811020) /* ref:split_a_p0_inbufh */, UINT32_C(0x30405060) /* ref:split_a_p0_inbufl */, 1 /* ref:split_a_p0_level */, 1 /* ref:split_a_p0_generation */, 8339760 /* ref:split_a_p0_change_tick */ },
        { UINT32_C(0x02807987) /* ref:split_a_p1_inbufh */, UINT32_C(0x7789C864) /* ref:split_a_p1_inbufl */, 2 /* ref:split_a_p1_level */, 1 /* ref:split_a_p1_generation */, 8339760 /* ref:split_a_p1_change_tick */ },
        { UINT32_C(0x1080AA55) /* ref:split_a_p2_inbufh */, UINT32_C(0xAC532E2F) /* ref:split_a_p2_inbufl */, 0 /* ref:split_a_p2_level */, 0 /* ref:split_a_p2_generation */, 0 /* ref:split_a_p2_change_tick */ },
        { UINT32_C(0xCAA801FE) /* ref:split_a_p3_inbufh */, UINT32_C(0x02FD03FC) /* ref:split_a_p3_inbufl */, 0 /* ref:split_a_p3_level */, 0 /* ref:split_a_p3_generation */, 0 /* ref:split_a_p3_change_tick */ },
    },
    UINT32_C(0x20202028) /* ref:split_a_sisr */,
    { 1 /* ref:split_a_ev_norep */, 0 /* ref:split_a_ev_unrun */, 0 /* ref:split_a_ev_locks */, 23 /* ref:split_a_ev_rdst */, 0 /* ref:split_a_ev_tstart */ }, /* no-response, refusals, lock skips, delivered, TSTART */
};
static const struct split_tags split_b_tags = {
    3158244 /* ref:split_b_end_retired */, 3 /* ref:split_b_polls */, 5 /* ref:split_b_cuts */,
    UINT64_C(0x6D0740D6AB7E8E7A) /* ref:split_b_checkpoint_digest */,
    { 3158244 /* ref:split_b_calls_b1 */, 185782 /* ref:split_b_calls_b17 */, 775 /* ref:split_b_calls_b4096 */, 1606 /* ref:split_b_calls_seeded */ },
    {
        { UINT32_C(0xD080AA55) /* ref:split_b_p0_inbufh */, UINT32_C(0xAC532E2F) /* ref:split_b_p0_inbufl */, 0 /* ref:split_b_p0_level */, 2 /* ref:split_b_p0_generation */, 9326985 /* ref:split_b_p0_change_tick */ },
        { UINT32_C(0x02807987) /* ref:split_b_p1_inbufh */, UINT32_C(0x7789C864) /* ref:split_b_p1_inbufl */, 2 /* ref:split_b_p1_level */, 1 /* ref:split_b_p1_generation */, 8292780 /* ref:split_b_p1_change_tick */ },
        { UINT32_C(0x1080AA55) /* ref:split_b_p2_inbufh */, UINT32_C(0xAC532E2F) /* ref:split_b_p2_inbufl */, 0 /* ref:split_b_p2_level */, 0 /* ref:split_b_p2_generation */, 0 /* ref:split_b_p2_change_tick */ },
        { UINT32_C(0x02807987) /* ref:split_b_p3_inbufh */, UINT32_C(0x7789C864) /* ref:split_b_p3_inbufl */, 0 /* ref:split_b_p3_level */, 0 /* ref:split_b_p3_generation */, 0 /* ref:split_b_p3_change_tick */ },
    },
    UINT32_C(0x28202020) /* ref:split_b_sisr */,
    { 1 /* ref:split_b_ev_norep */, 0 /* ref:split_b_ev_unrun */, 0 /* ref:split_b_ev_locks */, 11 /* ref:split_b_ev_rdst */, 0 /* ref:split_b_ev_tstart */ }, /* no-response, refusals, lock skips, delivered, TSTART */
};

/* The two schedules, built once from the oracle's tick literals. */
#define SPLIT_NSETS_A 10u
#define SPLIT_NSETS_B 9u
static struct sset sets_a[SPLIT_NSETS_A], sets_b[SPLIT_NSETS_B];
static uint64_t polls_a[6], polls_b[3], end_a, end_b; /* poll ticks and end ticks */
static void split_setup(void) {
    const uint64_t f = NOM_FIELD_TICKS;
    for (unsigned port = 0; port < PORTS; ++port) {
        sets_a[port] = (struct sset){ 0, port, &pads[port] };
        sets_b[port] = (struct sset){ 0, port, &pads[port] };
    }
    /* Scenario a: nominal timing, fields 1 to 3. The polls of field 3 are those of field 1 two fields later. */
    polls_a[0] = NOM_P1_TICK; polls_a[1] = NOM_P2_TICK; polls_a[2] = NOM_F2P1_TICK; polls_a[3] = NOM_F2P2_TICK;
    polls_a[4] = NOM_P1_TICK + 2u * f; polls_a[5] = NOM_P2_TICK + 2u * f;
    end_a = 4u * f;
    sets_a[4] = (struct sset){ polls_a[0] - 3u, 0, &pad_alt };         /* one instruction before the first poll */
    sets_a[5] = (struct sset){ polls_a[1], 0, &pads[0] };              /* exactly at the second poll: seen by the next */
    sets_a[6] = (struct sset){ polls_a[2] + 3u, 1, &pad_alt2 };        /* one instruction after */
    sets_a[7] = (struct sset){ polls_a[3] - 3u, 2, &pad_alt };
    sets_a[8] = (struct sset){ polls_a[4], 3, NULL };                  /* NONE exactly at a poll */
    sets_a[9] = (struct sset){ polls_a[5] + 300u, 3, &pads[3] };       /* a store well after a poll */
    /* Scenario b: the width 342 from field 1; field 1 has 27 half-lines, field 2 has 15, and so on in turn. */
    const uint64_t long_hl = short_cases[0].f1_halflines, short_hl = short_cases[0].halflines;
    const uint64_t f2 = REP_FIELD1 + long_hl * TPH_342, f3 = f2 + short_hl * TPH_342, f4 = f3 + long_hl * TPH_342;
    const uint64_t f5 = f4 + short_hl * TPH_342, f6 = f5 + long_hl * TPH_342;
    polls_b[0] = REP_P1_TICK; polls_b[1] = f3 + FIRST_TICKS_342; polls_b[2] = f5 + FIRST_TICKS_342;
    end_b = f6;
    sets_b[4] = (struct sset){ polls_b[0] - 3u, 0, &pad_alt };
    sets_b[5] = (struct sset){ f2 + 3000u, 3, &pad_alt2 };             /* inside the short field, no poll near */
    sets_b[6] = (struct sset){ polls_b[1], 1, &pad_alt2 };
    sets_b[7] = (struct sset){ polls_b[1] + 3u, 2, &pad_alt };
    sets_b[8] = (struct sset){ polls_b[2] - 3u, 0, NULL };
}

/* A scenario's description. */
struct scen {
    const char *row;
    const struct sset *sets;
    unsigned nsets, npolls;
    const uint64_t *polls;
    uint64_t end_ticks;
    const struct split_tags *tags;
};

/* The partition driver. Calls retire min(draw, next cut - retired) instructions; the sets of a cut are applied when
 * the call that ends at it returns, after the observation of that cut. Cuts are the instruction indices of the sets. */
enum { POLICY_1, POLICY_17, POLICY_4096, POLICY_SEEDED, POLICY_COUNT };
struct drv {
    gc_machine *m;
    const struct sset *sets;
    unsigned nsets, next, policy;
    uint64_t retired, calls, fold, seen_cut;
    uint32_t rng, sum;
    unsigned ninstants;
    uint64_t instant_at[8];
    uint32_t instant_delta[8];
};
static int drv_init(struct drv *d, gc_machine *m, const struct sset *sets, unsigned nsets, unsigned policy) {
    memset(d, 0, sizeof(*d));
    d->m = m; d->sets = sets; d->nsets = nsets; d->policy = policy;
    d->rng = SPLIT_SEED; d->fold = FNV_BASIS; d->seen_cut = UINT64_MAX;
    return 0;
}
static uint64_t cut_of(const struct drv *d) { return d->sets[d->next].tick / 3u; }
static uint32_t draw(struct drv *d) {
    switch (d->policy) {
    case POLICY_1: return 1u;
    case POLICY_17: return 17u;
    case POLICY_4096: return GC_MAX_BUDGET;
    default: return 1u + xorshift32(&d->rng) % GC_MAX_BUDGET;
    }
}
/* The observation at a cut: the state hash, the five counters and the four rumble records, folded into one digest. */
static int observe_cut(struct drv *d) {
    uint32_t ev[5];
    CHECK(gc_test_si_events(d->m, ev) == 1);
    d->fold = fnv_u32(fnv_u32(d->fold, (uint32_t)gc_test_si_state_hash(d->m)), (uint32_t)(gc_test_si_state_hash(d->m) >> 32));
    for (unsigned i = 0; i < 5u; ++i) d->fold = fnv_u32(d->fold, ev[i]);
    for (uint32_t port = 0; port < PORTS; ++port) {
        gc_pad_output o;
        RUN(read_out(d->m, port, &o));
        d->fold = fnv_u32(fnv_u32(fnv_u32(d->fold, o.motor), o.generation), (uint32_t)o.change_tick);
    }
    return 0;
}
static int apply_set(struct drv *d, const struct sset *s) {
    if (s->pad) return set_api(d->m, s->port, s->pad);
    return set_none(d->m, s->port);
}
/* One-instruction calls watch the poll instants: the call after which the outcome counter rose. */
static int watch_instants(struct drv *d) {
    uint32_t ev[5];
    CHECK(gc_test_si_events(d->m, ev) == 1);
    const uint32_t sum = ev[0] + ev[1] + ev[2] + ev[3];
    if (sum != d->sum) {
        CHECK(d->ninstants < COUNT(d->instant_at));
        d->instant_at[d->ninstants] = d->retired;
        d->instant_delta[d->ninstants++] = sum - d->sum;
        d->sum = sum;
    }
    return 0;
}
static int drive_to(struct drv *d, uint64_t target) {
    while (d->retired < target) {
        while (d->next < d->nsets && cut_of(d) == d->retired) {
            if (d->retired > 0 && d->seen_cut != d->retired) { RUN(observe_cut(d)); d->seen_cut = d->retired; }
            RUN(apply_set(d, &d->sets[d->next]));
            ++d->next;
        }
        uint64_t limit = target;
        if (d->next < d->nsets && cut_of(d) < limit) limit = cut_of(d);
        CHECK(limit > d->retired);
        uint64_t n = draw(d);
        if (n > limit - d->retired) n = limit - d->retired;
        gc_progress pr;
        CHECK(gc_advance(d->m, (uint32_t)n, &pr) == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
        d->retired += n;
        ++d->calls;
        if (d->policy == POLICY_1) RUN(watch_instants(d));
    }
    return 0;
}

/* The calls a partition needs, from the schedule alone: the fixed budget or the seeded draws, trimmed to the next cut. */
static uint64_t calls_needed(const struct sset *sets, unsigned nsets, uint64_t end, unsigned policy) {
    uint64_t retired = 0, calls = 0;
    uint32_t rng = SPLIT_SEED;
    unsigned i = 0;
    while (retired < end) {
        while (i < nsets && sets[i].tick / 3u <= retired) ++i;
        const uint64_t limit = (i < nsets && sets[i].tick / 3u < end) ? sets[i].tick / 3u : end;
        uint64_t n = policy == POLICY_1 ? 1u : policy == POLICY_17 ? 17u : policy == POLICY_4096 ? GC_MAX_BUDGET
                                                                                                 : 1u + xorshift32(&rng) % GC_MAX_BUDGET;
        if (n > limit - retired) n = limit - retired;
        retired += n;
        ++calls;
    }
    return calls;
}

/* What a run shows at its end. */
struct final {
    struct snap s;
    uint8_t trace[64];
    uint32_t ev[5];
    gc_pad_output out[4];
    uint64_t fold, calls;
    unsigned ninstants;
    uint64_t instant_at[8];
    uint32_t instant_delta[8];
};
static int run_split(const struct scen *sc, unsigned policy, struct final *f) {
    const struct row *row = find_row(sc->row);
    struct drv d;
    gc_machine *m = NULL;
    CHECK(row != NULL && build(row->words, row->count, &m));
    RUN(drv_init(&d, m, sc->sets, sc->nsets, policy));
    RUN(drive_to(&d, sc->end_ticks / 3u));
    memset(f, 0, sizeof(*f));
    RUN(take(m, &f->s));
    CHECK(gc_read_memory(m, TRACE_BASE, f->trace, sizeof(f->trace)) == GC_OK);
    CHECK(gc_test_si_events(m, f->ev) == 1);
    for (uint32_t port = 0; port < PORTS; ++port) RUN(read_out(m, port, &f->out[port]));
    f->fold = d.fold; f->calls = d.calls; f->ninstants = d.ninstants;
    memcpy(f->instant_at, d.instant_at, sizeof(f->instant_at));
    memcpy(f->instant_delta, d.instant_delta, sizeof(f->instant_delta));
    gc_destroy(m);
    return 0;
}

/* The checkpoint of every poll, observed on a twin of the scenario: the same schedule of sets and a guest that has the
 * row, a counted delay to just after the poll instant and then reads SISR and the four pairs. The rumble records are read
 * at the poll instant itself, before any set of that tick. 21 words per poll in the oracle's layout: per port INBUFH,
 * INBUFL, level, generation and change tick (low 32 bits), then SISR. */
static int checkpoint_words(const struct scen *sc, unsigned poll, uint32_t w[21]) {
    const struct row *row = find_row(sc->row);
    struct prog p;
    struct drv d;
    uint32_t t[9];
    gc_pad_output o[4];
    CHECK(row != NULL);
    const uint64_t at = sc->polls[poll] / 3u;
    p_from_row(&p, row, row->count - 1u, 0);
    RUN(p_until(&p, at + 4u));
    p_read(&p, OFF_SISR);
    for (unsigned port = 0; port < PORTS; ++port) { p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); }
    const uint64_t end = p.index;
    p_finish(&p);
    gc_machine *m = NULL;
    CHECK(build(p.w, p.n, &m));
    RUN(drv_init(&d, m, sc->sets, sc->nsets, POLICY_SEEDED));
    RUN(drive_to(&d, at));
    for (uint32_t port = 0; port < PORTS; ++port) RUN(read_out(m, port, &o[port]));
    RUN(drive_to(&d, end + 1u));
    RUN(read_trace(m, 9, t));
    for (unsigned port = 0; port < PORTS; ++port) {
        w[5 * port] = t[1 + 2 * port]; w[5 * port + 1] = t[2 + 2 * port];
        w[5 * port + 2] = o[port].motor; w[5 * port + 3] = o[port].generation; w[5 * port + 4] = (uint32_t)o[port].change_tick;
    }
    w[20] = t[0];
    gc_destroy(m);
    return 0;
}

static int same_final(const struct final *a, const struct final *b) {
    CHECK(same_snap(&a->s, &b->s));
    CHECK(memcmp(a->trace, b->trace, sizeof(a->trace)) == 0);
    CHECK(memcmp(a->ev, b->ev, sizeof(a->ev)) == 0);
    for (unsigned port = 0; port < PORTS; ++port) CHECK(out_equal(&a->out[port], &b->out[port]));
    CHECK(a->fold == b->fold);
    return 0;
}

static int split_scenario(const struct scen *sc) {
    const struct split_tags *g = sc->tags;
    struct final f[POLICY_COUNT];
    uint32_t cp[6][21];
    uint64_t digest = FNV_BASIS;
    CHECK(sc->npolls == g->polls && sc->npolls <= COUNT(cp));
    CHECK(sc->end_ticks == 3u * g->end);
    /* The schedule is the oracle's: its set instruction indices, as many cuts as the oracle counts, and its call counts. */
    unsigned cuts = 0;
    uint64_t last = 0;
    for (unsigned i = 0; i < sc->nsets; ++i) {
        CHECK(sc->sets[i].tick % 3u == 0 && sc->sets[i].tick >= last);
        if (sc->sets[i].tick / 3u > 0 && sc->sets[i].tick / 3u < g->end && sc->sets[i].tick != last) ++cuts;
        last = sc->sets[i].tick;
    }
    CHECK(cuts == g->cuts);
    for (unsigned k = 0; k < POLICY_COUNT; ++k) CHECK(calls_needed(sc->sets, sc->nsets, g->end, k) == g->calls[k]);
    /* Every partition: the same cut observations, the same end state, equal to the oracle where it has a literal. */
    for (unsigned k = 0; k < POLICY_COUNT; ++k) {
        RUN(run_split(sc, k, &f[k]));
        CHECK(f[k].calls == g->calls[k]);
        RUN(same_final(&f[0], &f[k]));
    }
    CHECK(f[0].s.ticks == sc->end_ticks);
    for (unsigned i = 0; i < 5u; ++i) CHECK(f[0].ev[i] == g->ev[i]);
    CHECK(f[0].ev[0] + f[0].ev[1] + f[0].ev[2] + f[0].ev[3] == g->polls * PORTS);
    for (unsigned port = 0; port < PORTS; ++port) {
        CHECK(f[0].out[port].motor == g->port[port].level && f[0].out[port].generation == g->port[port].generation);
        CHECK(f[0].out[port].change_tick == g->port[port].tick);
    }
    /* One-instruction calls see each poll instant at the instruction the oracle places it. */
    CHECK(f[0].ninstants == g->polls);
    for (unsigned i = 0; i < sc->npolls; ++i) CHECK(f[0].instant_at[i] == sc->polls[i] / 3u && f[0].instant_delta[i] == PORTS);
    /* The words at every poll instant, and the digest over all of them. */
    for (unsigned i = 0; i < sc->npolls; ++i) {
        RUN(checkpoint_words(sc, i, cp[i]));
        for (unsigned j = 0; j < 21u; ++j) digest = fnv_u32(digest, cp[i][j]);
    }
    CHECK(digest == g->digest);
    /* The last poll is the last change of the registers: the final words are the last checkpoint's. */
    const uint32_t *lastw = cp[sc->npolls - 1u];
    for (unsigned port = 0; port < PORTS; ++port) CHECK(lastw[5 * port] == g->port[port].h && lastw[5 * port + 1] == g->port[port].l);
    CHECK(lastw[20] == g->sisr);
    return 0;
}

static int poll_split_invariance(void) {
    uint32_t s = SPLIT_SEED;
    uint64_t h = FNV_BASIS;
    split_setup();
    /* The seeded partition itself: 64 draws, their digest. */
    for (unsigned i = 0; i < SPLIT_DRAWS; ++i) h = fnv_u32(h, 1u + xorshift32(&s) % GC_MAX_BUDGET);
    CHECK(h == PARTITION_DIGEST);
    const struct scen a = { "arm_nominal", sets_a, SPLIT_NSETS_A, 6, polls_a, end_a, &split_a_tags };
    const struct scen b = { "arm_split_b", sets_b, SPLIT_NSETS_B, 3, polls_b, end_b, &split_b_tags };
    RUN(split_scenario(&a));
    RUN(split_scenario(&b));
    return 0;
}

/* ---- poll_wrong_split ---- */

/* The wrong split of the control. The set that the first poll must see is made one instruction before the poll tick by a
 * right call split. A host that lets one call run through the poll tick and applies the set afterwards (tick 8339760, the
 * poll's own tick) makes the poll sample the old store: the oracle has both results and they differ. */
#define WS_EXPECTED_H UINT32_C(0x1080AA55) /* ref:wrong_split_expected_inbufh */
#define WS_EXPECTED_L UINT32_C(0xAC532E2F) /* ref:wrong_split_expected_inbufl */
#define WS_SHIFTED_H UINT32_C(0x01811020) /* ref:wrong_split_shifted_inbufh */
#define WS_SHIFTED_L UINT32_C(0x30405060) /* ref:wrong_split_shifted_inbufl */
#define WS_EXPECTED_SET_TICK ((uint64_t)8339757 /* ref:wrong_split_expected_set_tick */)
#define WS_SHIFTED_SET_TICK ((uint64_t)8339760 /* ref:wrong_split_shifted_set_tick */)
#define WS_POLL_TICK ((uint64_t)8339760 /* ref:wrong_split_poll_tick */)

/* The first poll of the nominal guest with a replacement set for port 0 at the given tick (after the call that ends at
 * it); the two words the guest then reads from port 0. */
static int ws_words(uint64_t set_tick, uint32_t t[2]) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    CHECK(arm != NULL && set_tick % 3u == 0);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, set_tick / 3u));
    RUN(set_api(r.m, 0, &pad_alt));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 2, t));
    gc_destroy(r.m);
    return 0;
}

static int poll_wrong_split(void) {
    uint32_t right[2], wrong[2];
    CHECK(WS_EXPECTED_SET_TICK + 3u == WS_POLL_TICK && WS_SHIFTED_SET_TICK == WS_POLL_TICK && WS_POLL_TICK == NOM_P1_TICK);
    CHECK(WS_EXPECTED_H != WS_SHIFTED_H && WS_EXPECTED_L != WS_SHIFTED_L);
    RUN(ws_words(WS_EXPECTED_SET_TICK, right));
    CHECK(right[0] == WS_EXPECTED_H && right[1] == WS_EXPECTED_L);
    CHECK(right[0] == alt_words[0] && right[1] == alt_words[1]); /* the replacement pad's words */
    RUN(ws_words(WS_SHIFTED_SET_TICK, wrong));
    CHECK(wrong[0] == WS_SHIFTED_H && wrong[1] == WS_SHIFTED_L);
    CHECK(wrong[0] == pad_words[0][0] && wrong[1] == pad_words[0][1]); /* the old store's words */
    CHECK(wrong[0] != right[0] && wrong[1] != right[1]);
    return 0;
}

/* The failing controls. Each runs a wrong expectation and must fail with exit status 42, an empty stdout and the marker
 * on stderr; a harness that reported success here would prove nothing. --wrong-split runs the wrong call split and
 * expects the right split's word; --wrong-result expects the first poll's word for port 0 plus one. */
static int wrong_split_control(void) {
    uint32_t t[2];
    active = "wrong_split";
    RUN(ws_words(WS_SHIFTED_SET_TICK, t));
    ++checks;
    if (t[0] != WS_EXPECTED_H) {
        fprintf(stderr, "EXPECTED_PAD_WRONG_SPLIT observed=0x%08x expected=0x%08x\n", (unsigned)t[0], (unsigned)WS_EXPECTED_H);
        return 42;
    }
    return 0;
}
static int wrong_result_control(void) {
    const struct row *arm = find_row("arm_nominal");
    struct run r;
    struct prog p;
    uint32_t t[1];
    active = "wrong_result";
    CHECK(arm != NULL);
    p_from_row(&p, arm, arm->count - 1u, 0);
    RUN(p_until(&p, NOM_P1_R + 4u));
    p_read(&p, OFF_INBUFH(0));
    const uint64_t end = p.index;
    RUN(start_prog(&p, &r));
    RUN(run_to(&r, end));
    RUN(read_trace(r.m, 1, t));
    gc_destroy(r.m);
    ++checks;
    if (t[0] != pad_words[0][0] + 1u) {
        fprintf(stderr, "EXPECTED_PAD_WRONG_RESULT observed=0x%08x expected=0x%08x\n", (unsigned)t[0], (unsigned)(pad_words[0][0] + 1u));
        return 42;
    }
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"pad_set_contract", pad_set_contract},
        {"pad_set_refusals", pad_set_refusals},
        {"pad_port_isolation", pad_port_isolation},
        {"pad_output_motor", pad_output_motor},
        {"pad_output_refusals", pad_output_refusals},
        {"pad_lifecycle", pad_lifecycle},
        {"pad_alloc_counts", pad_alloc_counts},
        {"poll_split_invariance", poll_split_invariance},
        {"poll_wrong_split", poll_wrong_split},
        {"poll_schedule_nominal", poll_schedule_nominal},
        {"poll_schedule_reprogrammed", poll_schedule_reprogrammed},
        {"poll_short_field_clamp", poll_short_field_clamp},
        {"poll_sampling_rule", poll_sampling_rule},
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result_control();
    if (argc == 2 && strcmp(argv[1], "--wrong-split") == 0) return wrong_split_control();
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
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
