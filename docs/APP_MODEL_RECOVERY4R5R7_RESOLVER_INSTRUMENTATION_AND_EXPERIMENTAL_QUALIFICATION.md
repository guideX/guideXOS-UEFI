# RECOVERY4R5R7 resolver instrumentation and experimental qualification

**Outcome B — `RECOVERY4R5R7_EXPERIMENTAL_QUALIFICATION_PARTIAL`**

The instrumented CoreLib, resolver workload, experimental kernel and RDSK v1 package were built and checked offline. The exact candidate remains unapproved. Independent compiler reproduction and complete native input closure remain open, and the process-owned trace can be forged by code running in that process. No guest execution is claimed.

## Baseline and commits

Checkout `D:\dev\guideXOSUEFI_APP_MODEL`, branch `APP_MODEL`. Starting HEAD was `c2a18d5d1a3a89140fa0f4f9e2b84ed10a67b994`. The ending implementation HEAD was `c063826a6a6d6a6671441b72dcaf5ca43c438dc0`. This report and the owner dossier are committed afterward, so the report commit is the final checkout HEAD.

The pre-existing modified Phase 35 bytecode and untracked bytecode were left untouched. Historical R6 outputs, source locks and production pins remain intact. No branch switch, reset, cleanup, push, signing, production approval, QAC inspection or reservation, QEMU launch, or hardware test occurred.

## Execution path and evidence

The following is the intended guest sequence. Source and binary inspection establish the wiring. Every guest execution stage remains unobserved.

| Stage | Implementation and evidence |
|---|---|
| 1. UEFI handoff | Retained x64 `BOOTX64.EFI` and converted ELF. Loader identity and ELF structure checked. Handoff requires a guest. |
| 2. RDSK mount | Existing RDSK v1 loader and mounted filesystem path. Builder and complete 595-entry inventory verified offline. Mount requires a guest. |
| 3. Admission | `ManagedImageDescriptorReader` and `ExperimentalResolverIdentity` check the exact EXE digest, flags and GXMI digest. Compiled reader and hosted predicate checks passed. |
| 4. Process start | `Ring3Process.TryCreateManagedEntry`, scaffold validation, bootstrap and scheduler dispatch checks in `ExperimentalResolverDiagnostic`. Compiled calls inspected. Actual dispatch requires a guest. |
| 5. Runtime initialization | NativeAOT bootstrap, module initialization and managed `Main`. PE bootstrap bounds and TLS adapter verified statically. Event 1 marks reaching managed Main. |
| 6. Resolver entry | Instrumented Phase 26 V2 `InteropHelpers.FixupMethodCell` emits the entry observation for the two selected names. Compiled resolver inspected. |
| 7. PAL invocation | The real resolver calls `ResolveGuidexosProcAddress`, bound to `PalGetProcAddress`. Events 3 and 8 surround that call boundary. The lookup is an in-image call. |
| 8. Lookup | The Phase 23 PAL name table resolves `QueryPerformanceFrequency` and returns null for the missing name. The resolved frequency function calls the Phase 26 `int 0x80` veneer with operation `0x51`. The lookup itself does not use a syscall. |
| 9. PAL response | Events 4 and 9 record the actual nonzero or null return from the PAL call. |
| 10. Resolver result | Event 5 follows the method-cell target store. Event 10 records the null branch before the existing exception is thrown. No Windows fallback is reachable in the compiled target path. |
| 11. Workload checks | `Tests/Phase26/ExperimentalResolver/Program.cs` checks frequency, repeats the successful call, catches two missing-symbol exceptions and checks the saved error value. Compiled workload inspection confirms two calls to the same missing import. |
| 12. Process termination | The kernel checks terminal state, bootstrap result, exit 0 and absence of a recorded process fault. Premature exit without the required log fails. |
| 13. Diagnostic and cleanup | `RunExperimentalResolver` checks identity, dispatch, event sequence, termination and cleanup. It emits bounded serial observations and a final qualification result. Cleanup of a live timed-out process is refused. |

## Instrumentation and diagnostic contract

`Tools/Recovery4R5R7/instrument_corelib.py` applies a SHA-256-pinned transform to the actual V2 CoreLib source. Only the private experimental runtime is rebuilt. The transform records entry and PAL call/return within the resolver itself. The method-cell store and null handling are also observed. Production tracing is unchanged.

The process runtime-state page reserves a 32-entry log at offset `0x100`. A magic value, count, overflow flag and reserved word precede the event codes. Records contain codes only. The kernel bounds its read and prints fixed labels. No new syscall or pointer logging is used.

The exact required sequence is `1, 2, 3, 4, 5, 6, 11, 7, 8, 9, 10, 12, 7, 8, 9, 10, 12, 13`. Event 1 means managed Main was reached. Events 2–5 cover the positive resolver path. Event 6 verifies frequency and 11 verifies the repeated positive call. Events 7–10 cover each missing lookup, 12 records each caught exception, and 13 verifies error restoration. Codes 101–106 record workload failures.

`ResolverEvidenceContract.Matches` requires exact length, order, values and zero overflow and reserved fields. The kernel separately checks the admitted image, process dispatch, terminal result, fault and resource cleanup. It emits observations after termination, so serial observation order represents the recorded log rather than live scheduling. The final `RESOLVER_EVIDENCE_QUALIFIED=1` requires all checks. Exit 0 alone cannot pass. The historical Phase 26 four-lifetime, exit-42 diagnostic remains unchanged.

The log is writable from the admitted process. Exact sequence checking rejects missing, duplicate and reordered events, but a malicious process could fabricate the entire sequence. The recorded resolver markers originate in the actual resolver in this build. Independent source-to-binary verification is therefore essential to trust their origin. Kernel admission, dispatch, termination and cleanup are separate observations.

## Target negative coverage

The positive target is the existing PAL export `QueryPerformanceFrequency`, which reaches the kernel frequency operation and is expected to return 1,000,000,000. A repeated call must preserve the saved P/Invoke error value 1234. The nonexistent `GuideXosResolverTestMissing` is attempted twice and must return null at the PAL boundary and produce `EntryPointNotFoundException` both times. The workload checks the error state after the exceptions.

A controlled invalid-handle case is unavailable through ordinary generated imports. V2 accepts sentinel 1 and rejects other nonzero handles before the PAL call. The PAL ignores its opaque module argument, so an arbitrary handle has no guaranteed PAL rejection semantics. A reviewed target-only method-cell harness would be needed to exercise the CoreLib rejection safely. No such result is claimed. The compiled V2 branch has no reachable `Kernel32.GetProcAddress` fallback.

## Rebuild impact and candidate identities

The instrumented CoreLib and private pack changed, followed by the workload EXE and GXMI, experimental identity source, kernel, RDSK and ESP. The 41 managed-proof images were retained because they are separate historical inputs and were not rebuilt against the private test pack. Their staged, descriptor and compiled allowlist identities passed the managed audit. The RDSK count remains 595 because the EXE and GXMI replace two existing slots.

| Artifact | SHA-256 |
|---|---|
| Instrumented CoreLib DLL | `D487E4A050DCEE35B7E34B37EA8CEE2863FA869071462C624D96253F53AD09F7` |
| Private runtime pack | `C79B9BB8B30DA834DEA6F9BE4108092B488BCF734B7BD342089BC8B26197681F` |
| Kernel native PE | `99EFEC5008A71530497651B233EC89AA044ADD9A5548E8FE44DA5E2C418AF68A` |
| Kernel ELF | `9FAFE6F6B8FDBC82562082818C7A5B8A306DAD1C5BAB54DEDD0D8001E72702FF` |
| Resolver EXE | `F697FEA7E7093950F088F12F95657BE2C423E827372CE6E9897770D687D330E7` |
| Resolver GXMI | `8293247F1A7AAA9F733D9839CF7BDA81A4171C57D1A755372A1272DF300B1595` |
| EFI loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` |
| RDSK v1 | `93B16A660D62F5E883A39B396D95B66834FCD1E7AFF958162203D7C64875B14E` |
| RDSK file tree | `B1D2CA27B30E3773C4C84E559EC202E031F965148425541D7EF568DBF6EBA175` |
| ESP tree | `767AC2F6360A1806CA3A0C87EA1D2270F109A3A39D9E60AE44BFB6177C5D88FC` |
| Experimental configuration | `AE460E2754C75F2DC6B15DC03E08302B629A6E4F4DF71A94B485B4C7741CD6CC` |

The candidate is `out/recovery4r5r7/package-qualified-2/ESP`. Earlier R7 candidates remain as intermediate evidence. The tree hash covers sorted UTF-8 paths, a NUL byte and each raw SHA-256 digest. The compiled mode is `ExperimentalResolverEvidence`, flags `0x1F`, one lifetime and exit 0. The JSON describes the build selection and does not independently authorize it.

## Compiled and offline results

Release NativeAOT publish succeeded for the .NET 7 kernel and the .NET 9 workload. The ELF is x86-64 ELF64 with eight load segments and entry `0x10045FE0` inside an executable load segment. Normal linking was used without forced unresolved symbols. The kernel response referenced 176 files. The selected experimental reader calls its exact identity predicate and the diagnostic calls the event contract. The separately built production-policy kernel has no experimental predicate or contract symbols. Its historical Phase 26 admission predicate rejected the experimental digest in the hosted compiled-predicate test.

The inherited Phase 23 link shim still defines no-op security cookie and range-failure handlers. Their symbols appear in the selected workload map. Linker folding aliases many functions, so the full reachability and impact of these handlers remain unverified. No new runtime stubs or security bypasses were added. The [shim review](evidence/recovery4r5r7/qualified/inherited-shim-review.json) and [disassembly](evidence/recovery4r5r7/qualified/inherited-shim.disasm.txt) record this additional admission blocker. A target-specific review must establish the required security behavior and replace any reachable no-op handler with a real implementation before approval. Rebuild all affected artifacts afterward.

The compiled workload contains the direct PAL call and both error restoration paths. The selected native lookup has no host DLL imports or reachable Windows fallback. The native bootstrap range and TLS vector adapter passed binary checks. These checks do not execute the guest. Build output included the existing ILCompiler 9.0.0 NU1903 high-severity advisory warning, which remains a toolchain risk.

All 15 focused Phase 26 tests passed. The actual shared C# event contract passed 42 hosted synthetic checks. The compiled experimental and production identity predicates each passed 36 hosted cases. Package mutation checks rejected changed EXE, unknown identity, changed or mismatched GXMI, changed kernel, loader, RDSK and configuration, modified CoreLib and changed managed allowlist. The latter CoreLib check compares bytes with the measured package member. The wrong diagnostic is detected through the configuration hash and compiled selection checks. Missing PAL return, wrong result, early termination and timeout fail the event or lifecycle conditions in the shared contract and source checks. Actual fault, timeout, syscall, exception and cleanup behavior requires a guest.

The [qualified evidence](evidence/recovery4r5r7/qualified/) contains the package record, 595-entry inventory, 41-row audit, compiled disassembly, source comparison, evaluated source lists and build references. The earlier `final` evidence describes the intermediate single-failure candidate. The R6 package verifier also passed against its unchanged historical output.

## Provenance and remaining gates

The proposed `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` record is provisional. The pinned .NET 9 revision is `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, with resolver blob `6b246e4ee4567e2ff813bf26de6fbaa89ac2b34e`. A fresh local clone replayed the ordered Phase 21, 22 and 23 patches, followed by the pinned V2 and experimental transforms. Of 59,324 inventoried paths, 59,321 matched directly, two matched the explicit Phase 26 startup and thread adaptations, and one `ObjectWriter.cs` comment encoding difference remained. No paths were missing in that comparison. The [compressed inventory](evidence/recovery4r5r7/runtime-source-inventory.json.gz) has uncompressed SHA-256 `2F45E7F251173B6D02DDA44EACB5902CC3D7F90F8CDD423D3888CC982279DD23`.

The evidence includes 2,042 evaluated CoreLib and 350 kernel compile items, 44 retained generated or selected native inputs, the private pack members, actual ILC response selection, linker responses, source hashes and compiled output identities. The workload and kernel were built from the checked-out sources. The loader is byte-identical to the retained R6 loader. The RDSK was rebuilt by the supported v1 builder and independently inventoried. These observations establish measured build relationships and package closure. They do not independently reproduce the compiler or loader binaries.

The historical cache lock remains unchanged. Its 14 mismatches, 54 listed versus 53 modified paths, and six absent generated paths remain unresolved. The absent DLL/XML pairs are under the Phase 27 success, Phase 28 success and Phase 30 oversize runtime-pack CoreLib output directories. The historical audit has not passed.

The six absent paths share the prefix `src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/` and the suffix `/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.{dll,xml}`. The three intervening directories are `phase27-managed-service-proof/success-runtime-pack`, `phase28-managed-sdk/success-runtime-pack` and `phase30-managed-clipboard/oversize-runtime-pack`.

The measured .NET 9 `ilc.exe` SHA-256 is `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`. The original resolver source SHA-256 is `6C1BEB27D5BEB17A97A5A2B39F149C8131E0A254F7A845EFE7C6E059E0EDED50` and the V2 source SHA-256 is `C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D`. The instrumented source SHA-256 is `65E39A87B7B437D8621CDC7553C73DC4D28F963C9B51788FC0C5C655F645D8BB`.

The build uses the existing Phase 26 private-pack builder with the isolated runtime source and the experimental project. The supported identity generator in `Tools/Recovery4R5R6/generate_identity.py` derives the new admission source from the final EXE and GXMI. `Tools/Recovery4R5R7/build_kernel.py` publishes the selected kernel, and `Tools/pe_to_elf_v2.py` converts the native PE using the `KMain` map symbol. `Tools/Recovery4R5R7/stage_package.py` builds and audits the package. The scripts refuse to replace existing candidate output directories. Build logs and response files are retained under `out/recovery4r5r7/`.

The smallest remaining mandatory provenance work is to resolve the source encoding difference, capture the complete generated and transitive native include inputs, and independently rebuild or authenticate the exact compiler and loader binaries from reviewed inputs. Independently rebuild the workload and kernel with those verified tools and compare the resulting artifacts or explain every reproducibility difference. The retained compiler is inherited and its source-to-binary relationship is unproven. The source-evidence JSON retains its original limitations text. The separate replay comparison supplies the additional patch replay evidence.

Because the event buffer is process-writable, admission also requires confidence in the exact executable and runtime provenance. If that trust cannot be established, add a reviewed kernel-observed execution boundary before seeking approval. No provisional manifest supplies its own trust authority.

## Owner decisions and bounded guest procedure

The [owner dossier](APP_MODEL_RECOVERY4R5R7_EXPERIMENTAL_OWNER_REVIEW.md) identifies the exact candidate and separates experimental admission from QAC execution authorization. Both are withheld pending the gates above. Production V2, Ed25519 signing authority and final AMCONV3B identities remain separate.

After the provenance gates and both explicit decisions, rehash the complete ESP and RDSK immediately before launch. Reserve one exclusive QAC session for one managed lifetime with a 120-second wall-clock cap. The kernel also has a 4,000,000-iteration halt bound. Capture serial output and require the exact ordered observations, clean exit and cleanup. Stop on a fault, unexpected identity, missing or duplicate evidence, timeout or unexpected fallback. Use QMP shutdown, verify the owned process has exited, restore the prior boot configuration and release only the reservation owned by the session. Retain the logs and hashes. No part of this procedure was executed in R7.
