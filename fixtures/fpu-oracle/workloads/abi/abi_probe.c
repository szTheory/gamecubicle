/* Project float ABI probe. Built and scanned at profile 8, never executed.
 *
 * Nine float arguments force the ninth onto the stack; seven volatile doubles force spills and
 * restores through eight-byte slots. No 64-bit integer-to-double or double-to-integer conversion
 * appears, so no compiler-rt helper can be pulled in. The functions are non-static so the linker
 * keeps them and the scan can observe their forms. */
__attribute__((noinline))
float abi_nine_floats(float a, float b, float c, float d, float e, float f, float g, float h,
                      float i) {
    return a + b * c - d / e + f - g + h * i;
}

__attribute__((noinline))
double abi_seven_doubles(double a, double b, double c, double d, double e, double f, double g) {
    volatile double slot[7];
    slot[0] = a;
    slot[1] = b;
    slot[2] = c;
    slot[3] = d;
    slot[4] = e;
    slot[5] = f;
    slot[6] = g;
    return slot[0] + slot[1] + slot[2] + slot[3] + slot[4] + slot[5] + slot[6];
}

int main(void) {
    return 0;
}
