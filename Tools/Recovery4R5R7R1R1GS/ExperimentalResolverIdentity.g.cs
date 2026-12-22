// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0x7BA1CDB1U &&
                Read(hash, 4) == 0xBB83B3F8U &&
                Read(hash, 8) == 0x372B3420U &&
                Read(hash, 12) == 0x628D7F09U &&
                Read(hash, 16) == 0x96ECD8DAU &&
                Read(hash, 20) == 0xA52E2184U &&
                Read(hash, 24) == 0xCFE9E946U &&
                Read(hash, 28) == 0x8FE15B34U;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0x0D, 0xFF, 0x7D, 0x53, 0x9A, 0x3C, 0xED, 0x0D, 0x02, 0x5E, 0xE2, 0xB7, 0xC2, 0xA8, 0x0D, 0x79, 0xA1, 0x4F, 0x13, 0x32, 0x92, 0x9C, 0x35, 0x3D, 0xD8, 0x10, 0xF6, 0x2D, 0x3C, 0x45, 0x1C, 0x0E };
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
