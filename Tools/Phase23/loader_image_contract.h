#pragma once

// R21 research ABI, not connected to BootInfo or a production PE loader.
// Successful consistency checking is NOT authority to read or execute memory.
#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace guidexos { namespace image_contract {

constexpr uint32_t kVersion = 1;
constexpr uint32_t kPe32PlusAmd64 = 1;
constexpr uint32_t kImageAllocation = 1;
constexpr uint32_t kStackAllocation = 2;
constexpr uint32_t kRetainedIdentityRx = 1;
constexpr uint64_t kPage = 4096;

// Little-endian AMD64 wire format. Addresses are identity-mapped physical
// addresses; subordinate extents are image-relative RVAs, never file offsets.
// Length zero is permitted only for the optional unboxing range.
struct Descriptor {
    uint32_t Version, Size, ImageType, Reserved;
    uint64_t AllocationId, Generation, ImageBase, ImageBytes;
    uint32_t CodeRva, CodeBytes, UnboxRva, UnboxBytes;
    uint32_t ExceptionRva, ExceptionBytes;
};
static_assert(sizeof(Descriptor) == 72, "descriptor layout");
static_assert(offsetof(Descriptor, ImageBase) == 32, "descriptor offset");
static_assert(offsetof(Descriptor, CodeRva) == 48, "descriptor offset");

// This is an independently supplied loader ledger record, not a credential.
// A future loader must create and protect it as part of the allocation event;
// the kernel must reserve the pages and verify actual mappings and memory map.
struct Allocation {
    uint64_t Id, Generation, Base, Bytes;
    uint32_t Kind, Attributes;
};

enum class Result : uint32_t {
    ConsistentForStaging, Absent, Truncated, Version, Format, Range,
    Ledger, Ownership, Overlap, Mapping
};

inline bool Interval(uint64_t base, uint64_t bytes) {
    return base != 0 && bytes != 0 && bytes <= UINT64_MAX - base;
}
inline bool InImage(uint32_t rva, uint32_t bytes, uint64_t imageBytes,
                    bool optional) {
    if (bytes == 0) return optional && rva == 0;
    return rva != 0 && rva < imageBytes && bytes <= imageBytes - rva;
}

// The ledger argument must come from a separately established trusted channel.
// The bounded buffer is copied before interpretation. No pointers from this
// function are returned, and even success permits staging checks only.
inline Result Validate(const void* bytes, size_t length,
                       const Allocation* ledger, size_t count) {
    if (bytes == nullptr) return Result::Absent;
    if (length < sizeof(Descriptor)) return Result::Truncated;
    Descriptor d;
    memcpy(&d, bytes, sizeof(d));
    if (d.Version != kVersion) return Result::Version;
    if (d.Size != sizeof(d)) return Result::Truncated;
    if (d.ImageType != kPe32PlusAmd64 || d.Reserved != 0)
        return Result::Format;
    if (!Interval(d.ImageBase, d.ImageBytes) ||
        !InImage(d.CodeRva, d.CodeBytes, d.ImageBytes, false) ||
        !InImage(d.UnboxRva, d.UnboxBytes, d.ImageBytes, true) ||
        !InImage(d.ExceptionRva, d.ExceptionBytes, d.ImageBytes, false))
        return Result::Range;
    if (!ledger || count == 0 || count > 128 || !d.AllocationId || !d.Generation)
        return Result::Ledger;
    const Allocation* match = nullptr;
    for (size_t i = 0; i < count; ++i) {
        const Allocation& a = ledger[i];
        if (!a.Id || !a.Generation || !Interval(a.Base, a.Bytes) ||
            (a.Base & (kPage - 1)) || (a.Bytes & (kPage - 1)) ||
            (a.Kind != kImageAllocation && a.Kind != kStackAllocation))
            return Result::Ledger;
        for (size_t j = 0; j < i; ++j) {
            const Allocation& b = ledger[j];
            if (a.Id == b.Id || (a.Base < b.Base + b.Bytes &&
                                 b.Base < a.Base + a.Bytes))
                return Result::Overlap;
        }
        if (a.Id == d.AllocationId) match = &a;
    }
    if (!match || match->Kind != kImageAllocation ||
        match->Generation != d.Generation || d.ImageBase < match->Base ||
        d.ImageBase >= match->Base + match->Bytes ||
        d.ImageBytes > match->Base + match->Bytes - d.ImageBase)
        return Result::Ownership;
    if (match->Attributes != kRetainedIdentityRx) return Result::Mapping;
    return Result::ConsistentForStaging;
}

}} // namespace guidexos::image_contract
