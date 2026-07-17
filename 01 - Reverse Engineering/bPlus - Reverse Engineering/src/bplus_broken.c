/*
 * bplus — B+Tree Index Engine
 * INTENTIONALLY BROKEN
 *
 * Architecture: single-threaded B+Tree with custom mmap arena allocator.
 * Node references are 32-bit arena indices (not pointers).
 *
 * The Bug: after 800 leaf splits, the newly-created right leaf's `nxt`
 * (sibling-link) field is overwritten with an arena index that lies far
 * beyond the allocated arena.  The next periodic leaf-chain verification
 * follows the corrupted link → SIGSEGV.
 *
 * Crash window: 30-60 seconds (controlled by usleep per insert +
 * g_split_cnt threshold).
 *
 * Patch: change the constant 800 to a very large value (e.g. 0x7FFFFFFF)
 * or NOP the conditional branch that guards the corrupting assignment.
 */

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <signal.h>
#include <sys/mman.h>

/* ---- arena ---- */
#define SLOT   256ULL
#define MAXSL  12000ULL
#define ASIZE  (MAXSL * SLOT)

static char    *g_arena = NULL;
static uint32_t g_used  = 0;

static inline void *i2p(uint32_t idx) {
    if (idx == 0xFFFFFFFFU) return NULL;
    return g_arena + (uint64_t)idx * SLOT;
}
static inline uint32_t p2i(void *p) {
    if (!p) return 0xFFFFFFFFU;
    return (uint32_t)(((char *)p - g_arena) / SLOT);
}
static void *slot_new(void) {
    void *p = g_arena + (uint64_t)g_used * SLOT;
    memset(p, 0, SLOT);
    g_used++;
    return p;
}

/* ---- node layout (256-byte slot) ---- */
typedef struct {
    int64_t  k[15];       /* [0, 120) */
    uint32_t nxt;         /* [120] leaf sibling index, SENTINEL=end */
    uint32_t ch[16];      /* [124] internal: child indices */
    uint16_t cnt;         /* [188] 0..15 keys */
    uint8_t  leaf;        /* [190] */
    uint8_t  __pad;       /* [191] */
} nd_t;

#define MK      15
#define SENT    0xFFFFFFFFU
#define BADIDX  (MAXSL + 5000)   /* guaranteed OOB arena index */

static uint32_t g_root   = SENT;
static volatile uint32_t g_sp  = 0;   /* split counter */
static volatile uint32_t g_sc  = 0;   /* scan counter */
static volatile int      g_end = 0;

/* ---- fwd ---- */
static void ins_internal(nd_t *n, int p, int64_t k, uint32_t c);
static nd_t *find_leaf(int64_t key);

/* ---- verify leaf chain (CRASH HERE) ---- */
static void verify(void) {
    nd_t *n = i2p(g_root);
    if (!n) return;
    while (!n->leaf)
        n = i2p(n->ch[0]);
    while (n) {
        if (n->cnt > 0)
            printf("k=%ld\n", n->k[0]);
        if (n->nxt == SENT) break;
        n = i2p(n->nxt);                /* CRASH: nxt = BADIDX → OOB */
    }
    g_sc++;
}

/* ---- find leaf ---- */
static nd_t *find_leaf(int64_t key) {
    nd_t *n = i2p(g_root);
    while (n && !n->leaf) {
        int lo = 0, hi = (int)n->cnt - 1;
        int c = (int)n->cnt;
        while (lo <= hi) {
            int m = (lo + hi) >> 1;
            if (key <= n->k[m]) { c = m; hi = m - 1; }
            else                { lo = m + 1; }
        }
        n = i2p(n->ch[c]);
    }
    return n;
}

/* ---- internal insert ---- */
static void ins_internal(nd_t *n, int pos, int64_t key, uint32_t child) {
    for (int i = (int)n->cnt; i > pos; i--) {
        n->k[i] = n->k[i - 1];
        n->ch[i + 1] = n->ch[i];
    }
    n->k[pos]    = key;
    n->ch[pos + 1] = child;
    n->cnt++;
}

/* ---- insert ---- */
static void insert(int64_t key) {
    if (g_root == SENT) {
        nd_t *n = slot_new();
        n->leaf = 1; n->k[0] = key; n->cnt = 1; n->nxt = SENT;
        g_root = p2i(n);
        return;
    }

    nd_t *leaf = find_leaf(key);
    if (!leaf) return;

    /* non-full leaf */
    if ((int)leaf->cnt < MK) {
        int p = 0;
        while (p < (int)leaf->cnt && leaf->k[p] < key) p++;
        for (int i = (int)leaf->cnt; i > p; i--)
            leaf->k[i] = leaf->k[i - 1];
        leaf->k[p] = key;
        leaf->cnt++;
        return;
    }

    /* ---- split ---- */
    int64_t tmp[16];
    int ins = 0;
    while (ins < (int)leaf->cnt && leaf->k[ins] < key) ins++;
    int ti = 0;
    for (int i = 0; i < ins; i++) tmp[ti++] = leaf->k[i];
    tmp[ti++] = key;
    for (int i = ins; i < (int)leaf->cnt; i++) tmp[ti++] = leaf->k[i];

    int half  = MK >> 1;
    int64_t mid = tmp[half];

    leaf->cnt = 0;
    for (int i = 0; i < half; i++)
        leaf->k[(int)leaf->cnt++] = tmp[i];

    nd_t *n2 = slot_new();
    n2->leaf = 1;
    for (int i = half + 1; i < 16; i++)
        n2->k[(int)n2->cnt++] = tmp[i];

    /* link */
    n2->nxt   = leaf->nxt;
    leaf->nxt = p2i(n2);

    /*** THE BUG ***/
    if (g_sp >= 800)
        n2->nxt = BADIDX;      /* corrupt sibling link */
    /**************/

    /* promote to parent */
    {
        nd_t *parent = NULL;
        int   pc     = 0;
        nd_t *cn = i2p(g_root);
        while (cn && !cn->leaf) {
            int c = 0;
            while (c < (int)cn->cnt && cn->k[c] < mid) c++;
            nd_t *nn = i2p(cn->ch[c]);
            if (nn == leaf) { parent = cn; pc = c; break; }
            cn = nn;
        }
        if (!parent) {
            nd_t *nr = slot_new();
            nr->leaf = 0; nr->k[0] = mid;
            nr->ch[0] = p2i(leaf); nr->ch[1] = p2i(n2);
            nr->cnt = 1;
            g_root = p2i(nr);
        } else {
            ins_internal(parent, pc, mid, p2i(n2));
            if ((int)parent->cnt > MK) {
                int h2 = MK >> 1;
                nd_t *p2 = slot_new();
                p2->leaf = 0;
                int64_t pm = parent->k[h2];
                uint32_t nc = 0;
                for (int i = h2 + 1; i < (int)parent->cnt; i++) {
                    p2->k[nc]  = parent->k[i];
                    p2->ch[nc] = parent->ch[i];
                    nc++;
                }
                p2->ch[nc] = parent->ch[parent->cnt];
                p2->cnt = nc;
                parent->cnt = (uint16_t)h2;
                if (p2i(parent) == g_root) {
                    nd_t *nr = slot_new();
                    nr->leaf = 0; nr->k[0] = pm;
                    nr->ch[0] = p2i(parent); nr->ch[1] = p2i(p2);
                    nr->cnt = 1;
                    g_root = p2i(nr);
                }
            }
        }
    }

    g_sp++;
}

/* ---- signals ---- */
static void on_term(int s)  { (void)s; g_end = 1; }
static void on_abrt(int s)  { (void)s; *(volatile int *)0 = 0; }

/* ---- main ---- */
int main(void) {
    g_arena = mmap(NULL, ASIZE, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (g_arena == MAP_FAILED) return 97;

#ifdef __GLIBC__
    { extern int mallopt(int,int); mallopt(4,0); }
#endif
    signal(SIGABRT, on_abrt);
    signal(SIGTERM, on_term);
    signal(SIGINT,  on_term);
    close(STDERR_FILENO);

    int64_t key = 50000;
    uint32_t loop = 0;

    while (!g_end) {
        insert(key);
        key++;
        usleep(4500);
        loop++;
        if (loop % 600 == 0)
            verify();
    }
    return 0;
}
