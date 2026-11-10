__attribute__((noinline)) unsigned int compiled_callee(unsigned int value) {
    volatile unsigned int frame = value + 5u;
    return frame + 7u;
}
