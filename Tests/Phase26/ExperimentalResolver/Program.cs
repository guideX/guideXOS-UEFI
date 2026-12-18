using System;
using System.Runtime.InteropServices;

namespace guideXOS.ExperimentalResolver;

internal static unsafe class Program
{
    [DllImport("guidexos-resolver-test", EntryPoint = "QueryPerformanceFrequency", ExactSpelling = true)]
    private static extern ulong QueryPerformanceFrequency(out long frequency);

    [DllImport("guidexos-resolver-test", EntryPoint = "GuideXosResolverTestMissing", ExactSpelling = true)]
    private static extern void Missing();

    // The mapped runtime-state page reserves bytes 0x100..0x18f for this
    // separately built experiment. The kernel reads the bounded log at exit.
    private static void Observe(uint code)
    {
        uint* log = (uint*)0x0000401100010100UL;
        if (log[0] != 0x52543731U) return;
        uint count = log[1];
        if (count >= 32) { log[2] = 1; return; }
        log[4 + count] = code;
        log[1] = count + 1;
    }

    private static int Fail(int code)
    {
        Observe((uint)(100 + code));
        return code;
    }

    public static int Main()
    {
        uint* log = (uint*)0x0000401100010100UL;
        log[1] = 0;
        log[2] = 0;
        log[3] = 0;
        log[0] = 0x52543731U;
        // Managed Main is reached after NativeAOT runtime initialization.
        Observe(1);
        Marshal.SetLastPInvokeError(1234);
        if (QueryPerformanceFrequency(out long frequency) != 1 || frequency != 1_000_000_000L) return Fail(1);
        Observe(6);
        if (Marshal.GetLastPInvokeError() != 1234) return Fail(2);
        if (QueryPerformanceFrequency(out frequency) != 1 || frequency != 1_000_000_000L) return Fail(3);
        if (Marshal.GetLastPInvokeError() != 1234) return Fail(4);
        Observe(11);
        try { Missing(); return Fail(5); }
        catch (EntryPointNotFoundException)
        {
            Observe(12);
            try { Missing(); return Fail(5); }
            catch (EntryPointNotFoundException) { Observe(12); }
            if (Marshal.GetLastPInvokeError() != 1234) return Fail(6);
            Observe(13);
        }
        return 0;
    }
}
