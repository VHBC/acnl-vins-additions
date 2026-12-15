/* Higher frame rate. The game shows a frame every second screen refresh: the framework's +0x70, 2 from main (0x11c8ec), which
   FUN_0054d268 waits on. Everything else counts frames, not time, so it cannot simply be 1: the game would run at twice the speed.

   But a frame of FUN_0054d008 is made of separate calls: vt+0x6c runs the logic of every process (FUN_0054a498), vt+0x68 draws them,
   and vt+0x78 does the housekeeping, input among it (FUN_005cee84 in FUN_0024ea38). So with +0x70 at 1 the logic and that input step
   run only once two refreshes have gone by (c_frame_exec, c_frame_sys: they must go together or button presses are lost), and the
   frames between only draw. Going by the refresh count, not by turns, keeps the logic at 30 when the frames are slow: a frame that
   took two refreshes is simply followed by logic again, as in the stock game, where taking turns would make it 20.

   A frame between has nothing new to show unless something moves. The camera does: BsCamera's execute (FUN_0068f6c8) builds its view
   once a tick from the game camera's target and eye, so here that is done again half a tick ahead, by how far they moved in the last
   tick. Only the part that doesn't count: the game camera's own update (vt+0x10) and FUN_001a2068, which steps fades (FUN_0056b148),
   are left out.

   Models must then come along, or whatever the camera follows slides back and forth against it (a double image of the player). There
   are many ways for a model to be updated: a character's head goes through the g3d handles, its body and clothes are four more models
   that do not, and what it holds is placed from a bone during the draw. But every mesh of every model is drawn by FUN_0048df04(context,
   mesh, model), so that is what is watched (c_mesh_node). On a frame with logic the first mesh of a model notes where it stands (world
   matrix translation). On a frame between the matrices the draw reads next are carried on by hfps_ahead percent of how they changed from
   the last tick to this one, and after the draw they are put back: +0x8c (the world matrix with scale, what FUN_0048e1b4 and FUN_004966a8
   upload), each bone of the world matrix pose (skeleton +0x40, 0x30 a bone, FUN_0048dfe4 uploads it) and of the skinning pose (+0x50, what
   it uploads instead for smooth skin: made from the world pose by FUN_00737f20, before the first mesh, so it needs carrying on too; zeros
   in models without), element by element, which moves, turns and animates a model alike; the turn in a tick is small enough for the
   matrix to stay a rotation. Each matrix has one copy, of the last frame between, swapped with the real one on the way (ahead): it is the
   tick before when the next frame between comes. So the world matrix +0xbc only gets the move. A bone that jumps (a new animation
   cutting in, POSE_JUMP, POSE_TURN) only goes along with the first bone: carrying it on would overshoot. Models can share a skeleton (the
   node's own destructor checks +0x224), so its bones are done once. Nothing is deleted during a draw, so these stay valid until they are
   put back.

   Layouts are drawn from the renderer's lists (*0x975c20: +4 top, +0x10 bottom), emptied after each draw (FUN_00132478). Most register
   from their process's draw, so on every frame. But Fade and Wipe, the black fade and the circle, register from the logic (FUN_001b666c >
   FUN_0052a2fc, FUN_0052b75c), so a frame between would show the screen without them, at full brightness. So c_lyt_added keeps what
   registers (FUN_00569e6c) during the logic and a frame between registers those again, unless still listed. A list need not be empty
   then: the bottom draw registers a top layout (FUN_002e2d24) after the top was drawn, for the next frame. A layout must not be listed
   twice: it is its own list node (+8 next).

   The layouts themselves only change with the logic: their step (FUN_00568c10: animation, then each pane's global matrix, pane +0x80)
   marks them changed (+0x11d), a changed one records its own command list (vt+0x14 FUN_005692b4, run for a whole list by the list's
   vt+8 FUN_00567a80 just before it is drawn) and every draw replays that list. UI moves in jumps and stops dead (a cursor going a row
   down, an item dragged with the stylus), where carrying a move on overshoots and springs back, so panes are not carried on but caught
   up with: when a layout records on a frame with logic (c_rec_before / c_rec_after around FUN_005692b4, so after every calculation),
   its visible panes are set between the last tick and this one (hfps_ahead percent back of the way), put back straight after, and the
   layout marked changed, so on the frame between it records and shows this tick as it is. The UI is a refresh behind the rest for it.
   What is set between: the global matrix (+0x80), the size (+0x48, +0x4c: the circle wipe's borders only change that) and the global
   alpha (+0xb5: the black fade only changes that).

   AcObjectShow, what the player holds up (a caught insect), counts on one vt+0x30 (FUN_001f707c) per tick: the logic asks for it at +0x249
   (1, 2), that call moves it to +0x24a and clears it, and a call with nothing asked ends the showing, the next one starting it over. So
   a frame between puts back what the last call had.

   120 would need the emulator at 200%: the guest refreshes at 60 Hz, so that is as far as a game speed of 100% goes. */
#include "game.h"

#define FRAMEWORK_INTERVAL 0x70
#define VT_EXEC            0x6c
#define REFRESHES_A_TICK   2
#define VSYNC_BOTH         0x402                             /* the screens, as FUN_0054d268 asks */
#define vsyncs             FN(0x7b089c, int, int)
#define cam_view           FN(0x68ecd8, void, void *, void *, float *, u8 *, int)
#define cam_frustum        FN(0x7467c8, void, u8 *, u8 *)
#define BS_GAME_CAMERA     0x1a4                             /* zeroed by its delete, FUN_0068f7b0 */
#define BS_FRUSTUM         0x1ac
#define GC_TARGET          0x24                              /* with the eye after it, +0x30: six floats */
#define CAM_JUMP           40.0f                             /* a cut, not a move: units in a tick */
#define NODE_MODEL         0x901974                          /* nw::gfx::Model */
#define NODE_SKELETAL      0x9014bc                          /* nw::gfx::SkeletalModel */
#define NODE_SCALED        0x8c                              /* the world matrix with scale */
#define NODE_WORLD         0xc8                              /* translation of the world matrix, +0xbc: x, then a row (0x10) on */
#define NODE_SKELETON      0x220
#define SKEL_BONES         0x40                              /* begin, end */
#define SKEL_SKIN          0x50                              /* begin, end */
#define BONE_MATRIX        0x30
#define MODELS             512                               /* a power of 2 */
#define MODEL_HASH         23                                /* 32 - log2(MODELS) */
#define POSE_BONES         1536                              /* copies of bones kept, all models together */
#define LOGIC_LAYOUTS      32
#define PANES              1024                              /* a power of 2 */
#define PANE_HASH          22                                /* 32 - log2(PANES) */
#define PANES_DEEP         48
#define PANE_MATRIX        0x80                              /* the global matrix: 3 rows of 4 */
#define PANE_SIZE          0x48                              /* width, height */
#define PANE_ALPHA         0xb5                              /* global */
#define PANE_VALUES        15                                /* the matrix, the size, the alpha */
#define PANE_CHILDREN      0x14                              /* list head; a child's node is the child + 4, next at +0 */
#define PANE_SHOWN         0xb7                              /* bit 0 */
#define PANE_JUMP          120.0f                            /* pixels in a tick: a cut, not a move */
#define PANE_TURN          0.5f
#define LYT_LAYOUT         0x10                              /* the game's wrapper: its nw::lyt::Layout, whose root pane is at +0x10 */
#define LYT_CHANGED        0x11d
#define NW_LAYOUT          0x901b9c                          /* nw::lyt::Layout */
#define GAME_LAYOUT        0x90615c                          /* ssys::ma::lyt::DummyLayout, what the wrapper's is (0x12c984) */
#define SHOW_ASKED         0x249
#define SHOW_HAD           0x24a
#define LOGIC_SHOWS        4
#define show_step          FN(0x1f707c, int, u8 *)
#define LIST_TOP           4                                 /* of the renderer, *0x975c20 */
#define LIST_BOTTOM        0x10
#define lyt_add            FN(0x569e6c, void, u8 *, u8 *, int)
#define POSE_JUMP          15.0f                             /* a bone, against its model, in a tick: a cut */
#define POSE_TURN          0.7f                              /* an element of its rotation, likewise */

int hfps_on = 1;                                             /* on from boot; debug Toggles turns it off */
int hfps_ahead = 50;                                         /* debug Toggles: of a tick's move, in percent */
int hf_stat[3];                                              /* debug: models drawn with logic, between, moved */
static int between;                                          /* this frame only draws */
static int tick_at;                                          /* the refresh the last logic ran at */
static struct {
    u8 *bs, *cam, *gc; float *mat;
    float now[6], last[6];
    int ticks, fresh;
} cv;

void hfps_cam_note(void *bs, void *cam, float *mat, u8 *gc) {   /* a tick's view was built the game's own way */
    const float *at = (const float *)(gc + GC_TARGET);
    if (cv.gc != gc) cv.ticks = 0;
    for (int i = 0; i < 6; i++) { cv.last[i] = cv.now[i]; cv.now[i] = at[i]; }
    cv.bs = bs; cv.cam = cam; cv.mat = mat; cv.gc = gc;
    cv.ticks++;
    cv.fresh = 1;
}
void hfps_cam_none(void) { cv.ticks = 0; cv.fresh = 0; }     /* first person, planter preview: another eye */

static void cam_ahead(void) {
    if (!cv.fresh || cv.ticks < 2 || *(u8 **)(cv.bs + BS_GAME_CAMERA) != cv.gc) return;
    cv.fresh = 0;
    float *at = (float *)(cv.gc + GC_TARGET), keep[6];
    for (int i = 0; i < 6; i++) {
        float d = cv.now[i] - cv.last[i];
        if (d > CAM_JUMP || d < -CAM_JUMP) return;
    }
    for (int i = 0; i < 6; i++) { keep[i] = at[i]; at[i] = cv.now[i] + (cv.now[i] - cv.last[i]) * 0.5f; }
    cam_view(cv.bs, cv.cam, cv.mat, cv.gc, 1);
    (*(void (**)(u8 *))(*(u32 *)cv.cam + 8))(cv.cam);
    cam_frustum(cv.cam, cv.bs + BS_FRUSTUM);
    for (int i = 0; i < 6; i++) at[i] = keep[i];
}

typedef struct {
    u8 *node, *bones;                                        /* bones: the skeleton, if this model did it this frame */
    int tick, drawn;                                         /* the tick it was last noted in, the frame it was last looked at */
    int copy_tick, copy, copy_bones, copy_round;             /* the tick its copies are of, where its bones' are, how many, pose_round */
    int skin;                                                /* the skinning pose was done as well, after the bones in the copies */
    float was[3], at[3], step[3];                            /* the last two ticks, what this frame adds */
    float scaled[12];                                        /* copy of +0x8c */
} seen_t;
static seen_t seen[MODELS];
static float pose[POSE_BONES][12];
static u16 moved[MODELS];
static int moveds, tick = 1, draws;
static int pose_top, pose_round = 1, pose_full;

static seen_t *seen_take(u8 *n) {                            /* its entry, or a free one */
    u32 first = ((u32)n * 0x9E3779B1u) >> MODEL_HASH, i = first;
    for (int k = 0; k < 16; k++, i = (i + 1) & (MODELS - 1)) if (seen[i].node == n) return &seen[i];
    i = first;
    for (int k = 0; k < 16; k++, i = (i + 1) & (MODELS - 1)) if (tick - seen[i].tick > 1) return &seen[i];
    return 0;
}
static void translation(u8 *n, int at, float *o) { for (int i = 0; i < 3; i++) o[i] = *(float *)(n + at + i * 0x10); }
static void add_step(u8 *row, const float *step, float sign) { for (int i = 0; i < 3; i++) *(float *)(row + i * 0x10) += step[i] * sign; }

static void ahead(float *m, float *copy, int count, float f) {   /* f 0: only the copy */
    for (int i = 0; i < count; i++) {
        float now = m[i];
        m[i] = now + (now - copy[i]) * f;
        copy[i] = now;
    }
}
static void put_back(float *m, const float *copy, int count) { for (int i = 0; i < count; i++) m[i] = copy[i]; }

static void ahead_bones(float *m, float *copy, int bones, const float *root, float f) {
    for (int b = 0; b < bones; b++, m += 12, copy += 12) {
        int cut = 0;
        for (int i = 0; i < 12 && !cut; i++) {
            float c = m[i] - copy[i];
            if ((i & 3) == 3) c -= root[i / 4];
            float limit = (i & 3) == 3 ? POSE_JUMP : POSE_TURN;
            if (c > limit || c < -limit) cut = 1;
        }
        if (!cut) { ahead(m, copy, 12, f); continue; }
        for (int i = 0; i < 12; i++) {
            float now = m[i];
            if ((i & 3) == 3) m[i] = now + root[i / 4] * f;
            copy[i] = now;
        }
    }
}
static float *skin_of(u8 *sk, int bones) {                   /* the skinning pose, if this skeleton has one in use */
    float *s = *(float **)(sk + SKEL_SKIN);
    if ((*(u8 **)(sk + SKEL_SKIN + 4) - (u8 *)s) / BONE_MATRIX != bones) return 0;
    for (int b = 0; b < bones; b++) if (s[b * 12] != 0.0f || s[b * 12 + 5] != 0.0f) return s;
    return 0;
}
static float *bones_copy(seen_t *e, int bones) {             /* a place for its bones', 0 if there is none left */
    if (e->copy_round == pose_round && e->copy_bones == bones) return pose[e->copy];
    if (pose_top + bones > POSE_BONES) { pose_full = 1; return 0; }
    e->copy = pose_top; e->copy_bones = bones; e->copy_round = pose_round;
    e->copy_tick = 0;
    pose_top += bones;
    return pose[e->copy];
}
static void model_ahead(seen_t *e) {
    u8 *n = e->node, *sk = *(u32 *)n == NODE_SKELETAL ? *(u8 **)(n + NODE_SKELETON) : 0;
    float f = (float)hfps_ahead / 100.0f, d[3];
    int known = e->copy_tick == tick - 1;
    for (int k = 0; sk && k < moveds; k++) if (seen[moved[k]].bones == sk) sk = 0;   /* done, by a model sharing it */
    for (int i = 0; i < 3; i++) {
        d[i] = e->at[i] - e->was[i];
        if (d[i] > CAM_JUMP || d[i] < -CAM_JUMP) known = 0;
    }
    float *copy = 0, *m = 0, *skin = 0, root[3] = { 0.0f, 0.0f, 0.0f };
    int bones = 0;
    if (sk) {
        m = *(float **)(sk + SKEL_BONES);
        bones = (*(u8 **)(sk + SKEL_BONES + 4) - (u8 *)m) / BONE_MATRIX;
        skin = skin_of(sk, bones);
        copy = bones_copy(e, skin ? bones * 2 : bones);
        if (!copy) { sk = 0; skin = 0; }
        else if (e->copy_tick != tick - 1 || !bones) known = 0;
        else for (int i = 0; i < 3; i++) {
            root[i] = m[i * 4 + 3] - copy[i * 4 + 3];
            if (root[i] > CAM_JUMP || root[i] < -CAM_JUMP) known = 0;
        }
    }
    if (!known) f = 0.0f;
    e->bones = sk;
    e->skin = skin != 0;
    for (int i = 0; i < 3; i++) e->step[i] = d[i] * f;
    add_step(n + NODE_WORLD, e->step, 1.0f);
    ahead((float *)(n + NODE_SCALED), e->scaled, 12, f);
    if (sk) ahead_bones(m, copy, bones, root, f);
    if (skin) ahead_bones(skin, copy + bones * 12, bones, root, f);
    e->copy_tick = tick;
    moved[moveds++] = e - seen;
    hf_stat[2]++;
}
static void models_back(void) {
    for (int k = 0; k < moveds; k++) {
        seen_t *e = &seen[moved[k]];
        add_step(e->node + NODE_WORLD, e->step, -1.0f);
        put_back((float *)(e->node + NODE_SCALED), e->scaled, 12);
        if (!e->bones) continue;
        int bones = e->skin ? e->copy_bones / 2 : e->copy_bones;
        put_back(*(float **)(e->bones + SKEL_BONES), pose[e->copy], bones * 12);
        if (e->skin) put_back(*(float **)(e->bones + SKEL_SKIN), pose[e->copy + bones], bones * 12);
    }
    moveds = 0;
    if (pose_full) { pose_full = 0; pose_top = 0; pose_round++; }   /* of models long gone, mostly */
}
void c_mesh_node(u8 *n) {                                    /* FUN_0048df04 is about to draw a mesh of n */
    if (!hfps_on) return;
    u32 vt = *(u32 *)n;
    if (vt != NODE_MODEL && vt != NODE_SKELETAL) return;
    seen_t *e = seen_take(n);
    if (!e) return;
    if (e->node != n) { e->node = n; e->tick = 0; e->drawn = 0; e->copy_tick = 0; e->copy_round = 0; }
    if (e->drawn == draws) return;                           /* its other meshes, the other eye */
    e->drawn = draws;
    hf_stat[between]++;
    if (between) {
        if (e->tick == tick) model_ahead(e);
        return;
    }
    if (tick - e->tick > 1) translation(n, NODE_WORLD, e->at);   /* new here, or back after a rest */
    for (int i = 0; i < 3; i++) e->was[i] = e->at[i];
    translation(n, NODE_WORLD, e->at);
    e->tick = tick;
}

static struct { u8 *renderer, *lyt; int screen; } logic_lyt[LOGIC_LAYOUTS];
static int logic_lyts, in_logic;
typedef struct {
    u8 *pane;
    int tick, drawn;                                         /* the tick it was last noted in, the frame it was last looked at */
    float was[PANE_VALUES], at[PANE_VALUES];                 /* at the last two ticks */
} pane_t;
static pane_t panes[PANES];
static u16 moved_pane[PANES];
static int moved_panes;

static pane_t *pane_take(u8 *pane) {
    u32 first = ((u32)pane * 0x9E3779B1u) >> PANE_HASH, i = first;
    for (int k = 0; k < 16; k++, i = (i + 1) & (PANES - 1)) if (panes[i].pane == pane) return &panes[i];
    i = first;
    for (int k = 0; k < 16; k++, i = (i + 1) & (PANES - 1)) if (tick - panes[i].tick > 1) return &panes[i];
    return 0;
}
static void pane_get(u8 *pane, float *v) {
    for (int i = 0; i < 12; i++) v[i] = ((float *)(pane + PANE_MATRIX))[i];
    v[12] = ((float *)(pane + PANE_SIZE))[0];
    v[13] = ((float *)(pane + PANE_SIZE))[1];
    v[14] = (float)pane[PANE_ALPHA];
}
static void pane_set(u8 *pane, const float *v) {
    for (int i = 0; i < 12; i++) ((float *)(pane + PANE_MATRIX))[i] = v[i];
    ((float *)(pane + PANE_SIZE))[0] = v[12];
    ((float *)(pane + PANE_SIZE))[1] = v[13];
    pane[PANE_ALPHA] = (u8)(v[14] + 0.5f);
}
static int pane_between(pane_t *e, float f) {               /* 1 if it moved: the pane set between the last tick and this one */
    for (int i = 0; i < 14; i++) {
        float d = e->at[i] - e->was[i];
        float limit = i < 12 && (i & 3) != 3 ? PANE_TURN : PANE_JUMP;
        if (d > limit || d < -limit) return 0;
    }
    float v[PANE_VALUES];
    int moves = 0;
    for (int i = 0; i < PANE_VALUES; i++) {
        float d = (e->was[i] - e->at[i]) * f;
        if (d != 0.0f) moves = 1;
        v[i] = e->at[i] + d;
    }
    if (moves) pane_set(e->pane, v);
    return moves;
}
void c_rec_before(u8 *lyt) {                                 /* FUN_005692b4 is about to record lyt, if it changed */
    moved_panes = 0;
    u8 *layout = lyt + LYT_LAYOUT;
    if (!hfps_on || between || !lyt[LYT_CHANGED] || (*(u32 *)layout != GAME_LAYOUT && *(u32 *)layout != NW_LAYOUT)) return;
    u8 *stack[PANES_DEEP];
    int top = 0;
    float f = (float)hfps_ahead / 100.0f;
    u8 *root = *(u8 **)(layout + 0x10);
    if (root && (root[PANE_SHOWN] & 1)) stack[top++] = root;
    while (top) {
        u8 *pane = stack[--top];
        pane_t *e = pane_take(pane);
        if (e && e->drawn != draws) {
            if (e->pane != pane) { e->pane = pane; e->tick = 0; }
            e->drawn = draws;
            int known = e->tick == tick - 1;
            float v[PANE_VALUES];
            pane_get(pane, v);
            for (int i = 0; i < PANE_VALUES; i++) { e->was[i] = known ? e->at[i] : v[i]; e->at[i] = v[i]; }
            e->tick = tick;
            if (known && moved_panes < PANES && pane_between(e, f)) moved_pane[moved_panes++] = e - panes;
        }
        for (u8 *p = *(u8 **)(pane + PANE_CHILDREN); p != pane + PANE_CHILDREN && top < PANES_DEEP; p = *(u8 **)p)
            if (p[PANE_SHOWN - 4] & 1) stack[top++] = p - 4;
    }
}
void c_rec_after(u8 *lyt) {                                  /* ... and has: put it back, record it as it is on the frame between */
    for (int k = 0; k < moved_panes; k++) pane_set(panes[moved_pane[k]].pane, panes[moved_pane[k]].at);
    if (moved_panes) lyt[LYT_CHANGED] = 1;
    moved_panes = 0;
}

void c_lyt_added(u8 *renderer, u8 *lyt, int screen) {        /* FUN_00569e6c is about to register a layout */
    if (!in_logic || !hfps_on || logic_lyts >= LOGIC_LAYOUTS) return;
    logic_lyt[logic_lyts].renderer = renderer;
    logic_lyt[logic_lyts].lyt = lyt;
    logic_lyt[logic_lyts].screen = screen;
    logic_lyts++;
}
static int lyt_listed(u8 *renderer, u8 *lyt, int screen) {
    for (u8 *p = *(u8 **)(renderer + (screen ? LIST_BOTTOM : LIST_TOP) + 4); p; p = *(u8 **)(p + 8)) if (p == lyt) return 1;
    return 0;
}
static void layouts_again(void) {
    for (int i = 0; i < logic_lyts; i++)
        if (!lyt_listed(logic_lyt[i].renderer, logic_lyt[i].lyt, logic_lyt[i].screen))
            lyt_add(logic_lyt[i].renderer, logic_lyt[i].lyt, logic_lyt[i].screen);
}

static u8 *logic_show[LOGIC_SHOWS];
static int logic_shows;
void c_show_step(u8 *show) {                                 /* FUN_001f707c is about to run */
    if (between) show[SHOW_ASKED] = show[SHOW_HAD];
    else if (in_logic && hfps_on && logic_shows < LOGIC_SHOWS) logic_show[logic_shows++] = show;
}

void c_frame_exec(u8 *fw) {                                  /* blx of vt+0x6c at 0x54d038 */
    *(u32 *)(fw + FRAMEWORK_INTERVAL) = hfps_on ? 1 : REFRESHES_A_TICK;
    models_back();                                           /* in case the housekeeping had no time for it */
    draws++;
    between = 0;
    if (hfps_on) {
        int now = vsyncs(VSYNC_BOTH);
        between = (u32)(now - tick_at) < REFRESHES_A_TICK;
        if (!between) tick_at = now;
    }
    if (between) {
        cam_ahead();
        layouts_again();
        for (int i = 0; i < logic_shows; i++) show_step(logic_show[i]);   /* it ran with the logic: it won't by itself */
        return;
    }
    tick++;
    logic_lyts = 0; logic_shows = 0; in_logic = 1;
    (*(void (**)(u8 *))(*(u32 *)fw + VT_EXEC))(fw);
    in_logic = 0;
}
void c_frame_sys(void) {                                     /* bl at 0x24eaac */
    if (between) models_back();
    else FN(0x5cee84, void, void)();
}
