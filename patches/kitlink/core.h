/* Pattern state core (docs/KITLOCK.md): what core.c, store.c and the two features share.
 * Panel task only.
 *
 * A payload is built with one or both features (build.sh):
 *   KL_LINK  the pattern memory (link.c, in beta on branch beta/kitlink): automatic snapshots,
 *            PTN SELECT + KIT, double press, green pads;
 *   KL_LOCK  the lock (lock.c): CLEAR + KIT locks the state, TAP + KIT recalls it.
 */
#ifndef CORE_H
#define CORE_H
#include "tr8_v161.h"

#ifndef KL_LINK
#define KL_LINK 1
#endif
#ifndef KL_LOCK
#define KL_LOCK 0
#endif

#define NPAT 16
#define NKIT 16
#define NCTL 48                       /* control ids 1..48: every control but the master volume */
#define LINK_IDX 0                    /* Ptn2 index 0 = global id 0x127, no firmware code reads it */

/* store.c */
extern uint8_t snap[NPAT][NCTL];      /* the controls of each pattern, index = id - 1 */
extern uint16_t have;                 /* bit p: snap[p] holds a snapshot */
extern uint16_t locked;               /* bit p: pattern p is locked (KL_LOCK; kept in its record) */
int store_ready(void);                /* 1 once the snapshots are read from flash */
void store_mark(int pat);             /* snap[pat] or its lock changed: write it */
int store_tick(void);                 /* each screen tick; 0 when a write failed */

/* core.c */
extern uint8_t links[NPAT];           /* kit + 1 of each pattern, 0 = no memory */
extern int8_t last_pat;               /* pattern in use; -1 before the first tick */
extern uint8_t bare;                  /* the pattern in use was entered without its recall and no
                                         control was moved since: keep its snapshot */
void use_kit(int n, int force);      /* save the kit in use, load kit n (force: even the same) */
void save_kit(int kit, int force);    /* commit the kit in use (and effects) if edited; not a
                                         locked pattern's kit unless force */
void take(int pat);                   /* snapshot = the controls in use */
void recall(int pat);                 /* the controls take the snapshot (catch) */
void show(const char *s);             /* gesture text, released with the modifier button */
void show_kit(int kit);               /* "L  2" .. "L 16" */
void set_link(int pat, int link);     /* pattern in use: link = kit + 1, 0 = none */

static inline int is_locked(int pat)
{
    return KL_LOCK && (locked >> pat & 1);
}

/* link.c (KL_LINK; in beta on branch beta/kitlink) */
int link_press(int pat);              /* PTN SELECT + KIT */
void link_tick(void);
int link_wait(void);                  /* 1: a second pad press may still come */
int link_skip(int pat);               /* 1: the change to pat is a double press */
void link_same(void);                 /* tick without a pattern change */

/* lock.c (KL_LOCK) */
int lock_press(int pat);              /* CLEAR + KIT */
int recall_press(int pat);            /* TAP + KIT */

#endif
