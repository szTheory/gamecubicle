#ifndef GC_VI_H
#define GC_VI_H
#include "gamecubicle/gamecubicle.h"

/* homebrew-vi-1 time-model constants (private; no exported symbol).
 * K (GC_TICKS_PER_RETIRED) is a versioned model constant, never a hardware cycle count:
 * ticks advance by K per retired instruction and GC_TIME_MODEL_VERSION changes whenever
 * that mapping, the time-base divisor or the tick rate changes. The tick rate is the
 * 486 MHz core clock figure; the time base counts at one twelfth of it (40.5 MHz). */
#define GC_TICKS_PER_RETIRED 3u
#define GC_TICKS_PER_TIMEBASE 12u
#define GC_TIME_MODEL_VERSION 1u
#define GC_TICKS_PER_SECOND 486000000u

#endif
