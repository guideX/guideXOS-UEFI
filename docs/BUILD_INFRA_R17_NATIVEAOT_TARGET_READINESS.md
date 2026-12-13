# BUILD_INFRA-R17 — Phase 19 Import Closure and NativeAOT Target Readiness

**Outcome B — `R17_IMPORT_CLOSED_TARGET_ADVANCED`.** The Phase 19 discrepancy is reproduced, traced to a real MSVC CRT import, and closed with an exact identity lock under the pinned toolchain. The production linker now rejects unresolved externals. This advances target safety, but this checkout still has no source-matched `guidexos-x64` kernel compile or production link.

## 1. Starting identity and preservation

R17 was isolated at `C:\Users\guideX\.codex\worktrees\build-infra-r17\guideXOSUEFI_BUILD_INFRA_R17`, branch `codex/build-infra-r17`, from the verified R16 commit `41a2ea1cb219c46ee2f86f0938c62cb14735b14e`. The reported R16 worktree was clean. The starting BUILD_INFRA, MI9, and MODERN_INPUT identities were respectively `6c3e8e5645787f30f015dbbc111289d41f067147`, `5adefe5d6b01e13f9461fc8841e0d24d7f931c0c`, and `f41a59f3ee3f84d361cd25910398579ab91463d7`; those workspaces were not changed.

An existing `D:\dev\guideXOSUEFI_FONT_POSTPROMOTION` checkout was inspected read-only for later runtime evidence. Its branch is `FONT_POSTPROMOTION_QUALIFICATION`, HEAD `6115747a8cec956acb4e0a7b0137e61189a2618c`, with pre-existing untracked test `bin/obj` directories. Its nested `out\rt` is at the pinned runtime commit but has 57 pre-existing Git status entries. Neither checkout was reset, cleaned, or modified. Their artifacts are inventory evidence only; they were not copied into or consumed by R17.

## 2. Reproduced import discrepancy and root cause

The R16 committed baseline was reproduced from its preserved build log and manifest:

| Evidence | Value |
|---|---|
| R16 integration result | `expected 131/11, got 132/11`; log SHA-256 `E0D825F87EC860480A443AD47744CEDE4A4A45DAFBCC30D8BFCF0706A338C745` |
| R16 manifest | SHA-256 `7EB34D5CE015D5D6EF940ABAB043870941142205C616610DFC96CCFD3ECF3583`; PE SHA-256 `D4C21692150C4E9EFBD1413DF9EAF2DB022EA17D98FBD4E9C1293B1CBA3C2EEF`; 886,272 bytes |
| Earlier 131-import proof comparison | Manifest SHA-256 `0E99A0E8219AF7196A62F511F40127717E53DE035F505DD40D0431579ADFFB94`; PE SHA-256 `A680B256139E59907737CB9021354315C62FF3816F2318BFD91765A594BBAEA0`; 886,784 bytes |
| Exact set delta | R16 adds `KERNEL32.dll!IsProcessorFeaturePresent`; no identities were removed |

An independent comparison of the two manifests confirms that this is the only identity difference. The R16 build uses NativeAOT/ILCompiler 9.0.0, MSVC 14.52.37025, and Windows SDK 10.0.26100.0. A separate 14.52 relink diagnostic map attributes `__processor_features_init` to `LIBCMT.lib(processor_features.obj)` and shows its `__imp_IsProcessorFeaturePresent` reference resolved from `kernel32:KERNEL32.dll`. The member exists in the pinned `LIBCMT.lib` (SHA-256 `3E31FC7708C00ABDC5F3AF055E09B56C846F703754CA85666A4D3493ED2434E8`).

The relink is explicitly separate from the original R16 build output: map SHA-256 `1B0B606DC6CBF2686DA640F501C50B1F77B37EFB44E83DE26EB7FF44B33EB9E3`, linker log SHA-256 `52E4B61BD8FCB9AB8B79C6C3387515860C71D0010D55D888C134797600A6353A`, and diagnostic PE SHA-256 `9A471B2ADDD48F1C74A8C54D7C179ED60B928BA94ED4CAB47883A44B19D296C6`. The map identifies the actual CRT member and import-library provider, so the extra entry is not an import-parser artifact or a fabricated PAL dependency.

This is a genuine toolchain-dependent stock Windows import. Under the locked MSVC 14.52 toolchain, the R17 clean stock proof generated the same 132 identities. The 131-entry expectation was stale for that toolchain; removing the CRT import would weaken the proof and was not attempted.

## 3. Phase 19 correction and provenance

`Tools/Phase19/stock-imports.lock.json` now records all 132 `(DLL, symbol)` pairs from the R16 baseline, its PE/manifest/build-log identities, the older 131-entry comparison, and the separately labeled CRT relink evidence. `phase19_runtime_audit.py` compares normalized DLL names and exact symbol names, rejects duplicate identities, and prints both missing and unexpected pairs on any change. It checks distinct DLL count as an additional integrity condition; count equality alone does not pass.

`runtime-pack.lock.json` now records the exact .NET SDK 10.0.401 Windows x64 archive URL and SHA-512, MSVC 14.52.37025 and Windows SDK 10.0.26100.0 versions, and SHA-256 locks for `link.exe`, `cl.exe`, `lib.exe`, `LIBCMT.lib`, `kernel32.lib`, and `ucrt.lib`. The SDK probe now runs from `UserManagedProof`, where the pinned `global.json` is discovered, rather than from the repository root.

The machine-wide .NET installation exposed SDK 11.0.101 only. I restored SDK 10.0.401 into the ignored R17 output folder, without changing global installation state. Microsoft’s release metadata lists the Windows x64 archive with SHA-512 `24B670AD3D923BFCF47DF6C3B034152398B42F6DBC388E10D783AEE1CFB5E5817D399FC0AE2A12CFA822A55E61D34830CCB15C50EF6EFEE437AB874BB7C79430`; the downloaded archive matched before extraction. The fixed version is independently listed in the [official .NET 10 release metadata](https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/10.0/releases.json).

The R17 stock NativeAOT proof then built successfully. The result was a Windows proof executable of 886,272 bytes (SHA-256 `3A4DE3804FBDD7C53E8EDFE03C128DDD6A3D5851F6597B63A91A9FA785A53D50`), with 132 imports across 11 DLLs. The new Phase 19 audit passed the exact identity lock (`identitySetMatch=true`). Its PE bytes differ from the preserved R16 image; the import set, rather than whole-image equality, is the comparison under test. The current-lock audit record is `out\build-infra-r17\fresh-r17-import-audit-final.json`, SHA-256 `13A12186797234F0F1989FB9FF51DACE9CEEB0E577132F9CE8E43ED1E4A0AE14`. This remains a Windows proof and contract build, not a custom-target payload.

The stock build emitted a NuGet `NU1903` warning for cached `Microsoft.DotNet.ILCompiler` 9.0.0. It did not prevent the build; the package version remains the R16-pinned input for this reproduction.

## 4. Runtime, private ILC, Phase 23, and Phase 29 inventory

The R17 checkout does not contain the later generated runtime and managed outputs. A separate active checkout does contain the following, verified read-only. Its runtime Git remote is `https://github.com/dotnet/runtime.git`; `out\rt` HEAD is exactly `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, but the checkout is patched and dirty. The pinned source identity is authentic evidence; those dirty outputs are not safe substitutes for a clean, R17-source-matched build.

| Input | Verified state and evidence |
|---|---|
| Required runtime revision | `dotnet/runtime` commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`; canonical remote recorded in the Phase 21/22/23 records |
| Phase 21 patch record | Present in the other checkout; SHA-256 `FCCEB04A9D87F9C689E8ED9E4D3787BB064860F1FA3A4EC060CF05F59F7E5CA0` |
| Phase 22 patch record | Present; SHA-256 `09C8EAF89ABA3406EB396F66FCA09F895C5B253D286F3295490A37B81DD80324` |
| Phase 23 private ILC patch record | Present; SHA-256 `D678CE87E38AECDA6F1C76DFFCE5BE19D8C989D235F065BD5F10F83E7714AE22`; identity `guidexos-ilc-target-v1` |
| Private ILC build | Record SHA-256 `DD21613CE81E304397F8EF1E5080D270B9E4C8D021228E4B5DA9D274F6EFBB31`; `ilc.exe` 156,160 bytes, SHA-256 `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`. Host JIT interface is from the stock Windows ILC package and recorded separately; it is not a target runtime asset. |
| Phase 23 target pack | Manifest SHA-256 `7431AAF0CF31D289C18344585E6577054EAD95DB58BCD50894222DCDFDBA9A42`; target `guidexos-x64`, COFF, Microsoft x64 ABI, no stock Windows fallback, no SDK native libraries or direct P/Invokes. The manifest explicitly says CoreLib adaptation is incomplete and that the pack is not execution authorization. |
| Phase 23 package archives | `Microsoft.DotNet.ILCompiler` 9.0.0: 42,562,663 bytes, SHA-256 `AE136690BCA9041442086C8947085D5452C3E1B1529FE0CC225104CB5B7ACDB8`; `runtime.guidexos-x64.Microsoft.DotNet.ILCompiler` 9.0.0: 5,969,449 bytes, SHA-256 `9FC8EE448249C0901D5601B1A1DE3FE95A69582E7CEBF34DAEBC6392284F523A`; host-only `runtime.win-x64` support package: 81,802,232 bytes, SHA-256 `1655672246B183BBF21B39AD23C6D607BB8A471AF4EEE9ACB18432AF1D088D5B`. |

The Phase 23 pack manifest records seven target/link inputs:

| Asset | SHA-256 |
|---|---|
| `Runtime.WorkstationGC.lib` | `0151E13DFADD44C41A305F0709BCC3848AD17B3E9AE0EFA7D0A9CB4BC8264D28` |
| `Runtime.VxsortDisabled.lib` | `1550C0504116B83F6BD4A309877C3EF8EF37AA7C1285A3A753943EE4CC218478` |
| `standalonegc-disabled.lib` | `6CDC3BE686984B083F3371083506774D3FE026BDD3E83BA6C6D7713CA6EF7382` |
| `zlibstatic.lib` | `BD64559D4CCC07F62B74D29EB06D1FF32A566F8935F90F1A4B0D9310BC79AC8D` |
| `guidexos_nativeaot_pal_contract.obj` | `3CB53121DA20DD427AB1638B1CE5A823AACF39BE7AF33D248F4DF2B328287482` |
| `guidexos_link_shim.obj` | `6A67D2D7E63287529F8F8AF63540447266C674F5335146385517F9C7DE989652` |
| `bootstrapper.obj` | `586A5578ED5E4F289657BA4D6994F134E38181B5D4B043116685569F99853907` |

The tracked Phase 29 producer is `Tools/Phase29/build_phase29_managed_notification.ps1`. Its separate-checkout record is SHA-256 `71675A36F173E3A17281BEEC9684CD3CBD207ED14EA2CD0EE1B16EA9BC887E60`. The five recorded output files were present and each actual file hash matched its record: success `6BE1960D9203A1D8A1DF8C14E88B8A5B7644E189CDDF94F90C9217548EEB6A75`; title failure `34F1F223D97ACD6F73C8BCED2226C82C8BBACDFA695D1BF94EC272946D94C3A6`; body failure `C6455D1DBEEE6468152200298B6650F425D51C0D08739542D4148A4ACD724397`; invalid type `1E049C4A5E6C8367ECADB2D28531626EBD1017C7E0900971DE9DFD48B9A0467C`; fail-fast `7050582347D7C124326CCB8A815FEEC7DEC896114395BC9B2BD7CECD330C2E38`. These are separate managed proof payloads, not a production kernel.

`build.ps1` generates `guideXOS\obj\ManagedArtifactIdentities.g.cs` by running `Tools/ManagedArtifacts/managed_artifacts.py --stage generated` against the selected `ramdisk_src\Native` payloads and their GXMI descriptors/build records. The generated file exists only in the other checkout (SHA-256 `ACDC855D24A1E69E30D1B39C5245353ED1A84B6DB08844E6EA9514A9AD6422F5`). It is not accepted for R17 because its source checkout and managed inputs do not match this branch. R17 did not fabricate or copy that generated file.

Safe acquisition for future work is a new clean clone from the recorded canonical runtime remote, checkout of the exact commit, validation of all patch-record input hashes, then ordered application/reverse-check of the Phase 21/22/23 patches into that isolated clone. Do not reuse or reset the dirty `out\rt` checkout.

Some consuming proof sources match byte-for-byte across the two repository revisions, but the Phase 22 runtime builder differs and the R17 Phase 23 runtime overlay is absent from the sibling checkout. The runtime output is therefore not accepted as a drop-in R17 target pack based only on its matching runtime commit; a clean rebuild and source-linked pack record are still required.

## 5. Production target configuration and link policy

The private target exists in the Phase 22 runtime identifier graph and in the Phase 23 proof project. `Tools/Phase23/build_user_managed_proof.ps1` selects `Phase23Guidexos=true`, `RuntimeIdentifier=guidexos-x64`, `PublishAot=true`, `PublishReadyToRun=false`, the private runtime pack, private ILC, and explicit MSVC tools. There is no separate crossgen target configuration; this path is NativeAOT/ILCompiler, not ReadyToRun crossgen.

The kernel project is not wired to that target. `guideXOS.csproj` still targets `net7.0`, hardcodes `win-x64`, references `Microsoft.DotNet.ILCompiler` `7.0.0-alpha.1.22074.1`, and declares `EntryPointSymbol=KMainWrapper` plus `LinkerSubsystem=NATIVE`. `build.ps1` publishes the project without Phase 23 target properties and searches only `net7.0\win-x64` output locations. It then converts the produced PE image to ELF for the UEFI boot path. The Phase 23 pack instead uses NativeAOT 9.0.0 and records `wmain` as its user-proof entry point. Kernel integration must account for these different entry and output contracts.

R17 removed `/FORCE:UNRESOLVED` from the active production `guideXOS.csproj` linker arguments. The ordinary production link will now fail on unresolved symbols. The remaining `/FORCE:UNRESOLVED` text is in the named Phase 23 link-partition diagnostic experiment and in tracked `pp.xml`, a generated, unreferenced preprocessed-project snapshot; neither is invoked by the production `build.ps1` path. R17 added no symbol stubs. The legacy `guideXOS/native_stubs.asm` labels itself as containing no-op stubs; it is not evidence that NativeAOT runtime contracts are implemented and must not be treated as a substitute for real providers.

The authentic Phase 23 proof attempt in this checkout stopped at preflight because `out\dotnet\phase23-runtime-pack\guidexos-runtime-pack.manifest.json` is absent. No compiler or link step ran. The separate-checkout pack was not substituted because its managed/kernel source identity is not matched to R17. A production kernel candidate, standard link map, final binary audit, guest boot, and MI9 xHCI qualification therefore remain unavailable. QEMU and QAC were not run.

## 6. Historical 44 unresolved symbols and provider matrix

The list below is the R16/P23R15 standard-link inventory; it is not a new R17 kernel link result. In P23R15, `guidexos_pal_thread_id` had resolved from the earlier 45-symbol set. The following 44 remained unresolved. The historical link had `LNK1120`; the forced map was diagnostic only and was not executed.

| Category and unresolved symbols | Required provider | Current evidence/status |
|---|---|---|
| **Startup and PAL registration:** `PalInit`, `PalGetModuleHandleFromPointer`, `InitializeGCEventLock`, `guidexos_pal_fail_fast` | Target PAL initialization, module bounds/identity, real GC event synchronization, and fatal fail-fast semantics before or during runtime startup. | First three were identified ahead of `RuntimeInstance::Initialize`/`ThreadStore::Create`. No source-matched R17 provider or normal kernel link proves them. The Phase 19 contract object is an ABI boundary, not the complete provider family. |
| **ThreadStore and synchronization:** `PalCompatibleWaitAny`, `PalSleep`, `PalSwitchToThread`, `PalStartBackgroundGCThread`, `PalStartFinalizerThread`, `PalCreateEventW`, `PalCreateLowMemoryResourceNotification` | Kernel-owned waits, scheduler/yield, background/finalizer threads, events, and memory-pressure notification with truthful supported semantics. | The later Phase 23 pack contains target GC/runtime inputs in the other checkout, but the R17 kernel does not select them and no ThreadStore runtime was executed. Hijack callback registration remains fail-closed. |
| **Module, code manager, unwind/context:** `PalGetModuleBounds`, `PalGetModuleFileName`, `PopulateControlSegmentRegisters`, `RhpCalculateStackTraceWorker`, `RhpCidResolve` | NativeAOT module registration and bounds, valid x64 context population, stack walking, and code-manager dispatch from the pinned runtime/ILC. | COFF and unwind metadata requirements are represented in the target design, but there is no source-matched R17 PE/COFF kernel or code-manager link evidence. |
| **Exceptions and failure handling:** `RhExceptionHandling_FailedAllocation`, `RhRethrow`, `RhThrowEx`, `RhThrowHwEx`, `RhpFailFastForPInvokeExceptionCoop`, `RhpFailFastForPInvokeExceptionPreemp` | NativeAOT EH dispatch, rethrow/throw helpers, allocation-failure behavior, and fail-fast paths from real runtime/assembly providers. | Hosted unwind tests pass, but do not implement or qualify these target runtime symbols. No R17 kernel provider map exists. |
| **GC, time, VM, CPU, finalization:** `PalGetProcessCpuCount`, `PalGetTickCount64`, `PalVirtualAlloc`, `PalVirtualFree`, `PalQueryPerformanceCounter`, `PalQueryPerformanceFrequency`, `PalPrintFatalError`, `PalCopyTCharAsChar`, `guidexos_pal_monotonic_frequency`, `guidexos_pal_monotonic_ticks`, `guidexos_pal_vm_commit`, `guidexos_pal_vm_release`, `guidexos_pal_vm_reserve`, `InitializeGCSelector`, `do_vxsort_avx2`, `do_vxsort_avx512`, `ProcessFinalizers` | Workstation GC selector/algorithm libraries plus target CPU, clock, virtual-memory, fatal-diagnostic, and finalizer providers backed by the kernel’s actual ownership model. | The separate pack has WorkstationGC, Vxsort-disabled, and standalone-GC-disabled assets, but a manifest is not a successful provider link. CoreLib is explicitly not fully adapted. Target VM/time/CPU/finalizer closure remains unverified. |
| **Generated NativeAOT CPU/configuration inputs:** `IsSupportedInstructionSet`, `InitSupportedInstructionSet`, `g_requiredCpuFeatures`, `g_compilerEmbeddedKnobsBlob`, `g_compilerEmbeddedSettingsBlob` | Authentic private ILC output and compiler-derived target CPU/configuration data. | A private ILC binary exists only in the separate checkout. R17 did not compile the kernel with it; handwritten replacement constants would not be valid evidence. |

The unresolved inventory requires source-matched per-symbol map attribution after kernel target wiring. No member was accepted as “unused” from a forced link, and no fake successful implementation was introduced.

## 7. Qualification results

| Check | Result | Boundary |
|---|---:|---|
| Focused Phase 19 and target configuration regressions | 7 passed (2 existing R16 checks plus 5 R17 checks) | Import identity substitution, exact symbol/ordinal handling, lock/toolchain use, SDK pin location, and production linker flag contract. |
| Managed-artifact suite | 45 passed | Existing BUILD_INFRA audit/generator tests; not a NativeAOT kernel build. |
| Hosted finalizer context | 20 passed | Windows hosted fiber/stack ownership only. Executable SHA-256 `192F89739FD9C7A8A284BC5E8947E8F5D011280D24728518AD418D3471A79C50`. |
| x64 unwind | 69 passed; Windows reference mode included 20 cases | Hosted evaluator/reference behavior, not UEFI kernel unwind execution. |
| R16 baseline stock import audit with identity lock | Passed: 132 identities / 11 DLLs, exact match; audit JSON SHA-256 `455E12047C999A2678E325E27E405C8097AC3ADA74AFDED99C8FDC85ECF5D131` | Consumed the preserved R16 manifest read-only. |
| Fresh R17 stock Windows NativeAOT proof | Built; exact identity audit passed: 132 / 11 | Windows user proof only; no custom `guidexos-x64` payload or execution claim. |
| Authentic Phase 23 target proof attempt | Blocked before compiler | Required R17 target pack manifest absent. |
| Production kernel link, final binary provenance, guest boot | Not achieved | No source-matched kernel artifact. No QEMU/QAC. |

The new same-count regression changes one locked symbol while preserving the aggregate count and verifies that the audit fails with both the unexpected and missing identity. Production linker regression confirms the active project no longer contains `/FORCE:UNRESOLVED`.

## 8. Remaining blockers and recommended R18 scope

1. Acquire the pinned runtime into a clean isolated clone and verify the exact commit plus Phase 21/22/23 patch inputs. Keep the existing dirty runtime checkout untouched.
2. Rebuild private ILC and Phase 23 target pack in that source-matched workspace; complete CoreLib adaptation and validate every pack asset hash.
3. Migrate the kernel project from `net7.0`/ILCompiler 7 `win-x64` to the Phase 23 NativeAOT 9 target. Wire the graph, package feed, compiler, runtime pack, MSVC link inputs, `KMainWrapper` entry contract, and PE-to-ELF output path explicitly.
4. Audit the legacy assembly stubs and implement only the required real PAL, ThreadStore, code manager, unwind, EH, GC, CPU, time, and VM providers. Resolve each of the 44 symbols in an ordinary fail-closed link with a source-matched map; retain diagnostic `/FORCE` only in clearly labeled non-production experiments.
5. Generate managed artifact identities from source-matched Phase 29+ records and current ramdisk/GXMI inputs, then run the binary/provenance audit. Only after that should a verified guest candidate be admitted for separate QEMU and QAC gates.

R18 should be a bounded target-integration and provider-closure phase. It should not broaden into an unrestricted runtime rewrite or accept a stock Windows image, stale sibling artifact, identity stub, or forced unresolved link as production evidence.
