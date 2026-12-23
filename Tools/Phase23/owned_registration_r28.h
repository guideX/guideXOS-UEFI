#pragma once
#include "gc_metadata_r27.h"
#include <new>

namespace guidexos { namespace registration28 {

// Owns the manager and its callback storage. The image remains loader-owned
// and must stay mapped and immutable through the final reader.
struct Owned {
    registration25::Record Record{};
    void* Callbacks[14]{};
    void* ManagerObject = nullptr;
    void (*DestroyManager)(void*) = nullptr;
    Owned() = default;
    Owned(const Owned&) = delete;
    Owned& operator=(const Owned&) = delete;
    ~Owned() { if (ManagerObject && DestroyManager) DestroyManager(ManagerObject); }
};

class Registry {
    std::atomic<Owned*> published{nullptr};
public:
    // The caller retains ownership on failure. On success the pointer is
    // cleared and all readers acquire the same fully prepared object.
    bool Publish(Owned*& candidate) {
        if (!candidate || !candidate->ManagerObject || !candidate->DestroyManager ||
            registration25::Validate(candidate->Record, true) != registration25::Status::Ok ||
            !eh25::ValidateRoots(candidate->Record) || !gc27::ValidateDescriptors(candidate->Record))
            return false;
        Owned* expected = nullptr;
        if (!published.compare_exchange_strong(expected, candidate,
                std::memory_order_release, std::memory_order_relaxed)) return false;
        candidate = nullptr;
        return true;
    }
    const registration25::Record* Read() const {
        auto* state = published.load(std::memory_order_acquire);
        return state ? &state->Record : nullptr;
    }
    const registration25::Record* ForAddress(std::uintptr_t address, bool unboxing) const {
        auto* record = Read();
        if (!record) return nullptr;
        auto base = reinterpret_cast<std::uintptr_t>(record->Image);
        auto range = unboxing ? record->Unboxing : record->Managed;
        if (address < base || address - base < range.Rva ||
            address - base - range.Rva >= range.Size) return nullptr;
        return record;
    }
    // The caller must first stop every reader. No concurrent detach is safe.
    Owned* DetachAtShutdown() { return published.exchange(nullptr, std::memory_order_acq_rel); }
};

}} // namespace guidexos::registration28
