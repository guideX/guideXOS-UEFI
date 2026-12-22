#pragma once
// Included after the pinned COFF implementation in the target compile probe.
// Preparation does not authorize publication of the upstream manager.
#include "pe_registration_r27.h"

namespace guidexos { namespace coff27 {
struct Prepared {
    registration25::Record Record{};
    CoffNativeCodeManager* Manager = nullptr;
    void* Callbacks[256]{};
    ~Prepared() { delete Manager; }
};

// The caller owns the returned object. The image and callback input must be
// loader-attested readable spans. Nothing becomes visible to runtime readers
// here. The manager still requires bounded walk integration before publication.
inline Prepared* Prepare(pe27::Image image, registration25::Range managed,
                         registration25::Range unboxing,
                         const std::uintptr_t* callbacks, std::size_t count) {
    registration25::Record record{};
    if (!pe27::Describe(image, managed, unboxing, callbacks, count, record)) return nullptr;
    auto* state = new (nothrow) Prepared();
    if (!state) return nullptr;
    for (std::size_t i = 0; i < count; ++i)
        state->Callbacks[i] = reinterpret_cast<void*>(callbacks[i]);
    const TADDR base = reinterpret_cast<TADDR>(image.Base);
    state->Manager = new (nothrow) CoffNativeCodeManager(base,
        dac_cast<PTR_VOID>(base + managed.Rva), managed.Size,
        dac_cast<PTR_RUNTIME_FUNCTION>(base + record.FunctionRva), record.FunctionCount,
        dac_cast<PTR_PTR_VOID>(state->Callbacks), static_cast<uint32_t>(count));
    if (!state->Manager) { delete state; return nullptr; }
    record.Manager = static_cast<ICodeManager*>(state->Manager);
    if (registration25::Validate(record) != registration25::Status::Ok ||
        !eh25::ValidateRoots(record) || !gc27::ValidateDescriptors(record)) {
        delete state;
        return nullptr;
    }
    state->Record = record;
    return state;
}
}} // namespace guidexos::coff27
