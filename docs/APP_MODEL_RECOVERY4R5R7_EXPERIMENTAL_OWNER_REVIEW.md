# RECOVERY4R5R7 experimental owner review

**Decision status — withheld**

This dossier identifies one unapproved experimental candidate for review. The engineering result is partial. Independent compiler reproduction, complete native input closure and confidence in the process-owned event log remain open. No admission or execution authorization has been granted.

## Candidate

The sole candidate is `out/recovery4r5r7/package-qualified-2/ESP`. The [package evidence](evidence/recovery4r5r7/qualified/package-evidence.json) and [complete RDSK inventory](evidence/recovery4r5r7/qualified/rdsk-inventory.json) identify its contents.

| Identity | SHA-256 |
|---|---|
| Kernel ELF | `9FAFE6F6B8FDBC82562082818C7A5B8A306DAD1C5BAB54DEDD0D8001E72702FF` |
| Resolver EXE | `F697FEA7E7093950F088F12F95657BE2C423E827372CE6E9897770D687D330E7` |
| Resolver GXMI | `8293247F1A7AAA9F733D9839CF7BDA81A4171C57D1A755372A1272DF300B1595` |
| EFI loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` |
| RDSK v1 | `93B16A660D62F5E883A39B396D95B66834FCD1E7AFF958162203D7C64875B14E` |
| RDSK file tree | `B1D2CA27B30E3773C4C84E559EC202E031F965148425541D7EF568DBF6EBA175` |
| ESP tree | `767AC2F6360A1806CA3A0C87EA1D2270F109A3A39D9E60AE44BFB6177C5D88FC` |
| Experimental configuration | `AE460E2754C75F2DC6B15DC03E08302B629A6E4F4DF71A94B485B4C7741CD6CC` |

The purpose is one isolated managed lifetime that exercises the real V2 CoreLib resolver, the in-image PAL lookup, the frequency result, a repeated successful call, two missing-symbol failures and saved error restoration. The compiled selection is `ExperimentalResolverEvidence` with flags `0x1F` and expected exit 0.

## Evidence and limits

The [qualification report](APP_MODEL_RECOVERY4R5R7_RESOLVER_INSTRUMENTATION_AND_EXPERIMENTAL_QUALIFICATION.md) describes the pinned .NET 9 source, ordered patch replay, private runtime pack, .NET 7 kernel publish and package audit. The [qualified evidence](evidence/recovery4r5r7/qualified/) includes compiled resolver and kernel disassembly, workload inspection and the 41 managed-proof audit rows. The production-policy build retains its historical admission predicate and excludes the experimental diagnostic. The Phase 26 exit-42 contract remains separate.

The compiler and loader were inherited without an independent source-to-binary rebuild. Native include closure is incomplete and the source replay has one comment encoding difference. The event log is writable by the admitted process and a fully fabricated sequence could pass its content check. The historical cache lock still has 14 mismatches, 54 versus 53 paths and six absent generated files. No guest has run.

The inherited link shim also defines no-op security cookie and range-failure handlers present in the workload map. Linker folding obscures reachability. Review the [shim evidence](evidence/recovery4r5r7/qualified/inherited-shim-review.json) and establish real security behavior for any reachable handler before admission.

Before reconsidering admission, resolve the replay difference, establish complete generated and native input closure, independently verify the compiler and loader, and rebuild and compare the workload and kernel with reviewed tools. Resolve the inherited security-handler concern. Establish trust in the exact workload and runtime or add a reviewed kernel-observed execution boundary. Review any resulting identity changes and repeat all offline checks.

## Separate owner decisions

1. **Experimental admission approval** remains withheld. The owner must review the exact image, descriptor, runtime provenance, trace trust and compiled policy before approving this non-production candidate. Any changed artifact requires fresh review.
2. **QAC execution authorization** remains withheld. Only after admission approval may the owner separately authorize one exclusive, isolated QAC session for the exact approved ESP. This dossier grants neither decision.

Production V2 source approval, Ed25519 signing authority and final AMCONV3B candidate identities remain separate.

## Proposed single-session procedure

After both decisions, verify the full ESP tree, each file hash, RDSK inventory and exact diagnostic selection immediately before launch. Reserve one exclusive owned QAC slot. Preserve the prior boot configuration and launch only the approved image. Capture serial output for one managed lifetime. Limit the session to 120 seconds of wall time. The diagnostic also has a 4,000,000-iteration halt bound.

Require the exact event sequence described in the report, identity and dispatch success, exit 0, no recorded fault and balanced cleanup. Require `RESOLVER_EVIDENCE_QUALIFIED=1` and `RESOLVER_EVIDENCE_COMPLETE=1`. Stop on any unexpected identity, fault, missing or duplicate observation, fallback, premature termination or timeout.

Use QMP shutdown on completion or failure. Verify the owned process exited, restore the prior boot configuration, release only the reservation owned by this session and retain logs and measured hashes. Escalate any incomplete cleanup to the owner. No reservation, launch or cleanup was performed in this phase.
