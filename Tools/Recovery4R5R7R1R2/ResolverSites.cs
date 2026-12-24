namespace guideXOS.Misc {
    internal static unsafe class ResolverSites {
        internal static bool Begin(Ring3Process process) {
            if (process == null) return false;
            bool identity = HasExactIdentity(process);
            return ResolverObservationContract.Begin(ref process.ResolverTrace,
                process.Handle.Value, identity);
        }

        internal static bool TryTrap(IDT.IDTStackGeneric* stack, ulong rip) {
            if (stack == null || rip == 0) return false;
            Ring3Process process;
            if (!Ring3Process.TryGetCurrent(out process) ||
                process.ManagedImage == null) return false;
            bool identity = HasExactIdentity(process);
            if (!identity) return false;

            ulong site = rip - 1;
            ulong rawCode = stack->rs.rcx;
            uint code = (uint)rawCode;
            bool knownSite = ResolverSiteAddresses.Allows(site, code);
            if (!knownSite) return false;

            bool resultRegistersValid = rawCode == code;
            if ((code == 4 || code == 5) &&
                stack->rs.r14 != ResolverSiteAddresses.FrequencyTarget)
                resultRegistersValid = false;
            if ((code == 9 || code == 10) && stack->rs.r14 != 0)
                resultRegistersValid = false;

            // The kernel records the observed trap in this process's own
            // kernel object. A rejected sequence remains invalid even though
            // the recognized trap is resumed so the workload can terminate
            // and produce a bounded failure report.
            ResolverObservationContract.RecordSite(
                ref process.ResolverTrace, process.Handle.Value, identity,
                knownSite, resultRegistersValid, code);
            return true;
        }

        internal static void RecordFrequency(Ring3Process process,
                                             ulong operation,
                                             ulong result) {
            if (process == null) return;
            ResolverObservationContract.RecordPalFrequency(
                ref process.ResolverTrace, process.Handle.Value,
                HasExactIdentity(process), operation, result);
        }

        internal static void RecordUnsupportedOperation(Ring3Process process,
                                                        ulong operation) {
            if (process == null) return;
            ResolverObservationContract.RecordUnsupportedOperation(
                ref process.ResolverTrace, process.Handle.Value,
                HasExactIdentity(process));
        }

        internal static bool Complete(Ring3Process process) {
            return process != null && ResolverObservationContract.Complete(
                process.ResolverTrace, process.Handle.Value,
                HasExactIdentity(process));
        }

        private static bool HasExactIdentity(Ring3Process process) {
            if (process == null || process.ManagedImage == null ||
                process.ManagedImage.Descriptor == null) return false;
            var descriptor = process.ManagedImage.Descriptor;
            return ExperimentalResolverIdentity.Matches(
                descriptor.Sha256, descriptor.Flags);
        }
    }
}
