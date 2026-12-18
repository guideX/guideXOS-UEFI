// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0xA7FE97F6U &&
                Read(hash, 4) == 0x503909E7U &&
                Read(hash, 8) == 0x2FF188F0U &&
                Read(hash, 12) == 0xE27B6595U &&
                Read(hash, 16) == 0x27E823C4U &&
                Read(hash, 20) == 0xE9E62C37U &&
                Read(hash, 24) == 0xD6707789U &&
                Read(hash, 28) == 0xE730D387U;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0x82, 0x93, 0x24, 0x7F, 0x1A, 0x7A, 0xAA, 0x9F, 0x73, 0x3D, 0x98, 0x39, 0xCF, 0x7B, 0xDA, 0x81, 0xA4, 0x17, 0x1C, 0x57, 0xD1, 0xA7, 0x55, 0x37, 0x2A, 0x12, 0x72, 0xDF, 0x30, 0x0B, 0x15, 0x95 };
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
