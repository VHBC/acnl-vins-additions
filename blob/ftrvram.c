/* Bigger furniture geometry: a model's vertex / index buffers may spill from its bank's VRAM heaps into the shared VRAM.

   BsFtrMgr's setup (FUN_00690674) gives every furniture model bank, besides its model-file buffer (literal 0x690a78,
   StageHeap), two small VRAM heaps its vertex and index buffers go into: FUN_00566b68(size, "<bank>VramA" /
   "<bank>VramB", parent, ...), 0x5014 and 0x157c bytes (literals 0x690a9c / 0x690f78), children of the graphics
   memory manager's (*0x952b8c) rootVramA (+0xc, 3 MB at 0x1f000000) / rootVramB (+0x10, 0x1f300000), both
   ssys::ma::VramExpHeap (+0x2c last offset, +0x30 base). The GL driver allocates through graphic::MemoryMgr (vtable
   0x90abc0; *0x9752ec): slot 2 alloc FUN_00616fd8(m, area, type, ?, size), slot 3 free FUN_00616f40(m, area, ?, ?,
   ptr); areas 0x20000 / 0x30000 use the heaps at m+0x18 / m+0x1c, which point at a bank's heaps while its model
   loads. A model bigger than ~20 KB of vertices got no buffer (address 0) and the GPU hung (seen live: test_big, three
   of five vertex buffers at 0).
   Tried first and dropped: geometry in main memory (a VRAM heap over SystemHeap: the GL driver makes GPU addresses by
   the area asked for, VRAM, so it hung at the title; the files' location flags are overwritten by the loader).
   Here: a failed VRAM allocation is retried in the root it belongs to (the shared, ~1 MB free in town) and remembered,
   and its free goes back to that root (bank heaps are carved from the roots' ranges, so an address alone cannot tell).
   Real VRAM throughout. */
#include "game.h"

#define gfx_alloc_stock FN(0x616fd8, void *, u8 *, u32, u32, u32, u32)
#define gfx_free_stock  FN(0x616f40, void, u8 *, u32, u32, u32, void *)
#define GFX_ROOTS       (*(u8 *volatile *)0x952b8c)             /* +0xc rootVramA, +0x10 rootVramB */

static u8 *root_of(u32 area) {
    u8 *g = GFX_ROOTS;
    return !g ? 0 : area == 0x20000 ? *(u8 **)(g + 0xc) : area == 0x30000 ? *(u8 **)(g + 0x10) : 0;
}
#define SPILL_MAX 256
static u32 spilled[SPILL_MAX];                                 /* buffers we put in a root (0: free entry) */
u32 ftr_vram_spills, ftr_vram_spill_fail;                      /* (read over RPC) */
/* Our own emulator build offers 15 MB of video memory instead of the console's 6 (it says so in the kernel's
   config page, where a console and other emulators have 0); the game's second video heap, rootVramB, then reaches
   to 0x1FF00000 (build_mod.py, patch D4). A request for the first half (area 0x20000) that finds it full goes into
   that big second half: the address alone decides the physical address, the area is only where to look. */
#define VRAM_EXT   (*(volatile u32 *)0x1FF80080 == 0xF00000)
#define VRAM_B     0x1F300000u
u32 ftr_vram_b;                                                /* requests answered from the second half */
void *c_gfx_alloc(u8 *m, u32 area, u32 type, u32 a3, u32 size) {
    void *p = gfx_alloc_stock(m, area, type, a3, size);
    u8 *root = root_of(area);
    if (p || !root) return p;
    u8 **cur = (u8 **)(m + (area == 0x20000 ? 0x18 : 0x1c));
    u8 *keep = *cur;
    if (keep != root) {                                       /* the bank's heap is full: the shared VRAM */
        int k = 0;
        while (k < SPILL_MAX && spilled[k]) k++;
        if (k < SPILL_MAX) {
            *cur = root;
            p = gfx_alloc_stock(m, area, type, a3, size);
            *cur = keep;
            if (p) { spilled[k] = (u32)p; ftr_vram_spills++; return p; }
        }
    }
    if (area == 0x20000 && VRAM_EXT && (root = root_of(0x30000)) != 0) {
        *cur = root;
        p = gfx_alloc_stock(m, area, type, a3, size);
        *cur = keep;
        if (p) { ftr_vram_b++; return p; }
    }
    ftr_vram_spill_fail++;
    return 0;
}
void c_gfx_free(u8 *m, u32 area, u32 a2, u32 a3, void *ptr) {
    u8 *root = root_of(area);
    if (area == 0x20000 && (u32)ptr >= VRAM_B && (root = root_of(0x30000)) != 0) {   /* one we put in the second half */
        u8 **cur = (u8 **)(m + 0x18);
        u8 *keep = *cur;
        *cur = root;
        gfx_free_stock(m, area, a2, a3, ptr);
        *cur = keep;
        return;
    }
    for (int k = 0; root && ptr && k < SPILL_MAX; k++)
        if (spilled[k] == (u32)ptr) {                         /* one of ours: back to the root */
            spilled[k] = 0;
            u8 **cur = (u8 **)(m + (area == 0x20000 ? 0x18 : 0x1c));
            u8 *keep = *cur;
            *cur = root;
            gfx_free_stock(m, area, a2, a3, ptr);
            *cur = keep;
            return;
        }
    gfx_free_stock(m, area, a2, a3, ptr);
}
