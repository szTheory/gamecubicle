#ifndef GC_TEST_AI_H
#define GC_TEST_AI_H
#include <stddef.h>
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"
int gc_test_ai_pcm(const gc_machine *machine,uint8_t out[32],uint64_t *captures);
#endif
