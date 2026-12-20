namespace guideXOS.Misc {
    internal static unsafe class ResolverSites {
        internal static bool TryTrap(IDT.IDTStackGeneric* stack, ulong rip) {
            if (stack == null || rip == 0) return false;
            Ring3Process process;
            if (!Ring3Process.TryGetCurrent(out process) || process.ManagedImage == null)
                return false;
            var descriptor = process.ManagedImage.Descriptor;
            if (descriptor == null || !ExperimentalResolverIdentity.Matches(
                    descriptor.Sha256, descriptor.Flags)) return false;
            ulong site = rip - 1;
            uint code = (uint)stack->rs.rcx;
            if (!ResolverSiteAddresses.Allows(site, code)) return false;
            if (stack->rs.rcx != code) process.ResolverSiteInvalid = true;
            // The compiled resolver retains the PAL return in R14 at these sites.
            if ((code == 4 || code == 5) &&
                stack->rs.r14 != ResolverSiteAddresses.FrequencyTarget ||
                (code == 9 || code == 10) && stack->rs.r14 != 0)
                process.ResolverSiteInvalid = true;
            ResolverSiteContract.Advance(ref process.ResolverSiteIndex,
                ref process.ResolverSiteInvalid, code);
            return true;
        }

        internal static void RecordFrequency(Ring3Process process) {
            if (process.ManagedImage == null || process.ResolverSiteIndex == 0) return;
            var descriptor = process.ManagedImage.Descriptor;
            if (descriptor != null && ExperimentalResolverIdentity.Matches(
                    descriptor.Sha256, descriptor.Flags))
                ResolverSiteContract.Advance(ref process.ResolverSiteIndex,
                    ref process.ResolverSiteInvalid, 0x51);
        }

        internal static bool Complete(Ring3Process process) {
            return process != null && !process.ResolverSiteInvalid &&
                process.ResolverSiteIndex == ResolverSiteContract.Count;
        }
    }
}
