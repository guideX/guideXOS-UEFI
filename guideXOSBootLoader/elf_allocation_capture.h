#pragma once
#include <stdint.h>

// Loader-local observation only. This is not a handoff, an image parser,
// an attestation, or permission to register a NativeAOT module.
namespace guidexos { namespace loader_capture {
static constexpr uint64_t PageSize = 4096;
static constexpr uint32_t LoaderData = 2; // UEFI EfiLoaderData
static constexpr uint32_t KernelElfBacking = 1;
struct Allocation {
    uint64_t Base;
    uint64_t Pages;
    uint64_t ImageVirtualBase;
    uint64_t ImageBytes;
    uint32_t MemoryType;
    uint32_t Purpose;
};
inline bool PagesForBytes(uint64_t bytes, uint64_t* pages) {
    if (!pages || !bytes || bytes > UINT64_MAX - (PageSize - 1)) return false;
    *pages = (bytes + PageSize - 1) / PageSize;
    return *pages != 0 && *pages <= UINT64_MAX / PageSize;
}
// Called immediately after AllocatePages succeeds, with its returned address
// and the exact arguments used for that operation. Inputs alone are not proof.
inline bool RecordKernelElfAllocation(Allocation* out, uint64_t base,
    uint64_t pages, uint64_t virtualBase, uint64_t imageBytes,
    uint32_t memoryType) {
    uint64_t expectedPages = 0;
    if (!out || !base || (base & (PageSize - 1)) ||
        memoryType != LoaderData || !PagesForBytes(imageBytes, &expectedPages) ||
        pages != expectedPages || base > UINT64_MAX - pages * PageSize ||
        virtualBase > UINT64_MAX - imageBytes) return false;
    Allocation value = {base, pages, virtualBase, imageBytes, memoryType, KernelElfBacking};
    *out = value;
    return true;
}
}} // namespace guidexos::loader_capture
