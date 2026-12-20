namespace guideXOS.Misc {
    // Only the kernel calls this contract. 0x51 denotes the frequency service.
    internal static class ResolverSiteContract {
        internal const int Count = 14;

        internal static void Advance(ref int index, ref bool invalid, uint code) {
            if (invalid) return;
            uint expected;
            switch (index) {
                case 0: expected = 2; break;
                case 1: expected = 3; break;
                case 2: expected = 4; break;
                case 3: expected = 5; break;
                case 4: case 5: expected = 0x51; break;
                case 6: case 10: expected = 7; break;
                case 7: case 11: expected = 8; break;
                case 8: case 12: expected = 9; break;
                case 9: case 13: expected = 10; break;
                default: invalid = true; return;
            }
            if (code != expected) { invalid = true; return; }
            index++;
        }
    }
}
