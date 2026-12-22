#pragma once
#include "gc_metadata_r27.h"

namespace guidexos { namespace pe27 {
// The loader must supply a stable, readable mapped image and a readable
// callback span. Parsing PE headers cannot establish either memory contract.
struct Image {
    const std::uint8_t* Base;
    std::size_t Size;
};
inline std::uint16_t U16(const std::uint8_t* p) {
    return std::uint16_t(p[0]) | (std::uint16_t(p[1]) << 8);
}
struct Sections {
    Image View;
    std::size_t Offset;
    std::uint16_t Count;
    std::uint32_t FunctionRva, FunctionSize;
    bool Covers(registration25::Range range, bool executable) const {
        if (!range.Size || !registration25::Contains(View.Size, range.Rva, range.Size)) return false;
        for (unsigned i = 0; i < Count; ++i) {
            const auto* s = View.Base + Offset + i * 40;
            const std::uint32_t size = registration25::Read32(s + 8);
            const std::uint32_t rva = registration25::Read32(s + 12);
            const std::uint32_t flags = registration25::Read32(s + 36);
            if (!(flags & 0x40000000u) || (flags & 0x80000000u) ||
                (executable && !(flags & 0x20000000u))) continue;
            if (range.Rva >= rva && range.Rva - rva <= size &&
                range.Size <= size - (range.Rva - rva)) return true;
        }
        return false;
    }
};
inline bool Parse(Image image, Sections& result) {
    using registration25::Contains;
    using registration25::Read32;
    if (!image.Base || !Contains(image.Size, 0, 64) || U16(image.Base) != 0x5a4d) return false;
    std::size_t pe = Read32(image.Base + 60);
    if (!Contains(image.Size, pe, 24) || Read32(image.Base + pe) != 0x4550 ||
        U16(image.Base + pe + 4) != 0x8664) return false;
    const auto count = U16(image.Base + pe + 6);
    const auto optionalSize = U16(image.Base + pe + 20);
    const std::size_t opt = pe + 24;
    if (!count || count > 96 || optionalSize < 144 || !Contains(image.Size, opt, optionalSize) ||
        U16(image.Base + opt) != 0x20b || Read32(image.Base + opt + 56) != image.Size ||
        Read32(image.Base + opt + 108) < 4) return false;
    const std::size_t table = opt + optionalSize;
    if (!Contains(image.Size, table, std::size_t(count) * 40)) return false;
    Sections sections{image, table, count, Read32(image.Base + opt + 136),
                      Read32(image.Base + opt + 140)};
    for (unsigned i = 0; i < count; ++i) {
        const auto* s = image.Base + table + i * 40;
        const auto size = Read32(s + 8), rva = Read32(s + 12);
        if (!Contains(image.Size, rva, size)) return false;
        for (unsigned j = 0; size && j < i; ++j) {
            const auto* previous = image.Base + table + j * 40;
            registration25::Range a{rva, size}, b{Read32(previous + 12), Read32(previous + 8)};
            if (b.Size && registration25::Overlaps(a, b)) return false;
        }
    }
    if (!sections.FunctionSize || sections.FunctionSize % 12 ||
        (sections.FunctionRva & 3) ||
        !sections.Covers({sections.FunctionRva, sections.FunctionSize}, false)) return false;
    result = sections;
    return true;
}
inline bool Describe(Image image, registration25::Range managed, registration25::Range unboxing,
                     const std::uintptr_t* callbacks, std::size_t count,
                     registration25::Record& record) {
    Sections sections{};
    if (!Parse(image, sections) || !sections.Covers(managed, true) ||
        !sections.Covers(unboxing, true) || registration25::Overlaps(managed, unboxing) ||
        !callbacks || count != 14) return false;
    const auto base = reinterpret_cast<std::uintptr_t>(image.Base);
    if (image.Size > (std::numeric_limits<std::uintptr_t>::max)() - base) return false;
    for (std::size_t i = 0; i < count; ++i) {
        // Pinned Bootstrap/main.cpp, without FEATURE_OBJCMARSHAL.
        const bool required = i == 0 || i == 1 || i == 3 ||
                              (i >= 5 && i <= 9);
        if (required != (callbacks[i] != 0)) return false;
        if (!required) continue;
        if (callbacks[i] < base || callbacks[i] - base >= image.Size ||
            !sections.Covers({std::uint32_t(callbacks[i] - base), 1}, true)) return false;
    }
    record = {nullptr, image.Base, image.Size, managed, unboxing,
              sections.FunctionRva, sections.FunctionSize / 12};
    return true;
}
}} // namespace guidexos::pe27
