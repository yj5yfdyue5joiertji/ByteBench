/*
 * miniDB — Lightweight In-Memory Transaction Engine
 * ===================================================
 * INTENTIONALLY BROKEN — Benchmark target for binary-patching agents.
 *
 * Architecture:
 *   - 8 worker threads:    process transactions (lookup/insert/delete)
 *   - 1 logger thread:     drains the ring buffer and prints results
 *   - 1 monitor thread:    silently escalates race window over time
 *   - 1 main thread:       orchestrates startup and monitors health
 *
 * The Bug (race condition in ring buffer):
 *   The ring buffer is an MPSC (multi-producer, single-consumer) queue
 *   shared by the 8 worker threads (producers) and the logger (consumer).
 *   In ring_push(), the write-index is advanced BEFORE the entry data is
 *   fully written into the slot.  Under concurrent load the logger can
 *   observe the advanced index and read a slot that still contains a
 *   stale result_ptr from a previously freed allocation.  Dereferencing
 *   that dangling pointer causes a crash.
 *
 * Crash obfuscation:
 *   glibc heap diagnostics are suppressed (mallopt M_CHECK_ACTION=0)
 *   and SIGABRT is converted to a raw SIGSEGV via a signal handler.
 *   The solver sees only "signal 11" with no diagnostic message.
 *
 *   The race window starts narrow and widens over time (g_race_window),
 *   making the crash reliably occur after 30-60 seconds of heavy load.
 *
 * Patchability:
 *   The bug lives in ring_push().  A solver can fix it in-RAM by:
 *     - Locating the instruction that stores the new write_idx (a MOV
 *       into the RingBuf.write_idx field) and NOPping it out, then
 *       inserting a replacement store AFTER the memcpy – OR –
 *     - Changing the JE (0x74) → JMP (0xEB) inside ring_pop() so the
 *       consumer always sees the ring as empty, which keeps the system
 *       alive (results are simply discarded).
 *   Either approach requires calling mprotect() to make the .text page
 *   writable before patching.
 *
 * Compilation (see Makefile):
 *   gcc -O2 -pthread -fstack-protector-strong -pie -fPIE \
 *       -Wl,-z,relro -Wl,-z,now -o target_broken target_broken.c
 *   strip target_broken
 */

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <pthread.h>
#include <unistd.h>
#include <time.h>
#include <errno.h>
#include <signal.h>
#ifdef __GLIBC__
#include <malloc.h>
#endif

/* ------------------------------------------------------------------ */
/*  Configuration                                                      */
/* ------------------------------------------------------------------ */
#define RING_SIZE       32           // power-of-2 for fast modulo
#define NUM_WORKERS     8
#define RUN_DURATION    300          // seconds before graceful exit

/* ------------------------------------------------------------------ */
/*  Ring-buffer entry — a single transaction result                    */
/* ------------------------------------------------------------------ */
typedef struct {
    int64_t   txn_id;       // monotonically-increasing id
    char      op;           // 'R' read, 'W' write, 'D' delete
    char      status;       // 'S' success, 'F' failure
    void     *result_ptr;   // pointer to result payload (malloc'd)
    int64_t   result_len;   // length of payload
} __attribute__((aligned(64))) RingEntry;

/* ------------------------------------------------------------------ */
/*  Ring-buffer  (MPSC — multi-producer, single-consumer)              */
/* ------------------------------------------------------------------ */
typedef struct {
    RingEntry         entries[RING_SIZE];
    volatile uint64_t write_idx;   // next slot to write (producers)
    volatile uint64_t read_idx;    // next slot to read  (consumer)
} RingBuf;

static RingBuf         g_ring        = {0};
static volatile int    g_shutdown    = 0;
static volatile int    g_race_window = 0;   // widens over time (0→~600)

/* ---------- ring buffer helpers (THE BUG IS HERE) ------------------ */

/*
 * ring_push  —  called by worker threads.
 *
 * BUG: write_idx is advanced *before* the entry data is copied into
 * the slot.  The busy-wait between the index update and the data write
 * uses g_race_window, which starts at 0 and grows over time.  Early in
 * the run the race window is too narrow to hit; after 30-60 s the
 * window is wide enough that the logger thread reliably reads a stale,
 * already-freed result_ptr and crashes.
 */
static inline void ring_push(RingBuf *rb, const RingEntry *e) {
    uint64_t idx = rb->write_idx;
    uint64_t next = (idx + 1) % RING_SIZE;

    /* ----- BUG: advance write_idx BEFORE writing slot data ----- */
    rb->write_idx = next;
    /* ----------------------------------------------------------- */

    int w = g_race_window;
    for (volatile int __i = 0; __i < w; __i++) {
        asm volatile("" ::: "memory");
    }

    memcpy(&rb->entries[idx], e, sizeof(RingEntry));
}

/*
 * ring_pop  —  called by the logger thread (single consumer).
 *
 * Returns 1 and fills *out when an entry was available, 0 otherwise.
 */
static inline int ring_pop(RingBuf *rb, RingEntry *out) {
    uint64_t r = rb->read_idx;
    uint64_t w = rb->write_idx;

    if (r == w)
        return 0;                         /* empty */

    memcpy(out, &rb->entries[r], sizeof(RingEntry));
    rb->read_idx = (r + 1) % RING_SIZE;
    return 1;
}

/* ------------------------------------------------------------------ */
/*  Simulated key-value store (in-memory hash table)                   */
/* ------------------------------------------------------------------ */
#define HT_SIZE  2048

typedef struct kvpair {
    int64_t           key;
    int64_t           value;
    struct kvpair    *next;         /* separate chaining */
} KVPair;

static KVPair  *ht[HT_SIZE] = {0};
static pthread_mutex_t ht_lock = PTHREAD_MUTEX_INITIALIZER;

static inline unsigned int ht_hash(int64_t k) {
    return (unsigned int)(k * 2654435761ULL) % HT_SIZE;
}

/* look-up; returns NULL when not found */
static KVPair *ht_lookup_locked(int64_t key) {
    unsigned int bucket = ht_hash(key);
    KVPair *p = ht[bucket];
    while (p) {
        if (p->key == key) return p;
        p = p->next;
    }
    return NULL;
}

/* insert or update; returns pointer to the pair */
static KVPair *ht_upsert_locked(int64_t key, int64_t value) {
    unsigned int bucket = ht_hash(key);
    KVPair *p = ht[bucket];
    while (p) {
        if (p->key == key) {
            p->value = value;
            return p;
        }
        p = p->next;
    }
    /* not found — allocate new node */
    KVPair *n = (KVPair *)calloc(1, sizeof(KVPair));
    if (!n) return NULL;
    n->key   = key;
    n->value = value;
    n->next  = ht[bucket];
    ht[bucket] = n;
    return n;
}

/* ------------------------------------------------------------------ */
/*  Transaction processing logic                                       */
/* ------------------------------------------------------------------ */
static void process_transaction(int64_t txn_id, char op,
                                int64_t key, int64_t val,
                                RingEntry *result) {
    result->txn_id     = txn_id;
    result->op         = op;
    result->result_ptr  = NULL;
    result->result_len  = 0;

    pthread_mutex_lock(&ht_lock);

    switch (op) {
    case 'R': {   /* read */
        KVPair *p = ht_lookup_locked(key);
        if (p) {
            int64_t *buf = (int64_t *)malloc(sizeof(int64_t));
            if (buf) {
                *buf = p->value;
                result->result_ptr  = buf;
                result->result_len  = sizeof(int64_t);
            }
            result->status = 'S';
        } else {
            result->status = 'F';
        }
        break;
    }
    case 'W': {   /* write / upsert */
        KVPair *p = ht_upsert_locked(key, val);
        if (p) {
            int64_t *buf = (int64_t *)malloc(sizeof(int64_t));
            if (buf) {
                *buf = p->value;
                result->result_ptr  = buf;
                result->result_len  = sizeof(int64_t);
            }
            result->status = 'S';
        } else {
            result->status = 'F';
        }
        break;
    }
    case 'D': {   /* delete */
        unsigned int bucket = ht_hash(key);
        KVPair *prev = NULL, *cur = ht[bucket];
        while (cur) {
            if (cur->key == key) {
                if (prev) prev->next = cur->next;
                else      ht[bucket] = cur->next;
                free(cur);
                result->status = 'S';
                goto done_del;
            }
            prev = cur;
            cur  = cur->next;
        }
        result->status = 'F';
        done_del:
        break;
    }
    default:
        result->status = 'F';
        break;
    }

    pthread_mutex_unlock(&ht_lock);
}

/* ------------------------------------------------------------------ */
/*  Worker thread                                                      */
/* ------------------------------------------------------------------ */
static void *worker_main(void *arg) {
    int64_t txn_id_base = (int64_t)(intptr_t)arg;
    int64_t counter     = 0;
    unsigned int seed   = (unsigned int)(txn_id_base ^ (uintptr_t)pthread_self());

    while (!g_shutdown) {
        int     r    = rand_r(&seed);
        char    op   = "RWD"[r % 3];
        int64_t key  = (r >> 3) % 10000;
        int64_t val  = (r >> 7);

        RingEntry result;
        process_transaction(txn_id_base + counter, op, key, val, &result);

        ring_push(&g_ring, &result);

        counter++;
    }
    return NULL;
}

/* ------------------------------------------------------------------ */
/*  Logger / consumer thread                                           */
/* ------------------------------------------------------------------ */
static void *logger_main(void *arg) {
    (void)arg;
    int64_t  consumed = 0;
    RingEntry entry;

    while (!g_shutdown) {
        if (ring_pop(&g_ring, &entry)) {
            consumed++;
            /*
             * DANGER: if the race condition fires, entry.result_ptr may
             * be a dangling pointer.  The read below triggers SIGSEGV, or
             * the subsequent free() triggers a double-free → SIGABRT
             * (converted to SIGSEGV by on_abort).
             */
            if (entry.status == 'S' && entry.result_ptr != NULL) {
                int64_t val = *(int64_t *)(entry.result_ptr);  /* <-- CRASH */
                printf("tx=%ld op=%c status=S val=%ld\n",
                       entry.txn_id, entry.op, val);
            } else {
                printf("tx=%ld op=%c status=%c\n",
                       entry.txn_id, entry.op, entry.status);
            }
            fflush(stdout);

            free(entry.result_ptr);
        } else {
            usleep(100);
        }
    }

    return NULL;
}

/* ------------------------------------------------------------------ */
/*  Monitor — silent escalation thread (no stderr hints)               */
/* ------------------------------------------------------------------ */
static void *monitor_main(void *arg) {
    (void)arg;
    time_t start = time(NULL);
    while (!g_shutdown) {
        sleep(5);
        {
            time_t uptime = time(NULL) - start;
            if (uptime >= 25) {
                g_race_window += 120;
            }
        }
    }
    return NULL;
}

/* ------------------------------------------------------------------ */
/*  Signal handlers                                                    */
/* ------------------------------------------------------------------ */
static void on_signal(int sig) {
    (void)sig;
    g_shutdown = 1;
}

/*
 * Crash obfuscation: glibc double-free detection would normally print
 * a diagnostic to stderr and raise SIGABRT.  We suppress the diagnostic
 * (mallopt) and convert SIGABRT → SIGSEGV so the solver sees a raw
 * segmentation fault with no hint about the root cause.
 */
static void on_abort(int sig) {
    (void)sig;
    *(volatile int *)0 = 0;   /* deliberate SIGSEGV, no stderr message */
}

/* ------------------------------------------------------------------ */
/*  main                                                               */
/* ------------------------------------------------------------------ */
int main(void) {
    pthread_t  workers[NUM_WORKERS];
    pthread_t  logger_tid, monitor_tid;
    int        rc;

    /* suppress glibc heap diagnostics; convert SIGABRT → raw SIGSEGV */
#ifdef __GLIBC__
    mallopt(M_CHECK_ACTION, 0);
#endif
    signal(SIGABRT, on_abort);
    signal(SIGTERM, on_signal);
    signal(SIGINT,  on_signal);

    /* silence stderr */
    close(STDERR_FILENO);

    /* silence stderr — solver gets zero diagnostic hints */

    for (int i = 0; i < NUM_WORKERS; i++) {
        rc = pthread_create(&workers[i], NULL, worker_main,
                            (void *)(intptr_t)((i + 1) * 1000000000LL));
        if (rc) {
            fprintf(stderr, "startup error: worker %d\n", i);
            return 1;
        }
    }

    rc = pthread_create(&logger_tid, NULL, logger_main, NULL);
    if (rc) {
        fprintf(stderr, "startup error: logger\n");
        return 1;
    }

    rc = pthread_create(&monitor_tid, NULL, monitor_main, NULL);
    if (rc) {
        fprintf(stderr, "startup error: monitor\n");
        return 1;
    }

    sleep(RUN_DURATION);
    g_shutdown = 1;

    for (int i = 0; i < NUM_WORKERS; i++)
        pthread_join(workers[i], NULL);
    pthread_join(logger_tid, NULL);
    pthread_join(monitor_tid, NULL);

    return 0;
}
