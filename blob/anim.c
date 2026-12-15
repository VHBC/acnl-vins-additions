/* Custom player animations (made with the Blender add-on): every .bcres in romfs Vins/Anim/ is loaded at boot and
   its skeletal animations (DATA slot 9) are listed by the debug menu.

   Playing one never replaces a stock animation. The game turns an animation ID into its resource through the
   table at ANIM_MGR + 0xe80 (16-byte entries, the first word the CANM; FUN_0076f954), read once when the model
   binds it (FUN_001abd24 -> FUN_004eedec). So the stand-still entry (0xc nml_wait1) is aimed at ours just for
   that call and put back at once; the model then plays our CANM under ID 0xc (its face follows the wait's),
   and its own idle requests for 0xc leave it alone. Walking starts the walk as usual. A one-shot animation
   returns to the stock wait when it ends (canim_tick). */
#include "game.h"

#define ANIM_MGR    0xa14b5c
#define ANIM_ENTRY  ((u32 *)(ANIM_MGR + 0xe80 + WAIT_ID * 0x10))
#define WAIT_ID     0xc
#define model_anim  FN(0x1ce548, void, void *, int, int, int, int, float, float, float, float, float)
#define model_frame FN(0x70acac, float, void *, int)
#define PL_MODEL    0x1b4                                   /* player actor -> its model */

int rom_list(const char *path, void (*each)(const char *, int), int max);   /* items.c */
void *rom_read(const char *path, u32 *holder); void rom_free(u32 *holder);

#define POOL_SIZE 0x20000
#define CANIM_MAX 64
static u8 pool[POOL_SIZE] __attribute__((aligned(16)));
static u32 pool_used;
struct canim { const char *name; u8 *res; float frames; u8 loop; };
static struct canim anims[CANIM_MAX];
int canim_count, canim_skipped;
int canim_page, canim_shown;                                 /* debug menu list (blob/friend.c) */                              /* loaded / files that did not fit or were not CGFX */

static s32 rel(const u8 *p) { return *(const s32 *)p; }
static void add_file(const char *name, int is_dir) {
    int n = 0;
    while (name[n]) n++;
    if (is_dir || n < 7 || n > 48) return;
    const char *x = name + n - 6;
    if (!(x[0] == '.' && (x[1] | 32) == 'b' && (x[2] | 32) == 'c' && (x[3] | 32) == 'r' && (x[4] | 32) == 'e' && (x[5] | 32) == 's'))
        return;
    static const char dir[] = "Vins/Anim/";
    char path[64];
    for (int i = 0; i < 10; i++) path[i] = dir[i];
    for (int i = 0; i <= n; i++) path[10 + i] = name[i];
    u32 h[4];
    u8 *f = rom_read(path, h);
    if (!f) { canim_skipped++; return; }
    u32 size = h[2];
    if (size < 0x14 + 0x88 || f[0] != 'C' || f[1] != 'G' || f[2] != 'F' || f[3] != 'X' || pool_used + size > POOL_SIZE) {
        rom_free(h); canim_skipped++; return;
    }
    u8 *res = pool + pool_used;                              /* kept for good: the models point into it */
    for (u32 i = 0; i < size; i++) res[i] = f[i];
    rom_free(h);
    pool_used = (pool_used + size + 15) & ~15u;
    u8 *data = res + *(u16 *)(res + 6);
    u8 *slot = data + 8 + 8 * 9;                             /* skeletal animations */
    u32 count = *(u32 *)slot;
    if (!count) return;
    u8 *dict = slot + 4 + rel(slot + 4);
    for (u32 i = 0; i < count && canim_count < CANIM_MAX; i++) {
        u8 *node = dict + 0x1c + 0x10 * i;
        u8 *canm = node + 12 + rel(node + 12);
        if (canm[0] != 'C' || canm[1] != 'A' || canm[2] != 'N' || canm[3] != 'M') continue;
        struct canim *a = &anims[canim_count++];
        a->name = (const char *)(node + 8 + rel(node + 8));
        a->res = canm;
        a->frames = *(float *)(canm + 0x14);
        a->loop = *(u32 *)(canm + 0x10) & 1;
    }
}

void canim_init(void) { rom_list("Vins/Anim", add_file, 256); }
const char *canim_name(int k) { return k >= 0 && k < canim_count ? anims[k].name : 0; }

int canim_find(const char *name) {                          /* index of the animation called name, or -1 */
    for (int k = 0; k < canim_count; k++) {
        const char *a = anims[k].name; int i = 0;
        while (a[i] && a[i] == name[i]) i++;
        if (!a[i] && !name[i]) return k;
    }
    return -1;
}
float canim_frames(int k) { return k >= 0 && k < canim_count ? anims[k].frames : 0.0f; }
/* Bind custom animation k to a model (a player's: actor + 0x1b4); loop -1 = as exported. Nothing watches it. */
void canim_start(u8 *model, int k, int loop) {
    if (k < 0 || k >= canim_count || !model) return;
    u32 keep = ANIM_ENTRY[0];
    ANIM_ENTRY[0] = (u32)anims[k].res;
    model_anim(model, WAIT_ID, loop < 0 ? anims[k].loop : loop, 0xF, 0, 0.0f, 1.0f, 6.0f, 6.0f, 6.0f);
    ANIM_ENTRY[0] = keep;
}

/* For a model that is not played through model_anim (a villager's, kiss.c sit_play): the wait's entry aimed at
   animation k for the caller's own play call, and put back with what this returned. */
u32 canim_aim(int k) {
    u32 keep = ANIM_ENTRY[0];
    if (k >= 0 && k < canim_count) ANIM_ENTRY[0] = (u32)anims[k].res;
    return keep;
}
void canim_unaim(u32 keep) { ANIM_ENTRY[0] = keep; }

static u8 *playing_model; static int playing = -1, play_ticks; static float play_prev;
/* Play custom animation k; a one-shot goes back to standing when it ends (canim_tick). */
void canim_play(u8 *model, int k) {
    if (k < 0 || k >= canim_count || !model) return;
    canim_start(model, k, -1);
    playing_model = model; playing = k; play_ticks = 0; play_prev = 0.0f;
}
/* Once per frame: a one-shot animation that has ended goes back to the stock wait. */
void canim_tick(u8 *pl) {
    if (playing < 0) return;
    u8 *m = playing_model;
    if (m != pl + PL_MODEL || *(u16 *)(m + 0x70) != WAIT_ID) { playing = -1; return; }   /* something else took over */
    float f = model_frame(m, 0);
    int ended = f >= anims[playing].frames - 0.5f || f < play_prev || ++play_ticks > (int)anims[playing].frames * 2 + 30;
    play_prev = f;
    if (!anims[playing].loop && ended) {
        model_anim(m, WAIT_ID, 1, 0xF, 0, 0.0f, 1.0f, 8.0f, 8.0f, 8.0f);
        playing = -1;
    }
}
