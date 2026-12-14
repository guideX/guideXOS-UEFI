using NativeProc = void*;

extern "C" __declspec(dllimport) void __stdcall ExitProcess(unsigned int exitCode);
extern "C" NativeProc PalGetProcAddress(void* module, const char* functionName);
extern "C" unsigned int GetLastError();
extern "C" void SetLastError(unsigned int error);

extern "C" int __cdecl main()
{
    NativeProc getLastError = PalGetProcAddress(nullptr, "GetLastError");
    if (getLastError == nullptr || getLastError != reinterpret_cast<NativeProc>(&GetLastError)) return 11;
    if (PalGetProcAddress(nullptr, "__guidexos_missing_symbol__") != nullptr) return 12;
    if (PalGetProcAddress(nullptr, nullptr) != nullptr) return 13;
    if (PalGetProcAddress(nullptr, "GetLastError") != getLastError) return 14;
    if (PalGetProcAddress(reinterpret_cast<void*>(1), "SetLastError") != reinterpret_cast<NativeProc>(&SetLastError)) return 15;
    return 0;
}

extern "C" void __cdecl mainCRTStartup()
{
    ExitProcess(static_cast<unsigned int>(main()));
}
