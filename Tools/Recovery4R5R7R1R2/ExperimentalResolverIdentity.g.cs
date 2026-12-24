// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0x6F13BD5CU &&
                Read(hash, 4) == 0xDA3946ADU &&
                Read(hash, 8) == 0x5F2B48CAU &&
                Read(hash, 12) == 0xE5C69D1AU &&
                Read(hash, 16) == 0xD50CD4EDU &&
                Read(hash, 20) == 0xB63F3F86U &&
                Read(hash, 24) == 0x3450696BU &&
                Read(hash, 28) == 0x3D4052B3U;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0x65, 0x06, 0xE8, 0x65, 0xDF, 0xA3, 0x63, 0x09, 0x9B, 0x26, 0x99, 0x4C, 0x47, 0x94, 0xC0, 0x8E, 0x4D, 0xA0, 0x77, 0x32, 0x14, 0x2E, 0x83, 0x63, 0x21, 0x6A, 0xCD, 0x8F, 0x91, 0x22, 0x4C, 0xF9 };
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
