/* Project platform layer for the third-party 2048.c. Original project text. Inert terminal stubs. */
#ifndef GC_WORKLOAD_TERMIOS_H
#define GC_WORKLOAD_TERMIOS_H
#define TCSANOW 0
#define ICANON 2u
#define ECHO 8u
struct termios { unsigned int c_lflag; };
static inline int tcgetattr(int fd, struct termios *t) { (void)fd; t->c_lflag = 0; return 0; }
static inline int tcsetattr(int fd, int when, const struct termios *t) { (void)fd; (void)when; (void)t; return 0; }
#endif
