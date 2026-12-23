/* Many layouts at once, for the numbers only: cliff_many site.bin areas tiles seeds  (site.bin: see cliff_dump.cpp) */
#include <cstdio>
#include <cstdlib>
#include "cliff_land.h"
using namespace Cliffs;
int main(int, char** a) {
    FILE* f = std::fopen(a[1], "rb");
    int wh[2];
    std::fread(wh, 4, 2, f);
    Site s{wh[0], wh[1], {}, {}};
    const size_t n = size_t(s.w) * s.h;
    s.may.resize(n), s.walk.resize(n);
    std::fread(s.may.data(), 1, n, f), std::fread(s.walk.data(), 1, n, f);
    std::fclose(f);
    const int areas = std::atoi(a[2]);
    for (int seed = 1; seed <= std::atoi(a[4]); seed++) {
        Maker m(s, unsigned(seed));
        const int made = m.make(areas, std::atoi(a[3]));
        std::vector<char> seen(n);
        std::vector<std::array<int, 3>> list; /* size, middle */
        for (size_t i = 0; i < n; i++) {
            if (seen[i] || !m.land.at(int(i % s.w), int(i / s.w))) continue;
            std::vector<int> todo{int(i)};
            seen[i] = 1;
            long c = 0, sx = 0, sy = 0;
            while (!todo.empty()) {
                const int k = todo.back(), x = k % s.w, y = k / s.w;
                todo.pop_back();
                c++, sx += x, sy += y;
                const int nx[4] = {x + 1, x - 1, x, x}, ny[4] = {y, y, y + 1, y - 1};
                for (int q = 0; q < 4; q++) {
                    if (nx[q] < 0 || ny[q] < 0 || nx[q] >= s.w || ny[q] >= s.h) continue;
                    const int o = ny[q] * s.w + nx[q];
                    if (!seen[o] && m.land.at(nx[q], ny[q])) seen[o] = 1, todo.push_back(o);
                }
            }
            list.push_back({int(c), int(sx / c * 100 / s.w), int(sy / c * 100 / s.h)});
        }
        std::sort(list.rbegin(), list.rend());
        int acres = 0;
        size_t gv = 0, gi = 0, rv = 0, ri = 0;
        for (int y = 0; y < s.h / 16; y++)
            for (int x = 0; x < s.w / 16; x++)
                if (m.land.acre(x, y)) {
                    acres++;
                    const Builder b(m.land, x, y);
                    gv = std::max(gv, b.grass.v.size()), gi = std::max(gi, b.grass.i.size()), rv = std::max(rv, b.rock.v.size()), ri = std::max(ri, b.rock.i.size());
                }
        std::printf("made %d acres %2d mesh %zu/%zu %zu/%zu big %d at %d%%,%d%% others", made, acres, gv, gi, rv, ri, list.empty() ? 0 : list[0][0], list.empty() ? 0 : list[0][1], list.empty() ? 0 : list[0][2]);
        for (size_t k = 1; k < list.size(); k++) std::printf(" %d", list[k][0]);
        std::printf("\n");
    }
}
