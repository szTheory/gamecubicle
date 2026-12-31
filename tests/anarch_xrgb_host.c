/* Host build of the Anarch platform file that writes the pictures themselves, for tools/anarch_xrgb.py. Test code,
 * never shipped.
 *
 *   anarch_xrgb_host TAPE SEGMENT
 *
 * It plays one segment as anarch_host.c does, with that file's tape reader and platform layer, and writes each
 * presented 320x240 picture to stdout as its 153,600 YUYV bytes, the high byte of each halfword first, frame after
 * frame. It uses no emulator header and reads no DOL. */
#define main anarch_host_table_main /* that file is kept as recorded; this one brings its own main */
#include "anarch_host.c"
#undef main

static uint8_t bytes[GC_VIDEO_WIDTH * GC_VIDEO_HEIGHT * 2];

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: anarch_xrgb_host TAPE SEGMENT\n");
        return 1;
    }
    read_tape(argv[1]);
    const segment *s = NULL;
    for (unsigned i = 0; i < segment_count; ++i)
        if (!strcmp(segments[i].name, argv[2])) s = &segments[i];
    if (!s) {
        fprintf(stderr, "anarch_xrgb_host: the tape has no segment %s\n", argv[2]);
        return 1;
    }
    anarch_boot();
    for (unsigned i = 0; i < s->count; ++i) {
        const entry *e = &entries[s->first + i];
        held = e->buttons;
        held_sticks = (uint32_t)e->x << 8 | e->y;
        anarch_frame();
        const uint16_t *picture = screens[drawing ^ 1u];
        for (unsigned n = 0; n < GC_VIDEO_WIDTH * GC_VIDEO_HEIGHT; ++n) {
            bytes[2 * n] = (uint8_t)(picture[n] >> 8);
            bytes[2 * n + 1] = (uint8_t)picture[n];
        }
        if (fwrite(bytes, 1, sizeof bytes, stdout) != sizeof bytes) return 1;
    }
    return fflush(stdout) || ferror(stdout) ? 1 : 0;
}
