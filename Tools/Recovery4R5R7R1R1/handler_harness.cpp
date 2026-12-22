// Hosted tests of the actual experimental shim. Only the PAL exit is replaced.
// No target image or kernel is executed.
extern "C" __declspec(dllimport) void __stdcall ExitProcess(unsigned long);
extern "C" __declspec(dllimport) wchar_t* __stdcall GetCommandLineW();
extern "C" unsigned __int64 __security_cookie;
extern "C" void __security_check_cookie(unsigned __int64);
extern "C" void __report_rangecheckfailure();
extern "C" void __GSHandlerCheck(...);
extern "C" int ExperimentalEntry(int, wchar_t*[]);

static bool return_from_pal;
// Any other PAL call indicates an unexpected dependency in this test.
extern "C" void* guidexos_pal_vm_reserve(unsigned __int64, unsigned __int64) { ExitProcess(0xee01); return nullptr; }
extern "C" int guidexos_pal_vm_commit(void*, unsigned __int64, unsigned int) { ExitProcess(0xee02); return -1; }
extern "C" int guidexos_pal_vm_protect(void*, unsigned __int64, unsigned int) { ExitProcess(0xee03); return -1; }
extern "C" int guidexos_pal_vm_release(void*, unsigned __int64) { ExitProcess(0xee04); return -1; }
extern "C" unsigned __int64 guidexos_pal_thread_id() { ExitProcess(0xee05); return 0; }
extern "C" int guidexos_pal_thread_stack_bounds(void**, void**) { ExitProcess(0xee06); return -1; }
extern "C" unsigned __int64 guidexos_pal_monotonic_ticks() { ExitProcess(0xee07); return 0; }
extern "C" unsigned __int64 guidexos_pal_monotonic_frequency() { ExitProcess(0xee08); return 0; }
extern "C" unsigned __int64 guidexos_pal_system_time_ns() { ExitProcess(0xee09); return 0; }
extern "C" int guidexos_pal_random_bytes(void*, unsigned __int64) { ExitProcess(0xee0a); return -1; }
extern "C" void* guidexos_pal_memcpy(void*, const void*, unsigned __int64) { ExitProcess(0xee0b); return nullptr; }
extern "C" void* guidexos_pal_memmove(void*, const void*, unsigned __int64) { ExitProcess(0xee0c); return nullptr; }
extern "C" void* guidexos_pal_memset(void*, unsigned char, unsigned __int64) { ExitProcess(0xee0d); return nullptr; }
extern "C" int guidexos_pal_memcmp(const void*, const void*, unsigned __int64) { ExitProcess(0xee0e); return -1; }
extern "C" void guidexos_pal_fail_fast(unsigned int reason, void*)
{
    if (!return_from_pal) ExitProcess(reason);
}

extern "C" int wmain(int, wchar_t*[])
{
    if (!__security_cookie) return 1;
    __security_check_cookie(__security_cookie);
    return 0;
}

extern "C" void HarnessEntry()
{
    wchar_t* mode = GetCommandLineW();
    while (*mode) ++mode;
    if (mode == GetCommandLineW()) ExitProcess(2);
    --mode;
    __security_cookie = 0x123456789abcdef1ULL;
    switch (*mode)
    {
    case 'v': __security_check_cookie(__security_cookie); break;
    case 'i': __security_check_cookie(__security_cookie ^ 1); break;
    case 'z': __security_cookie = 0; __security_check_cookie(0); break;
    case 'r': __report_rangecheckfailure(); break;
    case 'g': __GSHandlerCheck(nullptr, nullptr, nullptr, nullptr); break;
    case 'e': ExitProcess(ExperimentalEntry(0, nullptr)); break;
    case 's': return_from_pal = true; __report_rangecheckfailure(); break;
    default: ExitProcess(2);
    }
    ExitProcess(0);
}
