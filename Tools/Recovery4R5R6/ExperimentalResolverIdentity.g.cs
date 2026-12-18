// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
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
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0xCC, 0x8A, 0xC3, 0x94, 0xCA, 0x44, 0x03, 0xC4, 0xAE, 0x6B, 0x86, 0xCC, 0x5C, 0x85, 0x2D, 0x64, 0x87, 0x57, 0xAA, 0x45, 0x47, 0x98, 0x04, 0x2E, 0xBC, 0x51, 0x1C, 0x76, 0xFC, 0x53, 0x84, 0xCD };
            byte* actual = stackalloc byte[32];
            fixed (byte* data = bytes) SHA256.Compute(data, bytes.Length, actual);
            for (int i = 0; i < 32; i++) if (actual[i] != expected[i]) return false;
            return true;
        }
        private static uint Read(byte[] b, int i) {
            return (uint)b[i] | ((uint)b[i+1] << 8) | ((uint)b[i+2] << 16) | ((uint)b[i+3] << 24);
        }
    }
}
