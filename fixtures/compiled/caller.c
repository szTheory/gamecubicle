volatile unsigned int compiled_input = 6;
volatile unsigned int compiled_mailbox;
extern unsigned int compiled_callee(unsigned int value);
__attribute__((noinline)) unsigned int compiled_caller(void) {
    volatile unsigned int frame = compiled_input;
    return compiled_callee(frame) + 11u;
}
