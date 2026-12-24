#pragma once
// Qualification factory only. This is not an RhRegisterOSModule provider.
// A loader must establish readable immutable image/callback spans before entry.
// The genuine COFF consumers still require target stack and failure contracts.
#include "owned_registration_r28.h"
#include "pe_registration_r27.h"

namespace guidexos { namespace coff29 {
enum class Status { Ok, InvalidImageOrRanges, StateAllocationFailed,
                    ManagerAllocationFailed, InvalidMetadata, PreparationFailed };
struct Result { Status Code; registration28::Owned* State; };

struct NativePolicy {
    static registration28::Owned* AllocateState() {
        return new (nothrow) registration28::Owned();
    }
    static CoffNativeCodeManager* AllocateManager(TADDR base, PTR_VOID managed,
            uint32_t size, PTR_RUNTIME_FUNCTION functions, uint32_t count,
            PTR_PTR_VOID callbacks, uint32_t callbackCount) {
        return new (nothrow) CoffNativeCodeManager(base, managed, size,
            functions, count, callbacks, callbackCount);
    }
    static void DestroyManager(void* manager) {
        delete static_cast<CoffNativeCodeManager*>(manager);
    }
    static bool FinishPreparation() { return true; }
};

// Policy supplies fallible allocations and a final preparation step so tests
// can exercise each failure with the actual source-built manager. Every exit
// before success destroys temporary ownership. Publication is a separate CAS.
template<class Policy = NativePolicy>
Result Prepare(pe27::Image image, registration25::Range managed,
               registration25::Range unboxing, const uintptr_t* callbacks,
               size_t callbackCount) {
    registration25::Record record{};
    if (!pe27::Describe(image, managed, unboxing, callbacks, callbackCount, record))
        return {Status::InvalidImageOrRanges, nullptr};
    auto* state = Policy::AllocateState();
    if (!state) return {Status::StateAllocationFailed, nullptr};
    for (size_t i = 0; i < callbackCount; ++i)
        state->Callbacks[i] = reinterpret_cast<void*>(callbacks[i]);
    const auto base = reinterpret_cast<TADDR>(image.Base);
    auto* manager = Policy::AllocateManager(base, dac_cast<PTR_VOID>(base + managed.Rva),
        managed.Size, dac_cast<PTR_RUNTIME_FUNCTION>(base + record.FunctionRva),
        record.FunctionCount, dac_cast<PTR_PTR_VOID>(state->Callbacks),
        static_cast<uint32_t>(callbackCount));
    if (!manager) { delete state; return {Status::ManagerAllocationFailed, nullptr}; }
    state->ManagerObject = manager;
    state->DestroyManager = Policy::DestroyManager;
    record.Manager = static_cast<ICodeManager*>(manager);
    state->Record = record;
    if (registration25::Validate(record, true) != registration25::Status::Ok ||
        !eh25::ValidateRoots(record) || !gc27::ValidateDescriptors(record)) {
        delete state;
        return {Status::InvalidMetadata, nullptr};
    }
    if (!Policy::FinishPreparation()) {
        delete state;
        return {Status::PreparationFailed, nullptr};
    }
    return {Status::Ok, state};
}
}} // namespace guidexos::coff29
