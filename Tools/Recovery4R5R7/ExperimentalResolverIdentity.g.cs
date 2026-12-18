// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0xF9555939U &&
                Read(hash, 4) == 0x9AC019C6U &&
                Read(hash, 8) == 0x172878D7U &&
                Read(hash, 12) == 0xA60DEAC2U &&
                Read(hash, 16) == 0x0E750B49U &&
                Read(hash, 20) == 0xB1AC5912U &&
                Read(hash, 24) == 0x54CA9FB7U &&
                Read(hash, 28) == 0x39F10951U;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0xB9, 0xD2, 0x2D, 0x28, 0xC0, 0xF1, 0x24, 0x23, 0xD9, 0xE2, 0x3A, 0xCC, 0xD6, 0x7D, 0x16, 0x1A, 0xFA, 0xA6, 0x44, 0xEF, 0x0F, 0x41, 0x07, 0xB1, 0xD3, 0xE8, 0x24, 0xEE, 0x90, 0x88, 0x66, 0x4B };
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
