#pragma once
// Bounded, allocation-free PE32+ file validation. No firmware calls or execution.
// The caller owns the source and any staging buffer for the duration of the call.
#include <cstddef>
#include <cstdint>
#include <limits>

namespace guidexos::pe {
constexpr uint32_t MaxSections = 96;
constexpr uint32_t MaxImageSize = 512u * 1024u * 1024u;
constexpr uint32_t Execute = 0x20000000u, Read = 0x40000000u, Write = 0x80000000u;
enum class Policy : uint32_t { Fixed = 0, Relocatable = 1 };
enum class Error : uint32_t {
    Ok, Argument, Dos, Nt, Machine, Optional, Alignment, ImageSize, SectionTable,
    SectionOverlap, Permissions, Entry, Directory, Imports, Tls, LoadConfig,
    Feature, Exception, RuntimeFunction, Unwind, RelocationsRequired,
    RelocationsContradict, RelocationBlock, RelocationType, RelocationTarget,
    Base, Arithmetic, Buffer, Aliasing
};
struct Section {
    uint8_t Name[8];
    uint32_t Rva, VirtualSize, RawOffset, RawSize, Flags;
};
struct Directory { uint32_t Rva, Size; };
struct Image {
    uint64_t PreferredBase;
    uint32_t ImageSize, HeadersSize, SectionAlignment, FileAlignment, EntryRva;
    uint16_t Machine, Subsystem, Characteristics, DllCharacteristics;
    uint32_t SectionCount, RuntimeFunctions, RelocationBlocks, Dir64Count, AbsoluteCount;
    Section Sections[MaxSections];
    Directory Directories[16];
};
struct File { const uint8_t* Data; size_t Size; };

namespace detail {
inline bool within(uint64_t bound, uint64_t offset, uint64_t size) {
    return offset <= bound && size <= bound - offset;
}
inline uint16_t u16(const uint8_t* p) {
    return uint16_t(p[0]) | uint16_t(uint16_t(p[1]) << 8);
}
inline uint32_t u32(const uint8_t* p) {
    return uint32_t(p[0]) | (uint32_t(p[1]) << 8) |
           (uint32_t(p[2]) << 16) | (uint32_t(p[3]) << 24);
}
inline uint64_t u64(const uint8_t* p) {
    return uint64_t(u32(p)) | (uint64_t(u32(p + 4)) << 32);
}
inline void put64(uint8_t* p, uint64_t v) {
    for (unsigned i = 0; i != 8; ++i) p[i] = uint8_t(v >> (8 * i));
}
inline bool power2(uint32_t v) { return v && !(v & (v - 1)); }
inline uint32_t span(const Section& s) { return s.VirtualSize > s.RawSize ? s.VirtualSize : s.RawSize; }
inline bool overlaps(uint64_t a, uint64_t n, uint64_t b, uint64_t m) {
    return n && m && a < b + m && b < a + n;
}
inline const Section* section(const Image& image, uint32_t rva, uint32_t size) {
    if (!size) return nullptr;
    for (uint32_t i = 0; i < image.SectionCount; ++i) {
        const Section& s = image.Sections[i];
        if (rva >= s.Rva && within(span(s), uint64_t(rva) - s.Rva, size)) return &s;
    }
    return nullptr;
}
inline const uint8_t* backed(File f, const Image& image, uint32_t rva, uint32_t size) {
    const Section* s = section(image, rva, size);
    if (!s || !within(s->RawSize, uint64_t(rva) - s->Rva, size)) return nullptr;
    uint64_t offset = uint64_t(s->RawOffset) + (rva - s->Rva);
    return within(f.Size, offset, size) ? f.Data + size_t(offset) : nullptr;
}
inline Error adjusted(uint64_t value, uint64_t preferred, uint64_t base, uint64_t& result) {
    if (base >= preferred) {
        uint64_t delta = base - preferred;
        if (value > UINT64_MAX - delta) return Error::Arithmetic;
        result = value + delta;
    } else {
        uint64_t delta = preferred - base;
        if (value < delta) return Error::Arithmetic;
        result = value - delta;
    }
    return Error::Ok;
}
// Reads relocation targets from the original file. If mapped is null this is
// a dry run. Ordering rules also reject duplicate and overlapping fixups.
inline Error relocations(File f, Image& image, uint64_t base, uint8_t* mapped, bool count) {
    Directory d = image.Directories[5];
    if (!d.Size) return Error::Ok;
    const uint8_t* p = backed(f, image, d.Rva, d.Size);
    if (!p) return Error::RelocationBlock;
    uint32_t cursor = 0;
    uint64_t lastEnd = 0;
    uint32_t lastPage = 0;
    bool first = true;
    while (cursor < d.Size) {
        if (!within(d.Size, cursor, 8)) return Error::RelocationBlock;
        uint32_t page = u32(p + cursor), size = u32(p + cursor + 4);
        if ((page & 4095u) || page >= image.ImageSize || size < 8 || (size & 3u) ||
            !within(d.Size, cursor, size) || (!first && page <= lastPage))
            return Error::RelocationBlock;
        first = false;
        lastPage = page;
        if (count) ++image.RelocationBlocks;
        for (uint32_t pos = 8; pos < size; pos += 2) {
            uint16_t item = u16(p + cursor + pos);
            uint32_t type = item >> 12, offset = item & 4095u;
            if (type == 0) {
                if (count) ++image.AbsoluteCount;
                continue;
            }
            if (type != 10) return Error::RelocationType;
            uint64_t target = uint64_t(page) + offset;
            if (target > UINT32_MAX || !within(image.ImageSize, target, 8) ||
                target < lastEnd || overlaps(target, 8, d.Rva, d.Size))
                return Error::RelocationTarget;
            const uint8_t* original = backed(f, image, uint32_t(target), 8);
            if (!original) return Error::RelocationTarget;
            uint64_t result = 0;
            Error e = adjusted(u64(original), image.PreferredBase, base, result);
            if (e != Error::Ok) return e;
            if (mapped) put64(mapped + size_t(target), result);
            if (count) ++image.Dir64Count;
            lastEnd = target + 8;
        }
        cursor += size;
    }
    return Error::Ok;
}
} // namespace detail

// Validate the supported AMD64 unwind record envelope and opcode slot lengths.
// NativeAOT GC/EH payloads following the record require separate validation.
inline bool validUnwind(File f, const Image& image, uint32_t rva) {
    using namespace detail;
    const uint8_t* u = (rva & 3u) ? nullptr : backed(f, image, rva, 4);
    if (!u || (u[0] & 7u) != 1) return false;
    uint32_t flags = u[0] >> 3;
    // The pinned COFF manager does not support chained unwind records.
    if (flags & ~3u) return false;
    uint32_t slots = u[2], bytes = 4u + ((slots + 1u) & ~1u) * 2u;
    const uint8_t* record = backed(f, image, rva, bytes + (flags ? 4u : 0u));
    if (!record) return false;
    uint8_t previous = 255;
    for (uint32_t slot = 0; slot < slots;) {
        uint8_t offset = record[4 + slot * 2], op = record[5 + slot * 2];
        uint32_t kind = op & 15u, info = op >> 4, extra = 0;
        if (offset > record[1] || offset > previous) return false;
        previous = offset;
        bool nonvolatile = info == 3 || info == 5 || info == 6 || info == 7 || info >= 12;
        switch (kind) {
        case 0: if (!nonvolatile) return false; break;
        case 1: if (info > 1) return false; extra = info ? 2u : 1u; break;
        case 2: break;
        case 3: if (info || !(record[3] & 15u)) return false; break;
        case 4: case 5:
            if (!nonvolatile) return false;
            extra = kind == 4 ? 1u : 2u; break;
        case 8: case 9:
            if (info < 6) return false;
            extra = kind == 8 ? 1u : 2u; break;
        default: return false;
        }
        if (extra > slots - slot - 1) return false;
        slot += 1 + extra;
    }
    if (flags) {
        uint32_t handler = u32(record + bytes);
        const Section* code = section(image, handler, 1);
        if (!code || !(code->Flags & Execute) || !backed(f, image, handler, 1)) return false;
    }
    return true;
}

// out is cleared even on failure. A partial report may be inspected for diagnosis.
// Success establishes structural suitability for staging only.
inline Error inspect(File f, Policy policy, Image& out) {
    using namespace detail;
    out = {};
    if (!f.Data || (policy != Policy::Fixed && policy != Policy::Relocatable)) return Error::Argument;
    if (!within(f.Size, 0, 64) || u16(f.Data) != 0x5a4d) return Error::Dos;
    uint32_t nt = u32(f.Data + 0x3c);
    if (nt < 64 || !within(f.Size, nt, 24) || u32(f.Data + nt) != 0x4550) return Error::Nt;
    const uint8_t* coff = f.Data + nt + 4;
    out.Machine = u16(coff);
    out.SectionCount = u16(coff + 2);
    uint16_t optSize = u16(coff + 16);
    out.Characteristics = u16(coff + 18);
    if (out.Machine != 0x8664) return Error::Machine;
    if (!out.SectionCount || out.SectionCount > MaxSections) return Error::SectionTable;
    uint64_t opt = uint64_t(nt) + 24;
    if (optSize != 240 || !within(f.Size, opt, optSize) || u16(f.Data + size_t(opt)) != 0x20b)
        return Error::Optional;
    const uint8_t* o = f.Data + size_t(opt);
    if (u32(o + 108) != 16) return Error::Optional;
    out.EntryRva = u32(o + 16);
    out.PreferredBase = u64(o + 24);
    out.SectionAlignment = u32(o + 32);
    out.FileAlignment = u32(o + 36);
    out.ImageSize = u32(o + 56);
    out.HeadersSize = u32(o + 60);
    out.Subsystem = u16(o + 68);
    out.DllCharacteristics = u16(o + 70);
    if (!power2(out.FileAlignment) || out.FileAlignment < 512 || out.FileAlignment > 65536 ||
        !power2(out.SectionAlignment) || out.SectionAlignment < 4096 ||
        out.SectionAlignment < out.FileAlignment || (out.PreferredBase & 65535u) ||
        !out.PreferredBase) return Error::Alignment;
    // Executable images only. The target currently requests CONSOLE; NATIVE
    // is permitted for the independent native format fixture.
    if (!(out.Characteristics & 2u) || (out.Characteristics & 0x2000u) ||
        (out.Subsystem != 1 && out.Subsystem != 3)) return Error::Feature;
    uint64_t table = opt + optSize, tableSize = uint64_t(out.SectionCount) * 40;
    uint64_t lastImageEnd = out.HeadersSize;
    if (!out.ImageSize || out.ImageSize > MaxImageSize ||
        out.ImageSize % out.SectionAlignment || !out.HeadersSize ||
        out.HeadersSize % out.FileAlignment || out.HeadersSize > out.ImageSize ||
        !within(f.Size, 0, out.HeadersSize) || !within(out.HeadersSize, table, tableSize) ||
        out.PreferredBase > UINT64_MAX - out.ImageSize) return Error::ImageSize;
    for (uint32_t i = 0; i < out.SectionCount; ++i) {
        const uint8_t* p = f.Data + size_t(table + uint64_t(i) * 40);
        Section& s = out.Sections[i];
        for (unsigned j = 0; j < 8; ++j) s.Name[j] = p[j];
        s.VirtualSize = u32(p + 8); s.Rva = u32(p + 12);
        s.RawSize = u32(p + 16); s.RawOffset = u32(p + 20); s.Flags = u32(p + 36);
        if (!span(s) || s.Rva < out.HeadersSize || s.Rva % out.SectionAlignment ||
            !within(out.ImageSize, s.Rva, span(s)) ||
            (s.RawSize && (s.RawOffset < out.HeadersSize || s.RawOffset % out.FileAlignment ||
             s.RawSize % out.FileAlignment || !within(f.Size, s.RawOffset, s.RawSize))) ||
            (!s.RawSize && s.RawOffset)) return Error::SectionTable;
        uint64_t alignedEnd = uint64_t(s.Rva) +
            ((uint64_t(span(s)) + out.SectionAlignment - 1) & ~(uint64_t(out.SectionAlignment) - 1));
        if (alignedEnd > lastImageEnd) lastImageEnd = alignedEnd;
        if (!(s.Flags & Read) || ((s.Flags & Write) && (s.Flags & Execute)))
            return Error::Permissions;
        for (uint32_t j = 0; j < i; ++j) {
            const Section& t = out.Sections[j];
            // Include alignment padding in the virtual overlap check.
            uint64_t a = (uint64_t(span(s)) + out.SectionAlignment - 1) & ~(uint64_t(out.SectionAlignment) - 1);
            uint64_t b = (uint64_t(span(t)) + out.SectionAlignment - 1) & ~(uint64_t(out.SectionAlignment) - 1);
            if (overlaps(s.Rva, a, t.Rva, b) ||
                overlaps(s.RawOffset, s.RawSize, t.RawOffset, t.RawSize)) return Error::SectionOverlap;
        }
    }
    if (lastImageEnd != out.ImageSize) return Error::ImageSize;
    const Section* entry = section(out, out.EntryRva, 1);
    if (!out.EntryRva || !entry || !(entry->Flags & Execute) || !backed(f, out, out.EntryRva, 1))
        return Error::Entry;
    for (uint32_t i = 0; i < 16; ++i) {
        Directory& d = out.Directories[i];
        d.Rva = u32(o + 112 + i * 8); d.Size = u32(o + 116 + i * 8);
        if ((!d.Rva) != (!d.Size)) return Error::Directory;
    }
    // No resolver is supplied. Reject even an empty-looking import descriptor.
    if (out.Directories[1].Size || out.Directories[11].Size ||
        out.Directories[12].Size || out.Directories[13].Size) return Error::Imports;
    if (out.Directories[9].Size) return Error::Tls;
    if (out.Directories[10].Size) return Error::LoadConfig;
    for (uint32_t i = 0; i < 16; ++i) {
        if (!out.Directories[i].Size) continue;
        if (i != 3 && i != 5 && i != 6) return Error::Feature;
        if (!backed(f, out, out.Directories[i].Rva, out.Directories[i].Size))
            return Error::Directory;
    }
    Directory ex = out.Directories[3];
    if (!ex.Size || (ex.Rva & 3u) || ex.Size % 12 || ex.Size / 12 > (1u << 20))
        return Error::Exception;
    const uint8_t* functions = backed(f, out, ex.Rva, ex.Size);
    if (!functions) return Error::Exception;
    out.RuntimeFunctions = ex.Size / 12;
    uint32_t previousEnd = 0;
    for (uint32_t i = 0; i < out.RuntimeFunctions; ++i) {
        const uint8_t* p = functions + size_t(i) * 12;
        uint32_t begin = u32(p), end = u32(p + 4), unwind = u32(p + 8);
        const Section* code = end > begin ? section(out, begin, end - begin) : nullptr;
        if (!code || !(code->Flags & Execute) || begin < previousEnd) return Error::RuntimeFunction;
        previousEnd = end;
        if (!validUnwind(f, out, unwind)) return Error::Unwind;
    }
    bool stripped = (out.Characteristics & 1u) != 0;
    bool hasReloc = out.Directories[5].Size != 0;
    if (stripped && hasReloc) return Error::RelocationsContradict;
    if (policy == Policy::Fixed && (!stripped || hasReloc || (out.DllCharacteristics & 0x40u))) return Error::RelocationsContradict;
    if (policy == Policy::Relocatable && (stripped || !hasReloc)) return Error::RelocationsRequired;
    Error e = relocations(f, out, out.PreferredBase, nullptr, true);
    if (e != Error::Ok) return e;
    if (policy == Policy::Relocatable && !out.Dir64Count) return Error::RelocationsRequired;
    return Error::Ok;
}

// Hosted staging experiment only. No allocation, page permissions, registration,
// or transfer of control. Caller supplies disjoint buffers and an actual chosen
// address; a fixed-base conflict is rejected. Failures precede any destination write.
inline Error stage(File f, Policy policy, uint64_t base, uint8_t* destination, size_t capacity) {
    using namespace detail;
    Image image{};
    Error e = inspect(f, policy, image);
    if (e != Error::Ok) return e;
    if (!base || (base & 65535u) || base > UINT64_MAX - image.ImageSize ||
        (policy == Policy::Fixed && base != image.PreferredBase)) return Error::Base;
    if (!destination || capacity < image.ImageSize) return Error::Buffer;
    uintptr_t src = reinterpret_cast<uintptr_t>(f.Data), dst = reinterpret_cast<uintptr_t>(destination);
    if (f.Size > UINTPTR_MAX - src || image.ImageSize > UINTPTR_MAX - dst ||
        overlaps(src, f.Size, dst, image.ImageSize)) return Error::Aliasing;
    e = relocations(f, image, base, nullptr, false);
    if (e != Error::Ok) return e;
    for (uint32_t i = 0; i < image.ImageSize; ++i) destination[i] = 0;
    for (uint32_t i = 0; i < image.HeadersSize; ++i) destination[i] = f.Data[i];
    for (uint32_t i = 0; i < image.SectionCount; ++i) {
        const Section& s = image.Sections[i];
        for (uint32_t j = 0; j < s.RawSize; ++j)
            destination[uint64_t(s.Rva) + j] = f.Data[uint64_t(s.RawOffset) + j];
    }
    return relocations(f, image, base, destination, false);
}
} // namespace guidexos::pe
