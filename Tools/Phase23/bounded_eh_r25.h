#pragma once
// Bounded reader for the pinned NativeAOT COFF EH encoding.
// Source contract: Runtime/windows/CoffNativeCodeManager.cpp and Runtime/inc/varint.h.
// The mapped image must remain readable and immutable throughout enumeration.
#include "code_registration_r25.h"

namespace guidexos { namespace eh25 {
enum class Status { Ready, Clause, End, Absent, Invalid };
struct Cursor {
    const std::uint8_t* Image;
    std::size_t Size, Offset;
    registration25::Range Managed;
    std::uint32_t MethodRva, Remaining;
};
struct Clause {
    std::uint32_t Kind, TryStart, TryEnd, HandlerRva, FilterRva, TypeRva;
};
// NativeAOT encodes 1..4 bytes with a low-bit length prefix, or 0x0f
// followed by a full little-endian uint32. No speculative reads are needed.
inline bool ReadUnsigned(const std::uint8_t* image, std::size_t size,
                         std::size_t& offset, std::uint32_t& value) {
    if (!image || offset >= size) return false;
    unsigned first = image[offset], length = 1;
    while (length <= 4 && (first & (1u << (length - 1)))) ++length;
    if (!registration25::Contains(size, offset, length)) return false;
    std::uint32_t result = 0;
    if (length == 5) result = registration25::Read32(image + offset + 1);
    else {
        for (unsigned i = 0; i < length; ++i)
            result |= std::uint32_t(image[offset + i]) << (8 * i);
        result >>= length;
    }
    offset += length;
    value = result;
    return true;
}
// root must be the main runtime function, as resolved by FindMethodInfo.
// The caller establishes image permissions and the identity of the method.
inline Status Initialize(const registration25::Record& r,
                         registration25::Function root, Cursor& out) {
    if (!r.Image || !r.Managed.Size ||
        !registration25::Contains(r.ImageSize, r.Managed.Rva, r.Managed.Size) ||
        root.Begin < r.Managed.Rva || root.Begin >=
            std::uint64_t(r.Managed.Rva) + r.Managed.Size ||
        root.End <= root.Begin || root.End > std::uint64_t(r.Managed.Rva) + r.Managed.Size ||
        !registration25::Contains(r.ImageSize, root.Unwind, 4))
        return Status::Invalid;
    const auto* u = r.Image + root.Unwind;
    unsigned version = u[0] & 7u, flags = u[0] >> 3;
    if (version != 1 || (flags & ~3u) || flags == 3) return Status::Invalid;
    std::size_t length = 4 + std::size_t(u[2]) * 2;
    if (flags) length = ((length + 3) & ~std::size_t(3)) + 4;
    if (!registration25::Contains(r.ImageSize, root.Unwind, length + 1))
        return Status::Invalid;
    std::size_t pos = std::size_t(root.Unwind) + length;
    unsigned blockFlags = r.Image[pos++];
    if ((blockFlags & 3u) != 0 || (blockFlags & ~0x1fu)) return Status::Invalid;
    if (blockFlags & 0x10) {
        if (!registration25::Contains(r.ImageSize, pos, 4)) return Status::Invalid;
        std::uint32_t associated = registration25::Read32(r.Image + pos);
        if (!associated || associated >= r.ImageSize) return Status::Invalid;
        pos += 4;
    }
    if (!(blockFlags & 4)) return Status::Absent;
    if (!registration25::Contains(r.ImageSize, pos, 4)) return Status::Invalid;
    std::uint32_t ehRva = registration25::Read32(r.Image + pos);
    if (!ehRva || ehRva > 0x7fffffffu || ehRva >= r.ImageSize) return Status::Invalid;
    pos = ehRva;
    std::uint32_t count = 0;
    if (!ReadUnsigned(r.Image, r.ImageSize, pos, count) ||
        count > (r.ImageSize - pos) / 2) return Status::Invalid;
    out = {r.Image, r.ImageSize, pos, r.Managed, root.Begin, count};
    return Status::Ready;
}
// On malformed input both cursor and output remain unchanged.
inline Status Next(Cursor& cursor, Clause& out) {
    if (!cursor.Image || cursor.Offset > cursor.Size) return Status::Invalid;
    if (!cursor.Remaining) return Status::End;
    Cursor next = cursor;
    Clause c{};
    std::uint32_t deltaKind = 0, handler = 0, filter = 0;
    if (!ReadUnsigned(next.Image, next.Size, next.Offset, c.TryStart) ||
        !ReadUnsigned(next.Image, next.Size, next.Offset, deltaKind))
        return Status::Invalid;
    c.Kind = deltaKind & 3u;
    std::uint64_t end = std::uint64_t(c.TryStart) + (deltaKind >> 2);
    std::uint64_t codeEnd = std::uint64_t(next.Managed.Rva) + next.Managed.Size;
    if (c.Kind > 2 || next.MethodRva < next.Managed.Rva || next.MethodRva >= codeEnd ||
        end > codeEnd - next.MethodRva || end <= c.TryStart ||
        !ReadUnsigned(next.Image, next.Size, next.Offset, handler) ||
        handler >= codeEnd - next.MethodRva) return Status::Invalid;
    c.TryEnd = std::uint32_t(end);
    c.HandlerRva = next.MethodRva + handler;
    if (c.Kind == 0) {
        if (!registration25::Contains(next.Size, next.Offset, 4)) return Status::Invalid;
        c.TypeRva = registration25::Read32(next.Image + next.Offset);
        next.Offset += 4;
        if (!c.TypeRva || c.TypeRva >= next.Size) return Status::Invalid;
    } else if (c.Kind == 2) {
        if (!ReadUnsigned(next.Image, next.Size, next.Offset, filter) ||
            filter >= codeEnd - next.MethodRva) return Status::Invalid;
        c.FilterRva = next.MethodRva + filter;
    }
    --next.Remaining;
    cursor = next;
    out = c;
    return Status::Clause;
}
// Match the pinned manager's backward search for the root of a funclet,
// stopping at the managed range boundary. Requires a validated function table.
inline bool ResolveMethod(const registration25::Record& r, std::uint32_t pc,
                          registration25::Function& root) {
    if (pc < r.Managed.Rva || pc - r.Managed.Rva >= r.Managed.Size) return false;
    std::uint32_t index = registration25::LookupIndex(r, pc);
    if (index == r.FunctionCount) return false;
    for (;;) {
        auto f = registration25::ReadFunction(r, index);
        if (f.Begin < r.Managed.Rva ||
            std::uint64_t(f.End) > std::uint64_t(r.Managed.Rva) + r.Managed.Size ||
            !registration25::Contains(r.ImageSize, f.Unwind, 4)) return false;
        const auto* u = r.Image + f.Unwind;
        unsigned flags = u[0] >> 3;
        if ((u[0] & 7u) != 1 || (flags & ~3u) || flags == 3) return false;
        std::size_t length = 4 + std::size_t(u[2]) * 2;
        if (flags) length = ((length + 3) & ~std::size_t(3)) + 4;
        if (!registration25::Contains(r.ImageSize, f.Unwind, length + 1)) return false;
        unsigned kind = u[length] & 3u;
        if (kind == 0) { root = f; return true; }
        if (kind == 3 || index == 0) return false;
        --index;
    }
}
// Validate EH envelopes for each managed root before a prepared record is
// published. The record's function table must first pass registration25::Validate.
// Funclets carry their root association in the preceding function entries.
inline bool ValidateRoots(const registration25::Record& r) {
    for (std::uint32_t i = 0; i < r.FunctionCount; ++i) {
        auto f = registration25::ReadFunction(r, i);
        if (f.Begin < r.Managed.Rva ||
            f.Begin >= std::uint64_t(r.Managed.Rva) + r.Managed.Size) continue;
        const auto* u = r.Image + f.Unwind;
        unsigned flags = u[0] >> 3;
        std::size_t length = 4 + std::size_t(u[2]) * 2;
        if (flags) length = ((length + 3) & ~std::size_t(3)) + 4;
        if (!registration25::Contains(r.ImageSize, f.Unwind, length + 1)) return false;
        unsigned kind = u[length] & 3u;
        if (kind == 3) return false;
        if (kind != 0) {
            registration25::Function root{};
            if (!ResolveMethod(r, f.Begin, root)) return false;
            continue;
        }
        Cursor cursor{};
        Status status = Initialize(r, f, cursor);
        if (status == Status::Absent) continue;
        if (status != Status::Ready) return false;
        Clause clause{};
        while ((status = Next(cursor, clause)) == Status::Clause) {}
        if (status != Status::End) return false;
    }
    return true;
}
}} // namespace guidexos::eh25
