// Experimental only. Resolver observations require instrumented runtime evidence.
using guideXOS.OS;
using guideXOS.GUI;
using Internal.Runtime.CompilerServices;
using System;

namespace guideXOS.Misc {
    internal static unsafe partial class Ring3Proof {
        private static bool _experimentalResolverScheduled;

        internal static void ScheduleExperimentalResolver() {
            if (_experimentalResolverScheduled) return;
            _experimentalResolverScheduled = true;
            Marker("EXPERIMENTAL_RESOLVER_SCHEDULED=1");
            new Thread(&RunExperimentalResolver, 131072).Start(0);
        }

        private static void RunExperimentalResolver() {
            Native.Cli();
            Marker("EXPERIMENTAL_RESOLVER_BEGIN=1");
            Ring3Process process;
            string failure;
            if (!Ring3Process.TryCreateManagedEntry(0, out process, out failure) ||
                process == null) {
                Marker("EXPERIMENTAL_RESOLVER_CREATE_FAILED=1");
                Native.Sti();
                return;
            }
            bool identity = process.ManagedImage != null &&
                ExperimentalResolverIdentity.Matches(process.ManagedImage.Descriptor.Sha256,
                    process.ManagedImage.Descriptor.Flags);
            bool scaffold = identity && process.ManagedImage.ValidateRuntimeScaffold();
            bool authorized = scaffold && process.ManagedImage.TryEnterManagedEntry();
            bool started = authorized && process.StartManagedBootstrap();
            if (started) Native.Sti();
            int spins = 0;
            while (started && !process.IsTerminal && spins++ < 4000000) Native.Hlt();
            bool completed = process.IsTerminal;
            bool result = completed && process.BootstrapResultSucceeded;
            bool exited = completed && process.State == Ring3ProcessState.Exited &&
                process.ExitCode == 0 && process.BootstrapReturnCode == 0;
            bool dispatched = process.SchedulerDispatches >= 1 &&
                process.SchedulerCr3Valid && process.SchedulerRsp0Valid;
            bool clean = process.Cleanup();
            bool stale = !process.TryResolveHandle(process.Handle);
            Marker(identity ? "EXPERIMENTAL_RESOLVER_IDENTITY=1" :
                "EXPERIMENTAL_RESOLVER_IDENTITY=0");
            Marker(started ? "EXPERIMENTAL_RESOLVER_STARTED=1" :
                "EXPERIMENTAL_RESOLVER_STARTED=0");
            Marker(result && exited ? "EXPERIMENTAL_RESOLVER_RETURN_ZERO=1" :
                "EXPERIMENTAL_RESOLVER_RETURN_ZERO=0");
            Marker(clean && stale ? "EXPERIMENTAL_RESOLVER_CLEANUP=1" :
                "EXPERIMENTAL_RESOLVER_CLEANUP=0");
            // The retained V2 runtime does not emit authenticated resolver/PAL
            // observations. A zero exit cannot satisfy the resolver contract.
            Marker("EXPERIMENTAL_RESOLVER_EVIDENCE_AVAILABLE=0");
            Marker("EXPERIMENTAL_RESOLVER_QUALIFIED=0");
            if (!started || !completed || !dispatched) Marker("EXPERIMENTAL_RESOLVER_LIFECYCLE_FAILED=1");
            Native.Sti();
        }
    }
}
