// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0x99F0DCB1U &&
                Read(hash, 4) == 0x2C9A8150U &&
                Read(hash, 8) == 0xE458917DU &&
                Read(hash, 12) == 0xDB47F196U &&
                Read(hash, 16) == 0x98DFD097U &&
                Read(hash, 20) == 0x4B056B37U &&
                Read(hash, 24) == 0xA959A981U &&
                Read(hash, 28) == 0x8AA97F48U;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0x0B, 0x4E, 0x65, 0x98, 0x9F, 0x7D, 0xFC, 0xC9, 0xFF, 0x67, 0x42, 0xBA, 0x7E, 0x4C, 0x8B, 0xC4, 0x17, 0xBB, 0x84, 0x52, 0x2E, 0xDD, 0x6B, 0x01, 0xEB, 0x4C, 0xC9, 0x0F, 0xB7, 0xD1, 0x0D, 0x4A };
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
