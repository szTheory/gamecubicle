/* Shared heatshrink round-trip runner. Original project text.
 *
 * The same file is compiled for the guest (kit shims, static configuration) and for the host. It builds five seeded
 * inputs, compresses each with the static encoder, decompresses with the static decoder, compares the decoded bytes
 * with the input and emits one text line per case:
 *   case=NAME in=N comp=N dec=N rt=0|1 comp_hex=...
 * Only the emit function differs between guest and host. Seed 0x46485331, xorshift32 (13, 17, 5). */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "heatshrink_encoder.h"
#include "heatshrink_decoder.h"
#include "roundtrip.h"

#define SEED 0x46485331u
#define IN_MAX 1024u
#define COMP_MAX 1536u
#define DEC_MAX (IN_MAX + 64u) /* room past the input so a too-long decode is seen, not clipped */
#define LINE_MAX_BYTES 4096u

static heatshrink_encoder enc;
static heatshrink_decoder dec;
static uint8_t input[IN_MAX];
static uint8_t comp[COMP_MAX];
static uint8_t decoded[DEC_MAX];
static char line[LINE_MAX_BYTES];

static uint32_t rng_state;

static void rng_seed(void) { rng_state = SEED; }

static uint32_t rng_next(void) {
    uint32_t x = rng_state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    rng_state = x;
    return x;
}

static const char *const WORDS[16] = {"the ", "gamecubicle ", "cube ", "machine ", "guest ", "host ", "of ", "and ",
                                      "byte ", "window ", "match ", "literal ", "stream ", "round ", "trip ", "pad "};

static const char *const NAMES[RT_CASE_COUNT] = {"empty", "one", "run", "random", "text"};

static size_t make_input(unsigned c) {
    size_t n = 0, i;
    rng_seed();
    switch (c) {
    case 0:
        return 0;
    case 1:
        input[0] = (uint8_t)(rng_next() >> 24);
        return 1;
    case 2:
        for (i = 0; i < 512; i++) input[i] = 0x5A;
        return 512;
    case 3:
        for (i = 0; i < 512; i++) input[i] = (uint8_t)(rng_next() >> 24);
        return 512;
    default:
        while (n < IN_MAX) {
            const char *w = WORDS[(rng_next() >> 24) & 15u];
            while (*w && n < IN_MAX) input[n++] = (uint8_t)*w++;
        }
        return n;
    }
}

/* Returns the compressed length, or (size_t)-1 on an API error or overflow. */
static size_t compress(const uint8_t *in, size_t n) {
    size_t sunk = 0, out = 0, got;
    heatshrink_encoder_reset(&enc);
    while (sunk < n) {
        size_t cnt = 0;
        if (heatshrink_encoder_sink(&enc, (uint8_t *)in + sunk, n - sunk, &cnt) < 0) return (size_t)-1;
        sunk += cnt;
        HSE_poll_res pr;
        do {
            if (out >= COMP_MAX) return (size_t)-1;
            got = 0;
            pr = heatshrink_encoder_poll(&enc, comp + out, COMP_MAX - out, &got);
            if (pr < 0) return (size_t)-1;
            out += got;
        } while (pr == HSER_POLL_MORE);
    }
    for (;;) {
        HSE_finish_res fr = heatshrink_encoder_finish(&enc);
        if (fr < 0) return (size_t)-1;
        HSE_poll_res pr;
        do {
            if (out >= COMP_MAX) return (size_t)-1;
            got = 0;
            pr = heatshrink_encoder_poll(&enc, comp + out, COMP_MAX - out, &got);
            if (pr < 0) return (size_t)-1;
            out += got;
        } while (pr == HSER_POLL_MORE);
        if (fr == HSER_FINISH_DONE) break;
    }
    return out;
}

static size_t decompress(const uint8_t *in, size_t n) {
    size_t sunk = 0, out = 0, got;
    heatshrink_decoder_reset(&dec);
    while (sunk < n) {
        size_t cnt = 0;
        if (heatshrink_decoder_sink(&dec, (uint8_t *)in + sunk, n - sunk, &cnt) < 0) return (size_t)-1;
        sunk += cnt;
        HSD_poll_res pr;
        do {
            if (out >= DEC_MAX) return (size_t)-1;
            got = 0;
            pr = heatshrink_decoder_poll(&dec, decoded + out, DEC_MAX - out, &got);
            if (pr < 0) return (size_t)-1;
            out += got;
        } while (pr == HSDR_POLL_MORE);
    }
    for (;;) {
        HSD_finish_res fr = heatshrink_decoder_finish(&dec);
        if (fr < 0) return (size_t)-1;
        if (fr == HSDR_FINISH_DONE) break;
        {
            HSD_poll_res pr;
            do {
                if (out >= DEC_MAX) return (size_t)-1;
                got = 0;
                pr = heatshrink_decoder_poll(&dec, decoded + out, DEC_MAX - out, &got);
                if (pr < 0) return (size_t)-1;
                out += got;
            } while (pr == HSDR_POLL_MORE);
        }
    }
    return out;
}

static size_t put_str(size_t p, const char *s) {
    while (*s && p < LINE_MAX_BYTES - 1) line[p++] = *s++;
    return p;
}

static size_t put_dec(size_t p, size_t v) {
    char t[12];
    int k = 0;
    if (v == 0) t[k++] = '0';
    while (v > 0 && k < 11) {
        t[k++] = (char)('0' + (int)(v % 10u));
        v /= 10u;
    }
    while (k > 0 && p < LINE_MAX_BYTES - 1) line[p++] = t[--k];
    return p;
}

unsigned rt_run(rt_emit_fn emit, unsigned mask) {
    static const char HEX[] = "0123456789abcdef";
    unsigned c, failed = 0;
    for (c = 0; c < RT_CASE_COUNT; c++) {
        size_t n, cn, dn, p, i;
        int rt;
        if (!(mask & (1u << c))) continue;
        n = make_input(c);
        cn = compress(input, n);
        dn = (cn == (size_t)-1) ? (size_t)-1 : decompress(comp, cn);
        rt = (cn != (size_t)-1 && dn == n && (n == 0 || memcmp(decoded, input, n) == 0)) ? 1 : 0;
        if (!rt) failed++;
        p = put_str(0, "case=");
        p = put_str(p, NAMES[c]);
        p = put_str(p, " in=");
        p = put_dec(p, n);
        p = put_str(p, " comp=");
        p = put_dec(p, cn == (size_t)-1 ? 0 : cn);
        p = put_str(p, " dec=");
        p = put_dec(p, dn == (size_t)-1 ? 0 : dn);
        p = put_str(p, rt ? " rt=1" : " rt=0");
        p = put_str(p, " comp_hex=");
        if (cn != (size_t)-1) {
            for (i = 0; i < cn && p + 2 < LINE_MAX_BYTES - 1; i++) {
                line[p++] = HEX[comp[i] >> 4];
                line[p++] = HEX[comp[i] & 15u];
            }
        }
        line[p++] = '\n';
        line[p] = 0;
        emit(line);
    }
    return failed;
}
