// Compare virtual frame walks over an authentic NativeAOT PE with Windows.
// The image is mapped as data. No code from it is executed.
#include <windows.h>
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <vector>
#include "../../Tools/Phase23/x64_unwind_bounded.h"
#include "../../Tools/Phase23/coff_walk_r28.h"
#include "../../Tools/Phase23/pe_registration_r27.h"
#include "../../Tools/Phase23/owned_registration_r28.h"

namespace uw = guidexos::unwind;
static_assert(sizeof(CONTEXT) == sizeof(uw::Context));
static_assert(offsetof(CONTEXT, Rip) == offsetof(uw::Context, Rip));
static_assert(offsetof(CONTEXT, Xmm0) == offsetof(uw::Context, Xmm));
static_assert(sizeof(KNONVOLATILE_CONTEXT_POINTERS) == sizeof(uw::ContextPointers));

struct Display {
    std::uintptr_t *pRbx, *pRbp, *pRsi, *pRdi, *pR12, *pR13, *pR14, *pR15;
    std::uintptr_t SP, IP, SSP;
    uw::Context::XmmValue Xmm[10];
};

template<class T>
static bool Read(const std::vector<std::uint8_t>& bytes, size_t pos, T& value)
{
    if (pos > bytes.size() || sizeof(T) > bytes.size() - pos) return false;
    std::memcpy(&value, bytes.data() + pos, sizeof(T));
    return true;
}

static bool MapImage(const char* path, std::vector<std::uint8_t>& image,
                     DWORD& table, DWORD& count)
{
    std::ifstream stream(path, std::ios::binary);
    if (!stream) return false;
    std::vector<std::uint8_t> file((std::istreambuf_iterator<char>(stream)), {});
    IMAGE_DOS_HEADER dos{};
    IMAGE_NT_HEADERS64 nt{};
    if (!Read(file, 0, dos) || dos.e_magic != IMAGE_DOS_SIGNATURE || dos.e_lfanew < 0 ||
        !Read(file, static_cast<size_t>(dos.e_lfanew), nt) ||
        nt.Signature != IMAGE_NT_SIGNATURE || nt.FileHeader.Machine != IMAGE_FILE_MACHINE_AMD64 ||
        nt.OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR64_MAGIC ||
        !nt.OptionalHeader.SizeOfImage || nt.OptionalHeader.SizeOfImage > 0x40000000u ||
        nt.OptionalHeader.SizeOfHeaders > file.size() ||
        nt.OptionalHeader.SizeOfHeaders > nt.OptionalHeader.SizeOfImage) return false;
    image.resize(nt.OptionalHeader.SizeOfImage);
    std::memcpy(image.data(), file.data(), nt.OptionalHeader.SizeOfHeaders);
    size_t section = static_cast<size_t>(dos.e_lfanew) + 24 + nt.FileHeader.SizeOfOptionalHeader;
    for (unsigned i = 0; i < nt.FileHeader.NumberOfSections; ++i) {
        IMAGE_SECTION_HEADER s{};
        if (!Read(file, section + i * sizeof(s), s) ||
            s.PointerToRawData > file.size() || s.SizeOfRawData > file.size() - s.PointerToRawData ||
            s.VirtualAddress > image.size() || s.SizeOfRawData > image.size() - s.VirtualAddress)
            return false;
        std::memcpy(image.data() + s.VirtualAddress, file.data() + s.PointerToRawData, s.SizeOfRawData);
    }
    auto dir = nt.OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXCEPTION];
    if (!dir.Size || dir.Size % sizeof(RUNTIME_FUNCTION) || dir.VirtualAddress > image.size() ||
        dir.Size > image.size() - dir.VirtualAddress) return false;
    table = dir.VirtualAddress;
    count = dir.Size / sizeof(RUNTIME_FUNCTION);
    return true;
}

int main(int argc, char** argv)
{
    std::vector<std::uint8_t> image;
    DWORD table = 0, count = 0;
    if (argc != 6 || !MapImage(argv[1], image, table, count)) {
        std::puts("FAIL image"); return 1;
    }
    // Ranges come from the matching linker map. Callback values are synthetic
    // executable addresses used only for validation and are never invoked.
    auto number = [](const char* s) { return static_cast<std::uint32_t>(std::strtoul(s, nullptr, 0)); };
    guidexos::registration25::Range managed{number(argv[2]), number(argv[3])};
    guidexos::registration25::Range unbox{number(argv[4]), number(argv[5])};
    const auto imageBase = reinterpret_cast<std::uintptr_t>(image.data());
    std::uintptr_t callbacks[14]{};
    for (unsigned i : {0u, 1u, 3u, 5u, 6u, 7u, 8u, 9u}) callbacks[i] = imageBase + managed.Rva;
    guidexos::registration25::Record record{};
    if (!guidexos::pe27::Describe({image.data(), image.size()}, managed, unbox, callbacks, 14, record))
        return 1;
    record.Manager = &record;
    auto validation = guidexos::registration25::Validate(record, true);
    bool eh = guidexos::eh25::ValidateRoots(record);
    bool gc = guidexos::gc27::ValidateDescriptors(record);
    if (!gc) {
        for (unsigned i = 0; i < record.FunctionCount; ++i) {
            auto f = guidexos::registration25::ReadFunction(record, i);
            if (f.Begin < managed.Rva || f.Begin - managed.Rva >= managed.Size) continue;
            auto* u = record.Image + f.Unwind;
            size_t length = 4 + size_t(u[2])*2;
            if (u[0] >> 3) length = ((length+3)&~size_t(3))+4;
            if (!guidexos::registration25::Contains(record.ImageSize, f.Unwind, length+1)) {
                std::printf("GC_DESCRIPTOR_OUT_OF_BOUNDS rva=%x unwind=%x\n", f.Begin, f.Unwind);
                break;
            }
            if (((u[length]&3) == 0 && !guidexos::gc27::ValidateRootDescriptors(record, f)) ||
                (u[length]&3) == 3) {
                std::printf("GC_DESCRIPTOR_FAIL rva=%x unwind=%x flags=%x\n", f.Begin, f.Unwind, u[length]);
                const std::uint8_t* stream = nullptr;
                size_t size = 0;
                if (guidexos::gc27::RootStream(record, f, stream, size)) {
                    guidexos::gc27::BitReader reader(stream, size);
                    guidexos::gc27::HeaderPrefix header{};
                    guidexos::gc27::SlotCounts slots{};
                    bool prefix = guidexos::gc27::ReadToSlots(reader, header);
                    auto position = reader.Position();
                    bool descriptors = prefix && guidexos::gc27::ReadSlotTable(reader, slots);
                    std::printf("GC_STAGE prefix=%u slots=%u position=%zu end=%zu slim=%u flags=%x length=%u\n",
                        prefix, descriptors, position, reader.Position(), header.Slim, header.Flags, header.CodeLength);
                    guidexos::gc27::BitReader counts(stream, size);
                    std::uint64_t present=0, regs=0, stack=0, untracked=0;
                    counts.Seek(position);
                    if (counts.Read(1,present) && (!present || counts.Unsigned(2,regs)) &&
                        counts.Read(1,present) && (!present || (counts.Unsigned(2,stack) && counts.Unsigned(1,untracked))))
                        std::printf("GC_COUNTS regs=%llu stack=%llu untracked=%llu position=%zu\n", regs,stack,untracked,counts.Position());
                }
                break;
            }
        }
    }
    if (!eh) {
        for (unsigned i = 0; i < record.FunctionCount; ++i) {
            auto f = guidexos::registration25::ReadFunction(record, i);
            if (f.Begin < managed.Rva || f.Begin - managed.Rva >= managed.Size) continue;
            guidexos::registration25::Function root{};
            if (!guidexos::eh25::ResolveMethod(record, f.Begin, root)) {
                std::printf("EH_RESOLVE_FAIL rva=%x\n", f.Begin); break;
            }
            if (root.Begin != f.Begin) continue;
            guidexos::eh25::Cursor cursor{};
            auto status = guidexos::eh25::Initialize(record, root, cursor);
            if (status == guidexos::eh25::Status::Absent) continue;
            if (status == guidexos::eh25::Status::Ready) {
                guidexos::eh25::Clause clause{};
                while ((status = guidexos::eh25::Next(cursor, clause)) == guidexos::eh25::Status::Clause) {}
            }
            if (status != guidexos::eh25::Status::End) {
                std::printf("EH_DECODE_FAIL rva=%x status=%u offset=%zu remaining=%u\n",
                    f.Begin, static_cast<unsigned>(status), cursor.Offset, cursor.Remaining); break;
            }
        }
    }
    if (validation != guidexos::registration25::Status::Ok || !eh || !gc) {
        std::printf("FAIL authentic registration metadata structural=%u eh=%u gc=%u\n",
            static_cast<unsigned>(validation), eh, gc); return 1;
    }
    std::puts("AUTHENTIC_REGISTRATION managed_metadata=1 callbacks_synthetic=1");
    // Every reference walk uses a generously sized, aligned synthetic stack.
    std::vector<std::uint64_t> stack(1u << 19);
    for (size_t i = 0; i < stack.size(); ++i) stack[i] = 0x10000000ull + i * 8;
    // RtlVirtualUnwind may inspect executable bytes to recognize epilogues.
    // Use a private executable mapping as data. No fixture code is called.
    auto* mapped = static_cast<std::uint8_t*>(VirtualAlloc(nullptr, image.size(),
        MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE));
    if (!mapped) return 1;
    std::memcpy(mapped, image.data(), image.size());
    const auto base = reinterpret_cast<std::uintptr_t>(mapped);
    const auto stackBase = reinterpret_cast<std::uintptr_t>(stack.data());
    const auto sp = stackBase + 0x100000;
    uw::ImageView view{base, mapped, image.size(), true, true};
    uw::StackView stackView{stackBase, reinterpret_cast<std::uint8_t*>(stack.data()), stack.size()*8};
    unsigned passed = 0, skipped = 0, handler = 0, restored = 0, failures = 0, epilogues = 0;
    unsigned rejected[256]{};
    for (DWORD i = 0; i < count; ++i) {
        RUNTIME_FUNCTION fn{};
        if (!Read(image, table + size_t(i)*sizeof(fn), fn) ||
            fn.BeginAddress >= fn.EndAddress || fn.EndAddress > image.size() ||
            fn.UnwindData > image.size() || 4 > image.size() - fn.UnwindData) {
            ++failures; continue;
        }
        const auto* info = mapped + fn.UnwindData;
        for (unsigned phase = 0; phase < 3; ++phase) {
            DWORD offset = phase ? info[1] : 0;
            if (phase == 2) {
                // Find an actual instruction sequence in the final 48 bytes.
                // The Windows reference independently recognizes the same PC.
                uw::detail::ParsedInfo parsed{};
                if (uw::detail::ParseInfo(view, fn.UnwindData, &parsed) != uw::Status::Success) {
                    ++skipped; continue;
                }
                auto length = fn.EndAddress - fn.BeginAddress;
                // NativeAOT uses plain RET. Exclude a final byte that belongs
                // to a RET immediate or a prefixed instruction.
                if (length < 1 || mapped[fn.EndAddress - 1] != 0xC3 ||
                    (length >= 3 && mapped[fn.EndAddress - 3] == 0xC2) ||
                    (length >= 2 && uw::detail::IsRex(mapped[fn.EndAddress - 2]))) {
                    ++skipped; continue;
                }
                bool found = false;
                for (DWORD n = length > 48 ? length - 48 : 0; n < length; ++n) {
                    uw::detail::EpilogueSequence sequence{};
                    bool tail = false;
                    if (uw::detail::ParseEpilogue(view, {fn.BeginAddress, fn.EndAddress},
                            {fn.BeginAddress, fn.EndAddress, fn.UnwindData},
                            base + fn.BeginAddress + n, parsed, &sequence, &tail) == uw::Status::Success &&
                        !tail && n + sequence.BytesRead == length) {
                        offset = n; found = true; break;
                    }
                }
                if (!found) { ++skipped; continue; }
            }
            if (offset >= fn.EndAddress - fn.BeginAddress) { ++skipped; continue; }
            uw::Context context{};
            context.Rsp = sp; context.Rip = base + fn.BeginAddress + offset;
            context.Rbx = context.Rbp = context.Rsi = context.Rdi =
                context.R12 = context.R13 = context.R14 = context.R15 = sp + 0x1000;
            unsigned frameReg = info[3] & 15, frameOffset = info[3] >> 4;
            if (phase && frameReg) {
                auto* reg = uw::detail::IntegerRegister(&context, static_cast<std::uint8_t>(frameReg));
                if (reg) *reg = sp + frameOffset * 16;
            }
            const uw::Context initial = context;
            CONTEXT reference{};
            std::memcpy(&reference, &context, sizeof(reference));
            uw::ContextPointers locations{};
            uw::UnwindResult result{};
            uw::ExecutableCodeRange code{fn.BeginAddress, fn.EndAddress};
            auto outcome = uw::UnwindFrame(view, code, stackView,
                table + i * sizeof(fn), context.Rip, &context, &locations, &result);
            if (outcome != uw::Status::Success) {
                ++skipped;
                ++rejected[static_cast<unsigned>(outcome)];
                continue;
            }
            KNONVOLATILE_CONTEXT_POINTERS refs{};
            PVOID data = nullptr;
            DWORD64 frame = 0;
            RtlVirtualUnwind(0, base, reference.Rip,
                reinterpret_cast<PRUNTIME_FUNCTION>(mapped + table + size_t(i)*sizeof(fn)),
                &reference, &data, &frame, &refs);
            uw::Context expected{};
            uw::ContextPointers expectedLocations{};
            std::memcpy(&expected, &reference, sizeof(expected));
            std::memcpy(&expectedLocations, &refs, sizeof(expectedLocations));
            bool equal = context.Rsp == expected.Rsp && context.Rip == expected.Rip;
            std::uintptr_t values[] = {initial.Rbx, initial.Rbp, initial.Rsi, initial.Rdi,
                initial.R12, initial.R13, initial.R14, initial.R15};
            Display display{&values[0], &values[1], &values[2], &values[3],
                &values[4], &values[5], &values[6], &values[7],
                initial.Rsp, initial.Rip, 0x1000, {}};
            auto adapted = guidexos::coff28::UnwindDisplay(view, code, stackView,
                table + i * sizeof(fn), &display, false);
            equal = equal && adapted == uw::Status::Success && display.SP == expected.Rsp &&
                display.IP == expected.Rip && display.SSP == 0x1008;
            unsigned registerIndex = 0;
            std::uintptr_t* actualLocations[] = {display.pRbx, display.pRbp, display.pRsi,
                display.pRdi, display.pR12, display.pR13, display.pR14, display.pR15};
            for (unsigned reg : {3u, 5u, 6u, 7u, 12u, 13u, 14u, 15u}) {
                equal = equal && *uw::detail::IntegerRegister(&context, static_cast<std::uint8_t>(reg)) ==
                    *uw::detail::IntegerRegister(&expected, static_cast<std::uint8_t>(reg)) &&
                    locations.IntegerContext[reg] == expectedLocations.IntegerContext[reg];
                auto* expectedLocation = expectedLocations.IntegerContext[reg] ?
                    reinterpret_cast<std::uintptr_t*>(expectedLocations.IntegerContext[reg]) : &values[registerIndex];
                equal = equal && actualLocations[registerIndex] == expectedLocation;
                ++registerIndex;
                if (locations.IntegerContext[reg]) ++restored;
            }
            for (unsigned reg = 6; reg < 16; ++reg) {
                equal = equal && context.Xmm[reg].Low == expected.Xmm[reg].Low &&
                    context.Xmm[reg].High == expected.Xmm[reg].High;
            }
            if (!equal) {
                if (failures < 8) {
                    std::printf("MISMATCH rva=%lx phase=%u offset=%lx status=%u rsp=%llx/%llx rip=%llx/%llx\n",
                        fn.BeginAddress, phase, offset, unsigned(adapted), context.Rsp, expected.Rsp,
                        context.Rip, expected.Rip);
                    for (unsigned reg : {3u, 5u, 6u, 7u, 12u, 13u, 14u, 15u}) {
                        auto a = *uw::detail::IntegerRegister(&context, static_cast<std::uint8_t>(reg));
                        auto b = *uw::detail::IntegerRegister(&expected, static_cast<std::uint8_t>(reg));
                        if (a != b || locations.IntegerContext[reg] != expectedLocations.IntegerContext[reg])
                            std::printf("REG %u value=%llx/%llx location=%p/%p\n", reg, a, b,
                                locations.IntegerContext[reg], expectedLocations.IntegerContext[reg]);
                    }
                    std::printf("CODE offset=%lx bytes=", offset);
                    for (unsigned j = 0; j < 12 && fn.BeginAddress + offset + j < fn.EndAddress; ++j)
                        std::printf("%02x", image[fn.BeginAddress + offset + j]);
                    std::puts("");
                }
                ++failures;
            } else {
                ++passed;
                if (phase == 2) ++epilogues;
                if (info[0] >> 3) ++handler;
            }
        }
    }
    std::printf("R28_UNWIND functions=%lu comparisons=%u handler_comparisons=%u saved_locations=%u epilogues=%u skipped=%u failures=%u\n",
        count, passed, handler, restored, epilogues, skipped, failures);
    for (unsigned i = 0; i < 256; ++i)
        if (rejected[i]) std::printf("REJECT status=%u count=%u\n", i, rejected[i]);
    std::uintptr_t value = 123;
    Display unchanged{&value, &value, &value, &value, &value, &value, &value, &value,
        sp, base, 0x1000, {}};
    Display before = unchanged;
    auto invalid = guidexos::coff28::UnwindDisplay(view, {0, 1}, {}, 0, &unchanged, false);
    if (invalid == uw::Status::Success || unchanged.SP != before.SP ||
        unchanged.IP != before.IP || unchanged.SSP != before.SSP ||
        unchanged.pRbx != before.pRbx || unchanged.pR15 != before.pR15) return 1;
    auto missing = guidexos::coff28::UnwindDisplay(view, {0, 1}, stackView,
        uw::NoRuntimeFunction, &unchanged, false);
    if (missing != uw::Status::NoFunction || unchanged.SP != before.SP ||
        unchanged.IP != before.IP || unchanged.SSP != before.SSP) return 1;
    std::puts("FAILURE_ATOMICITY invalid_bounds=1 missing_function=1");
    VirtualFree(mapped, 0, MEM_RELEASE);
    return failures || !passed || !restored || !handler || !epilogues ? 1 : 0;
}
