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

        private static void RunExperimentalResolver() {
            Native.Cli();
            Marker("RESOLVER_EVIDENCE_BEGIN=1");
            Ring3Process process;
            string failure;
            if (!Ring3Process.TryCreateManagedEntry(0, out process, out failure) ||
                process == null) {
                Marker("RESOLVER_EVIDENCE_CREATE_FAILED=1");
                Native.Sti();
                return;
            }

            bool identity = process.ManagedImage != null &&
                ExperimentalResolverIdentity.Matches(
                    process.ManagedImage.Descriptor.Sha256,
                    process.ManagedImage.Descriptor.Flags);
            bool traceBound = identity && ResolverSites.Begin(process);
            bool scaffold = traceBound &&
                process.ManagedImage.ValidateRuntimeScaffold();
            bool started = scaffold && process.ManagedImage.TryEnterManagedEntry() &&
                process.StartManagedBootstrap();
            if (started) Native.Sti();
            int spins = 0;
            while (started && !process.IsTerminal && spins++ < 4000000)
                Native.Hlt();
            Native.Cli();

            bool completed = process.IsTerminal;
            bool trace = completed && ResolverSites.Complete(process);
            bool result = completed && process.BootstrapResultSucceeded &&
                (process.State == Ring3ProcessState.Exiting ||
                 process.State == Ring3ProcessState.Exited) &&
                process.ExitCode == 0 && process.BootstrapReturnCode == 0 &&
                process.Fault.Process.Value == 0;
            bool dispatched = process.SchedulerDispatches >= 1 &&
                process.SchedulerCr3Valid && process.SchedulerRsp0Valid;
            bool clean = (!started || completed) && process.Cleanup();
            bool stale = clean && process.State == Ring3ProcessState.Exited &&
                !process.TryResolveHandle(process.Handle);

            Marker(identity ? "RESOLVER_EVIDENCE_IDENTITY=1" :
                "RESOLVER_EVIDENCE_IDENTITY=0");
            Marker(traceBound ? "RESOLVER_TRACE_PROCESS_BOUND=1" :
                "RESOLVER_TRACE_PROCESS_BOUND=0");
            Marker(started && dispatched ? "RESOLVER_EVIDENCE_STARTED=1" :
                "RESOLVER_EVIDENCE_STARTED=0");
            Marker(trace ? "RESOLVER_TRACE_SEQUENCE_COMPLETE=1" :
                "RESOLVER_TRACE_SEQUENCE_COMPLETE=0");
            Marker(result ? "RESOLVER_EVIDENCE_EXIT=1" :
                "RESOLVER_EVIDENCE_EXIT=0");
            Marker(clean && stale ? "RESOLVER_EVIDENCE_CLEANUP=1" :
                "RESOLVER_EVIDENCE_CLEANUP=0");
            // Site traps can be reached by a direct user-mode jump. The
            // current architecture cannot attest resolver control-flow origin.
            Marker("RESOLVER_EVIDENCE_QUALIFIED=0");
            Marker("RESOLVER_EVIDENCE_COMPLETE=1");
            Native.Sti();
        }
    }
}
