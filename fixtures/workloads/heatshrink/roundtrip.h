/* Shared heatshrink round-trip runner, compiled for the guest and for the host. Original project text. */
#ifndef RT_ROUNDTRIP_H
#define RT_ROUNDTRIP_H

#define RT_CASE_COUNT 5u

/* Receives one NUL-terminated output line (ending in a newline). */
typedef void (*rt_emit_fn)(const char *line);

/* Runs the cases whose bit is set in mask (bit 0 = empty, 1 = one, 2 = run, 3 = random, 4 = text), emitting one
 * line per case. Returns the number of cases that did not round-trip, or 1000 plus the failure count when the
 * input shape is wrong. */
unsigned rt_run(rt_emit_fn emit, unsigned mask);

#endif
