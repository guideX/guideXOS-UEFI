#include "../../Tools/Phase23/owned_registration_r28.h"
#include <array>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <thread>

using namespace guidexos;
static void Check(bool ok) { if (!ok) { std::puts("FAIL"); std::abort(); } }
static std::atomic<unsigned> live{0};
struct Manager {
    Manager() { ++live; }
    ~Manager() { --live; }
};
static void Destroy(void* p) { delete static_cast<Manager*>(p); }
struct Fixture {
    alignas(8) std::array<std::uint8_t, 1024> image{};
    void Put(unsigned pos, std::uint32_t value) {
        for (unsigned i = 0; i < 4; ++i) image[pos+i] = std::uint8_t(value >> (8*i));
    }
    Fixture() {
        Put(512, 64); Put(516, 96); Put(520, 640); image[640] = 1;
        unsigned pos = 645 * 8;
        auto write = [&](unsigned v, unsigned n) {
            for (unsigned i = 0; i < n; ++i, ++pos)
                image[pos/8] |= std::uint8_t(((v >> i) & 1) << (pos%8));
        };
        write(0,4); write(32,9); write(0,3); write(0,2);
    }
    registration28::Owned* Prepare(bool invalid = false) {
        auto* o = new (std::nothrow) registration28::Owned();
        if (!o) return nullptr;
        o->ManagerObject = new (std::nothrow) Manager();
        if (!o->ManagerObject) { delete o; return nullptr; }
        o->DestroyManager = Destroy;
        o->Record = {o->ManagerObject, image.data(), invalid ? 645u : image.size(),
            {64,32}, {256,16}, 512, 1};
        return o;
    }
};
int main() {
    Fixture f;
    registration28::Registry registry;
    auto* bad = f.Prepare(true);
    Check(bad && !registry.Publish(bad) && bad && !registry.Read() && live == 1);
    delete bad;
    Check(live == 0);
    auto* owner = f.Prepare();
    Check(owner && registry.Publish(owner) && !owner && live == 1);
    const auto* published = registry.Read();
    Check(published && registry.ForAddress(reinterpret_cast<std::uintptr_t>(f.image.data())+64, false) == published);
    Check(registry.ForAddress(reinterpret_cast<std::uintptr_t>(f.image.data())+256, true) == published);
    auto* duplicate = f.Prepare();
    Check(duplicate && !registry.Publish(duplicate) && duplicate && registry.Read() == published);
    delete duplicate;
    std::atomic<bool> stop{false};
    std::atomic<unsigned> reads{0};
    std::thread reader([&] {
        while (!stop.load(std::memory_order_acquire)) {
            Check(registry.Read() == published);
            ++reads;
        }
    });
    while (!reads.load(std::memory_order_acquire)) std::this_thread::yield();
    stop.store(true, std::memory_order_release);
    reader.join(); // Detachment and destruction require reader quiescence.
    auto* retired = registry.DetachAtShutdown();
    Check(retired && !registry.Read() && live == 1);
    delete retired;
    Check(live == 0);
    std::puts("PASS validation_failure=1 duplicate=1 reader_quiescence=1 ownership=1");
}
