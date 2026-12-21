/* Workload platform layer shim. Original project text.
 * sqrtf is the project Newton implementation in the workload libc.c: finite positive inputs are
 * within one ulp of the correctly rounded square root, a non-positive or NaN input returns zero,
 * and +inf returns +inf. The trig functions are declared only so HandmadeMath.h's unused static
 * inline bodies type-check; no trig category is compiled and none is defined, so a trig reference
 * would fail the link rather than run. */
#ifndef GC_WORKLOAD_MATH_H
#define GC_WORKLOAD_MATH_H

float sqrtf(float x);
float sinf(float x);
float cosf(float x);
float tanf(float x);
float acosf(float x);

#endif
