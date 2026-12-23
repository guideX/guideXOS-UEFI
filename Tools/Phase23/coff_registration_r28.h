#pragma once
// Include after the target CoffNativeCodeManager definition. This factory is
// compiled in the R28 probe only. The upstream manager still needs bounded
// GC/EH and walked-thread integration before runtime publication is safe.
#include "owned_registration_r28.h"
#include "pe_registration_r27.h"

namespace guidexos { namespace coff28 {

inline void DestroyCoffManager(void* manager) {
    delete static_cast<CoffNativeCodeManager*>(manager);
}

// Image and callback spans must be attested by the loader. No ownership of
// either input is assumed. Callback values are copied into stable storage.
inline registration28::Owned* PrepareCoff(pe27::Image image,
        registration25::Range managed, registration25::Range unboxing,
        const std::uintptr_t* callbacks, std::size_t count)
{
    registration25::Record record{};
    if (!pe27::Describe(image, managed, unboxing, callbacks, count, record)) return nullptr;
    auto* state = new (nothrow) registration28::Owned();
    if (!state) return nullptr;
    for (std::size_t i = 0; i < count; ++i)
        state->Callbacks[i] = reinterpret_cast<void*>(callbacks[i]);
    const TADDR base = reinterpret_cast<TADDR>(image.Base);
    auto* manager = new (nothrow) CoffNativeCodeManager(base,
        dac_cast<PTR_VOID>(base + managed.Rva), managed.Size,
        dac_cast<PTR_RUNTIME_FUNCTION>(base + record.FunctionRva), record.FunctionCount,
        dac_cast<PTR_PTR_VOID>(state->Callbacks), static_cast<uint32_t>(count));
    if (!manager) { delete state; return nullptr; }
    state->ManagerObject = manager;
    state->DestroyManager = DestroyCoffManager;
    record.Manager = static_cast<ICodeManager*>(manager);
    state->Record = record;
    if (registration25::Validate(record, true) != registration25::Status::Ok ||
        !eh25::ValidateRoots(record) || !gc27::ValidateDescriptors(record)) {
        delete state;
        return nullptr;
    }
    return state;
}
}} // namespace guidexos::coff28
