#pragma once
// Source-matched NativeAOT bootstrap registration preflight. This produces RVAs
// only. The caller must authenticate the linker descriptor and image separately.
// No runtime state is created or published by this interface.
#include "../PeContract/pe_contract.h"

namespace guidexos::registration24 {
enum class Status : uint32_t {
    Ok, Image, Descriptor, CodeRange, Overlap, CallbackTable, CallbackSlot,
    CallbackTarget, CallbackRelocation, FunctionRange
};
struct Range { uint32_t Rva, Size; };
struct Descriptor {
    uint32_t Version;
    Range Managed, Unboxing;
    uint32_t CallbackRva, CallbackCount;
};
struct Plan {
    uint64_t PreferredBase;
    uint32_t ImageSize, ExceptionRva, ExceptionCount;
    Range Managed, Unboxing;
    uint32_t CallbackRva, CallbackCount;
    uint32_t ManagedFunctionCount, UnboxingFunctionCount;
};
// This version matches the pinned bootstrap with FEATURE_OBJCMARSHAL off.
inline bool required(uint32_t slot) {
    return slot == 0 || slot == 1 || slot == 3 || (slot >= 5 && slot <= 9);
}
inline bool readableCode(pe::File f, const pe::Image& i, Range r) {
    const auto* s = pe::detail::section(i, r.Rva, r.Size);
    return s && (s->Flags & pe::Execute) && !(s->Flags & pe::Write) &&
        pe::detail::backed(f, i, r.Rva, r.Size);
}
// Inspect the validated relocation directory for exactly the requested fixup.
inline bool hasFixup(pe::File f, const pe::Image& i, uint32_t target, bool overlap = false) {
    auto d = i.Directories[5];
    const uint8_t* p = pe::detail::backed(f, i, d.Rva, d.Size);
    if (!p) return false;
    for (uint32_t pos = 0; pos < d.Size;) {
        uint32_t page = pe::detail::u32(p + pos);
        uint32_t size = pe::detail::u32(p + pos + 4);
        for (uint32_t j = 8; j < size; j += 2) {
            uint16_t item = pe::detail::u16(p + pos + j);
            if ((item >> 12) == 10) {
                uint64_t address = uint64_t(page) + (item & 4095u);
                if (overlap ? pe::detail::overlaps(address, 8, target, 8) : address == target)
                    return true;
            }
        }
        pos += size;
    }
    return false;
}
// The output is unchanged on failure. This is static structural qualification
// only. GC/EH payloads, runtime lifetime and publication remain unqualified.
inline Status prepare(pe::File f, pe::Policy policy, const Descriptor& d, Plan& out) {
    pe::Image i{};
    if (pe::inspect(f, policy, i) != pe::Error::Ok) return Status::Image;
    if (d.Version != 1 || d.CallbackCount != 14) return Status::Descriptor;
    if (!readableCode(f, i, d.Managed) || !readableCode(f, i, d.Unboxing))
        return Status::CodeRange;
    if (pe::detail::overlaps(d.Managed.Rva, d.Managed.Size, d.Unboxing.Rva, d.Unboxing.Size))
        return Status::Overlap;
    auto ex = i.Directories[3];
    const uint8_t* functions = pe::detail::backed(f, i, ex.Rva, ex.Size);
    uint32_t managedCount = 0, unboxingCount = 0;
    for (uint32_t j = 0; j < i.RuntimeFunctions; ++j) {
        uint32_t begin = pe::detail::u32(functions + uint64_t(j) * 12);
        uint32_t end = pe::detail::u32(functions + uint64_t(j) * 12 + 4);
        for (unsigned which = 0; which < 2; ++which) {
            Range r = which ? d.Unboxing : d.Managed;
            if (!pe::detail::overlaps(begin, end - begin, r.Rva, r.Size)) continue;
            if (begin < r.Rva || uint64_t(end) > uint64_t(r.Rva) + r.Size)
                return Status::FunctionRange;
            if (which) ++unboxingCount; else ++managedCount;
        }
    }
    // Unboxing stubs can be leaf functions without a RUNTIME_FUNCTION entry.
    if (!managedCount) return Status::FunctionRange;
    constexpr uint32_t bytes = 14 * 8;
    const auto* section = pe::detail::section(i, d.CallbackRva, bytes);
    const uint8_t* table = pe::detail::backed(f, i, d.CallbackRva, bytes);
    if ((d.CallbackRva & 7u) || !section || !table ||
        (section->Flags & (pe::Write | pe::Execute))) return Status::CallbackTable;
    if (policy == pe::Policy::Relocatable) {
        auto reloc = i.Directories[5];
        const uint8_t* p = pe::detail::backed(f, i, reloc.Rva, reloc.Size);
        for (uint32_t pos = 0; pos < reloc.Size;) {
            uint32_t page = pe::detail::u32(p + pos), size = pe::detail::u32(p + pos + 4);
            for (uint32_t j = 8; j < size; j += 2) {
                uint16_t item = pe::detail::u16(p + pos + j);
                if ((item >> 12) != 10) continue;
                uint64_t target = uint64_t(page) + (item & 4095u);
                if (!pe::detail::overlaps(target, 8, d.CallbackRva, bytes)) continue;
                if (target < d.CallbackRva || (target - d.CallbackRva) % 8 ||
                    target + 8 > uint64_t(d.CallbackRva) + bytes ||
                    !required(uint32_t(target - d.CallbackRva) / 8))
                    return Status::CallbackRelocation;
            }
            pos += size;
        }
    }
    for (uint32_t slot = 0; slot < 14; ++slot) {
        uint64_t address = pe::detail::u64(table + slot * 8);
        if (!required(slot)) {
            if (address) return Status::CallbackSlot;
            continue;
        }
        if (address < i.PreferredBase || address - i.PreferredBase >= i.ImageSize)
            return Status::CallbackTarget;
        Range target{uint32_t(address - i.PreferredBase), 1};
        if (!readableCode(f, i, target)) return Status::CallbackTarget;
        if (policy == pe::Policy::Relocatable && !hasFixup(f, i, d.CallbackRva + slot * 8))
            return Status::CallbackRelocation;
    }
    Plan plan{i.PreferredBase, i.ImageSize, i.Directories[3].Rva,
        i.RuntimeFunctions, d.Managed, d.Unboxing, d.CallbackRva, d.CallbackCount,
        managedCount, unboxingCount};
    out = plan;
    return Status::Ok;
}
} // namespace guidexos::registration24
