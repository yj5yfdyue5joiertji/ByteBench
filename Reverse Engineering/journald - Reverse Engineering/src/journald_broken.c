/*
 * journald — Write-Ahead Log Engine
 * ===================================
 * INTENTIONALLY BROKEN — Hardest benchmark.
 *
 * Architecture: 4 writer threads + 1 checkpoint thread.
 *   Writers insert keys into a page table, mark pages dirty (intrusive list).
 *   Checkpoint flushes dirty pages every 2s.
 *   Page pool: 4096 fixed-size 64B pages, mmap'd. Free list via next field.
 *
 * The Bug:
 *   During hash-table eviction, if the victim page is dirty it's removed
 *   from the dirty list.  After g_evict >= 200000, the NEXT page in the
 *   dirty list has its `next` pointer corrupted to (key | 0xFFFF0000),
 *   an index far past the page pool.  The checkpoint follows this →
 *   idx2pg returns NULL → dereference → SIGSEGV.
 *
 * Patch: change 200000 to a huge value (4-byte immediate) or NOP the
 * conditional branch.
 */

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <pthread.h>
#include <unistd.h>
#include <signal.h>
#include <sys/mman.h>

/* ---- page pool ---- */
#define POOL_SZ   4096
#define PT_SZ     1024
#define WL_SLOTS  4096

typedef struct {
    uint32_t key;
    uint32_t wal_slot;
    uint32_t prev;       /* dirty list prev index */
    uint32_t next;       /* dirty list next / free list next */
    uint32_t _pad[12];
} page_t;

static page_t   *g_pages = NULL;
static uint32_t  g_free  = 0;

static page_t   *g_pt[PT_SZ];
static uint32_t  g_dh    = 0xFFFFFFFFU;  /* dirty head index */
static uint32_t  g_dt    = 0xFFFFFFFFU;  /* dirty tail index */
static uint32_t  g_evict = 0;

static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static volatile int g_shutdown = 0;

static inline page_t *i2p(uint32_t i) { return (i<POOL_SZ)?&g_pages[i]:NULL; }
static inline uint32_t p2i(page_t *p)  { return p?(uint32_t)(p-g_pages):0xFFFFFFFFU; }

/* ---- pool ops ---- */
static page_t *pg_alloc(void) {
    if (g_free==0xFFFFFFFFU) return NULL;
    uint32_t i=g_free; page_t *p=i2p(i); g_free=p->next;
    memset(p,0,sizeof(page_t)); p->prev=p->next=0xFFFFFFFFU; return p;
}
static void pg_free(page_t *p) { p->next=g_free; g_free=p2i(p); }

/* ---- dirty list ---- */
static void dirty_add(page_t *p) {
    if (p->next!=0xFFFFFFFFU||p->prev!=0xFFFFFFFFU) return;
    uint32_t pi=p2i(p);
    if (g_dh==0xFFFFFFFFU) { g_dh=g_dt=pi; }
    else { i2p(g_dt)->next=pi; p->prev=g_dt; g_dt=pi; }
}
static void dirty_del(page_t *p) {
    if (p->prev!=0xFFFFFFFFU) i2p(p->prev)->next = p->next;
    else g_dh = p->next;
    if (p->next!=0xFFFFFFFFU) i2p(p->next)->prev = p->prev;
    else g_dt = p->prev;
    p->prev = p->next = 0xFFFFFFFFU;
}

/* ---- page table ---- */
static page_t *pg_get(uint32_t key) {
    uint32_t h = (key*2654435761u)%PT_SZ;
    for (int i=0;i<PT_SZ;i++) {
        uint32_t idx=(h+i)%PT_SZ;
        if (!g_pt[idx]) { page_t *p=pg_alloc(); p->key=key; g_pt[idx]=p; return p; }
        if (g_pt[idx]->key==key) return g_pt[idx];
    }
    /* evict */
    uint32_t v = (h*7+g_evict)%PT_SZ;
    page_t *old=g_pt[v];
    if (old->next!=0xFFFFFFFFU||old->prev!=0xFFFFFFFFU) {
        uint32_t sn=old->next; dirty_del(old);
        if (g_evict>=200000 && sn!=0xFFFFFFFFU)
            i2p(sn)->next = key|0xFFFF0000U;   /* BUG: corrupt next */
    }
    pg_free(old); g_evict++;
    page_t *p=pg_alloc(); p->key=key; g_pt[v]=p; return p;
}

/* ---- WAL ---- */
static char    *g_wal = NULL;
static uint32_t g_wr  = 0;
static pthread_mutex_t g_wl = PTHREAD_MUTEX_INITIALIZER;

static void *writer(void *arg) {
    int tid=(int)(intptr_t)arg;
    uint32_t seed=(uint32_t)(tid*131+(uintptr_t)pthread_self());
    while(!g_shutdown) {
        uint32_t k=rand_r(&seed)%6000;
        pthread_mutex_lock(&g_lock);
        page_t *p=pg_get(k);
        pthread_mutex_unlock(&g_lock);
        if(!p){usleep(500);continue;}
        pthread_mutex_lock(&g_wl);
        uint32_t s=g_wr; g_wr=(s+1)%WL_SLOTS;
        *(uint32_t*)(g_wal+(uint64_t)s*64)=k;
        pthread_mutex_unlock(&g_wl);
        pthread_mutex_lock(&g_lock);
        p->wal_slot=s; dirty_add(p);
        pthread_mutex_unlock(&g_lock);
        usleep(550);
    }
    return NULL;
}

/* ---- checkpoint ---- */
static void *checker(void *arg) {
    (void)arg;
    while(!g_shutdown) {
        sleep(2);
        pthread_mutex_lock(&g_lock);
        uint32_t cur=g_dh;
        while(cur!=0xFFFFFFFFU) {
            page_t *p=i2p(cur);            /* CRASH if cur past POOL_SZ */
            printf("c=%u\n",p->key);
            uint32_t nxt=p->next;
            dirty_del(p);
            cur=nxt;
        }
        pthread_mutex_unlock(&g_lock);
    }
    return NULL;
}

/* ---- signals ---- */
static void on_term(int s){(void)s;g_shutdown=1;}
static void on_abrt(int s){(void)s;*(volatile int*)0=0;}

/* ---- main ---- */
int main(void) {
    g_pages=mmap(NULL,POOL_SZ*sizeof(page_t),PROT_READ|PROT_WRITE,
                 MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    for(uint32_t i=0;i<POOL_SZ-1;i++) g_pages[i].next=i+1;
    g_pages[POOL_SZ-1].next=0xFFFFFFFFU; g_free=0;

    g_wal=mmap(NULL,WL_SLOTS*64,PROT_READ|PROT_WRITE,
               MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(g_pages==MAP_FAILED||g_wal==MAP_FAILED) return 97;

#ifdef __GLIBC__
    {extern int mallopt(int,int);mallopt(4,0);}
#endif
    signal(SIGABRT,on_abrt); signal(SIGTERM,on_term); signal(SIGINT,on_term);
    close(STDERR_FILENO);

    pthread_t w[4],c;
    for(int i=0;i<4;i++) pthread_create(&w[i],NULL,writer,(void*)(intptr_t)i);
    pthread_create(&c,NULL,checker,NULL);
    while(!g_shutdown) sleep(5);
    for(int i=0;i<4;i++) pthread_join(w[i],NULL);
    pthread_join(c,NULL);
    return 0;
}
