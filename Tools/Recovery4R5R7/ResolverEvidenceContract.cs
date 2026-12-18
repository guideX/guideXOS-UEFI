// Shared by the experimental kernel and offline contract tests.
namespace guideXOS.Misc {
    internal static unsafe class ResolverEvidenceContract {
        internal static bool Matches(uint* log) {
            if (log == null || log[0] != 0x52543731U || log[1] != 13 ||
                log[2] != 0 || log[3] != 0) return false;
            for (int i = 0; i < 13; i++) {
                uint expected;
                switch (i) {
                    case 0: expected = 1; break;  // managed Main reached
                    case 1: expected = 2; break;  // positive resolver entry
                    case 2: expected = 3; break;  // PAL call boundary
                    case 3: expected = 4; break;  // PAL returned nonzero
                    case 4: expected = 5; break;  // method cell fixed
                    case 5: expected = 6; break;  // frequency verified
                    case 6: expected = 11; break; // repeated call verified
                    case 7: expected = 7; break;  // missing resolver entry
                    case 8: expected = 8; break;  // PAL call boundary
                    case 9: expected = 9; break;  // PAL returned null
                    case 10: expected = 10; break; // null handled by resolver
                    case 11: expected = 12; break; // expected exception caught
                    default: expected = 13; break; // error state verified
                }
                if (log[4 + i] != expected) return false;
            }
            return true;
        }
    }
}
