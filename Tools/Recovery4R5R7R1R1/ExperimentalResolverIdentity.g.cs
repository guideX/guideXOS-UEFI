// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {
    internal static unsafe class ExperimentalResolverIdentity {
        internal static bool Matches(byte[] hash, uint flags) {
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return Read(hash, 0) == 0x3BA6DF39U &&
                Read(hash, 4) == 0x24C745F7U &&
                Read(hash, 8) == 0x1AB7351EU &&
                Read(hash, 12) == 0xF893AE3AU &&
                Read(hash, 16) == 0x787DCB85U &&
                Read(hash, 20) == 0x249ED3E8U &&
                Read(hash, 24) == 0x485A6A7FU &&
                Read(hash, 28) == 0xB3FC8475U;
        }
        internal static bool MatchesDescriptor(byte[] bytes) {
            if (bytes == null || bytes.Length != 260) return false;
            byte[] expected = new byte[] { 0x82, 0x9A, 0x39, 0xDE, 0x06, 0x75, 0xD5, 0xF9, 0x16, 0xD9, 0xC3, 0xD1, 0x9A, 0x8F, 0x38, 0x77, 0x66, 0x1E, 0x5E, 0x10, 0x06, 0x2B, 0x1C, 0x63, 0x37, 0xF0, 0x21, 0x05, 0xC8, 0x0E, 0xA3, 0x90 };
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
