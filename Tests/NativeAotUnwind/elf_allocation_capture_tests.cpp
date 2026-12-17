#include "../../guideXOSBootLoader/elf_allocation_capture.h"
#include <cstdio>
#include <cstring>
using namespace guidexos::loader_capture;
int main() {
    int passed = 0, failed = 0;
    auto check = [&](const char* name, bool ok) {
        if (ok) ++passed; else { ++failed; std::printf("FAIL %s\n", name); }
    };
    uint64_t p = 55;
    check("null pages", !PagesForBytes(1, nullptr));
    check("empty", !PagesForBytes(0, &p));
    check("one byte", PagesForBytes(1, &p) && p == 1);
    check("exact page", PagesForBytes(4096, &p) && p == 1);
    check("round up", PagesForBytes(4097, &p) && p == 2);
    check("overflow", !PagesForBytes(UINT64_MAX, &p));
    check("largest page-aligned length", PagesForBytes(UINT64_MAX - 4095, &p) && p == (UINT64_MAX / PageSize));
    Allocation a{};
    auto record = [&](uint64_t base, uint64_t pages, uint64_t va, uint64_t size, uint32_t type) {
        return RecordKernelElfAllocation(&a, base, pages, va, size, type);
    };
    check("capture success", record(0x100000, 2, 0x200000, 4097, LoaderData));
    check("actual fields", a.Base == 0x100000 && a.Pages == 2 && a.ImageVirtualBase == 0x200000 && a.ImageBytes == 4097 && a.MemoryType == LoaderData && a.Purpose == KernelElfBacking);
    Allocation saved = a;
    check("null record", !RecordKernelElfAllocation(nullptr, 0x100000, 2, 0x200000, 4097, LoaderData));
    check("zero base", !record(0, 2, 0x200000, 4097, LoaderData));
    check("unaligned base", !record(0x100001, 2, 0x200000, 4097, LoaderData));
    check("wrong type", !record(0x100000, 2, 0x200000, 4097, 7));
    check("zero pages", !record(0x100000, 0, 0x200000, 4097, LoaderData));
    check("short allocation", !record(0x100000, 1, 0x200000, 4097, LoaderData));
    check("excess allocation", !record(0x100000, 3, 0x200000, 4097, LoaderData));
    check("physical end overflow", !record(UINT64_MAX - 4095, 2, 0x200000, 4097, LoaderData));
    check("virtual end overflow", !record(0x100000, 2, UINT64_MAX - 10, 4097, LoaderData));
    check("empty image", !record(0x100000, 1, 0x200000, 0, LoaderData));
    check("failure atomic", std::memcmp(&a, &saved, sizeof(a)) == 0);
    std::printf("RESULT passed=%d failed=%d (capture consistency; hosted inputs)\n", passed, failed);
    return failed ? 1 : 0;
}
