#ifndef GC_TEST_AI_H
#define GC_TEST_AI_H
#include <stddef.h>
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"
int gc_test_ai_pcm(const gc_machine *machine,uint8_t out[32],uint64_t *captures);
int gc_test_ai_set_ticks(gc_machine *machine,uint64_t ticks);
int gc_test_ai_snapshot(const gc_machine *machine,uint32_t *count,uint32_t *compare,uint32_t *control,
                        uint64_t *anchor,uint64_t *events,uint64_t *slices);
enum { GC_TEST_AI_COMPARE_EVENT=1, GC_TEST_AI_DMA_EVENT=2, GC_TEST_AI_VI_EVENT=3 };
int gc_test_ai_schedule_tie(gc_machine *machine);
size_t gc_test_ai_order(const gc_machine *machine,uint8_t *out,size_t capacity);
int gc_test_ai_schedule_target_store(gc_machine *machine);
int gc_test_ai_schedule_earlier_compare_store(gc_machine *machine, unsigned form);
int gc_test_ai_schedule_control_enable_store(gc_machine *machine);
int gc_test_ai_enable_interrupt_hot_path(gc_machine *machine);
uint64_t gc_test_ai_settle_calls(const gc_machine *machine);
int gc_test_ai_schedule_write_at_capture(gc_machine *machine);
int gc_test_ai_dma_snapshot(const gc_machine *machine,uint64_t *current,uint32_t *remaining,
                            uint32_t *status,uint64_t *refusals,uint64_t *due);
int gc_test_audio_set_generation(gc_machine *machine, uint64_t generation);
uint64_t gc_test_audio_ring_hash(const gc_machine *machine);
int gc_test_audio_flip_oldest_sample(gc_machine *machine);
#endif
