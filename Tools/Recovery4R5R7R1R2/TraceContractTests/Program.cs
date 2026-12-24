using System.Reflection;
using guideXOS.Misc;

static class Program {
    private const ulong Owner = 0x0000001200000001UL;
    private const ulong OtherOwner = 0x0000001300000001UL;
    private const bool Identity = true;
    private static int _checks;

    private static void Check(string name, bool passed) {
        _checks++;
        if (!passed) throw new InvalidOperationException(name);
    }

    private static ResolverTraceState Begin() {
        ResolverTraceState state = default;
        Check("begin binds exact owner and image",
            ResolverObservationContract.Begin(ref state, Owner, Identity) &&
            state.Bound && state.OwnerHandle == Owner);
        return state;
    }

    private static bool Site(ref ResolverTraceState state, uint code,
                             ulong owner = Owner, bool identity = Identity,
                             bool addressAllowed = true,
                             bool registersValid = true) {
        return ResolverObservationContract.RecordSite(ref state, owner,
            identity, addressAllowed, registersValid, code);
    }

    private static bool Pal(ref ResolverTraceState state,
                            ulong owner = Owner, bool identity = Identity,
                            ulong operation = ResolverObservationContract.MonotonicFrequencyService,
                            ulong result = ResolverObservationContract.MonotonicFrequencyResult) {
        return ResolverObservationContract.RecordPalFrequency(ref state,
            owner, identity, operation, result);
    }

    private static ResolverTraceState CompleteTrace() {
        ResolverTraceState state = Begin();
        Site(ref state, 2); Site(ref state, 3); Site(ref state, 4); Site(ref state, 5);
        Pal(ref state); Pal(ref state);
        Site(ref state, 7); Site(ref state, 8); Site(ref state, 9); Site(ref state, 10);
        Site(ref state, 7); Site(ref state, 8); Site(ref state, 9); Site(ref state, 10);
        return state;
    }

    public static int Main() {
        ResolverTraceState good = CompleteTrace();
        Check("valid bounded sequence completes",
            ResolverObservationContract.Complete(good, Owner, Identity));

        ResolverTraceState bad = Begin();
        Check("forged entry marker outside pinned code site is rejected",
            !Site(ref bad, 2, addressAllowed: false) && bad.Invalid);

        bad = Begin();
        Site(ref bad, 2); Site(ref bad, 3);
        Check("forged resolver return with invalid result register is rejected",
            !Site(ref bad, 4, registersValid: false) && bad.Invalid);

        bad = Begin();
        Check("event from a different process is rejected",
            !Site(ref bad, 2, owner: OtherOwner) && bad.Invalid);

        bad = default;
        Check("wrong executable identity cannot bind trace",
            !ResolverObservationContract.Begin(ref bad, Owner, false) && bad.Invalid);

        bad = Begin();
        Check("wrong runtime identity cannot append an event",
            !Site(ref bad, 2, identity: false) && bad.Invalid);

        bad = Begin();
        Site(ref bad, 2);
        Check("duplicate event is rejected by sequence", !Site(ref bad, 2) && bad.Invalid);

        bad = Begin();
        Check("out-of-order event is rejected", !Site(ref bad, 3) && bad.Invalid);

        bad = Begin();
        Site(ref bad, 2); Site(ref bad, 3); Site(ref bad, 4); Site(ref bad, 5);
        Check("missing kernel PAL response is rejected", !Site(ref bad, 7) && bad.Invalid);

        bad = Begin();
        Site(ref bad, 2); Site(ref bad, 3); Site(ref bad, 4); Site(ref bad, 5);
        Check("forged PAL return from a different service is rejected",
            !Pal(ref bad, operation: 0x71) && bad.Invalid);

        bad = Begin();
        Site(ref bad, 2); Site(ref bad, 3); Site(ref bad, 4); Site(ref bad, 5);
        Check("forged PAL return value is rejected",
            !Pal(ref bad, result: 0) && bad.Invalid);

        bad = Begin();
        Site(ref bad, 2); Site(ref bad, 3); Site(ref bad, 4);
        Check("missing resolver result is rejected", !Pal(ref bad) && bad.Invalid);

        Check("exit zero without trace cannot qualify",
            !ResolverObservationContract.CanQualify(false, true));

        bad = CompleteTrace();
        Check("event beyond fixed capacity marks overflow",
            !Site(ref bad, 10) && bad.Overflow && bad.Invalid);

        Check("trace state has no public writable fields or user buffer",
            typeof(ResolverTraceState).GetFields(BindingFlags.Public |
                BindingFlags.Instance).Length == 0 &&
            typeof(ResolverTraceState).GetFields(BindingFlags.NonPublic |
                BindingFlags.Instance).All(f => !f.FieldType.IsArray &&
                    !f.FieldType.IsPointer));

        bad = CompleteTrace();
        ResolverObservationContract.Clear(ref bad);
        Check("stale prior-process state is cleared and rejected",
            !Site(ref bad, 2) && !bad.Bound);

        Check("unexpected termination cannot pass lifecycle gate",
            !ResolverObservationContract.LifecycleSucceeded(false, 0, true) &&
            !ResolverObservationContract.LifecycleSucceeded(true, 0, false));

        Check("historical Phase 26 diagnostic is not the experimental mode",
            !ResolverObservationContract.IsExperimentalDiagnostic("Ring3Phase26") &&
            ResolverObservationContract.IsExperimentalDiagnostic(
                "ExperimentalResolverEvidenceR1R2"));

        bad = Begin();
        Check("unsupported service poisons the experiment trace", Site(ref bad, 2));
        ResolverObservationContract.RecordUnsupportedOperation(ref bad, Owner, Identity);
        Check("unsupported service cannot be hidden by exit zero",
            !ResolverObservationContract.Complete(bad, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        // A same-site direct jump can reproduce the trap sequence. Preserve the
        // honest boundary: the sequence is observable, but never attests origin.
        Check("same-site trap sequence remains unqualified",
            ResolverObservationContract.Complete(good, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        // These separate names document concrete callers that produce the same
        // kernel-visible inputs. The contract intentionally cannot distinguish
        // them; the qualification gate must reject all of them.
        ResolverTraceState spoof = CompleteTrace();
        Check("direct jumps to each diagnostic trap site cannot qualify",
            ResolverObservationContract.Complete(spoof, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        spoof = CompleteTrace();
        Check("direct PAL frequency calls without PalGetProcAddress cannot qualify",
            ResolverObservationContract.Complete(spoof, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        spoof = CompleteTrace();
        Check("caller-emitted event sequence without resolver completion cannot qualify",
            ResolverObservationContract.Complete(spoof, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        spoof = CompleteTrace();
        Check("matching caller-supplied result registers cannot qualify",
            ResolverObservationContract.Complete(spoof, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        spoof = CompleteTrace();
        Check("valid executable identity with resolver path bypass cannot qualify",
            ResolverObservationContract.Complete(spoof, Owner, Identity) &&
            !ResolverObservationContract.CanQualify(true, true));

        Check("trace state binds a process but has no thread identity",
            typeof(ResolverTraceState).GetFields(BindingFlags.NonPublic |
                BindingFlags.Instance).All(f =>
                    !f.Name.Contains("Thread", StringComparison.OrdinalIgnoreCase)));

        Console.WriteLine($"resolver observation contract: {_checks}/{_checks} checks passed");
        return 0;
    }
}
