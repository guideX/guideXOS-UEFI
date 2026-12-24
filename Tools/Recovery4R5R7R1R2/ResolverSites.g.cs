// Generated from finalized R1R2 experimental image.
namespace guideXOS.Misc {
    internal static class ResolverSiteAddresses {
        internal const ulong FrequencyTarget = 0x401000001778UL;
        internal static bool Allows(ulong site, uint code) {
            if (site == 0x401000060FF0UL) return code == 2U || code == 7U;
            if (site == 0x401000061005UL) return code == 3U || code == 8U;
            if (site == 0x401000061040UL) return code == 4U || code == 9U;
            if (site == 0x401000061061UL) return code == 5U;
            if (site == 0x401000061086UL) return code == 10U;
            return false;
        }
    }
}
