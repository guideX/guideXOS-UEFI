// Experimental only. Generated from admission.json; no production approval.
namespace guideXOS.Misc {
    internal static class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0xD3C6181DU &&
                Read(hash, 4) == 0x35F9643DU &&
                Read(hash, 8) == 0x0DAC698DU &&
                Read(hash, 12) == 0xC59B26D4U &&
                Read(hash, 16) == 0x19A2FDA3U &&
                Read(hash, 20) == 0xEEFCA7D5U &&
                Read(hash, 24) == 0x7DF581C7U &&
                Read(hash, 28) == 0x19E8329DU;
        }
        private static uint Read(byte[] b, int i) {
            return (uint)b[i] | ((uint)b[i+1] << 8) | ((uint)b[i+2] << 16) | ((uint)b[i+3] << 24);
        }
    }
}
