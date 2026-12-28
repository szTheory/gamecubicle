#ifndef GC_STATE_H
#define GC_STATE_H

enum {
    STATE_RAM = 4096,
    STATE_VIDEO = STATE_RAM + GC_HOMEBREW_RAM_SIZE,
    STATE_AUDIO = STATE_VIDEO + GC_VIDEO_LATCH_BYTES,
    STATE_SIZE = STATE_AUDIO + GC_AUDIO_CAPACITY_FRAMES * 20
};
_Static_assert(STATE_SIZE == 26327040, "state format v1");

static uint32_t state_crc(const uint8_t *data) {
    uint32_t table[8][256];
    for (unsigned i = 0; i < 256; ++i) {
        uint32_t c = i;
        for (unsigned bit = 0; bit < 8; ++bit)
            c = (c >> 1) ^ ((c & 1) ? UINT32_C(0xedb88320) : 0);
        table[0][i] = c;
    }
    for (unsigned i = 0; i < 256; ++i) {
        uint32_t c = table[0][i];
        for (unsigned row = 1; row < 8; ++row) {
            c = table[0][c & 255] ^ (c >> 8);
            table[row][i] = c;
        }
    }
    uint32_t crc = UINT32_MAX;
    /* Each row advances a byte's contribution through that many zero bytes.
       The checksum occupies the first four bytes of the block at offset 56. */
    _Static_assert(STATE_SIZE % 8 == 0, "whole CRC blocks");
    for (size_t i = 0; i < STATE_SIZE; i += 8) {
        const uint8_t *p = data + i;
        if (i != 56)
            crc ^= (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
                   ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
        crc = table[7][crc & 255] ^ table[6][(crc >> 8) & 255] ^
              table[5][(crc >> 16) & 255] ^ table[4][crc >> 24] ^
              table[3][p[4]] ^ table[2][p[5]] ^ table[1][p[6]] ^ table[0][p[7]];
    }
    return ~crc;
}

static uint64_t state_read(const uint8_t *p, unsigned width) {
    uint64_t value = 0;
    for (unsigned i = 0; i < width; ++i) value = (value << 8) | p[i];
    return value;
}

static void state_write(uint8_t *p, unsigned width, uint64_t value) {
    for (unsigned i = 0; i < width; ++i) {
        p[width-1-i] = (uint8_t)value;
        value >>= 8;
    }
}

static int state_zero(const uint8_t *data, size_t length) {
    for (size_t i = 0; i < length; ++i)
        if (data[i]) return 0;
    return 1;
}

/* The walker operates on a local copy for saves and zeroed staging for reads.
 * Section boundaries also check padding and catch layout drift. */
static int state_fields(gc_machine *m, gc_gx *gx, uint64_t *end, const uint8_t *in, uint8_t *out) {
    size_t pos = 64;
#define FIELD(x, width) do { \
    if (in) (x) = state_read(in + pos, width); \
    else state_write(out + pos, width, (x)); \
    pos += width; \
} while (0)
#define ARRAY(x, width) do { \
    for (size_t i = 0; i < sizeof(x)/sizeof((x)[0]); ++i) FIELD((x)[i], width); \
} while (0)
#define BYTES(x) do { \
    if (in) memcpy((x), in + pos, sizeof(x)); \
    else memcpy(out + pos, (x), sizeof(x)); \
    pos += sizeof(x); \
} while (0)
#define SECTION(offset) do { \
    if (pos > (offset) || (in && !state_zero(in + pos, (offset) - pos))) return 0; \
    pos = (offset); \
} while (0)
    ARRAY(m->registers.gpr,4);
    FIELD(m->registers.cr,4);
    FIELD(m->registers.pc,4);
    FIELD(m->lr,4);
    FIELD(m->ctr,4);
    FIELD(m->xer,4);
    FIELD(m->terminal,4);
    FIELD(m->fault_instruction,4);
    FIELD(m->ticks,8);
    SECTION(256);
    ARRAY(m->fpu.fpr,8);
    FIELD(m->fpu.fpscr,4);
    ARRAY(m->ps1,8);
    ARRAY(m->gqr,4);
    FIELD(m->hid2,4);
    FIELD(m->paired_valid,4);
    SECTION(832);
    gc_intr *intr = &m->intr;
    FIELD(intr->msr,4);
    FIELD(intr->srr0,4);
    FIELD(intr->srr1,4);
    FIELD(intr->taken_ext,8);
    FIELD(intr->taken_dec,8);
    FIELD(intr->dec_value,4);
    FIELD(intr->dec_anchor,8);
    FIELD(intr->dec_pending,1);
    FIELD(intr->dec_armed,1);
    FIELD(intr->pi_mask,4);
    FIELD(intr->vi_6c,4);
    SECTION(896);
    gc_vi *vi = &m->vi;
    ARRAY(vi->r,2);
    FIELD(vi->int_status,1);
    FIELD(vi->parity,1);
    FIELD(vi->next_tick_valid,1);
    FIELD(vi->hlw,4);
    FIELD(vi->field_len,4);
    FIELD(vi->ticks_per_half_line,4);
    FIELD(vi->half_line,4);
    FIELD(vi->frame_half_line,4);
    FIELD(vi->fields,8);
    FIELD(vi->next_tick,8);
    FIELD(vi->line_tick,8);
    SECTION(1088);
    gc_si *si = &m->si;
    ARRAY(si->outbuf,4);
    for (unsigned i = 0; i < 4; ++i) {
        FIELD(si->inbuf[i][0],4);
        FIELD(si->inbuf[i][1],4);
    }
    BYTES(si->errstat);
    BYTES(si->errlatch);
    BYTES(si->lock);
    BYTES(si->motor);
    BYTES(si->sisr);
    FIELD(si->tcint,1);
    FIELD(si->tcintmsk,1);
    FIELD(si->comerr,1);
    FIELD(si->rdstintmsk,1);
    FIELD(si->outlngth,1);
    FIELD(si->inlngth,1);
    FIELD(si->channel,1);
    FIELD(si->sipoll,4);
    FIELD(si->siexilk,4);
    BYTES(si->sibuf);
    FIELD(si->poll_en,1);
    FIELD(si->poll_step,4);
    FIELD(si->poll_next,4);
    ARRAY(si->generation,4);
    ARRAY(si->change_tick,8);
    SECTION(1376);
    gc_video_info *video = &m->video_info;
    FIELD(m->video_valid,1);
    FIELD(video->flags,4);
    FIELD(video->format,4);
    FIELD(video->width,4);
    FIELD(video->height,4);
    FIELD(video->stride_bytes,4);
    FIELD(video->required_bytes,4);
    FIELD(video->parity,4);
    FIELD(video->field_serial,8);
    FIELD(video->latch_tick,8);
    SECTION(1440);
    gc_ai *ai = &m->ai;
    FIELD(ai->control,4);
    FIELD(ai->count,4);
    FIELD(ai->compare,4);
    FIELD(ai->volume,4);
    FIELD(ai->anchor,8);
    FIELD(ai->pending,1);
    FIELD(ai->dma_start,4);
    FIELD(ai->dma_length,4);
    FIELD(ai->dma_remaining,4);
    FIELD(ai->dma_current,8);
    FIELD(ai->dma_due,8);
    FIELD(ai->dma_period,8);
    FIELD(ai->dma_scheduled_period,4);
    FIELD(ai->dsp_masks,2);
    FIELD(ai->dma_enabled,1);
    FIELD(ai->dma_status,1);
    FIELD(ai->dma_due_valid,1);
    BYTES(ai->pcm);
    FIELD(ai->captures,8);
    FIELD(ai->dma_refusals,8);
    FIELD(*end,8);
    SECTION(1568);
    BYTES(gx->rgb);
    BYTES(gx->pending);
    FIELD(gx->pending_size,1);
    FIELD(gx->config_index,1);
    FIELD(gx->quads,1);
    FIELD(gx->phase,1);
    FIELD(gx->stores,2);
    FIELD(gx->commands,2);
    FIELD(gx->completed_copies,8);
    BYTES(gx->active_trace);
    BYTES(gx->completed_trace);
    FIELD(gx->completed_stores,2);
    FIELD(gx->completed_commands,2);
    SECTION(STATE_RAM);
#undef SECTION
#undef BYTES
#undef ARRAY
#undef FIELD
    return 1;
}

static int state_cpu_valid(const gc_machine *m) {
    const gc_intr *s = &m->intr;
    const uint64_t tb = m->ticks / GC_TICKS_PER_TIMEBASE;
    if (m->ticks % GC_TICKS_PER_RETIRED || (m->registers.pc & 3) ||
        (m->xer & ~GC_XER_WRITABLE) || m->terminal == GC_COMPLETE ||
        (unsigned)m->terminal > GC_CLOCK_EXHAUSTED ||
        (m->terminal == GC_CLOCK_EXHAUSTED && UINT64_MAX - m->ticks >= GC_TICKS_PER_RETIRED) ||
        (m->terminal == GC_BUDGET_EXHAUSTED && UINT64_MAX - m->ticks < GC_TICKS_PER_RETIRED) ||
        (m->terminal != GC_UNSUPPORTED && m->terminal != GC_MEMORY_FAULT && m->fault_instruction))
        return 0;
    /* RFI can restore reserved bits in its restore mask from guest-written SRR1. */
    if ((s->msr & ~(GC_MSR_STORABLE | GC_RFI_RESTORE_MASK)) || (s->msr & GC_MSR_REFUSED) ||
        (s->pi_mask & ~GC_PI_MASK_WIDTH) ||
        s->vi_6c > 1 || s->dec_pending > 1 || s->dec_armed ||
        s->dec_anchor > tb || intr_dec_crossing(s) <= tb ||
        s->taken_ext > m->ticks / 3 || s->taken_dec > m->ticks / 3)
        return 0;
    if (m->profile == GC_PROFILE_HOMEBREW_CPU)
        return !m->hid2 && !m->paired_valid && !m->fpu.fpscr &&
               state_zero((const uint8_t *)m->gqr,sizeof m->gqr) &&
               state_zero((const uint8_t *)m->ps1,sizeof m->ps1) &&
               state_zero((const uint8_t *)m->fpu.fpr,sizeof m->fpu.fpr);
    if ((m->hid2 & ~GC_HID2_PSE) || !(s->msr & GC_MSR_FP)) return 0;
    for (unsigned i = 0; i < 8; ++i) {
        const uint32_t gqr = m->gqr[i];
        if ((gqr & ~UINT32_C(0x3f073f07)) || ((gqr & 7) && (gqr & 7) < 4) ||
            ((gqr >> 16 & 7) && (gqr >> 16 & 7) < 4)) return 0;
    }
    for (unsigned i = 0; i < 32; ++i)
        if (!(m->paired_valid & (UINT32_C(1) << i)) && m->ps1[i]) return 0;
    return 1;
}

static int state_video_valid(const gc_machine *m, const uint8_t *pixels) {
    const gc_vi *v = &m->vi;
    const gc_video_info *info = &m->video_info;
    for (unsigned i = 0; i < 64; ++i) {
        const gc_vi_row *row = &gc_vi_table[i];
        if ((v->r[i] & ~row->mask) || (row->kind == GC_VI_READ_ONLY && v->r[i] != row->reset))
            return 0;
    }
    if (v->int_status > 15 || v->parity != (v->fields & 1) ||
        v->hlw < GC_VI_HLW_MIN || v->hlw > GC_VI_HLW_MAX ||
        v->ticks_per_half_line != GC_VI_SAMPLE_TICKS * v->hlw ||
        !v->field_len || v->field_len > GC_VI_FIELD_MAX || v->half_line >= v->field_len ||
        v->frame_half_line < v->half_line || v->frame_half_line - v->half_line > GC_VI_FIELD_MAX ||
        (!v->parity && v->frame_half_line != v->half_line) ||
        v->line_tick > m->ticks || v->next_tick_valid > 1 ||
        (v->next_tick_valid && v->next_tick <= m->ticks) ||
        v->next_tick - m->ticks > v->ticks_per_half_line ||
        (!v->next_tick_valid && v->next_tick != UINT64_MAX) ||
        v->fields > m->ticks / (GC_VI_HLW_MIN * GC_VI_SAMPLE_TICKS) ||
        m->video_valid != (v->fields != 0)) return 0;
    if (!m->video_valid)
        return state_zero((const uint8_t *)info,sizeof *info) && state_zero(pixels,GC_VIDEO_LATCH_BYTES);
    if (info->flags > GC_VIDEO_BLANK || info->format != GC_VIDEO_YUYV422 ||
        info->parity != (v->parity ^ 1u) || info->field_serial != v->fields ||
        !info->latch_tick || info->latch_tick > m->ticks ||
        info->width > 720 || info->width % 16 || info->height > 576 ||
        (!info->width != !info->height) || (!info->width && !info->flags) ||
        info->stride_bytes != info->width * 2 || info->required_bytes != info->stride_bytes * info->height)
        return 0;
    const size_t used = info->flags ? 0 : info->required_bytes;
    return state_zero(pixels + used, GC_VIDEO_LATCH_BYTES - used);
}

static int state_si_valid(const gc_machine *m) {
    const gc_si *s = &m->si;
    if (s->tcint > 1 || s->tcintmsk > 1 || s->comerr > 1 || s->rdstintmsk > 1 ||
        s->outlngth > 127 || s->inlngth > 127 || s->channel > 3 ||
        (s->sipoll & ~GC_SI_SIPOLL_MASK) || (s->siexilk & ~GC_SI_SIEXILK_MASK) ||
        s->poll_en > 15) return 0;
    for (unsigned i = 0; i < 4; ++i) {
        if ((s->outbuf[i] & ~GC_SI_OUTBUF_MASK) || (s->inbuf[i][0] & ~GC_SI_INBUFH_DATA) ||
            s->errstat[i] > 1 || s->errlatch[i] > 1 || s->lock[i] > 1 ||
            s->motor[i] > 2 || (s->sisr[i] & ~GC_SISR_FIELD) ||
            (s->lock[i] && (s->sisr[i] & GC_SISR_RDST)) || s->change_tick[i] > m->ticks)
            return 0;
    }
    if (!m->vi.fields) return !s->poll_en && !s->poll_next && !s->poll_step;
    if (s->poll_step < 14 || s->poll_step > 2046 || (s->poll_step & 1) ||
        s->poll_next < GC_SI_POLL_FIRST || (s->poll_next - GC_SI_POLL_FIRST) % s->poll_step)
        return 0;
    if (!s->poll_en) return s->poll_next == GC_SI_POLL_FIRST;
    return s->poll_next > m->vi.half_line &&
           (s->poll_next == GC_SI_POLL_FIRST || s->poll_next - s->poll_step <= m->vi.half_line);
}

static int state_gx_valid(const gc_gx *gx, uint64_t ticks) {
    if (gx->stores >= GC_GX_RENDER_BYTES || gx->pending_size >= GC_GX_COMMAND_BYTES ||
        gx->completed_copies > ticks / (GC_GX_RENDER_BYTES * 3u) ||
        gx->completed_stores > GC_GX_RENDER_BYTES ||
        !state_zero(gx->active_trace + gx->stores, GC_GX_RENDER_BYTES - gx->stores) ||
        !state_zero(gx->completed_trace + gx->completed_stores, GC_GX_RENDER_BYTES - gx->completed_stores) ||
        !state_zero(gx->pending + gx->pending_size, GC_GX_COMMAND_BYTES - gx->pending_size))
        return 0;
    gc_gx replay = {0};
    uint8_t scratch[GC_GX_XFB_BYTES];
    for (unsigned i = 0; i < gx->completed_stores; ++i)
        if (gx_write_byte(&replay,gx->completed_trace[i],scratch)) return 0;
    if (replay.completed_copies != (gx->completed_copies != 0) ||
        replay.completed_stores != gx->completed_stores ||
        replay.completed_commands != gx->completed_commands) return 0;
    for (unsigned i = 0; i < gx->stores; ++i)
        if (gx_write_byte(&replay,gx->active_trace[i],NULL)) return 0;
    if (gx->completed_copies <= 1 && memcmp(gx->rgb,replay.rgb,sizeof gx->rgb)) return 0;
    for (unsigned i = 0; i < GC_GX_RGB_BYTES; i += 3)
        if (gx->rgb[i] != gx->rgb[i+1] || gx->rgb[i] != gx->rgb[i+2]) return 0;
    return gx->stores == replay.stores && gx->commands == replay.commands &&
           gx->phase == replay.phase && gx->quads == replay.quads &&
           gx->config_index == replay.config_index && gx->pending_size == replay.pending_size &&
           !memcmp(gx->pending,replay.pending,gx->pending_size);
}

static int state_period(uint64_t period) {
    return period == GC_AI_PERIOD_SLOW || period == GC_AI_PERIOD_FAST;
}

static int state_audio_valid(const gc_machine *m, uint64_t end, const uint8_t *data) {
    const gc_ai *a = &m->ai;
    if ((a->control & ~0x57u) || a->volume > 65535 || a->anchor > m->ticks ||
        a->pending > 1 || a->dma_enabled > 1 || a->dma_status > 1 || a->dma_due_valid > 1 ||
        (a->dsp_masks & ~0x150u) || (a->dma_start & ~0x03ffffe0u) ||
        a->dma_length > 32767 || a->dma_remaining > 32767 || (!a->dma_enabled && a->dma_remaining) ||
        a->dma_current > 0x040fffe0 || (a->dma_current & 31) ||
        a->dma_period != ai_dma_period(a) || !state_period(a->dma_scheduled_period) ||
        (a->dma_due_valid && a->dma_due <= m->ticks) ||
        a->dma_due - m->ticks > 8u * a->dma_scheduled_period ||
        (!a->dma_due_valid && a->dma_due != UINT64_MAX) ||
        end % 8 || a->captures != end / 8 || a->dma_refusals > a->captures ||
        a->captures > m->ticks / (8 * GC_AI_PERIOD_FAST)) return 0;
    const size_t count = end < GC_AUDIO_CAPACITY_FRAMES ? (size_t)end : GC_AUDIO_CAPACITY_FRAMES;
    uint64_t prev = 0;
    unsigned invalid = 0;
    for (size_t i = 0; i < count; i += 8) {
        const uint32_t period = (uint32_t)state_read(data+8,4);
        const uint32_t kind = (uint32_t)state_read(data+12,4);
        if (!state_period(period) || kind < GC_AUDIO_SOURCE_PCM || kind > GC_AUDIO_SOURCE_INVALID)
            return 0;
        if (kind == GC_AUDIO_SOURCE_INVALID) ++invalid;
        for (unsigned j = 0; j < 8; ++j, data += 20) {
            const uint64_t tick = state_read(data,8);
            if (tick <= prev || tick > m->ticks || (j && tick - prev != period) ||
                state_read(data+8,4) != period || state_read(data+12,4) != kind ||
                (kind != GC_AUDIO_SOURCE_PCM && !state_zero(data+16,4))) return 0;
            prev = tick;
        }
    }
    return invalid <= a->dma_refusals && a->dma_refusals - invalid <= (end - count) / 8 &&
           state_zero(data, (GC_AUDIO_CAPACITY_FRAMES - count) * 20);
}

gc_status gc_state_size(const gc_machine *m, size_t *size) {
    if (!m || !size) return GC_INVALID_ARGUMENT;
    if (!m->state_dol_size) return GC_UNSUPPORTED_CAPABILITY;
    *size = STATE_SIZE;
    return GC_OK;
}

gc_status gc_save_state(const gc_machine *m, void *buffer, size_t capacity) {
    size_t required;
    if (!buffer) return GC_INVALID_ARGUMENT;
    gc_status status = gc_state_size(m,&required);
    if (status != GC_OK) return status;
    if (capacity < required) return GC_BUFFER_TOO_SMALL;
    uint8_t *out = buffer;
    gc_machine snapshot = *m;
    gc_gx gx = *m->gx;
    uint64_t end = m->audio->end_serial;
    snapshot.intr = intr_dec_settled(&m->intr, m->ticks / GC_TICKS_PER_TIMEBASE);
    if (!m->video_valid) snapshot.video_info = (gc_video_info){0};
    for (unsigned i = 0; i < 32; ++i)
        if (!(m->paired_valid & (UINT32_C(1) << i))) snapshot.ps1[i] = 0;
    memset(gx.pending + gx.pending_size,0,sizeof gx.pending - gx.pending_size);
    memset(gx.active_trace + gx.stores,0,sizeof gx.active_trace - gx.stores);
    memset(gx.completed_trace + gx.completed_stores,0,sizeof gx.completed_trace - gx.completed_stores);
    memset(out,0,STATE_RAM);
    memcpy(out,"GCSTATE1",8);
    state_write(out+8,4,1);
    state_write(out+12,4,STATE_SIZE);
    state_write(out+16,4,m->profile);
    state_write(out+20,4,m->state_dol_size);
    memcpy(out+24,m->state_dol_digest,32);
    int encoded = state_fields(&snapshot,&gx,&end,NULL,out);
    assert(encoded);
    (void)encoded;
    memcpy(out+STATE_RAM,m->ram,GC_HOMEBREW_RAM_SIZE);
    const size_t used = m->video_valid && !m->video_info.flags ? m->video_info.required_bytes : 0;
    memcpy(out+STATE_VIDEO,m->video,used);
    memset(out+STATE_VIDEO+used,0,GC_VIDEO_LATCH_BYTES-used);
    uint8_t *p = out+STATE_AUDIO;
    for (uint64_t i = audio_oldest(m->audio); i < end; ++i, p += 20) {
        const gc_audio_frame *f = audio_frame(m->audio,i);
        state_write(p,8,f->tick);
        state_write(p+8,4,f->period);
        state_write(p+12,4,f->source_kind);
        state_write(p+16,2,(uint16_t)f->left);
        state_write(p+18,2,(uint16_t)f->right);
    }
    memset(p,0,(size_t)(out+STATE_SIZE-p));
    state_write(out+56,4,state_crc(out));
    return GC_OK;
}

static void state_commit(gc_machine *m, const gc_machine *s, const gc_gx *gx,
                         uint64_t end, const uint8_t *data) {
    m->registers = s->registers;
    m->lr = s->lr;
    m->ctr = s->ctr;
    m->xer = s->xer;
    m->terminal = s->terminal;
    m->fault_instruction = s->fault_instruction;
    m->ticks = s->ticks;
    m->fpu = s->fpu;
    memcpy(m->ps1,s->ps1,sizeof m->ps1);
    memcpy(m->gqr,s->gqr,sizeof m->gqr);
    m->hid2 = s->hid2;
    m->paired_valid = s->paired_valid;
    m->intr = s->intr;
    m->vi = s->vi;
    m->si = s->si;
    m->ai = s->ai;
    *m->gx = *gx;
    m->video_valid = s->video_valid;
    m->video_info = s->video_info;
    m->video_info.struct_size = sizeof m->video_info;
    memcpy(m->ram,data+STATE_RAM,GC_HOMEBREW_RAM_SIZE);
    memcpy(m->video,data+STATE_VIDEO,GC_VIDEO_LATCH_BYTES);
    ++m->audio->generation;
    m->audio->end_serial = end;
    const uint8_t *p = data+STATE_AUDIO;
    for (uint64_t i = audio_oldest(m->audio); i < end; ++i, p += 20) {
        gc_audio_frame *f = &m->audio->frames[i % GC_AUDIO_CAPACITY_FRAMES];
        f->tick = state_read(p,8);
        f->period = (uint32_t)state_read(p+8,4);
        f->source_kind = (uint32_t)state_read(p+12,4);
        f->left = audio_sample(p+16);
        f->right = audio_sample(p+18);
    }
}

gc_status gc_restore_state(gc_machine *m, const void *buffer, size_t size) {
    size_t required;
    if (!buffer) return GC_INVALID_ARGUMENT;
    gc_status status = gc_state_size(m,&required);
    if (status != GC_OK) return status;
    if (size != required || audio_generation_exhausted(m)) return GC_INVALID_ARGUMENT;
    const uint8_t *in = buffer;
    if (memcmp(in,"GCSTATE1",8) || state_read(in+8,4) != 1 ||
        state_read(in+12,4) != STATE_SIZE || !state_zero(in+60,4)) return GC_INVALID_ARGUMENT;
    if (state_read(in+16,4) != (unsigned)m->profile || state_read(in+20,4) != m->state_dol_size ||
        memcmp(in+24,m->state_dol_digest,32)) return GC_UNSUPPORTED_CONTENT;
    if (state_read(in+56,4) != state_crc(in)) return GC_INVALID_ARGUMENT;
    gc_machine *s = gc_owned_calloc(1,sizeof *s);
    if (!s) return GC_OUT_OF_MEMORY;
    s->profile = m->profile;
    gc_gx gx = {0};
    uint64_t end = 0;
    const int valid = state_fields(s,&gx,&end,in,NULL) && state_cpu_valid(s) &&
                      state_video_valid(s,in+STATE_VIDEO) && state_si_valid(s) &&
                      state_gx_valid(&gx,s->ticks) && state_audio_valid(s,end,in+STATE_AUDIO);
    if (valid) state_commit(m,s,&gx,end,in);
    gc_owned_free(s);
    return valid ? GC_OK : GC_INVALID_ARGUMENT;
}
#endif
