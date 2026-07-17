/*
 * Test programs for the Binary Translator challenge.
 * Each function is compiled to position-independent x86-64.
 * The harness extracts the machine code bytes and provides them
 * as the input to the solver's translator.
 *
 * Functions follow a simple ABI:
 *   args in RDI, RSI, RDX (up to 3)
 *   return value in RAX
 *   callee-save: RBX, RBP, R12-R15
 *   stack: aligned to 16 bytes at call site
 */

/* Test 1: add(a,b) — simple arithmetic, no branches */
long add(long a, long b) { return a + b; }

/* Test 2: factorial(n) — loop + conditional branch */
long factorial(long n) {
    long r = 1;
    for (long i = 2; i <= n; i++) r *= i;
    return r;
}

/* Test 3: max(a,b) — conditional move or branch */
long max(long a, long b) { return (a > b) ? a : b; }

/* Test 4: sum_array(int *arr, long len) — loop + memory load */
long sum_array(int *arr, long len) {
    long s = 0;
    for (long i = 0; i < len; i++) s += arr[i];
    return s;
}

/* Test 5: fibonacci(n) — recursion (CALL/RET) */
long fibonacci(long n) {
    if (n <= 1) return n;
    return fibonacci(n - 1) + fibonacci(n - 2);
}
