/* Workload platform layer shim. Original project text.
 * Declarations only: the scalar skeeto workload is built in a later plan, and the SIMD variants
 * are never compiled. Nothing here is implemented yet. */
#ifndef GC_WORKLOAD_GETOPT_H
#define GC_WORKLOAD_GETOPT_H

struct option {
    const char *name;
    int has_arg;
    int *flag;
    int val;
};

int getopt(int argc, char *const argv[], const char *optstring);
extern char *optarg;
extern int optind;
extern int opterr;
extern int optopt;

#endif
