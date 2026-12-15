/* Debug: first person camera.

   BsCamera's execute (FUN_0068f6c8) updates its game camera (CameraGame, BsCamera +0x1a4: target Vec3 at +0x24, eye
   at +0x30, two s16 angles at +0x1c / +0x1e for the up vector), then FUN_0068ecd8(bs, camera, view matrix, game
   camera, 1) builds the view from those (through the town's rolling-world curve). At that call (bl at 0x68f704,
   the main camera) the eye goes to the player's head, looking the way the player faces, and the game camera's own
   values are put back right after, so its next update carries on from where it was and switching off is instant.
   The camera's up vector is built from the angles (FUN_004f1e44: (0,1,0) turned by -pitch +0x1c, yaw +0x1e and the
   rolling world's roll), not from eye and target, so the angles are zeroed for the call too (else the view rolls).
   Live (town): game camera +0x04 the player's position, +0x14 30.0 (field of view), +0x1c pitch 6917, +0x20 300.0
   distance; target = player + (0, 30, 16), eye = target + 300 x (0, sin pitch, cos pitch).
   Head: the player skeleton's head bone is at 26.4 units, the top of the head at 37.4; the eye sits at FP_HEIGHT,
   a little in front of the face. Yaw: actor +0x2e, 0 = +Z, 0x4000 = +X (FUN_00565cc0 is atan2(dx, dz)). */
#include "game.h"

#define FP_HEIGHT   33.0f                                   /* eye height above the player's feet */
#define FP_FORWARD  9.0f                                    /* in front of the face, out of the head */
#define FP_LOOK     100.0f                                  /* distance to the point looked at */
#define FP_DROP     12.0f                                   /* ... that much lower: a slight downward look */
#define cam_view    FN(0x68ecd8, void, void *, void *, float *, u8 *, int)

int fp_on;                                                  /* debug Toggles: first person */
static s16 fp_heading;                                      /* where the camera looks (tank controls turn it) */
static int fp_ready;                                        /* fp_heading taken from the player since fp_on */

static float fp_sin(float x) {                              /* x in [-pi, pi] */
    float x2 = x * x;
    return x * (1.0f - x2 / 6.0f * (1.0f - x2 / 20.0f * (1.0f - x2 / 42.0f * (1.0f - x2 / 72.0f))));
}
static void yaw_dir(s16 yaw, float *sx, float *cz) {
    float a = (float)yaw * (3.14159265f / 32768.0f);         /* s16: -pi .. pi */
    *sx = fp_sin(a);
    float b = a + 1.57079633f;                               /* cos a = sin(a + pi/2) */
    if (b > 3.14159265f) b -= 6.28318531f;
    *cz = fp_sin(b);
}

void fp_dir(s16 yaw, float *sx, float *cz) { yaw_dir(yaw, sx, cz); }
int pv_view(float *eye, float *at);                          /* blob/potting.c: the planter preview */
void hfps_cam_note(void *bs, void *cam, float *mat, u8 *gc); /* blob/hfps.c */
void hfps_cam_none(void);
static void fp_proj(u8 *cam, int on);
void c_cam_view(void *bs, void *cam, float *mat, u8 *gc, int main) {   /* bl FUN_0068ecd8 at 0x68f704 */
    float pe[3], pa[3];
    int pv = main && gc && pv_view(pe, pa);
    if (main) fp_proj((u8 *)cam, fp_on || pv);
    if (pv) {                                                /* as first person, below: the eye for this call only */
        hfps_cam_none();
        float *at = (float *)(gc + 0x24), *eye = (float *)(gc + 0x30), keep[6];
        s16 *ang = (s16 *)(gc + 0x1c), keep_ang[2] = { ang[0], ang[1] };
        for (int i = 0; i < 3; i++) { keep[i] = at[i]; keep[3 + i] = eye[i]; at[i] = pa[i]; eye[i] = pe[i]; }
        ang[0] = ang[1] = 0;
        cam_view(bs, cam, mat, gc, main);
        for (int i = 0; i < 3; i++) { at[i] = keep[i]; eye[i] = keep[3 + i]; }
        ang[0] = keep_ang[0]; ang[1] = keep_ang[1];
        return;
    }
    if (!fp_on) fp_ready = 0;
    u8 *pl = fp_on && main && gc ? player_get_local(4, 0) : 0;
    if (!pl) {
        cam_view(bs, cam, mat, gc, main);
        if (main && gc) hfps_cam_note(bs, cam, mat, gc);
        return;
    }
    hfps_cam_none();
    float *at = (float *)(gc + 0x24), *eye = (float *)(gc + 0x30), keep[6];
    s16 *ang = (s16 *)(gc + 0x1c), keep_ang[2] = { ang[0], ang[1] };
    for (int i = 0; i < 3; i++) { keep[i] = at[i]; keep[3 + i] = eye[i]; }
    ang[0] = ang[1] = 0;                                     /* the up vector: straight up (+ the town's curve) */
    if (!fp_ready) { fp_heading = *(s16 *)(pl + 0x2e); fp_ready = 1; }
    float sx, cz;
    yaw_dir(fp_heading, &sx, &cz);
    const float *p = (const float *)(pl + 0x14);
    eye[0] = p[0] + sx * FP_FORWARD; eye[1] = p[1] + FP_HEIGHT; eye[2] = p[2] + cz * FP_FORWARD;
    at[0] = eye[0] + sx * FP_LOOK; at[1] = eye[1] - FP_DROP; at[2] = eye[2] + cz * FP_LOOK;
    cam_view(bs, cam, mat, gc, main);
    for (int i = 0; i < 3; i++) { at[i] = keep[i]; eye[i] = keep[3 + i]; }
    ang[0] = keep_ang[0]; ang[1] = keep_ang[1];
}

/* Tank controls. The player's input step FUN_0068d410 (from 0x64e0d0) reads the Circle Pad through FUN_00521e74 (its
   only caller, bl at 0x68d8ac: -> the sead controller's left stick, pad +0x11c x / +0x120 y, up = +y; zeros while
   input is locked) and walks toward atan2(x, -y) + the camera's yaw (FUN_0057ba08(target, eye) of the game camera).
   In first person: left / right turn fp_heading, up / down become a stick that walks along it (forward / back,
   as far as the stick is pushed), and while not walking the player faces fp_heading. */
#define stick_stock  FN(0x521e74, float *, void)
#define yaw_between  FN(0x57ba08, s16, const float *, const float *)
#define FP_TURN      0x200                                  /* yaw per frame at full left / right */
#define FP_DEAD      0.2f
float *stones_stick(u8 *pl, float *st);                     /* stones.c: the stepping stones take the input */
float *fish_stick(u8 *pl, float *st);                       /* fish.c: aiming the fishing rod takes it */
float *sit_stick(u8 *pl, float *st);                        /* kiss.c: sitting with a villager on a walk */
float *c_stick(void) {
    float *st = stick_stock();
    float *ov = stones_stick(player_get_local(4, 0), st);
    if (ov) return ov;
    ov = sit_stick(player_get_local(4, 0), st);
    if (ov) return ov;
    ov = fish_stick(player_get_local(4, 0), st);
    if (ov) return ov;
    u8 *pl = fp_on && fp_ready ? player_get_local(4, 0) : 0;
    if (!pl || !st) return st;
    static float out[2];
    float x = st[0], y = st[1];
    if (x > FP_DEAD || x < -FP_DEAD) fp_heading -= (s16)(x * FP_TURN);   /* right: clockwise from above (+X to +Z) */
    if (y < FP_DEAD && y > -FP_DEAD) {                       /* standing: face the way the camera looks */
        out[0] = out[1] = 0.0f;
        *(s16 *)(pl + 0x2e) = fp_heading;
        return out;
    }
    u8 *bs = *(u8 **)0x94edd4;                               /* BsCamera (FUN_0068f4e8 stores it), its game camera's yaw */
    u8 *gc = bs ? *(u8 **)(bs + 0x1a4) : 0;
    s16 cam = gc ? yaw_between((float *)(gc + 0x24), (float *)(gc + 0x30)) : 0;
    float sx, cz;
    yaw_dir((s16)(fp_heading - cam), &sx, &cz);
    out[0] = sx * y;                                         /* atan2(x, -y) = heading - camera yaw (y < 0: back) */
    out[1] = -cz * y;
    return out;
}

/* Field of view. The camera at BsCamera +0x14 (set up by FUN_004f1ed0) has its projection parameters at +0x10:
   FUN_0054a98c(params, near s0, far s1, fovy s2 (radians), aspect s3) stores near +0x94, far +0x98, fovy +0x9c,
   sin / cos / tan of fovy / 2 at +0xa0..+0xa8, aspect +0xac and sets the changed flag +0x04; the projection is built
   from those during the camera's update (vt+8, right after FUN_0068ecd8). Town: fovy 0.384 (22 degrees), aspect
   1.667, near 50, far 1750. In first person the setter is called with fp_fov and a near plane by the eye (again
   when fp_fov changes or the scene brings a new camera); switched off, with the camera's own values.
   (FUN_007467c8, called after the update, only copies these values elsewhere: changing them there does nothing.) */
#define FP_NEAR     4.0f
#define proj_set    FN(0x54a98c, void, u8 *, float, float, float, float)
int fp_fov = 30;                                            /* degrees, vertical (debug Toggles: 15-30; wider breaks
                                                               Azahar's top screen display, seen in game) */
static void fp_proj(u8 *cam, int on) {
    static u8 *applied;                                      /* the camera that has first person's projection */
    static int applied_fov;
    static float keep[4];                                    /* its own near, far, fovy, aspect */
    if (!cam) return;
    u8 *pp = cam + 0x10;
    if (applied && applied != cam) applied = 0;              /* another scene's camera: its values are its own */
    if (on) {
        if (applied && applied_fov == fp_fov) return;
        if (!applied) {
            float *f = (float *)(pp + 0x94);
            keep[0] = f[0]; keep[1] = f[1]; keep[2] = f[2]; keep[3] = *(float *)(pp + 0xac);
        }
        proj_set(pp, FP_NEAR, keep[1], (float)fp_fov / 57.29578f, keep[3]);
        applied = cam; applied_fov = fp_fov;
    } else if (applied) {
        proj_set(pp, keep[0], keep[1], keep[2], keep[3]);
        applied = 0;
    }
}
