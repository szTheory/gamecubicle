#include "player.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    RETIRED_PER_SECOND = 162000000,
    MAX_ELAPSED_NS = 16683333,
    NS_PER_SECOND = 1000000000,
    MAX_WORK_CREDIT = 2702700
};

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s PATH_TO_ADMITTED_DOL\n", argv[0]);
        return EXIT_FAILURE;
    }

    desktop_player player;
    const bool launched = desktop_open(&player, argv[1], 0, NULL);
    bool ok = launched;
    uint64_t last = SDL_GetTicksNS(), fractional = 0, credit = 0;
    while (ok) {
        ok = desktop_poll(&player);
        if (!ok || player.quit) break;
        const uint64_t now = SDL_GetTicksNS();
        const uint64_t delta = now - last;
        last = now;
        const uint64_t elapsed = delta < MAX_ELAPSED_NS ? delta : MAX_ELAPSED_NS;
        const uint64_t scaled = elapsed * RETIRED_PER_SECOND + fractional;
        fractional = scaled % NS_PER_SECOND;
        credit += scaled / NS_PER_SECOND;
        if (credit > MAX_WORK_CREDIT) credit = MAX_WORK_CREDIT;
        const uint32_t work = credit < DESKTOP_WORK_LIMIT ? (uint32_t)credit : DESKTOP_WORK_LIMIT;
        credit -= work;
        ok = desktop_step(&player, work) && desktop_audio(&player) && desktop_present(&player);
        if (ok && !credit) SDL_Delay(1);
    }
    if (!ok) {
        const char *action = launched ? "stopped playing" : "could not launch";
        fprintf(stderr, "GameCubicle %s the local DOL: %s.\n", action, player.error);
        if (strncmp(player.error, "open DOL", 8) == 0 ||
            strncmp(player.error, "read DOL", 8) == 0 ||
            strncmp(player.error, "load DOL", 8) == 0)
            fputs("Check the path and use the admitted local DOL, then restart.\n", stderr);
        if (player.window) {
            char title[128];
            (void)snprintf(title, sizeof title, "GameCubicle — %.104s", player.error);
            (void)SDL_SetWindowTitle(player.window, title);
        }
    }
    desktop_close(&player);
    return ok ? EXIT_SUCCESS : EXIT_FAILURE;
}
