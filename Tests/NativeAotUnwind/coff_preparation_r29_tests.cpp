// Included in the target-macro COFF translation unit by run_source_consumers_r29.py.
// The hosted PE is mapped as data; callbacks and managed code are never invoked.
#include "coff_preparation_r29.h"
#include <thread>

namespace {
struct TestPolicy : guidexos::coff29::NativePolicy {
    static inline int failure = 0;
    static inline unsigned constructed = 0, destroyed = 0;
    static guidexos::registration28::Owned* AllocateState() {
        return failure == 1 ? nullptr : NativePolicy::AllocateState();
    }
    static CoffNativeCodeManager* AllocateManager(TADDR base, PTR_VOID managed,
            uint32_t size, PTR_RUNTIME_FUNCTION functions, uint32_t count,
            PTR_PTR_VOID callbacks, uint32_t callbackCount) {
        if (failure == 2) return nullptr;
        auto* result = NativePolicy::AllocateManager(base, managed, size,
            functions, count, callbacks, callbackCount);
        if (result) ++constructed;
        return result;
    }
    static void DestroyManager(void* p) { ++destroyed; NativePolicy::DestroyManager(p); }
    static bool FinishPreparation() { return failure != 3; }
};

static void RunPreparationTests(MappedImage& image, const char* map) {
    using namespace guidexos;
    const auto preferred = reinterpret_cast<const IMAGE_NT_HEADERS64*>(image.bytes.data() +
        reinterpret_cast<const IMAGE_DOS_HEADER*>(image.bytes.data())->e_lfanew)->OptionalHeader.ImageBase;
    MethodSymbol ma{}, mz{}, ua{}, uz{};
    Require(ReadMapAddress(map, "__managedcode_a", preferred, ma) &&
            ReadMapAddress(map, "__managedcode_z", preferred, mz) &&
            ReadMapAddress(map, "__unbox_a", preferred, ua) &&
            ReadMapAddress(map, "__unbox_z", preferred, uz), "registration map ranges missing");
    registration25::Range managed{ma.rva, mz.rva - ma.rva}, unbox{ua.rva, uz.rva - ua.rva};
    const auto base = reinterpret_cast<uintptr_t>(image.bytes.data());
    uintptr_t callbacks[14]{};
    for (unsigned i : {0u, 1u, 3u, 5u, 6u, 7u, 8u, 9u}) callbacks[i] = base + managed.Rva;
    pe27::Image view{image.bytes.data(), image.bytes.size()};
    registration28::Registry registry;
    auto prepare = [&] { return coff29::Prepare<TestPolicy>(view, managed, unbox, callbacks, 14); };
    unsigned cases = 0;
    auto failures = [&] {
        const auto* before = registry.Read();
        auto unchanged = [&](coff29::Result result, coff29::Status expected) {
            Require(result.Code == expected && !result.State, "wrong preparation failure status");
            Require(registry.Read() == before, "failure changed published manager");
            Require(registry.ForAddress(base + unbox.Rva, true) == before,
                    "failure changed published unboxing range");
            ++cases;
        };
        for (int f : {1, 2, 3}) {
            TestPolicy::failure = f;
            unchanged(prepare(), f == 1 ? coff29::Status::StateAllocationFailed :
                f == 2 ? coff29::Status::ManagerAllocationFailed : coff29::Status::PreparationFailed);
        }
        TestPolicy::failure = 0;
        auto saved = managed;
        managed.Size = 0; unchanged(prepare(), coff29::Status::InvalidImageOrRanges);
        managed = {UINT32_MAX, 16}; unchanged(prepare(), coff29::Status::InvalidImageOrRanges);
        managed = unbox; unchanged(prepare(), coff29::Status::InvalidImageOrRanges);
        managed = saved;
        auto callback = callbacks[0]; callbacks[0] = base + image.functionTableRva;
        unchanged(prepare(), coff29::Status::InvalidImageOrRanges); callbacks[0] = callback;
        unchanged(coff29::Prepare<TestPolicy>(view, managed, unbox, callbacks, 15),
                  coff29::Status::InvalidImageOrRanges);
        auto* function = FindFunction(image, managed.Rva + 1);
        if (!function) {
            for (uint32_t i = 0; i < image.functionCount; ++i)
                if (image.functions[i].BeginAddress >= managed.Rva &&
                    image.functions[i].BeginAddress - managed.Rva < managed.Size) {
                    function = &image.functions[i]; break;
                }
        }
        Require(function != nullptr, "no managed function for metadata failure injection");
        // Use a private image copy: never mutate the immutable published image.
        auto corrupt = image.bytes;
        corrupt[function->UnwindInfoAddress] = 7; // unsupported unwind version
        auto savedView = view;
        uintptr_t badCallbacks[14]{};
        for (unsigned i = 0; i < 14; ++i)
            if (callbacks[i]) badCallbacks[i] = reinterpret_cast<uintptr_t>(corrupt.data()) + managed.Rva;
        unchanged(coff29::Prepare<TestPolicy>({corrupt.data(), corrupt.size()}, managed,
                  unbox, badCallbacks, 14), coff29::Status::InvalidMetadata);
        auto rejectCorrupt = [&] {
            unchanged(coff29::Prepare<TestPolicy>({corrupt.data(), corrupt.size()}, managed,
                unbox, badCallbacks, 14), coff29::Status::InvalidMetadata);
        };
        corrupt = image.bytes;
        std::memcpy(corrupt.data() + image.functionTableRva + 4,
                    corrupt.data() + image.functionTableRva, 4); // empty function interval
        rejectCorrupt();
        registration25::Record descriptor{};
        Require(pe27::Describe(view, managed, unbox, callbacks, 14, descriptor), "valid descriptor missing");
        bool gcCorrupted = false, ehCorrupted = false;
        for (uint32_t i = 0; i < descriptor.FunctionCount && (!gcCorrupted || !ehCorrupted); ++i) {
            auto f = registration25::ReadFunction(descriptor, i);
            if (f.Begin < managed.Rva || f.Begin - managed.Rva >= managed.Size) continue;
            const uint8_t* stream = nullptr;
            size_t length = 0;
            if (!gcCorrupted && gc27::RootStream(descriptor, f, stream, length) && length >= 32) {
                corrupt = image.bytes;
                std::memset(corrupt.data() + (stream - image.bytes.data()), 0xff, 32);
                rejectCorrupt();
                gcCorrupted = true;
            }
            eh25::Cursor cursor{};
            if (!ehCorrupted && eh25::Initialize(descriptor, f, cursor) == eh25::Status::Ready) {
                corrupt = image.bytes;
                auto* u = corrupt.data() + f.Unwind;
                size_t offset = 4 + size_t(u[2]) * 2;
                if (u[0] >> 3) offset = ((offset + 3) & ~size_t(3)) + 4;
                auto blockFlags = u[offset++];
                if (blockFlags & 0x10) offset += 4;
                std::memset(u + offset, 0xff, 4); // invalid EH RVA
                rejectCorrupt();
                ehCorrupted = true;
            }
        }
        Require(gcCorrupted && ehCorrupted, "fixture did not exercise independent GC/EH failures");
        Require(view.Base == savedView.Base, "private corruption changed input mapping");
    };
    failures();
    Require(!registry.Read() && TestPolicy::constructed == TestPolicy::destroyed,
            "failed empty registration leaked manager");
    auto valid = prepare();
    Require(valid.Code == coff29::Status::Ok && valid.State, "valid preparation failed");
    auto* state = valid.State;
    const auto* copy = state->Callbacks;
    Require(copy != reinterpret_cast<void* const*>(callbacks) &&
            copy[0] == reinterpret_cast<void*>(callbacks[0]), "callback storage not owned");
    Require(registry.Publish(state) && !state, "valid publication failed");
    const auto* published = registry.Read();
    auto* actual = static_cast<ICodeManager*>(published->Manager);
    MethodInfo info{};
    bool found = false;
    uint32_t lookupPc = 0;
    for (uint32_t i = 0; i < image.functionCount && !found; ++i)
        if (image.functions[i].BeginAddress >= managed.Rva &&
            image.functions[i].BeginAddress - managed.Rva < managed.Size)
            found = actual->FindMethodInfo(image.bytes.data() + (lookupPc = image.functions[i].BeginAddress), &info);
    Require(found, "published genuine manager lookup failed");
    failures();
    auto duplicate = prepare();
    Require(duplicate.Code == coff29::Status::Ok && duplicate.State &&
            !registry.Publish(duplicate.State) && duplicate.State && registry.Read() == published,
            "duplicate changed publication or ownership");
    delete duplicate.State;
    std::atomic<bool> stop{false};
    std::atomic<unsigned> reads{0};
    std::thread reader([&] {
        while (!stop.load(std::memory_order_acquire)) {
            Require(registry.Read() == published &&
                    registry.ForAddress(base + unbox.Rva, true) == published,
                    "reader observed partial publication");
            MethodInfo local{};
            Require(actual->FindMethodInfo(image.bytes.data() + lookupPc, &local),
                    "live reader lost genuine manager");
            ++reads;
        }
    });
    while (!reads.load(std::memory_order_acquire)) std::this_thread::yield();
    stop.store(true, std::memory_order_release);
    reader.join();
    delete registry.DetachAtShutdown();
    Require(!registry.Read() && TestPolicy::constructed == TestPolicy::destroyed,
            "manager lifetime did not end after reader quiescence");
    auto left = prepare(), right = prepare();
    Require(left.State && right.State, "race preparation failed");
    std::atomic<bool> start{false};
    bool leftWon = false, rightWon = false;
    std::thread one([&] { while (!start.load(std::memory_order_acquire)) std::this_thread::yield();
                         leftWon = registry.Publish(left.State); });
    std::thread two([&] { while (!start.load(std::memory_order_acquire)) std::this_thread::yield();
                         rightWon = registry.Publish(right.State); });
    start.store(true, std::memory_order_release);
    one.join(); two.join();
    Require(leftWon != rightWon && (left.State == nullptr) != (right.State == nullptr),
            "concurrent duplicate publication did not retain loser ownership");
    delete left.State; delete right.State;
    delete registry.DetachAtShutdown();
    Require(TestPolicy::constructed == TestPolicy::destroyed, "publication race leaked manager");
    std::cout << "R29_PREPARATION failures=" << cases << " valid=1 duplicate=1 "
        "real_manager=1 callbacks_owned=1 quiescence=1 publication_race=1 constructed=" << TestPolicy::constructed
        << " destroyed=" << TestPolicy::destroyed << " target_execution=0\n";
}
}
