namespace guideXOS.Misc {
    // This state is embedded in a kernel-owned Ring3Process object. It is not
    // a user-mapped event buffer and exposes no user-callable submission API.
    internal struct ResolverTraceState {
        internal ulong OwnerHandle;
        internal uint Sequence;
        internal uint PalFrequencyCalls;
        internal bool Bound;
        internal bool Invalid;
        internal bool Overflow;
    }

    internal static class ResolverObservationContract {
        internal const uint EventCount = 14;
        internal const ulong MonotonicFrequencyService = 0x51UL;
        internal const ulong MonotonicFrequencyResult = 1000000000UL;

        internal static bool Begin(ref ResolverTraceState state,
                                   ulong processHandle,
                                   bool exactExecutableIdentity) {
            Clear(ref state);
            if (processHandle == 0 || !exactExecutableIdentity) {
                state.Invalid = true;
                return false;
            }
            state.OwnerHandle = processHandle;
            state.Bound = true;
            return true;
        }

        internal static bool RecordSite(ref ResolverTraceState state,
                                        ulong processHandle,
                                        bool exactExecutableIdentity,
                                        bool expectedReadOnlyCodeSite,
                                        bool resultRegistersValid,
                                        uint code) {
            if (!CanRecord(ref state, processHandle,
                           exactExecutableIdentity)) return false;
            if (!expectedReadOnlyCodeSite || !resultRegistersValid ||
                !ExpectedSiteCode(state.Sequence, code)) {
                state.Invalid = true;
                return false;
            }
            return Advance(ref state);
        }

        internal static bool RecordPalFrequency(ref ResolverTraceState state,
                                                ulong processHandle,
                                                bool exactExecutableIdentity,
                                                ulong service,
                                                ulong result) {
            if (!CanRecord(ref state, processHandle,
                           exactExecutableIdentity)) return false;
            if ((state.Sequence != 4 && state.Sequence != 5) ||
                service != MonotonicFrequencyService ||
                result != MonotonicFrequencyResult) {
                state.Invalid = true;
                return false;
            }
            state.PalFrequencyCalls++;
            return Advance(ref state);
        }

        internal static void RecordUnsupportedOperation(
            ref ResolverTraceState state, ulong processHandle,
            bool exactExecutableIdentity) {
            if (state.Bound && state.OwnerHandle == processHandle &&
                exactExecutableIdentity) state.Invalid = true;
        }

        internal static bool Complete(ResolverTraceState state,
                                      ulong processHandle,
                                      bool exactExecutableIdentity) {
            return state.Bound && !state.Invalid && !state.Overflow &&
                state.OwnerHandle == processHandle &&
                exactExecutableIdentity && state.Sequence == EventCount &&
                state.PalFrequencyCalls == 2;
        }

        // Resolver-origin control flow is not independently attested by the
        // current architecture. A complete observation can never authorize a
        // qualified result on its own.
        internal static bool CanQualify(bool completeTrace, bool exitZero) {
            return false;
        }

        internal static bool LifecycleSucceeded(bool processTerminal,
                                                int exitCode,
                                                bool faultFree) {
            return processTerminal && exitCode == 0 && faultFree;
        }

        internal static bool IsExperimentalDiagnostic(string mode) {
            return mode == "ExperimentalResolverEvidenceR1R2";
        }

        internal static void Clear(ref ResolverTraceState state) {
            state = default(ResolverTraceState);
        }

        private static bool CanRecord(ref ResolverTraceState state,
                                      ulong processHandle,
                                      bool exactExecutableIdentity) {
            if (!state.Bound || state.Invalid ||
                state.OwnerHandle != processHandle ||
                !exactExecutableIdentity) {
                if (state.Bound) state.Invalid = true;
                return false;
            }
            if (state.Sequence >= EventCount) {
                state.Overflow = true;
                state.Invalid = true;
                return false;
            }
            return true;
        }

        private static bool Advance(ref ResolverTraceState state) {
            if (state.Sequence >= EventCount) {
                state.Overflow = true;
                state.Invalid = true;
                return false;
            }
            state.Sequence++;
            return true;
        }

        private static bool ExpectedSiteCode(uint sequence, uint code) {
            switch (sequence) {
                case 0: return code == 2;
                case 1: return code == 3;
                case 2: return code == 4;
                case 3: return code == 5;
                case 6: case 10: return code == 7;
                case 7: case 11: return code == 8;
                case 8: case 12: return code == 9;
                case 9: case 13: return code == 10;
                default: return false;
            }
        }
    }
}
