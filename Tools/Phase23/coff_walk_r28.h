#pragma once
#include "x64_unwind_bounded.h"
#include <cstring>

namespace guidexos { namespace coff28 {

// The caller must attest the image, executable range, walked-thread stack
// mapping and all non-null register locations for the duration of this call.
// This adapter does not obtain bounds from the executing thread.
template<class Display>
unwind::Status UnwindDisplay(const unwind::ImageView& image,
                             const unwind::ExecutableCodeRange& code,
                             const unwind::StackView& stack,
                             std::uint32_t functionRva, Display* display,
                             bool gcOnly)
{
    if (!display) return unwind::Status::InvalidArgument;
    // An absent table entry is not proof of a leaf frame.
    if (functionRva == unwind::NoRuntimeFunction) return unwind::Status::NoFunction;
    unwind::Context context{};
#define GX_LOAD(field, reg) if (display->field) context.reg = *display->field
    GX_LOAD(pRbx, Rbx); GX_LOAD(pRbp, Rbp); GX_LOAD(pRsi, Rsi); GX_LOAD(pRdi, Rdi);
    GX_LOAD(pR12, R12); GX_LOAD(pR13, R13); GX_LOAD(pR14, R14); GX_LOAD(pR15, R15);
#undef GX_LOAD
    context.Rsp = display->SP;
    context.Rip = display->IP;
    static_assert(sizeof(display->Xmm) == 10 * sizeof(unwind::Context::XmmValue), "x64 XMM layout");
    if (!gcOnly) std::memcpy(&context.Xmm[6], display->Xmm, sizeof(display->Xmm));
    if (!gcOnly && display->SSP && display->SSP > UINTPTR_MAX - 8)
        return unwind::Status::ArithmeticOverflow;
    unwind::ContextPointers locations{};
    unwind::UnwindResult result{};
    auto strictImage = image;
    strictImage.WindowsEpiloguesOnly = true;
    auto status = unwind::UnwindFrame(strictImage, code, stack, functionRva,
        context.Rip, &context, &locations, &result);
    if (status != unwind::Status::Success) return status;
    // Commit only after every bounded read succeeds. Registers not restored
    // by this frame retain their original writable locations.
#define GX_COMMIT(field, index) \
    if (locations.IntegerContext[index]) \
        display->field = reinterpret_cast<decltype(display->field)>(locations.IntegerContext[index])
    GX_COMMIT(pRbx, 3); GX_COMMIT(pRbp, 5); GX_COMMIT(pRsi, 6); GX_COMMIT(pRdi, 7);
    GX_COMMIT(pR12, 12); GX_COMMIT(pR13, 13); GX_COMMIT(pR14, 14); GX_COMMIT(pR15, 15);
#undef GX_COMMIT
    display->SP = context.Rsp;
    display->IP = context.Rip;
    if (!gcOnly) {
        std::memcpy(display->Xmm, &context.Xmm[6], sizeof(display->Xmm));
        if (display->SSP) display->SSP += 8;
    }
    return unwind::Status::Success;
}

}} // namespace guidexos::coff28
