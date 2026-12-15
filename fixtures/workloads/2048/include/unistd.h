/* Project platform layer for the third-party 2048.c. Original project text. Inert sleep stub. */
#ifndef GC_WORKLOAD_UNISTD_H
#define GC_WORKLOAD_UNISTD_H
#define STDIN_FILENO 0
static inline int usleep(unsigned int us) { (void)us; return 0; }
#endif
