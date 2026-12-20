/* Project platform layer for the third-party 2048.c. Original project text. Inert clock stub. */
#ifndef GC_WORKLOAD_TIME_H
#define GC_WORKLOAD_TIME_H
typedef long time_t;
static inline time_t time(time_t *t) { if (t) *t = 0; return 0; }
#endif
