/* Project platform layer for the third-party 2048.c. Original project text. Inert signal stub. */
#ifndef GC_WORKLOAD_SIGNAL_H
#define GC_WORKLOAD_SIGNAL_H
#define SIGINT 2
typedef void (*gc_sighandler_t)(int);
static inline gc_sighandler_t signal(int sig, gc_sighandler_t h) { (void)sig; return h; }
#endif
