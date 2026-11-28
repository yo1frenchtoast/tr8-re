/* Shared by cond.c (sequencer and panel), store.c (panel task only) and, in the combined
 * patches, chain.c. Built with -DWITH_CHAIN and/or -DWITH_POLY when the patch is linked with
 * the bar chain or the per-instrument length (build.sh). */
#ifndef COND_H
#define COND_H
#include "tr8_v161.h"

#define NI     11
#define NPAT   16
#define NBAR   8                  /* bars of the chain; without it only bar 0 is used */
#define NRATIO 35                 /* 1:2 .. 8:8 */
#define NPROB  6

/* Condition of a step: 0 = none, 1..35 = ratio, -1..-6 = probability. Indexed by pattern, bar,
 * variation, pattern row (the order of the step masks and of Setup[7] - 4) and step. The 176
 * bytes of one pattern, bar and variation are one flash record. The table is in patch RAM above
 * the image: it holds nothing valid until store_ready(). */
extern volatile int8_t cond_tab[NPAT][NBAR][2][NI][16];

int  store_ready(void);           /* 1 once the stored conditions are in cond_tab */
void store_mark(int pat, int bar, int v); /* those conditions changed in RAM        */
void store_request(void);         /* write the changes at the next ticks          */
int  store_tick(void);            /* load, or write one record; 0 = a write failed */

/* Called by chain.c when it copies steps (panel task). */
void cond_copy(int pat, int sbar, int sv, int dbar, int dv);
void cond_copy_steps(int pat, int v, int len, int count);

/* The next code after cond in the hook chain is the firmware. */
uint32_t cond_trig(volatile uint32_t *p, int step, int flam);
void cond_run(void *p, int a, int run);
int  cond_press(int id);
int  cond_release(int id);
void cond_led4(void *obj, int led, int a, int b, int c);

#ifdef WITH_CHAIN
int chain_play_bar(void);         /* bar in the player struct, 0 = the pattern      */
int chain_edit_bar(void);         /* bar in the working copy, 0 = the pattern       */
#else
#define chain_play_bar() 0
#define chain_edit_bar() 0
#endif

#ifdef WITH_POLY
extern volatile uint32_t poly_n;  /* poly.c: advances since the last start or stop  */
#endif
#endif
