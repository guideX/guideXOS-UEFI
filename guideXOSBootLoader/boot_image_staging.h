#pragma once

#include <stddef.h>
#include <stdint.h>

namespace guidexos { namespace boot_image {
// AMD64 little-endian appendix in the final page of BootMemoryHandoff.
// The legacy structure sizes and offsets are independent of this appendix.
static constexpr size_t Offset = 0x4200;
static constexpr uint32_t Magic = 0x4D495847; // GXIM
static constexpr uint32_t Elf64 = 1;
static constexpr uint32_t BootSessionRetained = 1;
static constexpr uint16_t MaxSegments = 24;
static constexpr uint64_t PageSize = 4096;
static constexpr uint64_t LowCanonicalLimit = 1ull << 47;
static constexpr uint64_t MaxMappedBytes = 2048ull * 512 * PageSize;
static constexpr uint32_t Execute = 1, Write = 2, Read = 4; // ELF PF_*

struct Segment {
    uint64_t VirtualAddress;
    uint64_t MemoryBytes;
    uint64_t FileBytes;
    uint32_t Permissions;
    uint32_t Reserved;
};

struct Descriptor {
    uint32_t Magic;
    uint16_t Version;
    uint16_t Size;
    uint32_t Format;
    uint32_t Lifetime;
    uint32_t MemoryType;
    uint16_t SegmentCount;
    uint16_t MetadataCount;
    uint64_t PhysicalBase;
    uint64_t AllocationPages;
    uint64_t VirtualBase;
    uint64_t ImageBytes;
    uint64_t MappedBytes;
    uint64_t EntryAddress;
    uint64_t PageTableRoot;
    Segment Segments[MaxSegments];
};

static_assert(sizeof(Segment) == 32 && offsetof(Segment, Permissions) == 24,
    "C# segment layout mismatch");
static_assert(sizeof(Descriptor) == 848 && offsetof(Descriptor, PhysicalBase) == 24 &&
    offsetof(Descriptor, PageTableRoot) == 72 && offsetof(Descriptor, Segments) == 80,
    "C# image staging layout mismatch");

inline bool AppendSegment(Descriptor& image, uint64_t address, uint64_t memoryBytes,
    uint64_t fileBytes, uint32_t permissions)
{
    // Limit the v1 staging format to disjoint, whole-page-start PT_LOADs
    // in the low canonical half. The legacy path has a broader input format.
    if (image.SegmentCount == MaxSegments || (address & (PageSize - 1)) ||
        address >= LowCanonicalLimit || !memoryBytes ||
        memoryBytes > LowCanonicalLimit - address || fileBytes > memoryBytes ||
        (permissions != Read && permissions != (Read | Write) &&
            permissions != (Read | Execute)))
        return false;

    if (image.SegmentCount != 0) {
        const Segment& previous = image.Segments[image.SegmentCount - 1];
        // Starts are page-aligned, so disjoint byte ranges cannot share a page.
        if (address < previous.VirtualAddress + previous.MemoryBytes)
            return false;
    }
    image.Segments[image.SegmentCount++] = {address, memoryBytes, fileBytes, permissions, 0};
    return true;
}
}}
