/* Pattern pages: the pocket design screen has 13 pages of 10 instead of one.

   A player's designs: 10 records of 0x870 bytes at player + 0x2c, then the slot order (10 bytes, +0x5460). Everything
   (wear, edit, display, the storage screen) reads those by slot, so a page is a copy swapped into them: page 0 is the
   player's own 10 (the save always holds these: dpage_stage puts them back around the save's staging copy, kept in
   dhome meanwhile), pages 1..12 are the town's, kept in vins_pages.dat.

   A design on the ground is map item 0x9d (FUN_00768c28); flags: slot bits 0-3 (FUN_0076bac4), owner bits 4-7
   (FUN_0076b1e0, whose only caller is the draw setup; a player 0-3), type bits 8-11 (0 = a player's), rotation above.
   FUN_0058faa0 makes it index = slot + owner * 10 at object +0x11e, and the draw callback 0x5901dc writes
   table[index] (GPU addresses, *(*0x94ee4c + 0xc) + 0x2b28, 40 entries filled by FUN_005a2750) >> 3 to the texture
   address register. So here a tile of page p > 0 has owner p + 3 (c_place_design, the item built at 0x598340),
   index 40 up (c_tile_owner, limit at 0x590110) and c_tile_tex gives the address from our own table, of textures
   we make: 32 x 32, 16 bits, FUN_001c4bc8(ctx {pixels, w, h}, x, y, colour) writes one, palette bytes +0x58, 4-bit
   pixels +0x6c, colours u16 at 0x95c010 (as FUN_0070bd74). That write keeps each pixel's low 4 bits: they are the
   surface of the texture's mask (MyDesign/spc_msk/32x32/myD_msk_004, varying per pixel; all 15 washed the tiles
   out, seen), so they are taken from a stock tile texture the first time the town has them (dmask).
   Page 0's textures of the local player are the stock ones while page 0 is in; on another page the stock ones follow
   the records (edits go to FUN_006ab0b0, a reload reads them), so its tiles use a copy of ours (made on leaving page
   0), edits go to our texture (c_dsn_refresh) and on coming back the stock ones are refreshed. FUN_006aaf98 (a design
   changed: furniture showing it) is the page 0 designs' business only (c_dsn_tiles). */
#include "game.h"

#define DP_PAGES     13
#define DP_LIVE      0x546a                                  /* records + slot order */
#define DP_STRIDE    0x5470
#define DP_TEX       (DP_PAGES * 10)                         /* textures: page 0, then the town's pages */
#define DP_OWNERS    40                                      /* then the save's four players' page 0 designs, by tile index */
#define DP_ALL       (DP_TEX + DP_OWNERS)
#define DP_TEX_BYTES 0x800
#define DP_MAGIC     0x53475056                              /* "VPGS" */
#define DP_PATH      "/vins_pages.dat"
#define save_write   FN(0x1b8e44, int, const char *, int, const void *, u32, int)
#define save_read    FN(0x1b8b74, int, const char *, int, void *, u32)
#define local_index  FN(0x2ff8b0, int, int)
#define refresh_all  FN(0x6ab0b0, void, u8 *)
#define gfx_alloc    FN(0x616fd8, void *, u8 *, u32, u32, u32, u32)
#define gfx_phys     FN(0x1435b4, u32, void *)
#define put_pixel    FN(0x1c4bc8, void, u32 *, u32, u32, u32)

static struct { u32 magic, version; u8 page[DP_PAGES - 1][DP_STRIDE]; } vp __attribute__((aligned(8)));
static u8 dhome[DP_STRIDE] __attribute__((aligned(8)));
int dpage;                                                   /* the page in the player's records */
static int dlocal;                                           /* the local player's index, while dpage != 0 */
static u16 *dtex_mem;                                        /* DP_TEX textures, GPU memory */
static u32 dtex[DP_ALL];                                     /* their GPU addresses (0: not made) */
static int dbuild = DP_TEX;                                  /* textures still to make, from here */
static u16 dmask[DP_TEX_BYTES / 2];                          /* the low 4 bits of a stock tile texture */
static int dmask_ok;
static u8 dtrans[DP_ALL];                                    /* the texture has transparent pixels */
static int dwas_live;                                        /* a player was loaded: back at the title, the save may be newer */

static void edit_tick(void);
static u8 *live(void) { u8 *pl = *(u8 **)(0xaaef18 + 0x234); return pl ? pl + 0x2c : 0; }
static u8 *buf(int p) { return p ? vp.page[p - 1] : dhome; }
static void copy(u8 *d, const u8 *s, u32 n) {
    for (; n >= 4; n -= 4, d += 4, s += 4) *(u32 *)d = *(const u32 *)s;
    for (; n; n--) *d++ = *s++;
}
static int blank(const u8 *b) { return b[0x5460] == b[0x5461]; }   /* no slot order yet */
/* A tile index below 40 -> the design, from the save (FUN_002fb96c's layout). In memory the local player's records are the page in
   use, on the title screen too: page 0 is in dhome then. */
static const u8 *save_rec(u32 idx) {
    if (dpage && (int)(idx / 10) == dlocal) return dhome + (idx % 10) * 0x870;
    u8 *save = *(u8 **)0x95bf74;
    return save ? save + 0xa0 + (idx / 10) * 0xa480 + 0x2c + (idx % 10) * 0x870 : 0;
}
#define design_reset FN(0x1b3684, void, u8 *)                /* the game's blank design: type 9, default palette and
                                                                pixels and name, this player's ownership (+0x2a..) */

/* A design's edge style: byte +0x6a of the record, zero in stock designs and spare in the format, so it goes wherever the design goes.
   It only colours the texture, the design's pixels stay as drawn. Regular 0.

   Inset and Bumpy are lit by the game's sun. FUN_002d6bc8 turns the town's light once a day around a fixed height, from the clock:
   towards the sun (0.5 sin t, 0.87, -0.5 cos t) with t the fraction of the day, so east at 6, south (behind the camera) at noon, west
   at 18. Its east and west are used as they are, but south is not: lit from the bottom of the picture a bump reads as a dent and the
   other way round (seen), so the light here always comes partly from the top of the picture. A height comes from the distance to the
   edge through a profile (a rounded shoulder for Bumpy; for Inset a rim falling inwards and a middle swelling back, a pillow), blurred
   so the pixel steps of the edge don't show in it, and each pixel is shaded by how much its slope faces the light, with a little
   dither as the texture has 16 levels a channel. sun_step goes up 64 times a day, and dpage_tick then lights the styled textures
   again, so the bright side swings across with the day. Outline adds a dark pixel outside the edge.

   Inset and Bumpy are Photoshop's Pillow Emboss and Emboss: the height runs across the edge and the ground beside the shape is lit
   too. Bumpy is one ramp up over the edge, Inset a groove along it. On a transparent pixel the light is white or black through
   its alpha, which has only levels 1 to 3 (see c_tile_fade), so it is dithered, and it stops at the tile. Inset2 and Bumpy2 are the
   pillow and shoulder inside the shape only.

   What lies past a tile's border depends on what is beside that tile, which one texture cannot know, and a path's pieces are different
   designs. So the effect is worked out on a bigger canvas, the tile and TX_M pixels of each of the eight tiles around it: their real
   pixels, a design's, or nothing (an edge) for anything else. A texture alone assumes it is surrounded by itself. c_tile_tex
   looks at the eight (tile_word), and a tile with other neighbours uses a copy made for them, kept in the dvar textures. */
#define DESIGN_STYLE 0x6a
int style_strength = 60;                                     /* percent, all the styles: the debug menu's Switches (not saved) */
enum { STYLE_REGULAR, STYLE_INSET, STYLE_BUMPY, STYLE_OUTLINE, STYLE_INSET2, STYLE_BUMPY2, STYLES };
#define TX_M 6                                               /* pixels of the tiles around: more than the effect reaches */
#define TX_N (32 + 2 * TX_M)
static const signed char sin64[64] = { 0, 6, 12, 19, 24, 30, 36, 41, 45, 49, 53, 56, 59, 61, 63, 64, 64, 64, 63, 61, 59, 56, 53, 49, 45, 41, 36, 30, 24, 19, 12, 6, 0, -6, -12, -19, -24, -30, -36, -41, -45, -49, -53, -56, -59, -61, -63, -64, -64, -64, -63, -61, -59, -56, -53, -49, -45, -41, -36, -30, -24, -19, -12, -6 };
static int sun_step(void) {
    const u8 *c = FN(0x2fb378, const u8 *, void)();          /* as FUN_002d6bc8: +7 hour, +8 minute, +9 second */
    return (c[7] * 3600 + c[8] * 60 + c[9]) * 64 / 86400 & 63;
}
static u16 shade(u32 c, int k, int dither) {                 /* RGB in the top 12 bits; k / 64 towards white, or black if negative */
    u32 out = c & 0xf;
    for (int s = 4; s < 16; s += 4) {
        int v = ((c >> s) & 0xf) * 17;
        v = k > 0 ? v + (255 - v) * k / 64 : v * (64 + k) / 64;
        v = (v + dither) / 17;
        out |= (v > 15 ? 15 : v) << s;
    }
    return out;
}
static u8 tx_solid[32][32];
static u8 tx_hole[TX_N][TX_N], tx_d[TX_N][TX_N], tx_o[TX_N][TX_N], tx_h[TX_N][TX_N], tx_t[TX_N][TX_N];
static signed char tx_glow[32][32];                          /* on a transparent pixel: white above 0, black below, alpha level */
static u16 tx_col[32][32];
static void tx_chamfer(u8 (*D)[TX_N]) {                      /* distances: 3 a pixel, 4 a diagonal */
    for (int y = 1; y < TX_N - 1; y++)
        for (int x = 1; x < TX_N - 1; x++) {
            int d = D[y][x], n;
            if ((n = D[y][x - 1] + 3) < d) d = n;
            if ((n = D[y - 1][x] + 3) < d) d = n;
            if ((n = D[y - 1][x - 1] + 4) < d) d = n;
            if ((n = D[y - 1][x + 1] + 4) < d) d = n;
            D[y][x] = d;
        }
    for (int y = TX_N - 2; y > 0; y--)
        for (int x = TX_N - 2; x > 0; x--) {
            int d = D[y][x], n;
            if ((n = D[y][x + 1] + 3) < d) d = n;
            if ((n = D[y + 1][x] + 3) < d) d = n;
            if ((n = D[y + 1][x + 1] + 4) < d) d = n;
            if ((n = D[y + 1][x - 1] + 4) < d) d = n;
            D[y][x] = d;
        }
}
/* height by distance to the edge in thirds of a pixel */
/* height across the edge: inside minus outside, thirds of a pixel, from -12: Inset's groove, Bumpy's ramp */
static const u8 across[2][25] = { { 255, 255, 255, 255, 246, 223, 189, 149, 106, 66, 32, 9, 0, 9, 32, 66, 106, 149, 189, 223, 246, 255, 255, 255, 255 },
                                  { 0, 0, 0, 0, 2, 9, 19, 32, 48, 66, 86, 106, 128, 149, 169, 189, 207, 223, 236, 246, 253, 255, 255, 255, 255 } };
static const u8 profile[2][31] = { { 255, 240, 201, 149, 92, 43, 9, 0, 3, 8, 17, 27, 39, 51, 64, 76, 88, 98, 106, 112, 115, 115, 115, 115, 115, 115, 115, 115, 115, 115, 115 },
                                   { 0, 4, 15, 32, 54, 79, 106, 135, 163, 189, 212, 232, 246, 254, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255 } };
#define TX_E(x, y) tx_hole[(y) + TX_M][(x) + TX_M]            /* in the tile's own coordinates */
static void tex_style(u32 style) {
    if (style == STYLE_OUTLINE) {
        static const signed char side[4][2] = { {0,-1}, {-1,0}, {1,0}, {0,1} };
        for (int y = 0; y < 32; y++)
            for (int x = 0; x < 32; x++) {
                if (!TX_E(x, y)) {                           /* a hole just past the border: no room outside, so just inside */
                    if ((x == 0 && TX_E(-1, y)) || (x == 31 && TX_E(32, y)) || (y == 0 && TX_E(x, -1)) || (y == 31 && TX_E(x, 32)))
                        tx_col[y][x] = shade(tx_col[y][x], -32 * style_strength / 100, 8);
                    continue;
                }
                for (int k = 0; k < 4; k++) {
                    int nx = x + side[k][0], ny = y + side[k][1];
                    if (nx < 0 || ny < 0 || nx > 31 || ny > 31 || TX_E(nx, ny)) continue;
                    tx_col[y][x] = shade(tx_col[ny][nx], -32 * style_strength / 100, 8);
                    tx_solid[y][x] = 1;
                    break;
                }
            }
        return;
    }
    int both = style == STYLE_INSET || style == STYLE_BUMPY;
    int bumpy = style == STYLE_BUMPY || style == STYLE_BUMPY2;
    for (int y = 0; y < TX_N; y++)
        for (int x = 0; x < TX_N; x++) { tx_d[y][x] = tx_hole[y][x] ? 0 : 30; tx_o[y][x] = tx_hole[y][x] ? 30 : 0; }
    tx_chamfer(tx_d);
    if (both) tx_chamfer(tx_o);
    for (int y = 0; y < TX_N; y++)
        for (int x = 0; x < TX_N; x++) {
            if (both) {
                int in = tx_d[y][x] > 12 ? 12 : tx_d[y][x], out = tx_o[y][x] > 12 ? 12 : tx_o[y][x];
                tx_h[y][x] = across[bumpy][in - out + 12];
            } else tx_h[y][x] = profile[bumpy][tx_d[y][x] > 30 ? 30 : tx_d[y][x]];
        }
    for (int pass = 0, passes = both || bumpy ? 2 : 1; pass < passes; pass++) {   /* 1 2 1 each way */
        for (int y = 0; y < TX_N; y++)
            for (int x = 0; x < TX_N; x++) {
                int v = 0;
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++) {
                        int ny = y + dy, nx = x + dx;
                        if (ny < 0) ny = 0; else if (ny >= TX_N) ny = TX_N - 1;
                        if (nx < 0) nx = 0; else if (nx >= TX_N) nx = TX_N - 1;
                        v += tx_h[ny][nx] << ((dx == 0) + (dy == 0));
                    }
                tx_t[y][x] = v / 16;
            }
        for (int y = 0; y < TX_N; y++)
            for (int x = 0; x < TX_N; x++) tx_h[y][x] = tx_t[y][x];
    }
    int step = sun_step(), cosine = sin64[(step + 16) & 63];
    int sx = sin64[step], sz = -(38 + (cosine < 0 ? -cosine : cosine) * 26 / 64), gain = both ? 245 : bumpy ? 265 : 272;
    static const u8 bayer[2][2] = { { 2, 10 }, { 14, 6 } };
    for (int y = 0; y < 32; y++)
        for (int x = 0; x < 32; x++) {
            if (TX_E(x, y) && !both) continue;
            int ex = x + TX_M, ey = y + TX_M;
            int gx = tx_h[ey][ex + 1] - tx_h[ey][ex - 1], gy = tx_h[ey + 1][ex] - tx_h[ey - 1][ex];
            int k = -(gx * sx + gy * sz) / gain;             /* sixty-fourths: the slope against the light */
            if (k > 26) k = 26;
            if (k < -26) k = -26;
            k = k * style_strength / 100;
            if (TX_E(x, y)) {                                /* the ground beside it */
                int a = k < 0 ? -k : k, level = (a + bayer[y & 1][x & 1]) / 22;
                if (level > 2) level = 2;
                tx_glow[y][x] = k < 0 ? -level : level;
            } else if (k) tx_col[y][x] = shade(tx_col[y][x], k, bayer[y & 1][x & 1]);
        }
}
/* one design -> t; 1: it has transparent pixels. around: the nine designs, top left first, the middle being rec, 0: none there;
   no around: surrounded by itself. */
static int tex_fill(const u8 *rec, u16 *t, const u8 *const *around) {
    for (int k = 0; k < DP_TEX_BYTES / 2; k++) t[k] = dmask_ok && dmask[k] ? dmask[k] : dmask_ok ? 1 : 4;   /* > 0: kept */
    u32 ctx[3] = { (u32)t, 32, 32 };
    const u16 *colours = (const u16 *)0x95c010;
    static u8 g[32][32];                                     /* the pixels */
    int clear = 0;
    for (u32 y = 0; y < 32; y++)
        for (u32 x = 0; x < 32; x++) {
            u32 b = rec[0x6c + y * 16 + (x >> 1)];
            g[y][x] = x & 1 ? b >> 4 : b & 0xf;
            if (g[y][x] == 0xf) clear = 1;
            tx_solid[y][x] = g[y][x] != 0xf;
            tx_glow[y][x] = 0;
            tx_col[y][x] = colours[rec[0x58 + (g[y][x] == 0xf ? 0 : g[y][x])]];
        }
    u32 style = rec[DESIGN_STYLE];
    if (style && style < STYLES) {
        for (int ey = 0; ey < TX_N; ey++) {
            int ty = ey - TX_M, cy = ty < 0 ? 0 : ty > 31 ? 2 : 1, wy = ty & 31;
            for (int ex = 0; ex < TX_N; ex++) {
                int tx = ex - TX_M, cx = tx < 0 ? 0 : tx > 31 ? 2 : 1, wx = tx & 31;
                const u8 *r = around ? around[cy * 3 + cx] : rec;
                if (!r) { tx_hole[ey][ex] = 1; continue; }
                u32 b = r[0x6c + wy * 16 + (wx >> 1)];
                tx_hole[ey][ex] = (wx & 1 ? b >> 4 : b & 0xf) == 0xf;
            }
        }
        tex_style(style);
    }
    for (int y = 0; y < 32; y++)
        for (int x = 0; x < 32; x++) {
            u32 c = tx_col[y][x];
            if (clear) {                                     /* (see c_tile_fade) coverage in the low alpha values */
                static const signed char ring[8][2] = { {0,-1}, {-1,0}, {1,0}, {0,1}, {-1,-1}, {1,-1}, {-1,1}, {1,1} };
                int op = tx_solid[y][x], cover = op ? 4 : 0, near = -1;
                for (int k = 0; k < 8; k++) {
                    int nx = x + ring[k][0], ny = y + ring[k][1], w = k < 4 ? 2 : 1;
                    int on = nx < 0 || ny < 0 || nx > 31 || ny > 31 ? op : tx_solid[ny][nx];
                    if (on) cover += w;
                    if (on && near < 0 && nx >= 0 && ny >= 0 && nx < 32 && ny < 32) near = tx_col[ny][nx];
                }
                u32 off = FN(0x757aa0, int, u32 *, u32, u32)(ctx, x, y), a = (cover * 4 + 8) / 16;
                if (cover == 16) a = (t[off] & 0xf) < 4 ? 4 : t[off] & 0xf;
                else if (op && !a) a = 1;
                int glow = tx_glow[y][x], level = glow < 0 ? -glow : glow;
                if (!op && near >= 0) c = near;              /* its neighbour's colour: smooth filtering stays clean */
                if (!op && (u32)level > a) { a = level; c = glow > 0 ? 0xfff0 : 0; }   /* the light on the ground */
                t[off] = a;
            }
            put_pixel(ctx, x, y, c);
        }
    return clear;
}
static u8 dstyled[DP_ALL];                                   /* the texture has a style */
#define DVARS 64                                             /* textures made for a tile's surroundings */
#define NB_NONE 0xff                                         /* beside it: no design */
static u16 *dvar_mem;
/* k: the texture; nb: the eight around it, top left first (texture or NB_NONE); addr 0 until made, sun the step it was lit at */
static struct { s16 k; u8 nb[8], sun; u32 addr, used; } dvar[DVARS];
static u32 dvar_frame;
static void tex_make(const u8 *rec, int i) {                 /* one design -> texture i */
    if (!dtex_mem) return;
    u16 *t = dtex_mem + i * (DP_TEX_BYTES / 2);
    dtrans[i] = tex_fill(rec, t, 0);
    dstyled[i] = rec[DESIGN_STYLE] != 0;
    dtex[i] = gfx_phys(t);
    for (int v = 0; v < DVARS; v++) {                        /* its copies, and those that show it beside them: again */
        int hit = dvar[v].k == i;
        for (int n = 0; n < 8; n++) if (dvar[v].nb[n] == i) hit = 1;
        if (hit) dvar[v].sun = 0xff;
    }
}
static void tex_page(const u8 *b, int p) {
    for (int s = 0; s < 10; s++) tex_make(b + s * 0x870, p * 10 + s);
}

void dpage_go(int p) {
    u8 *l = live();
    if (!l || p == dpage || p < 0 || p >= DP_PAGES) return;
    copy(buf(dpage), l, DP_LIVE);
    if (!dpage) { dlocal = local_index(4); tex_page(dhome, 0); }
    int fresh = p && blank(buf(p));
    if (fresh) for (int s = 0; s < 10; s++) buf(p)[0x5460 + s] = s;
    copy(l, buf(p), DP_LIVE);
    dpage = p;
    if (fresh) {                                             /* (its FUN_006aaf98 is skipped: dpage is set) */
        for (int s = 0; s < 10; s++) design_reset(l + s * 0x870);
        copy(buf(p), l, DP_LIVE);
        tex_page(buf(p), p);
    }
    if (!p) for (int s = 0; s < 10; s++) refresh_all(l + s * 0x870);   /* the stock textures again */
}

/* Around the copy every save is made from: the save holds page 0. */
void dpage_stage(int begin) {
    u8 *l = live();
    if (!dpage || !l) return;
    if (begin) { copy(buf(dpage), l, DP_LIVE); copy(l, dhome, DP_LIVE); }
    else copy(l, buf(dpage), DP_LIVE);
}
void dpage_save(void) {
    u8 *l = live();
    if (dpage && l) copy(buf(dpage), l, DP_LIVE);
    vp.magic = DP_MAGIC; vp.version = 1;
    save_write(DP_PATH, 0, &vp, sizeof vp, 0);
}
void dpage_load(void) {
    dpage = 0;
    for (int i = 0; i < DP_ALL; i++) { dtex[i] = 0; dstyled[i] = 0; }
    for (int v = 0; v < DVARS; v++) { dvar[v].k = -1; dvar[v].addr = 0; }
    dbuild = 0;
    if (save_read(DP_PATH, 0, &vp, sizeof vp) == 1 && vp.magic == DP_MAGIC && vp.version == 1) return;
    for (int p = 0; p < DP_PAGES - 1; p++) vp.page[p][0x5460] = vp.page[p][0x5461] = 0;   /* none: unused pages */
}

static void mask_take(void) {                                /* (*0x94ee58 + 0x2b28: the stock table, 0 until built) */
    u8 *mgr = *(u8 **)0x94ee58;
    u32 t = mgr ? *(u32 *)(mgr + 0x2b28) : 0;
    const u16 *src = t >= 0x18000000 && t < 0x18600000 ? (u16 *)(t + 0x07000000)      /* VRAM */
                   : t >= 0x20000000 && t < 0x30000000 ? (u16 *)(t + 0x10000000) : 0; /* device memory */
    if (!src) return;
    for (int k = 0; k < DP_TEX_BYTES / 2; k++) dmask[k] = src[k] & 0xf;
    dmask_ok = 1;
    dbuild = 0;                                              /* all of them again */
}
extern u32 dopt_table[];
static void dpage_gfx(void) {                                /* the textures' memory and surface mask, once they can be had */
    if (!dtex_mem && *(u8 **)0x9752ec) dtex_mem = gfx_alloc(*(u8 **)0x9752ec, 0x10000, 0, 0, DP_ALL * DP_TEX_BYTES);
    if (dtex_mem && !dvar_mem) {
        dvar_mem = gfx_alloc(*(u8 **)0x9752ec, 0x10000, 0, 0, DVARS * DP_TEX_BYTES);
        for (int v = 0; v < DVARS; v++) dvar[v].k = -1;
    }
    if (!dmask_ok) mask_take();
}
static const u8 *tex_rec(int i) {                            /* texture i's design, 0: none */
    if (i >= DP_TEX) return save_rec(i - DP_TEX);
    int p = i / 10;
    const u8 *b = !p && !dpage && live() ? live() : buf(p);
    if (blank(b)) return 0;
    return (p == dpage && live() ? live() : b) + (i % 10) * 0x870;
}
static void dvar_build(int n, int step) {                    /* up to n copies still to make */
    if (!dvar_mem) return;
    for (int v = 0; v < DVARS && n > 0; v++) {
        if (dvar[v].k < 0 || dvar[v].sun == step) continue;
        const u8 *r = tex_rec(dvar[v].k);
        if (r) {
            const u8 *around[9];
            for (int i = 0, a = 0; i < 9; i++) {
                if (i == 4) { around[i] = r; continue; }
                around[i] = dvar[v].nb[a] == NB_NONE ? 0 : tex_rec(dvar[v].nb[a]);
                a++;
            }
            u16 *t = dvar_mem + v * (DP_TEX_BYTES / 2);
            tex_fill(r, t, around);
            dvar[v].addr = gfx_phys(t);
            n--;
        }
        dvar[v].sun = step;
    }
}
/* The sun moved: the styled textures and their copies, a couple a frame. */
static void relight_tick(void) {
    static int sun = -1, next = DP_ALL, strength;
    int step = sun_step(), n = 0;
    if (step != sun) { sun = step; next = 0; }
    if (strength != style_strength) {                        /* the slider moved */
        strength = style_strength;
        next = 0;
        for (int v = 0; v < DVARS; v++) dvar[v].sun = 0xff;
    }
    for (; n < 2 && next < DP_ALL; next++) {
        const u8 *r = dstyled[next] ? tex_rec(next) : 0;
        if (r) { tex_make(r, next); n++; }
    }
    dvar_frame++;
    dvar_build(3 - n, step);
}
void dpage_tick(void) {                                      /* every frame: the textures, a few at a time */
    (void)*(volatile u32 *)dopt_table;                       /* (kept by the linker: build_mod.py points the game at it) */
    dpage_gfx();
    dlocal = local_index(4);
    edit_tick();
    for (int n = 0; n < 3 && dbuild < DP_TEX && dtex_mem; dbuild++) {
        int p = dbuild / 10, s = dbuild % 10;
        const u8 *b = !p && !dpage && live() ? live() : buf(p);
        if (blank(b)) continue;
        tex_make((p == dpage && live() ? live() : b) + s * 0x870, dbuild);
        n++;
    }
    relight_tick();
}

/* The tile index below 40 is owner * 10 + slot, an owner being one of the save's four players. Designs of the local player come
   from the textures above. The others', and everyone's on the title screen (no player there, so no dpage_tick either: it runs from
   the local player's execute), are made here the first time a tile asks, from the save (FUN_002fb96c's layout: *0x95bf74 + 0xa0 +
   player * 0xa480; a player's designs are at +0x2c, slot = record, and the save always holds page 0). Not in a dream town or with
   others in the session, where the tiles are not this save's. */
static int save_tiles(void) { return FN(0x305f2c, int, void)() != 3 && !FN(0x2fc900, int, void)() && *(u8 **)0x95bf74; }
static int local_tile(u32 idx) { return live() && idx / 10 == (u32)dlocal; }
#define cur_map      FN(0x6a5e34, void *, void)
#define item_at      FN(0x2feb00, u32 *, void *, int, int, int)  /* (map, x, y, layer) */
#define ITEM_DESIGN  0x9d
u32 und_tile(void *map, int x, int y);                       /* under.c */
static int tile_tex_of(u32 idx) {                            /* a tile index -> its texture, -1: none of ours */
    if (idx >= 40) return idx - 30 < DP_TEX ? (int)idx - 30 : -1;
    if (local_tile(idx)) return idx % 10;
    return save_tiles() ? DP_TEX + (int)idx : -1;
}
/* The word for texture k on this tile: a copy for what is around it if that is not more of itself, asked for if not there yet. */
static u32 *tile_word(int k, const u8 *obj) {
    if (!dstyled[k] || !obj || !dvar_mem) return &dtex[k];
    void *map = cur_map();
    if (!map) return &dtex[k];
    static const signed char around[8][2] = { {-1,-1}, {0,-1}, {1,-1}, {-1,0}, {1,0}, {-1,1}, {0,1}, {1,1} };
    int x = *(int *)(obj + 0x28), y = *(int *)(obj + 0x2c), alone = 1;
    u8 nb[8];
    for (int i = 0; i < 8; i++) {
        u32 w = und_tile(map, x + around[i][0], y + around[i][1]);   /* (under.c: also a pattern with an item on it) */
        int v = NB_NONE;
        if (w) {                                             /* flags in the top half: slot, owner, type 0 a player's */
            u32 f = w >> 16;
            if (!(f & 0xf00)) {
                int t = tile_tex_of((f & 0xf) + ((f >> 4) & 0xf) * 10);
                if (t >= 0) v = t;
            }
        }
        nb[i] = v;
        if (v != k) alone = 0;
    }
    if (alone) return &dtex[k];
    if (!live()) dvar_build(1, sun_step());                  /* the title screen: no dpage_tick, so as tiles ask */
    int oldest = 0;
    for (int v = 0; v < DVARS; v++) {
        int same = dvar[v].k == k;
        for (int n = 0; same && n < 8; n++) same = dvar[v].nb[n] == nb[n];
        if (same) {
            dvar[v].used = dvar_frame;
            return dvar[v].addr ? &dvar[v].addr : &dtex[k];
        }
        if (dvar[v].used < dvar[oldest].used) oldest = v;
    }
    if (dvar[oldest].k >= 0 && dvar[oldest].used + 1 >= dvar_frame) return &dtex[k];   /* all in view: this one stays plain */
    dvar[oldest].k = k;
    for (int n = 0; n < 8; n++) dvar[oldest].nb[n] = nb[n];
    dvar[oldest].addr = 0; dvar[oldest].sun = 0xff; dvar[oldest].used = dvar_frame;
    return &dtex[k];
}
/* The draw callback: r0 = index, r1 = the field object, r2 = the tile; -> the word holding the GPU address. */
u32 *c_tile_tex(u32 idx, u8 *mgr, u8 *obj) {
    dpage_gfx();
    if (live()) dwas_live = 1;
    else if (dwas_live) { dwas_live = 0; for (int i = DP_TEX; i < DP_ALL; i++) dtex[i] = 0; }
    if (idx >= 40) {
        u32 k = idx - 40 + 10;
        if (k < DP_TEX) {                                    /* (the title screen has no dpage_tick to make it) */
            if (!dtex[k] && dtex_mem && dmask_ok) {
                const u8 *r = tex_rec(k);
                if (r) tex_make(r, k);
            }
            if (dtex[k]) return tile_word(k, obj);
        }
        idx = 0;
    } else if (local_tile(idx) && dtex[idx % 10]) return tile_word(idx % 10, obj);
    else if (save_tiles()) {
        u32 k = DP_TEX + idx;
        if (!dtex[k] && dtex_mem && dmask_ok)
            tex_make(save_rec(idx), k);
        if (dtex[k]) return tile_word(k, obj);
    }
    return (u32 *)(mgr + 0x2b28) + idx;
}
int c_tile_owner(const u16 *item) {                          /* FUN_0076b1e0 at 0x590100: type 0 takes our owners too */
    if (!(item[1] & 0xf00)) return (item[1] >> 4) & 0xf;
    return FN(0x76b1e0, int, const u16 *)(item);
}
int c_place_design(u16 *item, int type, u32 owner, u32 slot) {   /* FUN_00304f30 at 0x598340: a design put down */
    int r = FN(0x304f30, int, u16 *, int, u32, u32)(item, type, owner, slot);
    if (r && dpage) item[1] = (item[1] & ~0xf0) | ((dpage + 3) << 4);
    return r;
}
/* Worn and carried designs. A design item (type 0) names an owner (bits 4-7) and a slot (bits 0-3), and the game made
   the local player's ones (FUN_00304ef0: wear from the pocket screen, FUN_006bb91c) without the page, so a design of
   another page, worn, came back as page 0's on the next reload or room. Like tiles, those items now carry owner
   page + 3 (c_local_design), and FUN_00769d2c (item -> its design record: the clothes, the item's model, wearing)
   finds them in that page's copy (c_design_rec); while another page is in, page 0's own designs (owner = the local
   player) come from dhome. A page's copy is brought up to date from the records when the page is the one in, and on
   every edit (c_dsn_refresh), so the clothes made from it follow edits. */
static const u8 *page_rec(int p, u32 slot) {
    u8 *l = live();
    if (p == dpage && l) copy(buf(p) + slot * 0x870, l + slot * 0x870, 0x870);
    return blank(buf(p)) ? 0 : buf(p) + slot * 0x870;
}
const u8 *c_design_rec(const u16 *item) {                      /* FUN_00769d2c at its entry: 0 = the stock lookup */
    u32 f = item[1], owner = (f >> 4) & 0xf, slot = f & 0xf;
    if ((f & 0xf00) || slot > 9) return 0;                   /* not a player's design */
    if (owner >= 4 && owner - 3 < DP_PAGES) return page_rec(owner - 3, slot);
    if (dpage && live() && (int)owner == dlocal) return dhome + slot * 0x870;
    return 0;
}
/* The player model's designs (FUN_003189bc): FUN_005c44a0, FUN_005c4f3c and FUN_005c4fd0 take a player's worn piece
   (FUN_0071a7ec, FUN_0071a844, FUN_0071a868 of player + 10: a pointer to the item) and, when it is a design, its record
   by slot from that player's own records, whatever the owner: a pro design of another page came back as the same slot
   of the page in. Here the owner counts, as in c_design_rec. */
const u8 *c_worn_rec(u32 player, u32 k) {                    /* the three, replaced; k: which (0-2) */
    static const u32 piece[3] = { 0x71a7ec, 0x71a844, 0x71a868 };
    u8 *pl = FN(0x2fb96c, u8 *, u32)(player);
    if (!pl || k > 2) return 0;
    const u16 *src = FN(piece[k], const u16 *, u8 *)(pl + 10);
    u16 item[2] = { src[0], src[1] };
    if (!FN(0x76abd4, int, u16 *)(item) && !FN(0x76aa40, int, u16 *)(item)) return 0;
    const u8 *r = c_design_rec(item);
    return r ? r : pl + 0x2c + (FN(0x76bac4, u32, u16 *)(item) % 10) * 0x870;
}
int c_local_design(u16 *item, u32 slot) {                   /* FUN_00304ef0 and FUN_006bb91c, replaced */
    u32 me = local_index(4);
    int r = FN(0x304f30, int, u16 *, int, u32, u32)(item, 0, me < 8 ? me : 0, slot);
    if (r && dpage) item[1] = (item[1] & ~0xf0) | ((dpage + 3) << 4);
    return r;
}
int c_dsn_refresh(u8 *rec) {                                 /* FUN_006ab0b0(design): 1 = done here */
    u8 *l = live();
    if (!l || rec < l || rec >= l + 10 * 0x870) return 0;
    u32 s = (rec - l) / 0x870;
    u8 *mine = buf(dpage) + s * 0x870;                       /* clothes and items made from this page's copy */
    copy(mine, rec, 0x870);
    refresh_all(mine);                                       /* (comes back here: not the records, so stock) */
    tex_make(rec, dpage * 10 + s);
    return dpage != 0;                                       /* page 0: the stock textures too */
}
int c_dsn_tiles(void) { return dpage != 0; }                 /* FUN_006aaf98: 1 = skipped */

/* An icon's texture, FUN_0070bd74 at the five places that make icons (not its two for the world, FUN_006ab0b0: clothes): it
   shows a transparent pixel as palette colour 0, so those become the usual light checker here. */
void c_icon_tex(u8 *d, u32 tex, int one) {
    FN(0x70bd74, void, u8 *, u32, int)(d, tex, one);
    if (!tex) return;
    u32 ctx[3];
    FN(0x1c4c14, void, u32 *, u32)(ctx, tex);
    int pages = one ? 1 : 4, split = d[0x69] < 9;
    for (int p = 0; p < pages; p++)
        for (u32 y = 0; y < 32; y++)
            for (u32 x = 0; x < 32; x++) {
                u32 b = d[0x6c + (p * split) * 0x200 + y * 16 + (x >> 1)];
                if ((x & 1 ? b >> 4 : b & 0xf) == 0xf)
                    put_pixel(ctx, x, y + p * 32, ((x >> 2) ^ (y >> 2)) & 1 ? 0xbbb0 : 0xfff0);
            }
}

/* The screen: its 10 icons again from the records (the same steps as FUN_002db05c) and the page number. */
void dpage_label(u8 *text) {
    static u16 s[12];
    int n = 0, p = dpage + 1;
    if (p >= 10) s[n++] = '1';
    s[n++] = '0' + p % 10;
    s[n++] = '/'; s[n++] = '1'; s[n++] = '0' + DP_PAGES % 10; s[n] = 0;
    if (text) (*(void (**)(void *, const u16 *, int))(*(u32 *)text + 0x78))(text, s, 0);   /* TextBox::SetString */
}
void dpage_icons(u8 *screen) {
    u8 *l = live();
    if (!l) return;
    for (int i = 0; i < 10; i++) {
        u8 *icon = screen + 0x6bc + i * 0x290, *rec = l + l[0x5460 + i] * 0x870;
        c_icon_tex(rec, *(u32 *)(icon + 0x27c), 1);
        *(u8 **)(icon + 0x28c) = rec;
        FN(0x3206bc, void, u8 *)(icon);
        FN(0x32069c, void, u8 *, int)(icon, *(u8 *)(rec + 0x69) < 9);
    }
}

/* Pro designs from the pocket screen. Stock sends a type < 9 away at its Edit option (FUN_00256ce0, 0x256da0) because the
   screen opens the editor (menu 0x7b, FUN_006d1e74(slot, mode) at 0x1a0cd4) with mode 9, which makes the design plain.
   The editor's request word is slot | mode << 4 (0x94f860, FUN_00194bc0): mode 0xc keeps the design's type (type < 6
   gets the 32 x 64 canvas), and bit 12 is the 64 x 64 path a type 8 needs (FUN_00198868). */
int c_edit_open(u32 slot, int mode) {
    u8 *l = live();
    int type = l && slot < 10 ? l[slot * 0x870 + 0x69] : 9;
    int r = FN(0x6d1e74, int, u32, int)(slot, type < 9 ? 0xc : mode);
    if (r && type == 8) *(volatile u32 *)0x94f860 |= 0x1000;
    return r;
}

/* The editor's top-screen preview, BsMyDesignEditModel (made with the scene): its garment models load only in the Able
   Sisters' room (+0x19e5 = room == 0x3f, FUN_002f47d8; its other branch loads the town's signboard instead), and
   FUN_002f5110(model, design, 0) picks the model by design type at +0x19d6: a pro design elsewhere called a model that
   was never loaded (pc 0, seen). There the plain preview (0xb) stands in. */
void c_edit_model(u8 *model, u8 *design, int p3) {
    FN(0x2f5110, void, u8 *, u8 *, int)(model, design, p3);
    if (!model[0x19e5] && model[0x19d6] < 8) model[0x19d6] = 0xb;
}
/* The part picker turns the garment (FUN_002f4ab0 opening it, FUN_002f48c4 closing it: an animator per model at +0x1094 +
   index * 0x20). The plain preview has none (seen: pc 0 from FUN_004ee9cc), so they are skipped while it stands in. */
static int edit_stand_in(const u8 *model) { return !model[0x19e5] && model[0x19d6] == 0xb; }
void c_edit_turn(u8 *model) { if (!edit_stand_in(model)) FN(0x2f4ab0, void, u8 *)(model); }
void c_edit_back(u8 *model) { if (!edit_stand_in(model)) FN(0x2f48c4, void, u8 *)(model); }

/* Change shape. The pocket screen's option list (FUN_00258734) ends with the option id's handler from the table at literal
   0x259ae4, {fn, adj} by id (FUN_00259a4c); build_mod.py points that literal at dopt_table, the stock eight and ours. Edit
   (id 5) now opens a short list, Edit (id 8, the stock handler) / Change shape, and Change shape the shapes. A shape is the
   type byte +0x69: 0-2 dress long / short / no sleeves, 3-5 shirt the same, 6 horned hat, 7 knit hat, 8 standee, 9 plain.
   The art stays as it is: FUN_001b3ab0, the editor's clean-up after a type change, wipes pixels outside a standee. */
#define OPT_CANCEL   7
#define UI_SHAPE     586                                     /* SYS_2D_UI, tools/build_ui_text.py */
#define UI_STYLE     597                                     /* the same: Styles, the four, More..., Inset2, Bumpy2 */
#define OPT_STYLES   13                                      /* the option id of Styles; its rows are the next four */
#define OPT_LIST     0x22b4                                  /* the screen's option list */
struct opt_row { u16 msg, id; };
static const char ui_file[12] = "SYS_2D_UI";
static void opt_show(u8 *screen, const struct opt_row *r, int n) {
    u8 *list = screen + OPT_LIST;
    u8 e[6][0x20] __attribute__((aligned(8)));
    for (int i = 0; i < n; i++) {
        FN(0x5e35dc, void *, void *)(e[i]);
        FN(0x5e34c4, void, void *, const char *, u32, u32, u32, u32, u32)(e[i], ui_file, r[i].msg, 0, 0, r[i].id, r[i].id == OPT_CANCEL ? 1 : 7);
    }
    FN(0x5e49c0, void, u8 *, int, int)(list, n, n - 1);       /* B: the last row, Cancel */
    for (int i = 0; i < n; i++) FN(0x5e4994, void, u8 *, int, void *)(list, i, e[i]);
    FN(0x5e4988, void, u8 *)(list);
    FN(0x5d4a78, void, u8 *, int, int, int)(list, 0, 0, 0);
    for (int i = 0; i < n; i++) FN(0x5e3618, void *, void *)(e[i]);
}
static void opt_edit(u8 *screen) {
    static const struct opt_row r[] = { { 0x141, 8 }, { UI_SHAPE, 9 }, { UI_STYLE, OPT_STYLES }, { 0xb, OPT_CANCEL } };
    opt_show(screen, r, 4);
}
static void opt_styles(u8 *screen) {
    static const struct opt_row r[] = { { UI_STYLE + 1, OPT_STYLES + 1 }, { UI_STYLE + 2, OPT_STYLES + 2 }, { UI_STYLE + 3, OPT_STYLES + 3 },
                                        { UI_STYLE + 4, OPT_STYLES + 4 }, { UI_STYLE + 5, OPT_STYLES + 5 }, { 0xb, OPT_CANCEL } };
    opt_show(screen, r, 6);
}
static void opt_styles2(u8 *screen) {
    static const struct opt_row r[] = { { UI_STYLE + 6, OPT_STYLES + 6 }, { UI_STYLE + 7, 30 }, { 0xb, OPT_CANCEL } };
    opt_show(screen, r, 3);
}
static void opt_shape(u8 *screen) {
    static const struct opt_row r[] = { { UI_SHAPE + 1, 10 }, { UI_SHAPE + 2, 11 }, { UI_SHAPE + 3, 12 }, { UI_SHAPE + 4, 28 }, { UI_SHAPE + 5, 29 }, { 0xb, OPT_CANCEL } };
    opt_show(screen, r, 6);
}
static void opt_sleeves(u8 *screen, int base) {
    struct opt_row r[] = { { UI_SHAPE + 6, base }, { UI_SHAPE + 7, base + 1 }, { UI_SHAPE + 8, base + 2 }, { 0xb, OPT_CANCEL } };
    opt_show(screen, r, 4);
}
static void opt_dress(u8 *screen) { opt_sleeves(screen, 20); }
static void opt_shirt(u8 *screen) { opt_sleeves(screen, 23); }
static void opt_hat(u8 *screen) {
    static const struct opt_row r[] = { { UI_SHAPE + 9, 26 }, { UI_SHAPE + 10, 27 }, { 0xb, OPT_CANCEL } };
    opt_show(screen, r, 3);
}
/* QR codes (work/findings/qr_menu.md). The sewing machine's two menus, 0x80 make and 0x81 read, are in ModuleShop, loaded only
   in shops. c_room_modules (FUN_006a4530 at its two calls) asks for it as well wherever Indoor came up, unless the room did
   already: RequestModule keeps duplicates, and unloading one breaks the other's imports (the campground crash). The game
   has ten module slots and town uses nine, so a refusal is expected somewhere: mod_shop stays 0 and the button stays
   hidden. Both menus also make a 6 MB heap under *0x952c3c on opening (12.3 MB free seen in town), so with less than
   QR_ROOM free the button says so instead (blob/design.c qr_toggle). */
#define QR_ROOM      0x680000
#define SAFE_STRING  0x9047f8                                /* the vtable: literal 0x6a4840 */
int mod_shop;
static int mod_indoor;
static int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }
void c_module_note(u8 *mgr, const u32 *name) {               /* RequestModule FUN_006a42e4, before it */
    (void)mgr;
    const char *n = (const char *)name[1];
    if (same(n, "Shop")) mod_shop = 1;
    if (same(n, "Indoor")) mod_indoor = 1;
}
void c_room_modules(u8 *mgr) {
    mod_shop = mod_indoor = 0;
    FN(0x6a4530, void, u8 *)(mgr);
    if (!mod_indoor || mod_shop) return;
    u32 name[2] = { SAFE_STRING, (u32)"Shop" };
    mod_shop = FN(0x6a42e4, int, u8 *, u32 *)(mgr, name);
}
int qr_room(void) {
    u32 *heap = *(u32 **)0x952c3c;                           /* the free list's largest block: vt+0x40(heap, align) */
    return heap && FN(*(u32 *)(*heap + 0x40), u32, u32 *, int)(heap, 4) >= QR_ROOM;
}
static void shape_set(u8 *screen, int type) {
    u8 *l = live();
    int slot = FN(0x7234f8, int, u8 *)(screen + 0x464);
    if (l && slot >= 0 && slot < 10) {
        u8 *rec = l + l[0x5460 + slot] * 0x870;
        rec[0x69] = type;
        dpage_icons(screen);
    }
    FN(0x257644, void, u8 *)(screen);                        /* back to the grid, as Cancel */
}
static void style_set(u8 *screen, int style) {
    u8 *l = live();
    int slot = FN(0x7234f8, int, u8 *)(screen + 0x464);
    if (l && slot >= 0 && slot < 10) {
        u8 *rec = l + l[0x5460 + slot] * 0x870;
        rec[DESIGN_STYLE] = style;
        c_dsn_refresh(rec);                                  /* the tiles in town show it at once */
    }
    FN(0x257644, void, u8 *)(screen);                        /* back to the grid, as Cancel */
}
#define STYLE(n) static void style_##n(u8 *screen) { style_set(screen, n); }
STYLE(0) STYLE(1) STYLE(2) STYLE(3) STYLE(4) STYLE(5)
#define SHAPE(n) static void shape_##n(u8 *screen) { shape_set(screen, n); }
SHAPE(0) SHAPE(1) SHAPE(2) SHAPE(3) SHAPE(4) SHAPE(5) SHAPE(6) SHAPE(7) SHAPE(8) SHAPE(9)
#define H(fn) (u32)(fn), 0
u32 dopt_table[] = {
    H(0x2570d0), H(0x2596b8), H(0x2594b0), H(0x257d5c), H(0x258c0c), H(opt_edit), H(0x2574d8), H(0x257644),   /* stock; 5: Edit */
    H(0x256ce0), H(opt_shape), H(opt_dress), H(opt_shirt), H(opt_hat), H(opt_styles), H(style_0), H(style_1),
    H(style_2), H(style_3), H(opt_styles2), H(style_4),
    H(shape_0), H(shape_1), H(shape_2), H(shape_3), H(shape_4), H(shape_5), H(shape_6), H(shape_7), H(shape_8), H(shape_9),
    H(style_5),
};

/* Transparent pixels: pixel value 0xF in a design.

   The editor works on a canvas of u16 RGB | index (FUN_0070ba0c fills it from the design, FUN_001b3340 writes it back at
   Done). Index 0xF there means "masked": never painted, the fill and the stamps skip it, and the write-back makes it 0xC.
   So transparency on the canvas is a reserved value: an RGB in no palette colour (table 0x95c010), with index 14. It is
   the checker's two colours, CLEAR_A and CLEAR_B by position, and that lives in one place: every canvas write comes through
   FUN_001c4bf4 and every read through FUN_0070d904, and both are ours (c_canvas_write, c_canvas_read). Writing either value
   picks the square's colour, reading gives CLEAR_A for both, so the paint (the u16 at editor +0x9e6), fill and stamps see one
   value, and undo copies canvases whole so the squares stay put. c_canvas_load puts it where a design has 0xF, after the
   stock fill (which made those index 0 and the same steps as stock here find them again), and c_canvas_get turns it into
   0xF for the write-back, where the "0xF or more -> 0xC" limit moved into it (the masked pixels). Changing palette colour 15
   (index 14) rewrites by index, so it paints the transparent pixels. */
#define EDIT_VT      0x8eae94                                /* BsMenuEdit */
#define MENU_NOW     (*(volatile u32 *)0x98c500)
#define TOUCH        ((const volatile u8 *)0xad56e0)         /* +0 held, +1 changed this frame, +0xa x, +0xc y */
#define CLEAR_A      0xeefe                                  /* the checker, light and dark: RGB in no colour, index 14 */
#define CLEAR_B      0xbbce
#define CLEAR_CELL   1                                       /* shift: canvas pixels per square */
#define PANE_ALPHA   0xb4                                    /* (the pane constructor, 0x4b78e8) */       
#define PANE_FLAGS   0xb7
#define EDIT_SEL     0x5c3c                                  /* the editor's palette selection */
static u8 *pal_layout, *pal_hi;                              /* the palette layout, the swatch's green box */
static u8 *pal_ok[15];                                       /* the colours' green boxes: P_ok_00.. */
static u32 paint_sel;                                        /* the palette selection when the swatch was touched */
u32 dsn_paints;                                              /* (read over RPC) */
u32 edit_paint;                                              /* != 0: the paint, over the palette's (cave at 0x1953dc:
                                                                FUN_001950dc sets +0x9e6 from the palette every frame) */
static inline u32 px(const u8 *r, u32 page, u32 row, u32 x) {
    u32 b = r[0x6c + page * 0x200 + row * 16 + (x >> 1)];
    return x & 1 ? b >> 4 : b & 0xf;
}
#define canvas_at(ctx, x, y) ((u16 *)(ctx)[0] + FN(0x757aa0, int, u32 *, u32, u32)(ctx, x, y))
void c_canvas_write(u32 *ctx, u32 x, u32 y, u32 v) {         /* FUN_001c4bf4 */
    v &= 0xffff;
    if (v == CLEAR_A || v == CLEAR_B) v = ((x >> CLEAR_CELL) ^ (y >> CLEAR_CELL)) & 1 ? CLEAR_B : CLEAR_A;
    *canvas_at(ctx, x, y) = v;
}
u32 c_canvas_read(u32 *ctx, u32 x, u32 y) {                  /* FUN_0070d904 */
    u32 v = *canvas_at(ctx, x, y);
    return v == CLEAR_B ? CLEAR_A : v;
}
void c_canvas_load(u8 *d, void *tex, u32 part) {             /* FUN_0070ba0c at its three callers */
    FN(0x70ba0c, void, u8 *, void *, u32)(d, tex, part);
    if (!tex) return;
    u32 ctx[3];
    FN(0x1c4c14, void, u32 *, void *)(ctx, tex);
    u32 v = CLEAR_A;
    #define canvas_put FN(0x1c4bf4, void, u32 *, u32, u32, u32)
    if (d[0x69] == 8) {                                      /* the standee: four pages, offset, with a shape mask */
        const u8 *off = (const u8 *)0x88e8c0;
        const u32 *mask = (const u32 *)0x88e9c8;
        for (u32 p = 0; p < 4; p++)
            for (u32 y = 0; y < 32; y++)
                for (u32 x = 0; x < 32; x++) {
                    u32 cx = off[p * 2] + x;
                    if (cx < 0x34 && !(mask[y + p * 32] & (1u << x)) && px(d, p, y, x) == 0xf) canvas_put(ctx, cx, off[p * 2 + 1] + y, v);
                }
        return;
    }
    struct { int y0; u32 page, w, h; char rot, extra; int y1; } m;
    FN(0x70b7e8, void, u8 *, void *, u32)(d, &m, part);
    for (u32 x = 0; x < m.w; x++)
        for (u32 y = 0; y < m.h; y++)
            if (px(d, m.page & 3, (m.y0 + y) & 0x1f, x & 0x1f) == 0xf) {
                if (m.rot) canvas_put(ctx, m.h - y - 1, x, v); else canvas_put(ctx, x, y, v);
            }
    if (m.extra)
        for (u32 x = 0; x < 32; x++)
            for (u32 y = 0; y < 16; y++)
                if (px(d, 3, (m.y1 + y) & 0x1f, x) == 0xf) canvas_put(ctx, x, y + 0x20, v);
}
u32 c_canvas_get(u32 *ctx, u32 x, u32 y) {                   /* FUN_0070d904 in FUN_001b3340: -> the design's index */
    u32 v = FN(0x70d904, u32, u32 *, u32, u32)(ctx, x, y) & 0xffff;
    if (v == CLEAR_A) return 0xf;
    return (v & 0xf) == 0xf ? 0xc : v;
}
void c_pal_build(u8 *layout, u32 a, u32 b, u32 c) {          /* edit_palt.bclyt, bl FUN_00569184 at 0x60ed3c */
    FN(0x569184, void, u8 *, u32, u32, u32)(layout, a, b, c);
    pal_layout = layout;
    pal_hi = FN(0x56878c, u8 *, void *, const char *)(layout, "P_vtrans_h");
    char name[] = "P_ok_00";
    for (int i = 0; i < 15; i++) {
        name[5] = '0' + i / 10;
        name[6] = '0' + i % 10;
        pal_ok[i] = FN(0x56878c, u8 *, void *, const char *)(layout, name);
    }
}
/* A palette colour made transparent. The screen for changing colours works on the design itself (0x98b2b8) and a change there
   sets the widget's +0x1f4b, which makes the editor reload the canvas from the design (FUN_00195dd4). So the transparent swatch,
   which stays up on that screen, turns the selected slot's pixels into 0xF in the design and sets the same flag; c_canvas_load
   then shows them as the checker. The slot keeps its colour. Back only restores the palette bytes, so the pixels are kept here and
   c_pal_back, at its two restore loops (FUN_001b3174 at 0x610180 and 0x6104e8; 0x610480 is the preset page), puts them back. */
#define PAL_WIDGET   0x3d1c                                  /* in the editor: EDIT_SEL is its +0x1f20 */
#define PAL_STATE    0xc
#define PAL_SETTING  0x60ff0c                                /* the state: changing colours */
#define PAL_SLOT     0x1f20
#define PAL_CHANGED  0x1f4b
#define PAL_MODE     0x1f4c                                  /* 0: not on this screen */
#define WORK_DESIGN  ((u8 *)0x98b2b8)
#define DESIGN_PIX   0x6c
#define DESIGN_KIND  0x69                                    /* 9: the plain one-page pattern */
static u8 pal_pixels[0x800];                                 /* the design's pixels before the first colour went */
static int pal_saved;
static void pal_clear_slot(u8 *w) {
    u8 *pix = WORK_DESIGN + DESIGN_PIX;
    u32 slot = *(u32 *)(w + PAL_SLOT), bytes = WORK_DESIGN[DESIGN_KIND] == 9 ? 0x200 : 0x800;
    if (slot > 14) return;
    if (!pal_saved) {
        for (u32 i = 0; i < 0x800; i++) pal_pixels[i] = pix[i];
        pal_saved = 1;
    }
    for (u32 i = 0; i < bytes; i++) {
        u32 lo = pix[i] & 0xf, hi = pix[i] >> 4;
        if (lo == slot) lo = 0xf;
        if (hi == slot) hi = 0xf;
        pix[i] = hi << 4 | lo;
    }
    w[PAL_CHANGED] = 1;
}
void c_pal_back(u8 *design, u32 slot, u32 colour) {
    FN(0x1b3174, void, u8 *, u32, u32)(design, slot, colour);
    if (pal_saved) {
        for (u32 i = 0; i < 0x800; i++) design[DESIGN_PIX + i] = pal_pixels[i];
        pal_saved = 0;
    }
}

static void edit_tick(void) {
    u32 m = MENU_NOW;
    u8 *ed = m ? (u8 *)m - 0x14 : 0;
    if (!ed || *(u32 *)ed != EDIT_VT) { pal_hi = 0; edit_paint = 0; pal_saved = 0; return; }
    u32 sel = *(u32 *)(ed + EDIT_SEL);
    u8 *w = ed + PAL_WIDGET;
    if (!w[PAL_MODE]) pal_saved = 0;                         /* left with OK: those pixels stay */
    if (edit_paint && sel != paint_sel) edit_paint = 0;      /* a colour chosen with the buttons */
    if (pal_hi) {
        /* The colours' boxes go by alpha: edit_palt_select drives their visibility, never their alpha. */
        pal_hi[PANE_FLAGS] = (pal_hi[PANE_FLAGS] & ~1) | (edit_paint != 0);
        for (int i = 0; i < 15; i++)
            if (pal_ok[i]) pal_ok[i][PANE_ALPHA] = edit_paint ? 0 : 0xff;
    }
    if (TOUCH[0] && TOUCH[1]) {
        int x = *(volatile s16 *)(TOUCH + 0xa), y = *(volatile s16 *)(TOUCH + 0xc);
        if (x >= 16 && x < 52 && y >= 107 && y < 143) {         /* the swatch: tools/build_edit_layout.py POS */
            if (w[PAL_MODE]) {                                  /* changing colours: the selected one goes */
                if (*(u32 *)(w + PAL_STATE) == PAL_SETTING) pal_clear_slot(w);
            } else {
                edit_paint = CLEAR_A;
                paint_sel = sel;
                dsn_paints++;
            }
        } else if (x >= 244 && y >= 44 && y < 170) edit_paint = 0;   /* a palette colour */
    }
}

/* On the ground: a tile with transparent pixels is blended over the ground. FUN_00590298 draws a tile; with +0x68 bit 0x800
   it calls FUN_0058fcb0 before the mesh (an object fading: its own alpha test, blend and last TEV stage) and afterwards
   drops all cached state (FUN_004f05cc(0x1fff), the material bound again). c_tile_flags gives such tiles that bit (only as
   read there: both reads at 0x59045c / 0x59047c, nothing is stored), and c_tile_fade writes, in place of FUN_0058fcb0: the
   last TEV stage's alpha = texture 0 alpha x 4, alpha test GREATER 0 and blending (registers as FUN_0012d5bc). A texture's
   alpha is also its surface (dmask), so x 4 makes every surface value of 4 and up solid and leaves 0..3 for coverage:
   tex_make gives pixels away from an edge their surface (at least 4), and the rest a weighted count of the solid pixels
   around them, a one pixel feather, and transparent pixels a neighbour's colour for the smooth filter (FUN_00590298 sets
   linear, 0x5903c8). */
static int tile_clear(const u8 *obj) {
    u32 idx = obj[0x11e], k = idx >= 40 ? idx - 30 : local_tile(idx) ? idx % 10 : save_tiles() ? DP_TEX + idx : DP_ALL;
    return k < DP_ALL && dtrans[k];
}
u32 c_tile_flags(u8 *obj) {
    u32 f = *(u32 *)(obj + 0x68);
    if ((*(u16 *)(obj + 0x64) & 0x7fff) == 0x9d && !(f & 0x800) && tile_clear(obj)) f |= 0x800;
    return f;
}
void c_tile_fade(u8 *obj) {
    if (*(u32 *)(obj + 0x68) & 0x800) { FN(0x58fcb0, void, u8 *)(obj); return; }    /* really fading */
    static const u32 cmd[] = {
        (3 << 16) | (3 << 20) | (3 << 24), 0x000c00f8,       /* TEV5 alpha sources: texture 0 */
        0, 0x000600f9,                                       /* its alpha operands: source alpha */
        0, 0x000400fa,                                       /* combine: replace */
        2 << 16, 0x000400fc,                                 /* scale 4 */
        1 | (6 << 4), 0x000f0104,                            /* alpha test: enabled, GREATER, reference 0 */
        0xe40100, 0x00030100,                                /* blending on */
        0x76760000, 0x000f0101,                              /* source alpha, one minus source alpha */
    };
    u32 *p;
    FN(0x1277dc, void, u32, u32 **)(0x208, &p);
    u32 *start = p;
    for (u32 i = 0; i < sizeof cmd / 4; i++) *p++ = cmd[i];
    FN(0x1279b4, void, u32)((u8 *)p - (u8 *)start);
}
