#include "../../Tools/Phase23/bounded_eh_r25.h"
#include <array>
#include <cstdint>
#include <cstdio>

// This is a contract-gap probe, not a NativeAOT code manager or a target test.
// Never call the upstream decoder with the deliberately missing GC payload.
int main() {
    using namespace guidexos;
    std::array<std::uint8_t, 1024> image{};
    auto put = [&](unsigned at, std::uint32_t value) {
        for (unsigned i = 0; i < 4; ++i)
            image[at + i] = static_cast<std::uint8_t>(value >> (8 * i));
    };
    int opaqueManager = 0;
    registration25::Record record{&opaqueManager, image.data(), image.size(),
        {64, 128}, {256, 32}, 512, 1};
    put(512, 64); put(516, 96); put(520, 1016);
    image[1016] = 1; // version 1, no handler, zero unwind slots
    image[1020] = 0; // root; no EH or associated data
    // Cut the mapped extent immediately after the root flags. The native
    // manager's GetCodeOffset would return image + 1021 as the GC token.
    record.ImageSize = 1021;
    bool structural = registration25::Validate(record) == registration25::Status::Ok;
    bool eh = eh25::ValidateRoots(record);
    bool gcStartsAtEnd = 1021 == record.ImageSize;
    if (!structural || !eh || !gcStartsAtEnd) {
        std::printf("FAIL structural=%d eh=%d gcStartsAtEnd=%d\n", structural, eh, gcStartsAtEnd);
        return 1;
    }
    std::puts("PASS: R25 structural and EH checks accept a root with no GC payload; decoder must not be called");
    return 0;
}
