#include "../../Tools/Phase23/code_registration_r25.h"
#include <array>
#include <atomic>
#include <cstdio>
#include <thread>
#include <vector>
using namespace guidexos::registration25;

struct Fixture {
    alignas(8) std::array<std::uint8_t, 1024> bytes{};
    int manager = 42; // Opaque test identity, never invoked as a runtime manager.
    Record record{};
    void Put(unsigned at, std::uint32_t v) {
        for (unsigned i = 0; i < 4; ++i) bytes[at + i] = std::uint8_t(v >> (8 * i));
    }
    Fixture() {
        record = {&manager, bytes.data(), bytes.size(), {64, 128}, {256, 32}, 512, 3};
        Put(512, 64); Put(516, 96); Put(520, 640);
        Put(524, 112); Put(528, 160); Put(532, 648);
        Put(536, 256); Put(540, 280); Put(544, 656);
        bytes[640] = bytes[648] = bytes[656] = 1;
    }
};
static int passed = 0, failed = 0;
#define CHECK(expr) do { if (!(expr)) { std::printf("FAIL line %d: %s\n", __LINE__, #expr); ++failed; } else ++passed; } while (0)
int main() {
    Fixture f;
    Registry registry;
    CHECK(registry.Read() == nullptr);
    CHECK(registry.Publish(nullptr) == Status::InvalidRecord);
    CHECK(Validate(f.record) == Status::Ok);
    CHECK(registry.Publish(&f.record) == Status::Ok);
    CHECK(registry.Read() == &f.record);
    CHECK(registry.Publish(&f.record) == Status::Duplicate);
    auto base = reinterpret_cast<std::uintptr_t>(f.bytes.data());
    CHECK(registry.ForAddress(base + 63, false) == nullptr);
    CHECK(registry.ForAddress(base + 64, false) == &f.record);
    CHECK(registry.ForAddress(base + 191, false) == &f.record);
    CHECK(registry.ForAddress(base + 192, false) == nullptr);
    CHECK(registry.ForAddress(base + 256, true) == &f.record);
    CHECK(registry.ForAddress(base + 288, true) == nullptr);
    CHECK(registry.ForAddress(base + 256, false) == nullptr);
    Function function{};
    CHECK(Lookup(f.record, 64, function) && function.Begin == 64);
    CHECK(Lookup(f.record, 159, function) && function.Begin == 112);
    CHECK(Lookup(f.record, 279, function) && function.Begin == 256);
    CHECK(!Lookup(f.record, 96, function));
    CHECK(!Lookup(f.record, 280, function));
    CHECK(registry.DetachAtShutdown() == &f.record);
    CHECK(registry.Read() == nullptr);
    auto reject = [&](Record r, Status expected) {
        CHECK(registry.Publish(&r) == expected);
        CHECK(registry.Read() == nullptr);
    };
    Record r = f.record; r.Manager = nullptr; reject(r, Status::InvalidRecord);
    r = f.record; r.Image = nullptr; reject(r, Status::InvalidRecord);
    r = f.record; r.ImageSize = (std::numeric_limits<std::size_t>::max)(); reject(r, Status::InvalidRecord);
    r = f.record; r.Managed.Size = 0; reject(r, Status::InvalidRange);
    r = f.record; r.Unboxing = {100, 16}; reject(r, Status::InvalidRange);
    r = f.record; r.Unboxing = {1020, 8}; reject(r, Status::InvalidRange);
    r = f.record; r.FunctionRva = 513; reject(r, Status::InvalidTable);
    r = f.record; r.FunctionCount = 0xffffffffu; reject(r, Status::InvalidTable);
    r = f.record; r.FunctionCount = 0; reject(r, Status::InvalidTable);
    f.Put(524, 80); reject(f.record, Status::InvalidTable); f.Put(524, 112);
    f.Put(516, 200); reject(f.record, Status::InvalidTable); f.Put(516, 96);
    f.Put(520, 1024); reject(f.record, Status::InvalidUnwind); f.Put(520, 640);
    f.bytes[640] = 2; reject(f.record, Status::InvalidUnwind);
    f.bytes[640] = 0x21; reject(f.record, Status::InvalidUnwind);
    f.bytes[640] = 1;
    f.Put(520, 1020); f.bytes[1020] = 1; f.bytes[1022] = 255;
    reject(f.record, Status::InvalidUnwind); f.Put(520, 640);
    f.bytes[640] = 9; f.Put(644, 1024); reject(f.record, Status::InvalidUnwind);
    f.Put(644, 80); CHECK(Validate(f.record) == Status::Ok); f.bytes[640] = 1;
    // Each contender owns a stable record; readers may inspect only after acquire.
    std::array<Record, 16> records;
    records.fill(f.record);
    std::atomic<int> wins{0}, duplicates{0}, observed{0};
    std::vector<std::thread> threads;
    for (unsigned i = 0; i < records.size(); ++i) threads.emplace_back([&, i] {
        Status s = registry.Publish(&records[i]);
        if (s == Status::Ok) ++wins;
        if (s == Status::Duplicate) ++duplicates;
        const Record* p = registry.ForAddress(base + 64, false);
        if (p && p->Manager == &f.manager && p->Unboxing.Rva == 256) ++observed;
    });
    for (auto& t : threads) t.join();
    CHECK(wins == 1);
    CHECK(duplicates == 15);
    CHECK(observed == 16);
    registry.DetachAtShutdown();
    std::printf("RESULT passed=%d failed=%d skipped=0\n", passed, failed);
    return failed ? 1 : 0;
}
