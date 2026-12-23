#pragma once
// GUIDEXOS NativeAOT single-manager publication contract.
// The caller owns and authenticates the mapped image and keeps the record,
// manager, callback table and image alive until all runtime readers quiesce.
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <limits>

namespace guidexos { namespace registration25 {
struct Range { std::uint32_t Rva, Size; };
struct Record {
    void* Manager;
    const std::uint8_t* Image;
    std::size_t ImageSize;
    Range Managed, Unboxing;
    std::uint32_t FunctionRva, FunctionCount;
};
struct Function { std::uint32_t Begin, End, Unwind; };
enum class Status { Ok, InvalidRecord, InvalidRange, InvalidTable, InvalidUnwind, Duplicate };

inline std::uint32_t Read32(const std::uint8_t* p) {
    return std::uint32_t(p[0]) | (std::uint32_t(p[1]) << 8) |
        (std::uint32_t(p[2]) << 16) | (std::uint32_t(p[3]) << 24);
}
inline bool Contains(std::size_t size, std::size_t start, std::size_t length) {
    return start <= size && length <= size - start;
}
inline bool Overlaps(Range a, Range b) {
    return std::uint64_t(a.Rva) < std::uint64_t(b.Rva) + b.Size &&
        std::uint64_t(b.Rva) < std::uint64_t(a.Rva) + a.Size;
}
inline Function ReadFunction(const Record& r, std::uint32_t index) {
    const auto* p = r.Image + r.FunctionRva + std::size_t(index) * 12;
    return {Read32(p), Read32(p + 4), Read32(p + 8)};
}
// Requires a readable, stable mapped image of ImageSize bytes. Section
// permissions, image identity and metadata payloads are checked by the caller.
inline Status Validate(const Record& r, bool managedUnwindOnly = false) {
    auto base = reinterpret_cast<std::uintptr_t>(r.Image);
    if (!r.Manager || !r.Image || !r.ImageSize ||
        r.ImageSize > (std::numeric_limits<std::uintptr_t>::max)() - base)
        return Status::InvalidRecord;
    if (!r.Managed.Size || !r.Unboxing.Size ||
        !Contains(r.ImageSize, r.Managed.Rva, r.Managed.Size) ||
        !Contains(r.ImageSize, r.Unboxing.Rva, r.Unboxing.Size) ||
        Overlaps(r.Managed, r.Unboxing))
        return Status::InvalidRange;
    if (!r.FunctionCount || (r.FunctionRva & 3) ||
        r.FunctionRva > r.ImageSize ||
        r.FunctionCount > (r.ImageSize - r.FunctionRva) / 12)
        return Status::InvalidTable;
    std::uint32_t previousEnd = 0;
    bool managedFound = false;
    for (std::uint32_t i = 0; i < r.FunctionCount; ++i) {
        Function f = ReadFunction(r, i);
        if (f.Begin >= f.End || f.End > r.ImageSize || f.Begin < previousEnd)
            return Status::InvalidTable;
        previousEnd = f.End;
        Range function{f.Begin, f.End - f.Begin};
        Range ranges[] = {r.Managed, r.Unboxing};
        for (Range range : ranges) {
            if (!Overlaps(function, range)) continue;
            if (function.Rva < range.Rva ||
                std::uint64_t(function.Rva) + function.Size > std::uint64_t(range.Rva) + range.Size)
                return Status::InvalidTable;
        }
        if (Overlaps(function, r.Managed)) managedFound = true;
        // The PE exception directory also contains native functions. Their
        // unwind encodings need not satisfy the managed code manager contract.
        if (managedUnwindOnly && !Overlaps(function, r.Managed) && !Overlaps(function, r.Unboxing))
            continue;
        if ((f.Unwind & 3) || !Contains(r.ImageSize, f.Unwind, 4))
            return Status::InvalidUnwind;
        const auto* u = r.Image + f.Unwind;
        unsigned version = u[0] & 7u, flags = u[0] >> 3;
        // Version 1, no chained records. Handler RVA follows aligned unwind codes.
        if (version != 1 || (flags & ~3u) || flags == 3)
            return Status::InvalidUnwind;
        std::size_t length = (4u + std::size_t(u[2]) * 2u + 3u) & ~std::size_t(3);
        if (flags & 3) length += 4;
        if (!Contains(r.ImageSize, f.Unwind, length)) return Status::InvalidUnwind;
        if ((flags & 3) && Read32(u + length - 4) >= r.ImageSize)
            return Status::InvalidUnwind;
    }
    return managedFound ? Status::Ok : Status::InvalidTable;
}
// Binary search on a validated, immutable table, using half-open intervals.
inline std::uint32_t LookupIndex(const Record& r, std::uint32_t rva) {
    std::uint32_t low = 0, high = r.FunctionCount;
    while (low < high) {
        std::uint32_t mid = low + (high - low) / 2;
        Function f = ReadFunction(r, mid);
        if (rva < f.Begin) high = mid;
        else if (rva >= f.End) low = mid + 1;
        else return mid;
    }
    return r.FunctionCount;
}
inline bool Lookup(const Record& r, std::uint32_t rva, Function& out) {
    std::uint32_t index = LookupIndex(r, rva);
    if (index == r.FunctionCount) return false;
    out = ReadFunction(r, index);
    return true;
}
class Registry {
    std::atomic<const Record*> published{nullptr};
public:
    Registry() = default;
    Registry(const Registry&) = delete;
    Registry& operator=(const Registry&) = delete;
    Status Publish(const Record* record) {
        if (!record) return Status::InvalidRecord;
        Status status = Validate(*record);
        if (status != Status::Ok) return status;
        const Record* expected = nullptr;
        return published.compare_exchange_strong(expected, record,
            std::memory_order_release, std::memory_order_relaxed)
            ? Status::Ok : Status::Duplicate;
    }
    const Record* Read() const { return published.load(std::memory_order_acquire); }
    const Record* ForAddress(std::uintptr_t address, bool unboxing) const {
        const Record* r = Read();
        if (!r) return nullptr;
        auto base = reinterpret_cast<std::uintptr_t>(r->Image);
        Range range = unboxing ? r->Unboxing : r->Managed;
        if (address < base || address - base < range.Rva ||
            address - base - range.Rva >= range.Size) return nullptr;
        return r;
    }
    // Only after all runtime readers have stopped. Does not free the record.
    const Record* DetachAtShutdown() {
        return published.exchange(nullptr, std::memory_order_acq_rel);
    }
};
}} // namespace guidexos::registration25
