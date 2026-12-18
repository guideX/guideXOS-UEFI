using System;
using guideXOS.Misc;

internal static unsafe class Program {
    private static int Main() {
        uint[] good = { 0x52543731, 18, 0, 0, 1, 2, 3, 4, 5, 6, 11, 7, 8, 9, 10, 12, 7, 8, 9, 10, 12, 13 };
        int checks = 0;
        fixed (uint* p = good) {
            if (!ResolverEvidenceContract.Matches(p)) return 1;
            checks++;
            for (int i = 0; i < good.Length; i++) {
                uint saved = p[i];
                p[i] = saved ^ 0x80000000U;
                if (ResolverEvidenceContract.Matches(p)) return 2;
                p[i] = saved;
                checks++;
            }
            for (int i = 4; i < good.Length - 1; i++) {
                uint saved = p[i]; p[i] = p[i + 1]; p[i + 1] = saved;
                if (ResolverEvidenceContract.Matches(p)) return 3;
                saved = p[i]; p[i] = p[i + 1]; p[i + 1] = saved;
                checks++;
            }
            p[1] = 12;
            if (ResolverEvidenceContract.Matches(p)) return 4;
            checks++;
        }
        if (ResolverEvidenceContract.Matches(null)) return 5;
        Console.WriteLine($"Contract checks passed: {checks + 1}. Synthetic inputs only.");
        return 0;
    }
}
