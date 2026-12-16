using System;
using System.Runtime.InteropServices;

namespace guideXOS.TargetRuntimeResolver;

// Exit 0 means every check passed. Each nonzero value identifies a failed check.
internal static class Program
{
    [DllImport("guidexos-resolver-test", EntryPoint = "QueryPerformanceFrequency", ExactSpelling = true)]
    private static extern ulong QueryPerformanceFrequency(out long frequency);

    [DllImport("guidexos-resolver-test", EntryPoint = "GuideXosResolverTestMissing", ExactSpelling = true)]
    private static extern void Missing();

    public static int Main()
    {
        Marshal.SetLastPInvokeError(1234);
        if (QueryPerformanceFrequency(out long frequency) != 1 ||
            frequency != 1_000_000_000L) return 1;
        if (Marshal.GetLastPInvokeError() != 1234) return 2;
        if (QueryPerformanceFrequency(out frequency) != 1 ||
            frequency != 1_000_000_000L) return 3;
        if (Marshal.GetLastPInvokeError() != 1234) return 4;
        try
        {
            Missing();
            return 5;
        }
        catch (EntryPointNotFoundException)
        {
            if (Marshal.GetLastPInvokeError() != 1234) return 6;
        }
        return 0;
    }
}
