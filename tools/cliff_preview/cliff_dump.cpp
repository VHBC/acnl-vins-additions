/* Runs the raised ground's layout and mesh maker (the program's native/cliff_land.h) outside the game.
   cliff_dump site.bin out.bin seed areas tiles   (or areas 0: site.bin's own land is used)
   site.bin: i32 w, h, u8 may[w*h], u8 walk[w*h], u8 land[w*h]
   out.bin: i32 made, w, h, u8 land[w*h], then per raised acre: i32 ax, ay, and for grass and rock: i32 nv, ni, verts
   (p3 n3 uv2 alpha as 9 floats), u16 indices; ends with ax = -1 */
#include <cstdio>
#include <cstdlib>
#include <string>
#include "cliff_land.h"
using namespace Cliffs;
int main(int, char** a) {
    FILE* f = std::fopen(a[1], "rb");
    int wh[2];
    std::fread(wh, 4, 2, f);
    Site s{wh[0], wh[1], {}, {}};
    const size_t n = size_t(s.w) * s.h;
    s.may.resize(n), s.walk.resize(n);
    std::vector<std::uint8_t> l(n);
    std::fread(s.may.data(), 1, n, f), std::fread(s.walk.data(), 1, n, f), std::fread(l.data(), 1, n, f);
    std::fclose(f);
    Maker m(s, unsigned(std::atoi(a[3])));
    int made = 0;
    if (std::atoi(a[4])) {
        made = m.make(std::atoi(a[4]), std::atoi(a[5]));
    } else {
        for (size_t i = 0; i < n; i++) m.land.t[i / s.w][i % s.w] = l[i];
    }
    f = std::fopen(a[2], "wb");
    const int head[3] = {made, s.w, s.h};
    std::fwrite(head, 4, 3, f);
    for (int y = 0; y < s.h; y++) std::fwrite(m.land.t[y], 1, size_t(s.w), f);
    size_t top[4] = {};
    for (int y = 0; y < s.h / 16; y++)
        for (int x = 0; x < s.w / 16; x++) {
            if (!m.land.acre(x, y)) continue;
            const Builder b(m.land, x, y);
            const int at[2] = {x, y};
            std::fwrite(at, 4, 2, f);
            int k = 0;
            for (const Mesh* q : {&b.grass, &b.rock}) {
                top[k] = std::max(top[k], q->v.size()), top[k + 1] = std::max(top[k + 1], q->i.size()), k += 2;
                const int c[2] = {int(q->v.size()), int(q->i.size())};
                std::fwrite(c, 4, 2, f);
                for (const Vert& v : q->v) {
                    const float o[9] = {v.p[0], v.p[1], v.p[2], v.n[0], v.n[1], v.n[2], v.uv[0], v.uv[1], v.alpha / 255.0f};
                    std::fwrite(o, 4, 9, f);
                }
                std::fwrite(q->i.data(), 2, q->i.size(), f);
            }
        }
    { /* out.bin.map: the town map's picture of every acre, 64 x 64 RGB, row by row */
        FILE* g = std::fopen((std::string(a[2]) + ".map").c_str(), "wb");
        std::array<std::uint8_t, 3> pic[64 * 64];
        for (int y = 0; y < s.h / 16; y++)
            for (int x = 0; x < s.w / 16; x++) map_picture(m.land, x, y, pic), std::fwrite(pic, 1, sizeof(pic), g);
        std::fclose(g);
    }
    const int end = -1;
    std::fwrite(&end, 4, 1, f);
    std::fclose(f);
    int up = 0, ramps = 0;
    for (auto& r : m.land.t) for (int t : r) up += t != 0, ramps += is_ramp(t);
    std::printf("made %d, raised tiles %d, ramps %d, most grass %zu v %zu i, rock %zu v %zu i\n", made, up, ramps / (RAMP_LEN * RAMP_WIDE), top[0], top[1], top[2], top[3]);
}
