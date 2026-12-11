#include "gamecubicle/gamecubicle.h"
#include "gx_fixture_generated.h"
#include "gx.h"
#include "test_alloc.h"
#include "test_ai.h"
#include "test_si.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GX_XFB_ADDRESS UINT32_C(0x80011000)
#define GX_MAILBOX_ADDRESS UINT32_C(0x80011500)
#define GX_MODEL_TICK_STEP UINT64_C(3)
#define GX_BOOT_COPY_RETIRED_BOUND 874u

static int fail(const char *stage) {
    fprintf(stderr, "GAME_GX_ASSERT %s\n", stage);
    return 0;
}

static int create_game(gc_profile_id profile, gc_machine **out) {
    const gc_create_options options = {
        .struct_size = sizeof(options), .profile = profile, .format = GC_CONTENT_DOL
    };
    return gc_create_homebrew_ex(&options, game_gx_dol, sizeof(game_gx_dol), out) == GC_OK;
}

static int advance_to(gc_machine *machine, uint64_t target, uint32_t partition) {
    gc_guest_time now = {.struct_size = sizeof(now)};
    if (gc_read_guest_time(machine, &now) != GC_OK || now.ticks > target ||
        (target - now.ticks) % GX_MODEL_TICK_STEP)
        return fail("advance target");
    uint64_t remaining = (target - now.ticks) / GX_MODEL_TICK_STEP;
    while (remaining) {
        const uint32_t requested = remaining < partition ? (uint32_t)remaining : partition;
        gc_progress step = {0};
        if (gc_advance(machine, requested, &step) != GC_OK)
            return fail("advance rejected");
        if (step.stop != GC_BUDGET_EXHAUSTED || step.retired != requested) {
            fprintf(stderr, "GAME_GX_GUEST_STOP %u address=%08" PRIx32 " word=%08" PRIx32 "\n",
                    (unsigned)step.stop, step.pc, step.instruction);
            return 0;
        }
        remaining -= step.retired;
    }
    if (gc_read_guest_time(machine, &now) != GC_OK || now.ticks != target)
        return fail("advance exact tick");
    return 1;
}

static int matches_ram(gc_machine *machine, uint32_t address, const unsigned char *expected,
                       size_t length) {
    unsigned char bytes[768];
    return length <= sizeof(bytes) && gc_read_memory(machine, address, bytes, length) == GC_OK &&
           memcmp(bytes, expected, length) == 0;
}

static int matches_field(gc_machine *machine, const struct game_gx_render *expected) {
    unsigned char pixels[768];
    gc_video_info info = {.struct_size = sizeof(info)};
    const struct game_gx_field *field = &expected->field;
    return gc_read_video(machine, &info, pixels, sizeof(pixels)) == GC_OK &&
           info.latch_tick == field->latch_tick && info.field_serial == field->field_serial &&
           info.parity == field->parity && info.flags == field->flags && info.format == field->format &&
           info.width == field->width && info.height == field->height &&
           info.stride_bytes == field->stride_bytes && info.required_bytes == field->required_bytes &&
           info.required_bytes == sizeof(pixels) && memcmp(pixels, expected->xfb, sizeof(pixels)) == 0;
}

static int observe_boot_copy(gc_machine *machine, const struct game_gx_render *expected, unsigned bound) {
    gc_gx gx;
    gc_video_info field = {.struct_size = sizeof(field)};
    unsigned char guards[4] = {0};
    unsigned seen_prefix = 0;
    for (unsigned retired = 0; retired <= bound; ++retired) {
        if (!gc_test_gx_snapshot(machine, &gx)) return fail("private GX snapshot");
        if (gx.completed_copies) {
            if (!seen_prefix || gx.completed_copies != 1 || gx.completed_stores != expected->fifo_size ||
                gx.completed_commands != expected->commands ||
                memcmp(gx.completed_trace, expected->fifo, expected->fifo_size) != 0)
                return fail("fifo_trace");
            if (memcmp(gx.rgb, expected->rgb, sizeof(gx.rgb)) != 0) return fail("efb_pixels");
            if (!matches_ram(machine, GX_XFB_ADDRESS, expected->xfb, GC_GX_XFB_BYTES)) return fail("xfb_ram");
            if (!matches_ram(machine, GX_XFB_ADDRESS - 4u, guards, sizeof(guards)) ||
                !matches_ram(machine, GX_XFB_ADDRESS + GC_GX_XFB_BYTES, guards, sizeof(guards)) ||
                gc_query_video(machine, &field) != GC_NO_FRAME)
                return fail("boot atomic RAM copy before VI");
            return 1;
        }
        if (gx.stores + 1u == expected->fifo_size) {
            if (gx.pending_size != 4u || gx.commands + 1u != expected->commands ||
                memcmp(gx.active_trace, expected->fifo, gx.stores) != 0)
                return fail("fifo_trace");
            if (memcmp(gx.rgb, expected->rgb, sizeof(gx.rgb)) != 0) return fail("efb_pixels");
            if (!matches_ram(machine, GX_XFB_ADDRESS, expected->prior_xfb, GC_GX_XFB_BYTES) ||
                gc_query_video(machine, &field) != GC_NO_FRAME)
                return fail("boot complete EFB and partial copy trigger");
            seen_prefix = 1;
        }
        if (retired == bound) break;
        gc_progress step = {0};
        if (gc_advance(machine, 1, &step) != GC_OK ||
            step.stop != GC_BUDGET_EXHAUSTED || step.retired != 1) {
            fprintf(stderr, "GAME_GX_GUEST_STOP boot_copy word=%08" PRIx32 "\n", step.instruction);
            return 0;
        }
    }
    return fail("copy_bound");
}

static int boot_expected(const struct game_gx_render *expected, unsigned bound) {
    gc_machine *machine = NULL;
    if (!create_game(GC_PROFILE_HOMEBREW_GX_AUDIO, &machine))
        return fail("boot profile 6 creation");
    gc_profile_info profile;
    uint32_t caps;
    gc_video_info prior = {.struct_size = sizeof(prior)};
    int ok = gc_query_profile(machine, &profile) == GC_OK &&
        profile.id == GC_PROFILE_HOMEBREW_GX_AUDIO && strcmp(profile.name, GC_HOMEBREW_GX_AUDIO_PROFILE) == 0 &&
        gc_query_capabilities(machine, &caps) == GC_OK && caps == UINT32_C(32375);
    if (!ok) (void)fail("boot profile capability");
    if (ok) ok = observe_boot_copy(machine, expected, bound);
    if (ok) ok = advance_to(machine, expected->field.latch_tick - GX_MODEL_TICK_STEP, GC_MAX_BUDGET);
    if (ok && gc_query_video(machine, &prior) != GC_NO_FRAME) ok = fail("vi_latch");
    if (ok) ok = advance_to(machine, expected->field.latch_tick, 1);
    if (ok && !matches_ram(machine, GX_XFB_ADDRESS, expected->xfb, GC_GX_XFB_BYTES)) ok = fail("xfb_ram");
    if (ok && !matches_ram(machine, GX_MAILBOX_ADDRESS, expected->mailbox, 40)) ok = fail("mailbox");
    if (ok && !matches_field(machine, expected)) ok = fail("vi_latch");
    gc_destroy(machine);
    return ok;
}

static int legacy(void) {
    gc_machine *machine = NULL;
    if (!create_game(GC_PROFILE_HOMEBREW_AUDIO, &machine))
        return fail("legacy profile creation");
    gc_progress fault, sticky;
    gc_video_info video = {.struct_size = sizeof(video)};
    const int ok = gc_advance(machine, GC_MAX_BUDGET, &fault) == GC_OK &&
        fault.stop == GC_MEMORY_FAULT && (fault.instruction >> 26) == 38 &&
        gc_advance(machine, 1, &sticky) == GC_OK && sticky.stop == fault.stop &&
        sticky.pc == fault.pc && sticky.retired == 0 &&
        matches_ram(machine, GX_XFB_ADDRESS, game_gx_renders[0].prior_xfb, 768) &&
        gc_query_video(machine, &video) == GC_NO_FRAME;
    gc_destroy(machine);
    return ok || fail("legacy FIFO refusal");
}

#define CONTROL_ADDRESS UINT32_C(0x80003100)
#define CONTROL_MAX_WORDS 3300u
typedef struct gx_program {
    uint8_t image[256u + CONTROL_MAX_WORDS * 4u];
    unsigned count;
} gx_program;

static void be32(uint8_t *out, uint32_t word) {
    for (unsigned byte = 0; byte < 4; ++byte) out[byte] = (uint8_t)(word >> (24u - 8u * byte));
}

static uint32_t dform(unsigned op, unsigned target, unsigned base, unsigned word) {
    return (op << 26) | (target << 21) | (base << 16) | (word & 0xffffu);
}

static void emit(gx_program *program, uint32_t word) {
    if (program->count >= CONTROL_MAX_WORDS) abort();
    be32(program->image + 256u + 4u * program->count++, word);
}

static void load_constant(gx_program *program, unsigned reg, uint32_t value) {
    emit(program, dform(15, reg, 0, value >> 16));
    emit(program, dform(24, reg, reg, value));
}

static void fifo_byte(gx_program *program, uint8_t value) {
    emit(program, dform(14, 4, 0, value));
    emit(program, dform(38, 4, 3, 0));
}

static void fifo_bytes(gx_program *program, const uint8_t *bytes, size_t count) {
    for (size_t index = 0; index < count; ++index) fifo_byte(program, bytes[index]);
}

static int create_control(gx_program *program, gc_profile_id profile, gc_machine **machine) {
    emit(program, UINT32_C(0x48000000)); /* immutable idle tail */
    if (profile == GC_PROFILE_SYNTHETIC)
        return gc_create(program->image + 256, program->count * 4u, machine) == GC_OK;
    be32(program->image, 256u);
    be32(program->image + 0x48, CONTROL_ADDRESS);
    be32(program->image + 0x90, program->count * 4u);
    be32(program->image + 0xe0, CONTROL_ADDRESS);
    gc_create_options options = {.struct_size = sizeof(options), .profile = profile, .format = GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, program->image, 256u + 4u * program->count, machine) == GC_OK;
}

static int exact_retire(gc_machine *machine, unsigned count) {
    gc_progress result;
    return gc_advance(machine, count, &result) == GC_OK && result.stop == GC_BUDGET_EXHAUSTED &&
           result.retired == count;
}

static int same_gx(const gc_gx *a, const gc_gx *b) {
    return a->phase == b->phase && a->commands == b->commands && a->stores == b->stores &&
        a->config_index == b->config_index && a->quads == b->quads && a->pending_size == b->pending_size &&
        a->completed_copies == b->completed_copies &&
        a->completed_stores == b->completed_stores && a->completed_commands == b->completed_commands &&
        memcmp(a->pending, b->pending, sizeof(a->pending)) == 0 &&
        memcmp(a->rgb, b->rgb, sizeof(a->rgb)) == 0 &&
        memcmp(a->active_trace, b->active_trace, a->stores) == 0 &&
        memcmp(a->completed_trace, b->completed_trace, a->completed_stores) == 0;
}

static int refuses_final(gx_program *program, const char *label) {
    gc_machine *machine = NULL;
    const unsigned prefix = program->count - 1u;
    if (!create_control(program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine))
        return fail(label);
    uint8_t prior[GC_GX_XFB_BYTES], after[GC_GX_XFB_BYTES];
    gc_gx before, refused;
    gc_progress fault, repeated;
    gc_guest_time cut = {.struct_size = sizeof(cut)};
    gc_registers registers_before, registers_after;
    int ok = exact_retire(machine, prefix) && gc_test_gx_snapshot(machine, &before) &&
        gc_read_memory(machine, GX_XFB_ADDRESS, prior, sizeof(prior)) == GC_OK &&
        gc_read_registers(machine, &registers_before) == GC_OK &&
        gc_advance(machine, 1, &fault) == GC_OK && fault.retired == 0 &&
        fault.stop == GC_MEMORY_FAULT && fault.pc == CONTROL_ADDRESS + 4u * prefix &&
        gc_test_gx_snapshot(machine, &refused) && same_gx(&before, &refused) &&
        gc_read_memory(machine, GX_XFB_ADDRESS, after, sizeof(after)) == GC_OK &&
        memcmp(prior, after, sizeof(prior)) == 0 &&
        gc_advance(machine, 17, &repeated) == GC_OK && repeated.retired == 0 &&
        repeated.stop == fault.stop && repeated.pc == fault.pc && repeated.instruction == fault.instruction &&
        gc_read_registers(machine, &registers_after) == GC_OK &&
        memcmp(&registers_before, &registers_after, sizeof(registers_before)) == 0 &&
        gc_read_guest_time(machine, &cut) == GC_OK && cut.ticks == prefix * GX_MODEL_TICK_STEP;
    gc_destroy(machine);
    return ok || fail(label);
}

static int fragment_and_fault(void) {
    gx_program program = {0};
    load_constant(&program, 3, GC_GX_FIFO);
    fifo_bytes(&program, game_gx_fifo_setup, 5);
    fifo_bytes(&program, game_gx_fifo_setup + 5, 1);
    fifo_byte(&program, 0x61u); /* the second CP command must start with 0x08 */
    gc_machine *machine = NULL;
    if (!create_control(&program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine)) return fail("fragment-create");
    gc_progress result;
    gc_gx prior, state;
    const int ok = exact_retire(machine, 12) && gc_test_gx_snapshot(machine, &prior) &&
        prior.stores == 5 && prior.pending_size == 5 && prior.commands == 0 &&
        matches_ram(machine, GX_XFB_ADDRESS, game_gx_before_first_copy, GC_GX_XFB_BYTES) &&
        exact_retire(machine, 2) && gc_test_gx_snapshot(machine, &state) &&
        state.stores == 6 && state.commands == 1 && state.pending_size == 0 &&
        exact_retire(machine, 1) && gc_advance(machine, 1, &result) == GC_OK &&
        result.stop == GC_MEMORY_FAULT && result.retired == 0 &&
        gc_test_gx_snapshot(machine, &prior) && same_gx(&state, &prior);
    gc_destroy(machine);
    if (!ok) return fail("fragment command transaction");

    const struct ingress {unsigned op; uint32_t address;} unsupported[] = {
        {44, GC_GX_FIFO}, {36, GC_GX_FIFO}, {32, GC_GX_FIFO}, {40, GC_GX_FIFO},
        {38, GC_GX_FIFO + 1u}, {38, UINT32_C(0x0c008000)},
    };
    for (size_t index = 0; index < sizeof(unsupported) / sizeof(unsupported[0]); ++index) {
        memset(&program, 0, sizeof(program));
        load_constant(&program, 3, unsupported[index].address);
        emit(&program, dform(14, 4, 0, 8));
        emit(&program, dform(unsupported[index].op, 4, 3, 0));
        if (!refuses_final(&program, "wrong FIFO store width, direction or address")) return 0;
    }
    for (unsigned id = 0; id < GC_PROFILE_HOMEBREW_GX_AUDIO; ++id) {
        memset(&program, 0, sizeof(program));
        load_constant(&program, 3, GC_GX_FIFO);
        fifo_byte(&program, 8);
        if (!create_control(&program, (gc_profile_id)id, &machine)) return fail("earlier-profile setup");
        uint32_t caps;
        const int refused = gc_query_capabilities(machine, &caps) == GC_OK && !(caps & GC_CAP_GX) &&
            gc_advance(machine, program.count, &result) == GC_OK &&
            result.stop == (id == 0 ? GC_UNSUPPORTED : GC_MEMORY_FAULT) && result.retired == 3;
        gc_destroy(machine);
        if (!refused) return fail("earlier-profile FIFO refusal");
    }
    return 1;
}

static int primitive_and_copy_refusals(void) {
    const struct game_gx_render *boot = &game_gx_renders[0];
    const size_t quad = sizeof(game_gx_fifo_setup);
    const size_t copy = boot->fifo_size - sizeof(game_gx_fifo_copy);
    const struct mutation {size_t offset; unsigned byte; const char *label;} mutants[] = {
        {0, 0x40, "display-list opcode"}, {1, 0x40, "CP register order"}, {5, 1, "CP value"},
        {43, 1, "XF transfer bound"}, {44, 12, "XF count"}, {196, 0xff, "XF or BP state"},
        {quad, 0x81, "VAT selection"}, {quad + 1, 1, "excess vertices"}, {quad + 2, 3, "incomplete quad count"},
        {copy + 2, 0, "copy sample mode"}, {copy + 58, 0xff, "wrong copy extent"},
        {copy + 64, 3, "wrong copy stride"}, {copy + 69, 0x81, "non-admitted copy address"},
        {copy + 67, 0xff, "copy address overflow"}, {copy + 73, 0x48, "unexpected clear mode"},
    };
    for (size_t index = 0; index < sizeof(mutants) / sizeof(mutants[0]); ++index) {
        gx_program program = {0};
        load_constant(&program, 3, GC_GX_FIFO);
        size_t at = mutants[index].offset;
        if (boot->fifo[at] == mutants[index].byte) return fail("ineffective refusing control");
        fifo_bytes(&program, boot->fifo, at);
        fifo_byte(&program, (uint8_t)mutants[index].byte);
        if (!refuses_final(&program, mutants[index].label)) return 0;
    }
    for (unsigned kind = 0; kind < 4; ++kind) {
        gx_program program = {0};
        uint8_t bad[GC_GX_QUAD_BYTES];
        load_constant(&program, 3, GC_GX_FIFO);
        fifo_bytes(&program, boot->fifo, quad + GC_GX_QUAD_BYTES);
        memcpy(bad, boot->fifo + quad, sizeof(bad));
        switch (kind) {
            case 0: bad[9] = 33; break;
            case 1: bad[22] = 11; break;
            case 2: bad[12] = 255; break;
            default: bad[26] = 1; break;
        }
        fifo_bytes(&program, bad, sizeof(bad));
        if (!refuses_final(&program, "invalid complete quad preserves completed EFB")) return 0;
    }
    gx_program program = {0};
    load_constant(&program, 3, GC_GX_FIFO);
    fifo_bytes(&program, boot->fifo, quad);
    for (unsigned draw = 0; draw < GC_GX_RENDER_QUADS; ++draw)
        fifo_bytes(&program, boot->fifo + quad, GC_GX_QUAD_BYTES);
    fifo_byte(&program, 0x80);
    return refuses_final(&program, "render primitive budget");
}

static void control_vi(gx_program *program) {
    static const uint16_t registers[][2] = {
        {0x00, 0x00c0}, {0x02, 1}, {0x0c, 0}, {0x0e, 0x18}, {0x10, 0}, {0x12, 0x18},
        {0x1c, 1}, {0x1e, 0x1000}, {0x24, 1}, {0x26, 0x1000}, {0x48, 0x0202}, {0x4a, 0}
    };
    load_constant(program, 3, UINT32_C(0xcc002000));
    for (size_t index = 0; index < sizeof(registers) / sizeof(registers[0]); ++index) {
        emit(program, dform(14, 4, 0, registers[index][1]));
        emit(program, dform(44, 4, 3, registers[index][0]));
    }
}

static void control_boot_latch(gx_program *program, const struct game_gx_render *boot) {
    control_vi(program);
    load_constant(program, 3, GC_GX_FIFO);
    fifo_bytes(program, boot->fifo, boot->fifo_size - 1u);
    const uint32_t delay = (uint32_t)(boot->field.latch_tick / GX_MODEL_TICK_STEP) - program->count - 5u;
    load_constant(program, 5, delay);
    emit(program, UINT32_C(0x7ca903a6)); /* mtctr r5 */
    emit(program, UINT32_C(0x42000000)); /* bdnz to self */
    fifo_byte(program, boot->fifo[boot->fifo_size - 1u]);
}

static int copy_vi_order(void) {
    gx_program program = {0};
    const struct game_gx_render *boot = &game_gx_renders[0];
    struct game_gx_render later = game_gx_renders[4];
    later.field.latch_tick = boot->field.latch_tick + UINT64_C(741312);
    later.field.parity = 1;
    later.field.field_serial = 2;
    control_boot_latch(&program, boot);
    fifo_bytes(&program, later.fifo, later.fifo_size);
    gc_machine *machine = NULL;
    if (!create_control(&program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine)) return fail("VI order fixture");
    gc_gx gx;
    gc_video_info info = {.struct_size = sizeof(info)};
    const int ok = advance_to(machine, boot->field.latch_tick - GX_MODEL_TICK_STEP, GC_MAX_BUDGET) &&
        gc_test_gx_snapshot(machine, &gx) && gx.pending_size == 4 && gx.completed_copies == 0 &&
        matches_ram(machine, GX_XFB_ADDRESS, boot->prior_xfb, GC_GX_XFB_BYTES) &&
        gc_query_video(machine, &info) == GC_NO_FRAME &&
        advance_to(machine, boot->field.latch_tick, 1) && matches_field(machine, boot) &&
        advance_to(machine, boot->field.latch_tick + 2u * later.fifo_size * GX_MODEL_TICK_STEP, 73) &&
        matches_ram(machine, GX_XFB_ADDRESS, later.xfb, GC_GX_XFB_BYTES) && matches_field(machine, boot) &&
        advance_to(machine, later.field.latch_tick, GC_MAX_BUDGET) && matches_field(machine, &later);
    gc_destroy(machine);
    return ok || fail("copy on field latch tick and stable retained field");
}

static int bounded_prefix(void) {
    gx_program program = {0};
    load_constant(&program, 3, GC_GX_FIFO);
    fifo_bytes(&program, game_gx_fifo_setup, 5);
    gc_machine *machine = NULL;
    if (!create_control(&program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine)) return fail("bounded prefix fixture");
    gc_gx before, after;
    const int ok = exact_retire(machine, 12) && gc_test_gx_snapshot(machine, &before) &&
        before.pending_size == 5 && before.commands == 0 && before.completed_copies == 0 &&
        exact_retire(machine, GC_MAX_BUDGET) && gc_test_gx_snapshot(machine, &after) &&
        same_gx(&before, &after) && matches_ram(machine, GX_XFB_ADDRESS, game_gx_before_first_copy, GC_GX_XFB_BYTES);
    gc_destroy(machine);
    return ok || fail("stalled truncated stream stays bounded and has no effects");
}

static int apply_event(gc_machine *machine, const struct game_gx_render *expected) {
    const gc_pad_port pad = {.struct_size = sizeof(pad),
         .device = GC_PAD_STANDARD, .buttons = expected->buttons, .stick_x = (int8_t)expected->stick_x};
    return gc_set_pad_port(machine, 0, &pad) == GC_OK;
}

static int poll_expected(gc_machine *machine, const struct game_gx_render *expected,
                         unsigned sample, uint32_t partition) {
    uint32_t port0[3], events[5];
    if (!advance_to(machine, expected->input_tick, partition) || !apply_event(machine, expected) ||
        !advance_to(machine, expected->poll_tick - GX_MODEL_TICK_STEP, partition) ||
        !gc_test_si_port0_reply(machine, port0) || (port0[2] & expected->rdst_mask) ||
        !gc_test_si_events(machine, events) || events[3] + 1u != sample)
        return fail("SI state before scheduled port-0 poll");
    if (!advance_to(machine, expected->poll_tick, 1) || !gc_test_si_port0_reply(machine, port0) ||
        port0[0] != expected->si_high || port0[1] != expected->si_low || !(port0[2] & expected->rdst_mask) ||
        !gc_test_si_events(machine, events) || events[3] != sample)
        return fail("SI port-0 reply at scheduled poll");
    return 1;
}

static int replay_copy(gc_machine *machine, const struct game_gx_render *expected,
                       const struct game_gx_render *previous, size_t index) {
    gc_gx gx;
    unsigned seen_prefix = 0;
    for (unsigned retired = 0; retired <= 859u; ++retired) {
        if (!gc_test_gx_snapshot(machine, &gx)) return fail("input copy observation");
        if (gx.completed_copies == index + 1u) {
            if (!seen_prefix || gx.completed_stores != expected->fifo_size ||
                gx.completed_commands != expected->commands ||
                memcmp(gx.completed_trace, expected->fifo, expected->fifo_size) != 0)
                return fail("input FIFO trace");
            if (memcmp(gx.rgb, expected->rgb, GC_GX_RGB_BYTES) != 0 ||
                !matches_ram(machine, GX_XFB_ADDRESS, expected->xfb, GC_GX_XFB_BYTES) ||
                !matches_field(machine, previous))
                return fail("input EFB/RAM copy and retained VI");
            return 1;
        }
        if (gx.stores + 1u == expected->fifo_size) {
            if (gx.pending_size != 4u || memcmp(gx.rgb, expected->rgb, GC_GX_RGB_BYTES) != 0 ||
                !matches_ram(machine, GX_XFB_ADDRESS, expected->prior_xfb, GC_GX_XFB_BYTES) ||
                !matches_field(machine, previous))
                return fail("input EFB-before-copy and prior output");
            seen_prefix = 1;
        }
        if (retired == 859u) break;
        gc_progress result = {0};
        if (gc_advance(machine, 1, &result) != GC_OK || result.stop != GC_BUDGET_EXHAUSTED ||
            result.retired != 1) {
            fprintf(stderr, "GAME_GX_GUEST_STOP input_copy word=%08" PRIx32 "\n", result.instruction);
            return 0;
        }
    }
    return fail("no copy progress within source-proved input work bound");
}

static int replay_partition(uint32_t partition) {
    gc_machine *machine = NULL;
    if (!create_game(GC_PROFILE_HOMEBREW_GX_AUDIO, &machine)) return fail("input replay create");
    const struct game_gx_render *boot = &game_gx_renders[0];
    int ok = observe_boot_copy(machine, boot, GX_BOOT_COPY_RETIRED_BOUND) &&
        advance_to(machine, boot->field.latch_tick, partition) && matches_field(machine, boot);
    for (size_t index = 1; ok && index < sizeof(game_gx_renders) / sizeof(game_gx_renders[0]); ++index) {
        const struct game_gx_render *expected = &game_gx_renders[index];
        const struct game_gx_render *previous = &game_gx_renders[index - 1];
        ok = poll_expected(machine, expected, (unsigned)index, partition) &&
            replay_copy(machine, expected, previous, index) &&
            advance_to(machine, expected->field.latch_tick - GX_MODEL_TICK_STEP, partition) &&
            matches_field(machine, previous) && advance_to(machine, expected->field.latch_tick, 1);
        if (ok && !matches_ram(machine, GX_MAILBOX_ADDRESS, expected->mailbox, 40)) ok = fail("input replay mailbox");
        if (ok && !matches_field(machine, expected)) ok = fail("input replay VI field");
    }
    gc_destroy(machine);
    return ok || fail("input replay partition");
}

static int stage_audio_at(gc_machine *machine, size_t segment_index, const char *mutant) {
    const struct game_gx_audio_segment *expected = &game_gx_audio_segments[segment_index];
    gc_audio_info window = {.struct_size = sizeof(window)};
    if (gc_query_audio(machine, &window) != GC_OK || window.generation != expected->generation ||
        window.capacity_frames != 16384u || window.oldest_serial != 0 ||
        window.end_serial != expected->serial_end || window.refused_blocks != 0)
        return fail("stage_audio_window");
    int16_t samples[1682 * 2];
    for (size_t i = 0; i < sizeof(samples) / sizeof(samples[0]); ++i) samples[i] = (int16_t)0x5a5a;
    gc_audio_read_info info = {.struct_size = sizeof(info)};
    uint64_t first_tick = expected->first_tick;
    if (mutant && strcmp(mutant, "wrong_stage_audio_timing") == 0) first_tick++;
    if (gc_read_audio(machine, (gc_audio_cursor){expected->generation, expected->serial_start},
                      &info, samples, expected->frames) != GC_OK ||
        info.frames_read != expected->frames || info.source_kind != expected->source ||
        info.rate_numerator != expected->numerator || info.ticks_per_frame != expected->period ||
        info.first_frame_serial != expected->serial_start || info.first_frame_tick != first_tick ||
        info.next_serial != expected->serial_end || info.lost_frames != 0)
        return fail("stage_audio_timing");
    for (uint32_t frame = 0; frame < expected->frames; ++frame) {
        const size_t offset = expected->pcm_offset + 4u * frame;
        const uint16_t left = (uint16_t)samples[2u * frame];
        const uint16_t right = (uint16_t)samples[2u * frame + 1u];
        unsigned char expected_bytes[4];
        memcpy(expected_bytes, game_gx_stage_pcm_be + offset, sizeof(expected_bytes));
        if (mutant && strcmp(mutant, "wrong_stage_pcm") == 0 && frame == 0) expected_bytes[0] ^= 1u;
        if (expected_bytes[0] != (unsigned char)(left >> 8) ||
            expected_bytes[1] != (unsigned char)left ||
            expected_bytes[2] != (unsigned char)(right >> 8) ||
            expected_bytes[3] != (unsigned char)right)
            return fail("stage_pcm");
    }
    if (samples[2u * expected->frames] != (int16_t)0x5a5a ||
        samples[2u * expected->frames + 1u] != (int16_t)0x5a5a)
        return fail("stage_audio_guard");
    return 1;
}

static int stage_public_refusals(gc_machine *machine);
static int stage_replay(uint32_t partition, const char *mutant, int check_refusals) {
    gc_machine *machine = NULL;
    if (!create_game(GC_PROFILE_HOMEBREW_GX_AUDIO, &machine)) return fail("stage replay create");
    const struct game_gx_render *boot = &game_gx_renders[0];
    int ok = observe_boot_copy(machine, boot, GX_BOOT_COPY_RETIRED_BOUND) &&
        advance_to(machine, boot->field.latch_tick, partition) && matches_field(machine, boot);
    size_t calls = 0;
    for (size_t index = 1; ok && index < sizeof(game_gx_renders) / sizeof(game_gx_renders[0]); ++index) {
        const struct game_gx_render *expected = &game_gx_renders[index];
        const struct game_gx_render *previous = &game_gx_renders[index - 1];
        ok = poll_expected(machine, expected, (unsigned)index, partition) &&
            replay_copy(machine, expected, previous, index) &&
            advance_to(machine, expected->field.latch_tick - GX_MODEL_TICK_STEP, partition) &&
            matches_field(machine, previous) && advance_to(machine, expected->field.latch_tick, 1);
        const unsigned char *mailbox = expected->mailbox;
        unsigned char altered_mailbox[40];
        if (mutant && strcmp(mutant, "wrong_stage_mailbox") == 0 && index == 12) {
            memcpy(altered_mailbox, mailbox, sizeof(altered_mailbox)); altered_mailbox[0] ^= 1u;
            mailbox = altered_mailbox;
        }
        if (ok && !matches_ram(machine, GX_MAILBOX_ADDRESS, mailbox, 40)) ok = fail("stage_mailbox");
        if (ok && !matches_field(machine, expected)) ok = fail("stage_vi");
        if (ok && (index == 12 || index == 14)) {
            const size_t segment = index == 12 ? 0 : 1;
            ok = stage_audio_at(machine, segment, mutant);
            calls += game_gx_audio_segments[segment].frames;
            if (calls > 1824u) ok = fail("stage_audio_call_bound");
        }
    }
    gc_guest_time time = {.struct_size = sizeof(time)};
    if (ok && (gc_read_guest_time(machine, &time) != GC_OK || time.ticks != UINT64_C(18486468))) {
        fprintf(stderr, "GAME_GX_ASSERT stage terminal guest time got=%" PRIu64 "\n", time.ticks);
        ok = 0;
    }
    if (ok && check_refusals) ok = stage_public_refusals(machine);
    gc_destroy(machine);
    return ok;
}

static int stage_public_refusals(gc_machine *machine) {
    gc_audio_info before = {.struct_size = sizeof(before)}, after = {.struct_size = sizeof(after)};
    gc_audio_info poison = {sizeof(poison) - 1u, 0xaaaaaaaa, 1, 2, 3, 4}, saved = poison;
    gc_audio_read_info read = {sizeof(read), 0xaaaa, 0xbbbb, 0xcccc, 0xdddd, 0xeeee,
                               UINT64_C(0x1111111111111111), UINT64_C(0x2222222222222222),
                               UINT64_C(0x3333333333333333), UINT64_C(0x4444444444444444)};
    const gc_audio_read_info saved_info = read;
    int16_t samples[4] = {1234, -2345, 3456, -4567};
    const int16_t saved_samples[4] = {1234, -2345, 3456, -4567};
    gc_guest_time time_before = {.struct_size = sizeof(time_before)}, time_after = {.struct_size = sizeof(time_after)};
    gc_gx gx_before, gx_after;
    gc_video_info field_before = {.struct_size = sizeof(field_before)}, field_after = {.struct_size = sizeof(field_after)};
    unsigned char pixels_before[768], pixels_after[768], mailbox[40], mailbox_after[40];
    const uint64_t hash = gc_test_audio_ring_hash(machine);
    if (gc_query_audio(machine, &before) != GC_OK || gc_read_guest_time(machine, &time_before) != GC_OK ||
        !gc_test_gx_snapshot(machine, &gx_before) || gc_query_video(machine, &field_before) != GC_OK ||
        gc_read_video(machine, &field_before, pixels_before, sizeof(pixels_before)) != GC_OK ||
        gc_read_memory(machine, GX_MAILBOX_ADDRESS, mailbox, sizeof(mailbox)) != GC_OK) return fail("stage refusal baseline");
    gc_status qstatus = gc_query_audio(machine, &poison);
    gc_status stale = gc_read_audio(machine, (gc_audio_cursor){before.generation + 1u, 0}, &read, samples, 1);
    gc_status beyond = gc_read_audio(machine, (gc_audio_cursor){before.generation, before.end_serial + 1u}, &read, samples, 1);
    gc_status load = gc_load_homebrew(machine, GC_CONTENT_DOL, (const uint8_t[]){0,0,0,0}, 4);
    if (qstatus != GC_INVALID_ARGUMENT || memcmp(&poison, &saved, sizeof(saved)) ||
        stale != GC_INVALID_ARGUMENT || beyond != GC_INVALID_ARGUMENT ||
        memcmp(samples, saved_samples, sizeof(samples)) || memcmp(&read, &saved_info, sizeof(read)) ||
        load != GC_MALFORMED_CONTENT) {
        fprintf(stderr, "GAME_GX_ASSERT stage refusal status q=%d stale=%d beyond=%d load=%d samples=%d,%d\n",
                qstatus, stale, beyond, load, samples[0], samples[1]);
        return 0;
    }
    if (gc_query_audio(machine, &after) != GC_OK || memcmp(&before, &after, sizeof(before)) ||
        gc_read_guest_time(machine, &time_after) != GC_OK || time_before.ticks != time_after.ticks ||
        !gc_test_gx_snapshot(machine, &gx_after) || !same_gx(&gx_before, &gx_after) ||
        gc_query_video(machine, &field_after) != GC_OK ||
        gc_read_video(machine, &field_after, pixels_after, sizeof(pixels_after)) != GC_OK ||
        memcmp(&field_before, &field_after, sizeof(field_before)) ||
        memcmp(pixels_before, pixels_after, sizeof(pixels_before)) ||
        gc_read_memory(machine, GX_MAILBOX_ADDRESS, mailbox_after, sizeof(mailbox_after)) != GC_OK ||
        memcmp(mailbox, mailbox_after, sizeof(mailbox)) || gc_test_audio_ring_hash(machine) != hash)
        return fail("stage refusal preserved machine observations");
    if (!stage_audio_at(machine, 1, NULL)) return 0;
    return 1;
}

static int live_state_unchanged(gc_machine *machine, const gc_gx *before, const gc_registers *registers,
                                uint64_t at, uint64_t pad_hash, const struct game_gx_render *field) {
    gc_gx after;
    gc_registers regs;
    gc_guest_time time = {.struct_size = sizeof(time)};
    return gc_test_gx_snapshot(machine, &after) && same_gx(before, &after) &&
        gc_read_registers(machine, &regs) == GC_OK && memcmp(registers, &regs, sizeof(regs)) == 0 &&
        gc_test_si_state_hash(machine) == pad_hash && gc_read_guest_time(machine, &time) == GC_OK && time.ticks == at &&
        matches_ram(machine, GX_XFB_ADDRESS, field->xfb, GC_GX_XFB_BYTES) && matches_field(machine, field);
}

static int reset_state(gc_machine *machine, const struct game_gx_render *boot) {
    gc_gx empty = {0}, gx;
    gc_video_info field = {.struct_size = sizeof(field)};
    gc_guest_time time = {.struct_size = sizeof(time)};
    return gc_test_gx_snapshot(machine, &gx) && same_gx(&empty, &gx) &&
        gc_read_guest_time(machine, &time) == GC_OK && time.ticks == 0 &&
        gc_query_video(machine, &field) == GC_NO_FRAME &&
        matches_ram(machine, GX_XFB_ADDRESS, boot->prior_xfb, GC_GX_XFB_BYTES);
}

static int lifecycle_isolation(void) {
    gx_program program = {0};
    const struct game_gx_render *boot = &game_gx_renders[0], *start = &game_gx_renders[1];
    const uint64_t partial_at = boot->field.latch_tick + 30u;
    control_boot_latch(&program, boot);
    fifo_bytes(&program, game_gx_fifo_setup, 5);
    gc_machine *machine = NULL, *peer = NULL;
    if (!create_control(&program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine) ||
        !create_game(GC_PROFILE_HOMEBREW_GX_AUDIO, &peer)) {
        gc_destroy(machine);
        gc_destroy(peer);
        return fail("lifecycle independent allocation");
    }
    gc_gx before, peer_before;
    gc_registers regs, peer_regs;
    const uint8_t malformed[4] = {0};
    int ok = apply_event(machine, start) &&
        advance_to(machine, boot->field.latch_tick, GC_MAX_BUDGET) &&
        observe_boot_copy(peer, boot, GX_BOOT_COPY_RETIRED_BOUND) &&
        advance_to(peer, boot->field.latch_tick, 257) &&
        advance_to(machine, partial_at, 9) && gc_test_gx_snapshot(machine, &before) &&
        before.pending_size == 5 && before.completed_copies == 1 &&
        gc_test_gx_snapshot(peer, &peer_before) && peer_before.pending_size == 0 &&
        gc_read_registers(machine, &regs) == GC_OK && gc_read_registers(peer, &peer_regs) == GC_OK;
    const uint64_t pad = gc_test_si_state_hash(machine), peer_pad = gc_test_si_state_hash(peer);
    if (ok) ok = gc_load_homebrew(machine, GC_CONTENT_DOL, malformed, sizeof(malformed)) == GC_MALFORMED_CONTENT &&
        live_state_unchanged(machine, &before, &regs, partial_at, pad, boot);
    if (ok) ok = gc_test_alloc_fail_at(1) &&
        gc_load_homebrew(machine, GC_CONTENT_DOL, game_gx_dol, sizeof(game_gx_dol)) == GC_OUT_OF_MEMORY &&
        live_state_unchanged(machine, &before, &regs, partial_at, pad, boot);
    (void)gc_test_alloc_fail_at(0);
    if (ok) ok = gc_reset(machine) == GC_OK && gc_test_alloc_attempts() == 0 && reset_state(machine, boot) &&
        live_state_unchanged(peer, &peer_before, &peer_regs, boot->field.latch_tick, peer_pad, boot);
    if (ok) ok = advance_to(machine, partial_at, GC_MAX_BUDGET) &&
        gc_test_gx_snapshot(machine, &before) && before.pending_size == 5 && before.completed_copies == 1 &&
        gc_load_homebrew(machine, GC_CONTENT_DOL, game_gx_dol, sizeof(game_gx_dol)) == GC_OK &&
        reset_state(machine, boot) && observe_boot_copy(machine, boot, GX_BOOT_COPY_RETIRED_BOUND) &&
        advance_to(machine, start->poll_tick, GC_MAX_BUDGET);
    uint32_t reply[3];
    if (ok) ok = gc_test_si_port0_reply(machine, reply) && reply[0] == start->si_high &&
        reply[1] == start->si_low && (reply[2] & start->rdst_mask) &&
        live_state_unchanged(peer, &peer_before, &peer_regs, boot->field.latch_tick, peer_pad, boot);
    gc_destroy(machine);
    gc_destroy(peer);
    return ok || fail("GX reset/replacement, refusal, pad retention or machine ownership");
}

static int profile_audio_inheritance(void) {
    gx_program program = {0};
    load_constant(&program, 3, UINT32_C(0xcc006c00));
    emit(&program, dform(14, 4, 0, 1));
    emit(&program, dform(36, 4, 3, 12)); /* compare target */
    emit(&program, dform(14, 4, 0, 7));
    emit(&program, dform(36, 4, 3, 0)); /* counter, fast rate, compare interrupt */
    load_constant(&program, 5, 5000);
    emit(&program, UINT32_C(0x7ca903a6));
    emit(&program, UINT32_C(0x42000000));
    emit(&program, dform(32, 4, 3, 0)); /* pending bit after compare */
    load_constant(&program, 3, UINT32_C(0x80010300));
    emit(&program, dform(36, 4, 3, 0));
    gc_machine *machine = NULL;
    if (!create_control(&program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine))
        return fail("GX profile audio fixture");
    const uint8_t control_value[4] = {0, 0, 0, 0x0f};
    gc_audio_info audio = {.struct_size = sizeof(audio)};
    const int ok = advance_to(machine, 85002, GC_MAX_BUDGET) &&
        matches_ram(machine, UINT32_C(0x80010300), control_value, sizeof(control_value)) &&
        gc_query_audio(machine, &audio) == GC_OK && audio.generation == 1 && audio.end_serial == 8;
    gc_destroy(machine);
    return ok || fail("GX profile AI compare and scheduled capture inheritance");
}

static int no_copy_control(void) {
    gx_program program = {0};
    control_vi(&program);
    load_constant(&program, 3, GC_GX_FIFO);
    fifo_bytes(&program, game_gx_fifo_setup, 5);
    gc_machine *machine = NULL;
    if (!create_control(&program, GC_PROFILE_HOMEBREW_GX_AUDIO, &machine)) return 2;
    const struct game_gx_render *boot = &game_gx_renders[0];
    gc_gx gx;
    const int ready = advance_to(machine, boot->field.latch_tick, GC_MAX_BUDGET) &&
        gc_test_gx_snapshot(machine, &gx) && gx.pending_size == 5u && gx.completed_copies == 0u &&
        matches_ram(machine, GX_XFB_ADDRESS, game_gx_before_first_copy, GC_GX_XFB_BYTES);
    const int stale = ready && !matches_field(machine, boot);
    gc_destroy(machine);
    if (!ready) return 2;
    if (!stale) return 0;
    (void)fail("no_copy_or_stale_output");
    return 1;
}

static int wrong_expectation(const char *mode) {
    if (strcmp(mode, "wrong_no_copy") == 0) return no_copy_control();
    if (strcmp(mode, "wrong_stage_mailbox") == 0) return stage_replay(37, mode, 0) ? 0 : 1;
    if (strcmp(mode, "wrong_stage_pcm") == 0) return stage_replay(37, mode, 0) ? 0 : 1;
    if (strcmp(mode, "wrong_stage_audio_timing") == 0) return stage_replay(37, mode, 0) ? 0 : 1;
    struct game_gx_render expected = game_gx_renders[0];
    uint8_t changed[GC_GX_RGB_BYTES];
    unsigned bound = GX_BOOT_COPY_RETIRED_BOUND;
    if (strcmp(mode, "wrong_fifo") == 0) {
        memcpy(changed, expected.fifo, expected.fifo_size);
        changed[1] ^= 1u;
        expected.fifo = changed;
    } else if (strcmp(mode, "wrong_efb") == 0) {
        memcpy(changed, expected.rgb, GC_GX_RGB_BYTES);
        changed[0] ^= 1u;
        expected.rgb = changed;
    } else if (strcmp(mode, "wrong_xfb") == 0) {
        memcpy(changed, expected.xfb, GC_GX_XFB_BYTES);
        changed[0] ^= 1u;
        expected.xfb = changed;
    } else if (strcmp(mode, "wrong_vi") == 0) {
        expected.field.parity ^= 1u;
    } else if (strcmp(mode, "wrong_bound") == 0) {
        bound = 1;
    } else if (strcmp(mode, "wrong_mailbox") == 0) {
        memcpy(changed, expected.mailbox, 40);
        changed[6] ^= 1u;
        expected.mailbox = changed;
    } else {
        return 2;
    }
    return boot_expected(&expected, bound) ? 0 : 1;
}

int main(int argc, char **argv) {
    const int tracer = argc == 1 || (argc == 2 && strcmp(argv[1], "tracer") == 0);
    const int protocol = argc == 1 || (argc == 2 && strcmp(argv[1], "protocol") == 0);
    const int replay = argc == 1 || (argc == 2 && strcmp(argv[1], "replay") == 0);
    if (!tracer && !protocol && !replay) {
        if (argc == 2 && strncmp(argv[1], "wrong_", 6) == 0) return wrong_expectation(argv[1]);
        fputs("expected GX test role: tracer, protocol, or replay\n", stderr);
        return 2;
    }
    if (tracer) {
        if (!boot_expected(&game_gx_renders[0], GX_BOOT_COPY_RETIRED_BOUND)) return 1;
        puts("GAME_GX_CASE_PASS boot_fifo_efb_xfb_vi");
        if (!legacy()) return 1;
        puts("GAME_GX_CASE_PASS legacy_fifo_refusal");
    }
    if (protocol) {
        if (!fragment_and_fault()) return 1;
        puts("GAME_GX_CASE_PASS fifo_fragment_and_fault");
        if (!primitive_and_copy_refusals()) return 1;
        puts("GAME_GX_CASE_PASS primitive_and_copy_refusals");
        if (!copy_vi_order()) return 1;
        puts("GAME_GX_CASE_PASS copy_vi_order");
        if (!bounded_prefix()) return 1;
        puts("GAME_GX_CASE_PASS bounded_prefix");
    }
    if (replay) {
        if (!replay_partition(37) || !replay_partition(GC_MAX_BUDGET)) return 1;
        puts("GAME_GX_CASE_PASS literal_tape_and_partitions");
        if (!lifecycle_isolation()) return 1;
        puts("GAME_GX_CASE_PASS lifecycle_isolation");
        if (!profile_audio_inheritance()) return 1;
        puts("GAME_GX_CASE_PASS profile_audio_inheritance");
        if (!stage_replay(37, NULL, 0) || !stage_replay(GC_MAX_BUDGET, NULL, 0)) return 1;
        puts("GAME_GX_CASE_PASS stage_terminal_and_pcm");
        if (!stage_replay(GC_MAX_BUDGET, NULL, 1)) return 1;
        puts("GAME_GX_CASE_PASS stage_public_refusals");
    }
    return 0;
}
