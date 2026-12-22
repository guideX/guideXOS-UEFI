#pragma once
#include "bounded_gc_bits_r27.h"
#include "bounded_eh_r25.h"

namespace guidexos { namespace gc27 {
// Locate the root's GC stream after the AMD64 unwind data and NativeAOT
// flags. The image must remain readable and immutable throughout use.
inline bool RootStream(const registration25::Record& r, registration25::Function f,
                       const std::uint8_t*& data, std::size_t& size) {
    if (!r.Image || !registration25::Contains(r.ImageSize, f.Unwind, 4)) return false;
    const auto* u = r.Image + f.Unwind;
    unsigned flags = u[0] >> 3;
    if ((u[0] & 7) != 1 || (flags & ~3u) || flags == 3) return false;
    std::size_t length = 4 + std::size_t(u[2]) * 2;
    if (flags) length = ((length + 3) & ~std::size_t(3)) + 4;
    if (!registration25::Contains(r.ImageSize, f.Unwind, length + 1)) return false;
    std::size_t pos = std::size_t(f.Unwind) + length;
    unsigned block = r.Image[pos++];
    if ((block & 3) != 0 || (block & ~0x1fu)) return false;
    if (block & 0x10) {
        if (!registration25::Contains(r.ImageSize, pos, 4)) return false;
        pos += 4;
    }
    if (block & 4) {
        if (!registration25::Contains(r.ImageSize, pos, 4)) return false;
        pos += 4;
    }
    if (pos >= r.ImageSize) return false;
    data = r.Image + pos;
    size = r.ImageSize - pos;
    return true;
}
inline bool ValidateRootDescriptors(const registration25::Record& r, registration25::Function f) {
    const std::uint8_t* data = nullptr;
    std::size_t size = 0;
    if (!RootStream(r, f, data, size)) return false;
    BitReader reader(data, size);
    HeaderPrefix header{};
    SlotCounts slots{};
    return ReadToSlots(reader, header) && ReadSlotTable(reader, slots);
}
// This checks descriptors only. The live map still needs bounded decoding.
inline bool ValidateDescriptors(const registration25::Record& r) {
    for (std::uint32_t i = 0; i < r.FunctionCount; ++i) {
        auto f = registration25::ReadFunction(r, i);
        if (f.Begin < r.Managed.Rva || f.Begin - r.Managed.Rva >= r.Managed.Size) continue;
        if (!registration25::Contains(r.ImageSize, f.Unwind, 4)) return false;
        const auto* u = r.Image + f.Unwind;
        unsigned flags = u[0] >> 3;
        std::size_t length = 4 + std::size_t(u[2]) * 2;
        if (flags) length = ((length + 3) & ~std::size_t(3)) + 4;
        if (!registration25::Contains(r.ImageSize, f.Unwind, length + 1)) return false;
        unsigned kind = u[length] & 3u;
        if (kind == 3 || (kind == 0 && !ValidateRootDescriptors(r, f))) return false;
    }
    return true;
}
}} // namespace guidexos::gc27
