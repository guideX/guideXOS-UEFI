using guideXOS.OS;
using guideXOS.GUI;
using Internal.Runtime.CompilerServices;

namespace guideXOS.Misc {
    internal static unsafe partial class Ring3Proof {
        private static bool _experimentalResolverScheduled;

        internal static void ScheduleExperimentalResolver() {
            if (_experimentalResolverScheduled) return;
            _experimentalResolverScheduled = true;
            new Thread(&RunExperimentalResolver, 131072).Start(0);
        }

        private static void EmitObservations(uint* log) {
            if (log == null || log[0] != 0x52543731U) return;
            uint count = log[1];
            if (count > 32) { Marker("RESOLVER_REPORTED_INVALID=1"); return; }
            for (uint i = 0; i < count; i++) {
                switch (log[4 + i]) {
                    case 1: Marker("RESOLVER_REPORTED_MANAGED_MAIN=1"); break;
                    case 2: Marker("RESOLVER_REPORTED_POSITIVE_ENTRY=1"); break;
                    case 3: Marker("RESOLVER_REPORTED_POSITIVE_PAL_CALL=1"); break;
                    case 4: Marker("RESOLVER_REPORTED_POSITIVE_PAL_RETURN=1"); break;
                    case 5: Marker("RESOLVER_REPORTED_POSITIVE_RESOLVED=1"); break;
                    case 6: Marker("RESOLVER_REPORTED_FREQUENCY_PASS=1"); break;
                    case 7: Marker("RESOLVER_REPORTED_MISSING_ENTRY=1"); break;
                    case 8: Marker("RESOLVER_REPORTED_MISSING_PAL_CALL=1"); break;
                    case 9: Marker("RESOLVER_REPORTED_MISSING_PAL_NULL=1"); break;
                    case 10: Marker("RESOLVER_REPORTED_MISSING_HANDLED=1"); break;
                    case 11: Marker("RESOLVER_REPORTED_REPEAT_PASS=1"); break;
                    case 12: Marker("RESOLVER_REPORTED_EXCEPTION_PASS=1"); break;
                    case 13: Marker("RESOLVER_REPORTED_ERROR_RESTORE_PASS=1"); break;
                    case 101: Marker("RESOLVER_REPORTED_FREQUENCY_FAIL=1"); break;
                    case 102: Marker("RESOLVER_REPORTED_ERROR_STATE_FAIL=1"); break;
                    case 103: Marker("RESOLVER_REPORTED_REPEAT_FAIL=1"); break;
                    case 104: Marker("RESOLVER_REPORTED_REPEAT_ERROR_STATE_FAIL=1"); break;
                    case 105: Marker("RESOLVER_REPORTED_MISSING_UNEXPECTED_SUCCESS=1"); break;
                    case 106: Marker("RESOLVER_REPORTED_MISSING_ERROR_STATE_FAIL=1"); break;
                    default: Marker("RESOLVER_REPORTED_FAILED_OR_UNKNOWN=1"); break;
                }
            }
            if (log[2] != 0) Marker("RESOLVER_REPORTED_OVERFLOW=1");
        }

        private static void RunExperimentalResolver() {
            Native.Cli();
            Marker("RESOLVER_EVIDENCE_BEGIN=1");
            Ring3Process process;
            string failure;
            if (!Ring3Process.TryCreateManagedEntry(0, out process, out failure) || process == null) {
                Marker("RESOLVER_EVIDENCE_CREATE_FAILED=1");
                Native.Sti();
                return;
            }
            bool identity = process.ManagedImage != null &&
                ExperimentalResolverIdentity.Matches(process.ManagedImage.Descriptor.Sha256,
                    process.ManagedImage.Descriptor.Flags);
            bool scaffold = identity && process.ManagedImage.ValidateRuntimeScaffold();
            bool started = scaffold && process.ManagedImage.TryEnterManagedEntry() &&
                process.StartManagedBootstrap();
            if (started) Native.Sti();
            int spins = 0;
            while (started && !process.IsTerminal && spins++ < 4000000) Native.Hlt();
            Native.Cli();
            bool completed = process.IsTerminal;
            bool result = completed && process.BootstrapResultSucceeded &&
                (process.State == Ring3ProcessState.Exiting || process.State == Ring3ProcessState.Exited) && process.ExitCode == 0 &&
                process.BootstrapReturnCode == 0 && process.Fault.Process.Value == 0;
            bool dispatched = process.SchedulerDispatches >= 1 &&
                process.SchedulerCr3Valid && process.SchedulerRsp0Valid;
            ulong physical = process.ManagedImage == null ? 0 : process.ManagedImage.RuntimePhysical;
            if (physical != 0) EmitObservations((uint*)(physical + 0x100));
            bool events = completed && physical != 0 &&
                ResolverEvidenceContract.Matches((uint*)(physical + 0x100));
            // A live process cannot be freed safely on timeout. Preserve it for
            // the owner to stop the isolated guest and retain fault evidence.
            bool clean = (!started || completed) && process.Cleanup();
            bool stale = clean && process.State == Ring3ProcessState.Exited && !process.TryResolveHandle(process.Handle);
            Marker(identity ? "RESOLVER_EVIDENCE_IDENTITY=1" : "RESOLVER_EVIDENCE_IDENTITY=0");
            Marker(started && dispatched ? "RESOLVER_EVIDENCE_STARTED=1" : "RESOLVER_EVIDENCE_STARTED=0");
            Marker(events ? "RESOLVER_REPORTED_SEQUENCE_MATCH=1" : "RESOLVER_REPORTED_SEQUENCE_MATCH=0");
            // The user-writable log cannot establish trusted resolver execution.
            Marker("RESOLVER_EVIDENCE_EVENTS=0");
            Marker(result ? "RESOLVER_EVIDENCE_EXIT=1" : "RESOLVER_EVIDENCE_EXIT=0");
            Marker(clean && stale ? "RESOLVER_EVIDENCE_CLEANUP=1" : "RESOLVER_EVIDENCE_CLEANUP=0");
            // Do not qualify until a separately reviewed trusted observation boundary exists.
            Marker("RESOLVER_EVIDENCE_QUALIFIED=0");
            Marker("RESOLVER_EVIDENCE_COMPLETE=1");
            Native.Sti();
        }
    }
}
