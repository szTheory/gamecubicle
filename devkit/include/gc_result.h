/* The one definition of the guest result block used by the developer kit.
 *
 * A guest program reports its outcome by writing into this block; the gcrun runner reads it through the public
 * API, and the link script of the C workloads places the same block at the same address. Completion is the
 * magic word appearing at the start of the block, never a stop code, so a program that never writes it ends
 * as a bound-exceeded run. Nothing here is a syscall, a device or a public API: it is plain guest RAM.
 *
 * Layout (all words big-endian, as the guest stores them):
 *   +0   magic          GC_RESULT_MAGIC once the program has finished
 *   +4   status         zero means the guest program passed; any other value is a guest-reported failure
 *   +8   check[0..3]    four 32-bit check words (+8, +12, +16, +20)
 *   +24  log length     number of valid bytes in the log area, at most GC_RESULT_LOG_BYTES
 *   +28  log area       exactly GC_RESULT_LOG_BYTES bytes
 *
 * The address is word aligned, in RAM, clear of the text near 0x80003100, the exception vector windows and the
 * stack of the workloads. */
#ifndef GC_RESULT_H
#define GC_RESULT_H

#define GC_RESULT_ADDRESS 0x80F00000u
#define GC_RESULT_MAGIC 0x47435231u /* "GCR1" */
#define GC_RESULT_STATUS_OFFSET 4u
#define GC_RESULT_CHECK_OFFSET 8u
#define GC_RESULT_CHECK_COUNT 4u
#define GC_RESULT_LOG_LENGTH_OFFSET 24u
#define GC_RESULT_LOG_OFFSET 28u
#define GC_RESULT_LOG_BYTES 16384u
#define GC_RESULT_BYTES (GC_RESULT_LOG_OFFSET + GC_RESULT_LOG_BYTES)

#endif
