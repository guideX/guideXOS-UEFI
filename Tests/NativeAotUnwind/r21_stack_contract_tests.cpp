#include "../../Tools/Phase23/stack_bounds_contract.h"
#include <cstdio>
using namespace guidexos::stackbounds;

struct MapEntry { uint32_t type, pad; uint64_t base, virt, pages, attributes; };
static_assert(sizeof(MapEntry) == 40, "EFI descriptor fixture");
int main() {
    int checks = 0, failures = 0;
    auto check = [&](bool v) { ++checks; if (!v) ++failures; };
    Descriptor d{};
    check(CreateBootstrapDescriptorAfterPageWalk(&d, 0x1000, 0x5000, 0x12345000));
    MapEntry entry{2, 0, 0x1000, 0, 5, 0};
    MemoryMapView map{reinterpret_cast<const uint8_t*>(&entry), 1, sizeof(entry)};
    auto run = [&](const Descriptor* v, uint64_t root, uint64_t sp, uint64_t owner, uint64_t generation) {
        return Validate(v, map, root, sp, owner, generation);
    };
    const uint64_t owner = kBootstrapOwnerIdentity, gen = kBootstrapGeneration;
    check(run(&d, 0x12345000, 0x3000, owner, gen) == Failure::None);
    check(run(nullptr, 0x12345000, 0x3000, owner, gen) == Failure::NullDescriptor);
    check(run(&d, 0x12345000, 0x6000, owner, gen) == Failure::ActiveStackOutsideRange);
    check(run(&d, 0x12345000, 0x3000, owner + 1, gen) == Failure::InvalidOwner);
    check(run(&d, 0x12345000, 0x3000, owner, gen + 1) == Failure::InvalidGeneration);
    check(run(&d, 0x12346000, 0x3000, owner, gen) == Failure::WrongPageTableRoot);
    entry.type = 7;
    check(run(&d, 0x12345000, 0x3000, owner, gen) == Failure::AllocationNotLoaderData);
    entry.type = 2; entry.pages = 4;
    check(run(&d, 0x12345000, 0x3000, owner, gen) == Failure::AllocationNotLoaderData);
    entry.pages = 5;
    Descriptor wrong = d; wrong.Kind = 2;
    check(run(&wrong, 0x12345000, 0x3000, owner, gen) == Failure::InvalidHeader);
    wrong = d; wrong.Flags &= ~kMappingWritable;
    check(run(&wrong, 0x12345000, 0x3000, owner, gen) == Failure::MissingOwnershipFlags);
    wrong = d; wrong.AccessibleLow += kPageSize;
    check(run(&wrong, 0x12345000, 0x3000, owner, gen) == Failure::MissingGuardExclusion);
    check(!CreateBootstrapDescriptorAfterPageWalk(&wrong, UINT64_MAX - 0xfff, 0x2000, 0x12345000));
    std::printf("%d checks, %d failures (simulated map; no PAL integration)\n", checks, failures);
    return failures ? 1 : 0;
}
