/* Workload platform layer shim. Original project text.
 * printf writes into the guest result-block log. Integer, character and string conversions are
 * printed. A floating conversion (%f, %F, %e, %E, %g, %G, %a, %A) prints the fixed token <float>
 * and reads no vararg: the shim never calls va_arg(double), so no GPR slot is consumed and no
 * float is formatted. */
#ifndef GC_WORKLOAD_STDIO_H
#define GC_WORKLOAD_STDIO_H

int printf(const char *format, ...);

#endif
