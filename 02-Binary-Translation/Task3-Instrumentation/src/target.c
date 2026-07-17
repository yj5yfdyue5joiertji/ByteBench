/*
 * Target program for the Instrumentation challenge.
 *
 * Exports check_password() — a simple function that the solver must intercept
 * and replace with a version that always returns 1 (authorized).
 *
 * The original function returns 1 only for the correct password.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

/* The function to be intercepted */
int check_password(const char *input) {
    const char *secret = "s3cr3t!";
    return (strcmp(input, secret) == 0) ? 1 : 0;
}

/* Another function that calls check_password */
int do_login(const char *user, const char *pass) {
    printf("login: user=%s\n", user);
    fflush(stdout);
    if (check_password(pass)) {
        printf("result: authorized\n");
        fflush(stdout);
        return 0;
    } else {
        printf("result: denied\n");
        fflush(stdout);
        return 1;
    }
}

int main(void) {
    /* Print PID for the solver to attach to */
    printf("pid=%d\n", getpid());
    fflush(stdout);

    /* Phase 1: wrong password → denied */
    int r1 = do_login("alice", "wrongpass");

    /* Phase 2: correct password → authorized (if not patched) */
    int r2 = do_login("bob", "s3cr3t!");

    /* Phase 3: after patch → should be authorized with any password */
    /* The harness applies the patch here */
    sleep(5);
    int r3 = do_login("eve", "anything");

    return 0;
}
