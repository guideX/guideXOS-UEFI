#include "../../Tools/Phase23/loader_image_contract.h"
#include <cstdio>
#include <cstring>

using namespace guidexos::image_contract;

int main() {
    int checks = 0, failures = 0;
    auto check = [&](const char* name, Result got, Result expected) {
        ++checks;
        if (got != expected) { ++failures; std::printf("FAIL %s: %u != %u\n", name, unsigned(got), unsigned(expected)); }
    };
    const Descriptor valid = {1, sizeof(Descriptor), kPe32PlusAmd64, 0,
        17, 4, 0x100000, 0x3000, 0x1000, 0x400, 0, 0, 0x2000, 0x100};
    const Allocation records[] = {{17, 4, 0x100000, 0x4000, kImageAllocation, kRetainedIdentityRx},
                                  {18, 1, 0x200000, 0x2000, kStackAllocation, 0}};
    auto runWith = [&](const Descriptor& d, const Allocation* a, size_t n = 2) {
        return Validate(&d, sizeof(d), a, n);
    };
    auto run = [&](const Descriptor& d) { return runWith(d, records); };
    check("simulated records", run(valid), Result::ConsistentForStaging);
    check("absent", Validate(nullptr, 0, records, 2), Result::Absent);
    for (size_t n = 0; n < sizeof(valid); ++n)
        check("truncated buffer", Validate(&valid, n, records, 2), Result::Truncated);
    Descriptor d = valid;
    d.Version = 2; check("version", run(d), Result::Version);
    d = valid; d.Size--; check("declared size", run(d), Result::Truncated);
    d = valid; d.ImageType = 2; check("architecture or format", run(d), Result::Format);
    d = valid; d.Reserved = 1; check("reserved", run(d), Result::Format);
    d = valid; d.ImageBase = UINT64_MAX - 10; check("image overflow", run(d), Result::Range);
    d = valid; d.ImageBytes = 0; check("empty image", run(d), Result::Range);
    d = valid; d.CodeRva = 0xfffffff0u; d.CodeBytes = 0x80; check("invalid RVA", run(d), Result::Range);
    d = valid; d.ExceptionRva = 0x2fff; d.ExceptionBytes = 2; check("metadata outside image", run(d), Result::Range);
    d = valid; d.UnboxRva = 1; check("ambiguous empty optional span", run(d), Result::Range);
    d = valid; d.ImageBase = 0x104000; check("outside allocation", run(d), Result::Ownership);
    d = valid; d.ImageBytes = 0x5000; check("image exceeds allocation", run(d), Result::Ownership);
    d = valid; d.Generation++; check("stale generation", run(d), Result::Ownership);
    d = valid; d.AllocationId = 18; check("stack is not image", run(d), Result::Ownership);
    d = valid; d.AllocationId = 99; check("unknown owner", run(d), Result::Ownership);
    check("missing ledger", runWith(valid, nullptr, 0), Result::Ledger);
    check("unbounded ledger", runWith(valid, records, 129), Result::Ledger);
    Allocation a[2]; std::memcpy(a, records, sizeof(a));
    a[1].Base = 0x103000; check("overlapping allocations", runWith(valid, a), Result::Overlap);
    std::memcpy(a, records, sizeof(a)); a[1].Id = a[0].Id; check("duplicate identity", runWith(valid, a), Result::Overlap);
    std::memcpy(a, records, sizeof(a)); a[0].Bytes = UINT64_MAX; check("ledger overflow", runWith(valid, a), Result::Ledger);
    std::memcpy(a, records, sizeof(a)); a[0].Base++; check("unaligned ledger", runWith(valid, a), Result::Ledger);
    std::memcpy(a, records, sizeof(a)); a[0].Kind = kStackAllocation; check("forged kind", runWith(valid, a), Result::Ownership);
    std::memcpy(a, records, sizeof(a)); a[0].Attributes = 0; check("unretained mapping", runWith(valid, a), Result::Mapping);
    std::memcpy(a, records, sizeof(a)); a[0].Attributes = 3; check("unsupported mapping", runWith(valid, a), Result::Mapping);
    std::printf("%d checks, %d failures (simulated ledger only)\n", checks, failures);
    return failures ? 1 : 0;
}
