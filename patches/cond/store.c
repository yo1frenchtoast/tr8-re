/*
 * Conditional trigs: the conditions in flash (docs/COND.md "Storage"). Panel task only.
 *
 * A ring of 24 blocks of 4 KB at 0x3C2000, below the bar chain's log. One 256-byte slot holds one
 * record: the conditions of one pattern, bar and variation.
 *   word 0 magic, 1 sequence number, 2 key ((pattern * 8 + bar) * 2 + variation), 3 checksum,
 *   4..47 data.
 * Every build with conditions has the same format and the same keys, so changing build keeps them.
 * The newest valid record of a key wins. One block is kept erased: when the head block fills, the
 * head moves to it, and the block with the fewest current records is reclaimed (its records are
 * copied to the head first, then it is erased). So a power cut at any step leaves every record
 * that was stored before.
 *
 * Every program and erase is read back. A failed one changes no index, and the key stays dirty.
 *
 * The firmware's own pattern store runs in the system task, which this (panel) task preempts, and
 * the flash primitives have no lock. Nothing here touches the flash while the store's busy byte
 * TR8_STORE_BUSY is set (FINDINGS section 6).
 */
#include "cond.h"

#define FL_BASE 0x3C2000u
#define NBLK  24
#define SPB   16                  /* slots per block    */
#define NSLOT (NBLK * SPB)
#define SLOTB 256u
#define SLOTW 64
#define RECW  48                  /* words of a record  */
#define NKEY  (NPAT * NBAR * 2)
#define MAGIC 0x32444E43u         /* "CND2"             */

static uint16_t where[NKEY];      /* slot + 1 of the newest record of each key, 0 = none */
static uint32_t kseq[NKEY];       /* its sequence number */
static uint16_t used[NBLK];       /* bit i: slot i of the block is not erased */
static uint32_t seq;              /* last sequence number used */
static uint8_t head;              /* block that takes the next record */
static volatile uint8_t loaded;   /* written after cond_tab: the sequencer reads it */
static uint8_t request;
static uint32_t dirty[NKEY / 32]; /* bit k: key k changed since it was stored */
static uint32_t buf[SLOTW];

int store_ready(void)
{
    return loaded;
}

void store_mark(int pat, int bar, int v)
{
    int k = (pat * NBAR + bar) * 2 + v;
    dirty[k >> 5] |= 1u << (k & 31);
}

void store_request(void)
{
    request = 1;
}

static volatile int8_t *data_of(int k)
{
    return &cond_tab[0][0][0][0][0] + k * NI * 16;
}

static uint32_t off_of(int slot)
{
    return FL_BASE + (uint32_t)slot * SLOTB;
}

static void rd(int slot, int words)
{
    TR8_FL_READ(off_of(slot), words * 4, buf);
}

/* FNV-1a over the record in buf, without the checksum word. */
static uint32_t sum(void)
{
    uint32_t h = 0x811C9DC5u;
    for (int i = 0; i < RECW; i++)
        if (i != 3)
            h = (h ^ buf[i]) * 0x01000193u;
    return h;
}

/* Read slot `slot`; 1 if it holds a whole record. */
static int valid(int slot)
{
    rd(slot, RECW);
    return buf[0] == MAGIC && buf[2] < NKEY && buf[3] == sum();
}

static int erased(int slot)
{
    rd(slot, SLOTW);
    for (int i = 0; i < SLOTW; i++)
        if (buf[i] != 0xFFFFFFFFu)
            return 0;
    return 1;
}

static int free_slot(int b)
{
    for (int i = 0; i < SPB; i++)
        if (!(used[b] >> i & 1))
            return b * SPB + i;
    return -1;
}

static int free_count(int b)
{
    int n = SPB;
    for (uint32_t m = used[b]; m; m &= m - 1)
        n--;
    return n;
}

/* Number of keys whose newest record is in block b. */
static int live(int b)
{
    int n = 0;
    for (int k = 0; k < NKEY; k++)
        n += where[k] && (where[k] - 1) / SPB == b;
    return n;
}

static int erase(int b)
{
    TR8_FL_BEGIN();
    TR8_FL_ERASE(FL_BASE + (uint32_t)b * 0x1000u);
    TR8_FL_END();
    for (int i = 0; i < SPB; i++)
        if (!erased(b * SPB + i))
            return 0;
    used[b] = 0;
    return 1;
}

/* Write the data words already in buf[4..47] as the record of key k into the erased slot. */
static int put(int slot, int k)
{
    buf[0] = MAGIC;
    buf[1] = ++seq;
    buf[2] = (uint32_t)k;
    uint32_t want = buf[3] = sum();
    used[slot / SPB] |= (uint16_t)(1u << (slot % SPB));     /* even if the write fails */
    TR8_FL_BEGIN();
    TR8_FL_PROG(off_of(slot), RECW * 4, buf);
    TR8_FL_END();
    if (!valid(slot) || buf[3] != want)
        return 0;
    where[k] = (uint16_t)(slot + 1);
    kseq[k] = seq;
    return 1;
}

/* Copy the current records of a block into the head, then erase it. */
static int reclaim(int b)
{
    for (int k = 0; k < NKEY; k++) {
        if (!where[k] || (where[k] - 1) / SPB != b)
            continue;
        int to = free_slot(head);
        if (to < 0 || !valid(where[k] - 1) || !put(to, k))
            return 0;
    }
    return erase(b);
}

/* Read every slot: the newest record of each key, the last sequence number and the head (the
 * block of the newest record). */
static void scan(void)
{
    int any = 0;

    for (int k = 0; k < NKEY; k++)
        where[k] = 0;
    for (int b = 0; b < NBLK; b++)
        used[b] = 0;
    for (int i = 0; i < NSLOT; i++) {
        if (!erased(i))
            used[i / SPB] |= (uint16_t)(1u << (i % SPB));
        if (!valid(i))
            continue;
        uint32_t k = buf[2], n = buf[1];
        if (!where[k] || (int32_t)(n - kseq[k]) > 0) {
            where[k] = (uint16_t)(i + 1);
            kseq[k] = n;
        }
        if (!any || (int32_t)(n - seq) > 0) {
            seq = n;
            head = (uint8_t)(i / SPB);
            any = 1;
        }
    }
}

static int erased_block(void)
{
    for (int b = 0; b < NBLK; b++)
        if (b != head && !used[b])
            return b;
    return -1;
}

/* Keep one block other than the head erased. If none is, a block was just entered or a reclaim
 * was interrupted: reclaim the block with the fewest current records. */
static int make_spare(void)
{
    int victim = -1;

    if (erased_block() >= 0)
        return 1;
    for (int b = 0; b < NBLK; b++)
        if (b != head && (victim < 0 || live(b) < live(victim)))
            victim = b;
    if (live(victim) <= free_count(head))
        return reclaim(victim);
    /* Repeated power cuts filled the head with half-written slots. It holds only copies of
     * records that are still in the other blocks (no new record is written before the spare
     * exists): erase it and start again from those. */
    if (!erase(head))
        return 0;
    scan();
    return 1;
}

static int save(int k)
{
    if (!make_spare())
        return 0;
    if (free_slot(head) < 0) {
        head = (uint8_t)erased_block();
        if (!make_spare())
            return 0;
    }
    int to = free_slot(head);
    if (to < 0)
        return 0;
    const volatile int8_t *s = data_of(k);
    volatile uint8_t *d = (volatile uint8_t *)&buf[4];
    for (int i = 0; i < NI * 16; i++)
        d[i] = (uint8_t)s[i];
    return put(to, k);
}

/* Fill the table from the newest record of each key. A value outside the list of conditions is
 * dropped: it would index the probability table. */
static void load(void)
{
    scan();
    for (int k = 0; k < NKEY; k++) {
        const int8_t *s = where[k] && valid(where[k] - 1) ? (const int8_t *)&buf[4] : 0;
        volatile int8_t *d = data_of(k);
        for (int i = 0; i < NI * 16; i++)
            d[i] = s && s[i] >= -NPROB && s[i] <= NRATIO ? s[i] : 0;
    }
    loaded = 1;                                    /* last: the sequencer reads the table now */
}

/* Panel tick. One record per tick, so the panel stays responsive. */
int store_tick(void)
{
    int w = 0;

    if (TR8_STORE_BUSY)
        return 1;                              /* the firmware is writing: next tick */
    if (!loaded) {
        load();
        return 1;
    }
    if (!request)
        return 1;
    while (w < NKEY / 32 && !dirty[w])
        w++;
    if (w == NKEY / 32 || TR8_SYSTEM_GET(TR8_HMI_SYSTEM, TR8_SYSTEM_LOCK, 0)) {
        request = 0;                           /* nothing to do, or Pattern Lock: keep dirty */
        return 1;
    }
    int bit = __builtin_ctz(dirty[w]);
    if (!save(w * 32 + bit)) {
        request = 0;                           /* tried again at the next change */
        return 0;
    }
    dirty[w] &= ~(1u << bit);
    return 1;
}
