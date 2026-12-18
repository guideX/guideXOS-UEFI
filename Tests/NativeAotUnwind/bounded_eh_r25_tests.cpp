#define main original_host_consumer_main
#include "code_manager_consumer_tests.cpp"
#undef main
#include "../../Tools/Phase23/bounded_eh_r25.h"

static void SyntheticContracts() {
    using namespace guidexos;
    const uint8_t enc[] = {0x2a, 0x01, 0x02, 0x03, 0x00, 0x02,
        0x07, 0x00, 0x00, 0x02, 0x0f, 0x00, 0x00, 0x00, 0x80};
    const uint32_t values[] = {21, 128, 0x4000, 0x200000, 0x80000000};
    size_t offset = 0;
    for (auto expected : values) {
        uint32_t actual = 0;
        Require(eh25::ReadUnsigned(enc, sizeof(enc), offset, actual) && actual == expected,
            "variable integer");
    }
    for (size_t size = 0; size < sizeof(enc); ++size) {
        size_t pos = 10;
        uint32_t value = 123;
        Require(!eh25::ReadUnsigned(enc, size < 10 ? 10 : size, pos, value) &&
            pos == 10 && value == 123, "truncated variable integer");
    }
    std::array<uint8_t, 128> image{};
    image[64] = 1; image[68] = 4; image[69] = 80;
    const uint8_t clauses[] = {6, 0, 32, 16, 100, 0, 0, 0,
        2, 18, 20, 4, 20, 24, 28};
    std::memcpy(image.data() + 80, clauses, sizeof(clauses));
    int identity = 0;
    registration25::Record record{&identity, image.data(), image.size(),
        {16, 32}, {48, 8}, 0, 0};
    eh25::Cursor cursor{};
    Require(eh25::Initialize(record, {16, 32, 64}, cursor) == eh25::Status::Ready, "synthetic init");
    eh25::Clause clause{};
    Require(eh25::Next(cursor, clause) == eh25::Status::Clause && clause.Kind == 0 &&
        clause.TypeRva == 100 && clause.HandlerRva == 24, "typed clause");
    Require(eh25::Next(cursor, clause) == eh25::Status::Clause && clause.Kind == 1 &&
        clause.HandlerRva == 26, "fault clause");
    Require(eh25::Next(cursor, clause) == eh25::Status::Clause && clause.Kind == 2 &&
        clause.FilterRva == 30, "filter clause");
    Require(eh25::Next(cursor, clause) == eh25::Status::End, "enumeration end");
    image[68] = 0;
    Require(eh25::Initialize(record, {16, 32, 64}, cursor) == eh25::Status::Absent, "no EH");
    image[68] = 4; image[69] = 255;
    Require(eh25::Initialize(record, {16, 32, 64}, cursor) == eh25::Status::Invalid, "invalid EH RVA");
    image[69] = 80; image[82] = 3;
    Require(eh25::Initialize(record, {16, 32, 64}, cursor) == eh25::Status::Ready, "reinitialize");
    auto before = cursor.Offset;
    Require(eh25::Next(cursor, clause) == eh25::Status::Invalid && cursor.Offset == before,
        "invalid kind preserves cursor");
}

int main(int argc, char** argv) {
    SyntheticContracts();
    using namespace guidexos;
    try {
        Require(argc == 3, "usage: bounded_eh fixture.exe fixture.map");
        MappedImage image;
        Require(image.Load(argv[1]), "fixture mapping failed");
        auto* base = image.bytes.data();
        const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
        auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
        MethodSymbol method;
        Require(ReadMapAddress(argv[2],
            "guideXOS_NativeAotGcEhFixture_GuideXos_NativeAotGcEhFixture_Program__CatchFixture",
            nt->OptionalHeader.ImageBase, method), "missing catch method");
        auto* fn = FindFunction(image, method.rva);
        Require(fn != nullptr, "missing function");
        CoffNativeCodeManager manager(reinterpret_cast<uintptr_t>(base), base + image.codeStartRva,
            image.codeSize, image.functions, image.functionCount, nullptr, 0);
        MethodInfo info{};
        Require(manager.CoffNativeCodeManager::FindMethodInfo(base + method.rva, &info), "method lookup");
        EHEnumState legacy{};
        void* start = nullptr;
        Require(manager.CoffNativeCodeManager::EHEnumInit(&info, &start, &legacy), "legacy init");
        registration25::Record record{&manager, base, image.bytes.size(),
            {image.codeStartRva, image.codeSize}, {0, 0}, image.functionTableRva, image.functionCount};
        MethodSymbol managedStart, managedEnd;
        Require(ReadMapAddress(argv[2], "?__managedcode_a@@YAPEAXXZ", nt->OptionalHeader.ImageBase, managedStart) &&
            ReadMapAddress(argv[2], "?__managedcode_z@@YAPEAXXZ", nt->OptionalHeader.ImageBase, managedEnd),
            "managed range symbols");
        record.Managed = {managedStart.rva, managedEnd.rva - managedStart.rva};
        Require(eh25::ValidateRoots(record), "managed EH envelopes");
        unsigned methodComparisons = 0;
        for (uint32_t index = 0; index < record.FunctionCount; ++index) {
            auto f = registration25::ReadFunction(record, index);
            if (f.Begin < record.Managed.Rva ||
                f.Begin - record.Managed.Rva >= record.Managed.Size) continue;
            registration25::Function root{};
            MethodInfo methodInfo{};
            Require(eh25::ResolveMethod(record, f.Begin, root), "bounded root lookup");
            Require(manager.CoffNativeCodeManager::FindMethodInfo(base + f.Begin, &methodInfo),
                "legacy root lookup");
            Require(manager.CoffNativeCodeManager::GetMethodStartAddress(&methodInfo) == base + root.Begin,
                "root lookup disagrees with genuine manager");
            ++methodComparisons;
        }
        std::cout << "METHOD_COMPARISONS count=" << methodComparisons << "\n";
        eh25::Cursor cursor{};
        Require(eh25::Initialize(record, {fn->BeginAddress, fn->EndAddress, fn->UnwindInfoAddress}, cursor)
            == eh25::Status::Ready, "bounded init");
        unsigned clauses = 0;
        EHClause old{};
        while (manager.CoffNativeCodeManager::EHEnumNext(&legacy, &old)) {
            eh25::Clause clause{};
            Require(eh25::Next(cursor, clause) == eh25::Status::Clause, "bounded clause");
            Require(clause.Kind == static_cast<unsigned>(old.m_clauseKind) &&
                clause.TryStart == old.m_tryStartOffset && clause.TryEnd == old.m_tryEndOffset &&
                base + clause.HandlerRva == old.m_handlerAddress &&
                base + clause.TypeRva == old.m_pTargetType, "clause disagrees with genuine manager");
            ++clauses;
        }
        eh25::Clause clause{};
        Require(clauses == 1 && eh25::Next(cursor, clause) == eh25::Status::End, "end of clauses");
        // Truncate the view immediately before the type RVA. No partial cursor/output.
        eh25::Cursor truncated{};
        Require(eh25::Initialize(record, {fn->BeginAddress, fn->EndAddress, fn->UnwindInfoAddress}, truncated)
            == eh25::Status::Ready, "reinitialize");
        auto probe = truncated;
        uint32_t value = 0;
        Require(eh25::ReadUnsigned(base, probe.Size, probe.Offset, value) &&
            eh25::ReadUnsigned(base, probe.Size, probe.Offset, value) &&
            eh25::ReadUnsigned(base, probe.Size, probe.Offset, value), "locate type");
        truncated.Size = probe.Offset + 3;
        const size_t previous = truncated.Offset;
        Require(eh25::Next(truncated, clause) == eh25::Status::Invalid &&
            truncated.Offset == previous && truncated.Remaining == 1, "truncation must preserve state");
        std::cout << "RESULT authentic_clauses=" << clauses << " comparisons=1 truncation=1 failed=0\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
}
