#include "../../Tools/Phase23/registration_transaction_r27.h"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <new>

using namespace guidexos;
static void Check(bool b) { if (!b) { std::puts("FAIL"); std::abort(); } }
struct Factory {
    alignas(8) std::array<std::uint8_t, 1024> image{};
    int failure = 0, states = 0, managers = 0;
    void Put(unsigned pos, std::uint32_t value) {
        for (unsigned i = 0; i < 4; ++i) image[pos + i] = std::uint8_t(value >> (8 * i));
    }
    Factory() {
        Put(512, 64); Put(516, 96); Put(520, 640);
        image[640] = 1; // unwind header, followed by root flags
        // Slim header, scalar return, code length 32, no safe points or slots.
        unsigned pos = 645 * 8;
        auto write = [&](unsigned v, unsigned n) {
            for (unsigned i = 0; i < n; ++i, ++pos)
                image[pos / 8] |= std::uint8_t(((v >> i) & 1) << (pos % 8));
        };
        write(0, 4); write(32, 9); write(0, 3); write(0, 2);
    }
    registration27::State* NewState() {
        if (failure == 1) return nullptr;
        auto* p = new (std::nothrow) registration27::State{};
        if (p) ++states;
        return p;
    }
    void* NewManager() {
        if (failure == 2) return nullptr;
        auto* p = new (std::nothrow) int(7);
        if (p) ++managers;
        return p;
    }
    bool Prepare(registration27::State& state, void*) {
        state.Record = {nullptr, image.data(), image.size(), {64, 32}, {256, 16}, 512, 1};
        if (failure == 4) state.Record.ImageSize = 645;
        return failure != 3;
    }
    void DeleteManager(void* p) { delete static_cast<int*>(p); --managers; }
    void DeleteState(registration27::State* p) { delete p; --states; }
};
int main() {
    Factory factory;
    registration25::Registry registry;
    registration27::State* owner = nullptr;
    for (int failure = 1; failure <= 4; ++failure) {
        factory.failure = failure;
        Check(!registration27::PrepareAndPublish(factory, registry, owner));
        Check(!owner && !registry.Read() && !factory.states && !factory.managers);
    }
    factory.failure = 0;
    Check(registration27::PrepareAndPublish(factory, registry, owner));
    Check(owner && registry.Read() == &owner->Record && factory.states == 1 && factory.managers == 1);
    registration27::State* duplicate = nullptr;
    Check(!registration27::PrepareAndPublish(factory, registry, duplicate));
    Check(!duplicate && registry.Read() == &owner->Record && factory.states == 1 && factory.managers == 1);
    Check(registry.DetachAtShutdown() == &owner->Record);
    registration27::ReleaseAfterQuiescence(factory, owner);
    Check(!owner && !factory.states && !factory.managers);
    std::puts("PASS allocation=2 preparation=1 validation=1 duplicate=1 quiescent_release=1");
}
