using System;
using guideXOS.Misc;

internal static class Program {
    private static readonly uint[] Sequence = { 2, 3, 4, 5, 0x51, 0x51, 7, 8, 9, 10, 7, 8, 9, 10 };

    private static bool Accept(uint[] codes) {
        int index = 0;
        bool invalid = false;
        foreach (uint code in codes) ResolverSiteContract.Advance(ref index, ref invalid, code);
        return !invalid && index == ResolverSiteContract.Count;
    }

    private static int Main() {
        int checks = 0;
        if (!Accept(Sequence) || Accept(Array.Empty<uint>())) return 1;
        checks += 2;
        for (int i = 0; i < Sequence.Length; i++) {
            uint saved = Sequence[i];
            Sequence[i] = 99;
            if (Accept(Sequence)) return 2;
            Sequence[i] = saved;
            checks++;
            if (i + 1 < Sequence.Length && Sequence[i] != Sequence[i + 1]) {
                (Sequence[i], Sequence[i + 1]) = (Sequence[i + 1], Sequence[i]);
                if (Accept(Sequence)) return 3;
                (Sequence[i], Sequence[i + 1]) = (Sequence[i + 1], Sequence[i]);
                checks++;
            }
        }
        int index = 0;
        bool invalid = false;
        foreach (uint code in Sequence) ResolverSiteContract.Advance(ref index, ref invalid, code);
        ResolverSiteContract.Advance(ref index, ref invalid, 10);
        if (!invalid) return 4;
        checks++;
        if (ResolverSiteAddresses.Allows(0, 2) || ResolverSiteAddresses.Allows(ulong.MaxValue, 2))
            return 5;
        checks += 2;
        Console.WriteLine($"Site contract checks passed: {checks}. Synthetic inputs.");
        return 0;
    }
}
