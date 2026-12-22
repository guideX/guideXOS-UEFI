// Windows-hosted SEH test for the exact MSVC GS object in the private pack.
#include <windows.h>
#include <intrin.h>

__declspec(noinline) void Touch(volatile unsigned char* buffer)
{
    buffer[0] = 7;
}

__declspec(noinline) void CorruptSlot(volatile unsigned char* buffer)
{
    volatile unsigned __int64* slot = (volatile unsigned __int64*)(buffer + 128);
    *slot ^= 1;
}

__declspec(noinline) void Trigger(bool corrupt)
{
    volatile unsigned char buffer[128];
    Touch(buffer);
    if (corrupt)
    {
        // The runner verifies the compiler's cookie position before execution.
        CorruptSlot(buffer);
    }
    RaiseException(0xe0424242, 0, 0, nullptr);
    if (buffer[0] != 7) ExitProcess(3);
}

int main(int argc, char** argv)
{
    bool corrupt = argc > 1 && argv[1][0] == 'c';
    __try { Trigger(corrupt); }
    __except (GetExceptionCode() == 0xe0424242 ? EXCEPTION_EXECUTE_HANDLER : EXCEPTION_CONTINUE_SEARCH)
    { return 0; }
    return 4;
}
