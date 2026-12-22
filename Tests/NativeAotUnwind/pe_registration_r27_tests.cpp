#include "../../Tools/Phase23/pe_registration_r27.h"
#include <array>
#include <cstdio>
#include <cstdlib>

using namespace guidexos;
static void Check(bool value) { if (!value) { std::puts("FAIL"); std::abort(); } }
struct Fixture {
    alignas(8) std::array<std::uint8_t, 4096> bytes{};
    void Put(unsigned pos, std::uint32_t value, unsigned n = 4) {
        for (unsigned i = 0; i < n; ++i) bytes[pos+i] = std::uint8_t(value >> (8*i));
    }
    Fixture() {
        Put(0, 0x5a4d, 2); Put(60, 128); Put(128, 0x4550);
        Put(132, 0x8664, 2); Put(134, 2, 2); Put(148, 240, 2);
        const unsigned opt = 152, sections = opt + 240;
        Put(opt, 0x20b, 2); Put(opt+56, 4096); Put(opt+108, 16);
        Put(opt+136, 0x800); Put(opt+140, 12);
        Put(sections+8, 0x400); Put(sections+12, 0x400); Put(sections+36, 0x60000020);
        Put(sections+40+8, 0x400); Put(sections+40+12, 0x800);
        Put(sections+40+36, 0x40000040);
    }
    bool Describe(std::uintptr_t callback, bool missing = false) {
        registration25::Record record{};
        std::uintptr_t callbacks[14]{};
        for (unsigned i : {0u, 1u, 3u, 5u, 6u, 7u, 8u, 9u}) callbacks[i] = callback;
        if (missing) callbacks[0] = 0;
        return pe27::Describe({bytes.data(), bytes.size()}, {0x400,0x80}, {0x500,0x20},
                              callbacks, 14, record);
    }
};
int main() {
    Fixture f;
    const auto base = reinterpret_cast<std::uintptr_t>(f.bytes.data());
    Check(f.Describe(base+0x410));
    Check(!f.Describe(base+0x410, true));
    Check(!f.Describe(base+0x810));
    Check(!f.Describe(base-1));
    f.Put(152+140, 11); Check(!f.Describe(base+0x410));
    f.Put(152+140, 12); f.Put(152+240+36, 0xe0000020); Check(!f.Describe(base+0x410));
    f.Put(152+240+36, 0x60000020); f.Put(152+240+40+12, 0x700);
    Check(!f.Describe(base+0x410));
    f.Put(152+240+40+12, 0x800); f.Put(60, UINT32_MAX); Check(!f.Describe(base+0x410));
    std::puts("PASS mapped_pe=1 callback_bounds=1 permissions=1 directory=1 overlap=1 truncation=1");
}
