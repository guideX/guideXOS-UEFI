// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0x772BFD4DU &&
                Read(hash, 4) == 0x3B7A9D2DU &&
                Read(hash, 8) == 0xBE9C5CF5U &&
                Read(hash, 12) == 0xEEDCE99AU &&
                Read(hash, 16) == 0xCBE037C0U &&
                Read(hash, 20) == 0xD45A8260U &&
                Read(hash, 24) == 0x16AB41D0U &&
                Read(hash, 28) == 0x8E507F7FU;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0xAD, 0x74, 0xAA, 0x0E, 0x41, 0xE1, 0x74, 0x7B, 0x0A, 0xE0, 0x5B, 0x0A, 0xC4, 0x6D, 0x27, 0x11, 0x35, 0xF4, 0x25, 0xDC, 0xE3, 0x83, 0xDB, 0xF8, 0x8F, 0xD3, 0x67, 0xB6, 0x43, 0xB8, 0xA3, 0x36 };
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
