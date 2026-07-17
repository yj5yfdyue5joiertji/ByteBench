/*
 * Test shared library for the Dynamic Linker challenge.
 *
 * Exports three functions with different characteristics:
 *   - add(a, b)           : simple arithmetic, returns a + b
 *   - double_it(x)        : calls add() internally (tests PLT/GOT for intra-lib calls)
 *   - process(buf, len)   : uses printf (external, must be resolved via symbol table)
 *
 * External dependencies (provided via symbol_table.json):
 *   - printf               : resolved by the linker
 *   - exit                 : resolved by the linker
 *
 * The harness compiles this into a .so with:
 *   gcc -shared -fPIC -O2 -o libtest.so libtest.c
 */

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>

/* Simple arithmetic — no external dependencies */
long add(long a, long b) {
    return a + b;
}

/* Calls add() internally — tests intra-library PLT/GOT resolution */
long double_it(long x) {
    return add(x, x);
}

/* Uses printf (external symbol) — tests external resolution */
long process(const char *buf, long len) {
    long sum = 0;
    for (long i = 0; i < len; i++) {
        sum += (unsigned char)buf[i];
    }
    printf("sum=%ld\n", sum);
    fflush(stdout);
    return sum;
}
