#include "../../Tools/Phase23/bounded_gc_bits_r27.h"
#include <array>
#include <cstdio>
#include <cstdlib>

using namespace guidexos::gc27;
static void Check(bool condition) { if (!condition) { std::puts("FAIL"); std::abort(); } }
struct Writer {
    std::array<std::uint8_t, 32> bytes{};
    unsigned pos = 0;
    void Write(std::uint64_t v, unsigned n) {
        for (unsigned i = 0; i < n; ++i, ++pos)
            bytes[pos / 8] |= std::uint8_t(((v >> i) & 1) << (pos % 8));
    }
    void Unsigned(std::uint64_t v, unsigned base) {
        const auto mask = (std::uint64_t(1) << base) - 1;
        do {
            auto chunk = v & mask;
            v >>= base;
            Write(chunk | (v ? mask + 1 : 0), base + 1);
        } while (v);
    }
};
int main() {
    unsigned cases = 0;
    for (unsigned base = 1; base <= 8; ++base) {
        for (std::uint64_t v : {0ull, 1ull, 7ull, 127ull, 255ull, 65535ull, 0xffffffffull}) {
            Writer w;
            w.Write(5, 3);
            w.Unsigned(v, base);
            BitReader r(w.bytes.data(), (w.pos + 7) / 8);
            std::uint64_t actual = 0;
            Check(r.Read(3, actual) && actual == 5);
            Check(r.Unsigned(base, actual) && actual == v && r.Position() == w.pos);
            Check(r.Seek(3) && r.Unsigned(base, actual) && actual == v);
            ++cases;
        }
    }
    std::uint8_t negative[] = {0x3f}; // base 6, signed -1
    BitReader s(negative, 1);
    std::int64_t signedValue = 0;
    Check(s.Signed(6, signedValue) && signedValue == -1);
    std::uint8_t incomplete[] = {0xff};
    BitReader bad(incomplete, 1);
    std::uint64_t unchanged = 123;
    Check(!bad.Unsigned(3, unchanged) && unchanged == 123 && !bad.Valid());
    Check(!bad.Seek(0));
    BitReader edge(incomplete, 1);
    Check(edge.Seek(8) && edge.Skip(0) && !edge.Read(1, unchanged));
    BitReader overflow(incomplete, 1);
    Check(!overflow.Skip((std::numeric_limits<std::size_t>::max)()));
    BitReader null(nullptr, 1);
    Check(!null.Read(0, unchanged));
    Writer bitmap;
    bitmap.Write(1, 1); bitmap.Write(1, 1); // RLE, first run uses run encoding
    bitmap.Unsigned(1, 2); bitmap.Unsigned(1, 4); bitmap.Unsigned(0, 2);
    BitReader br(bitmap.bytes.data(), (bitmap.pos + 7) / 8);
    std::array<std::uint8_t, 4> decoded{};
    Check(ReadBitVector(br, decoded.size(), decoded.data()));
    Check(decoded[0] == 0 && decoded[1] == 1 && decoded[2] == 1 && decoded[3] == 0);
    Writer chunk;
    chunk.Unsigned(1, 3); chunk.Write(1, 1);
    while (chunk.pos % 8) chunk.Write(0, 1);
    chunk.Write(0, 1); chunk.Write(5, 3); // could-be-live bitmap
    chunk.Write(1, 1); chunk.Write(1, 1); chunk.Write(10, 6); chunk.Write(0, 1);
    chunk.Write(0, 1); chunk.Write(0, 1);
    BitReader cr(chunk.bytes.data(), (chunk.pos + 7) / 8);
    std::array<std::uint8_t, 3> live{};
    Check(InterruptibleLive(cr, {true, 5, 64}, {3, 0, 0}, live.data(), live.size()) == LiveStatus::Ok);
    Check(live[0] == 0 && live[1] == 0 && live[2] == 0);
    Check(InterruptibleLive(cr, {true, 15, 64}, {3, 0, 0}, live.data(), live.size()) == LiveStatus::Ok);
    Check(live[0] == 1 && live[1] == 0 && live[2] == 0);
    std::printf("PASS unsigned_cases=%u signed=1 bounds=1\n", cases);
}
