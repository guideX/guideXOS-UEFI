# BUILD_INFRA-R16 — NativeAOT Production Build Dependency Closure

**Outcome B — `BUILD_INFRA_DEPENDENCY_ADVANCED`.** A clean-checkout Phase 19 NativeAOT prerequisite defect was repaired and exercised. The build now reaches its locked stock-image audit, which rejects the generated Windows proof because its import count is 132 rather than the recorded 131. No authentic guideXOS NativeAOT kernel, production link, artifact provenance, or guest execution was produced.

## 1. Scope and verified repository state

This was a BUILD_INFRA investigation. Modern Input sources, diagnostic ISOs, MI9 hosted evidence, and the SPARE_CAR_PC physical result were not modified.

| Repository | Verified starting identity | Ending/preservation state |
|---|---|---|
| `D:\dev\guideXOSUEFI_BUILD_INFRA` | `BUILD_INFRA`, `6c3e8e5645787f30f015dbbc111289d41f067147`, clean; origin `git@github.com:guideX/guideXOS-UEFI.git` | Not modified. |
| `D:\dev\guideXOSUEFI_MI9_KERNEL_HANDOFF` | `MI9_KERNEL_HANDOFF`, `5adefe5d6b01e13f9461fc8841e0d24d7f931c0c`, clean; matches the reported MI9 revision | Not modified. Its existing ignored outputs were preserved. |
| `D:\dev\guideXOSUEFI_MODERN_INPUT` | `MODERN_INPUT`, `f41a59f3ee3f84d361cd25910398579ab91463d7`, clean | Not modified. |
| `D:\dev\guideXOSUEFI_BUILD_INFRA_R16` | Isolated worktree, branch `codex/build-infra-r16`, based on BUILD_INFRA `6c3e8e5645787f30f015dbbc111289d41f067147` | Contains only the Phase 19 prerequisite fix and this report as intended tracked changes. Ignored outputs are retained. |
| `D:\dev\guideXOSUEFI_MI9_R16_REPRO` | Isolated repro worktree, detached at MI9 `5adefe5d6b01e13f9461fc8841e0d24d7f931c0c` | Repro logs and generated ignored build outputs are retained. |

An unrelated active runtime-recovery workspace at `D:\dev\guideXOSUEFI_RUNTIME_RECOVERY2R8` was dirty and was not changed. The expected `D:\dev\guideXOSUEFI_P23R8_RUNTIME_STAGING` checkout did not exist. Neither MI9 nor BUILD_INFRA had an `out\rt` pinned runtime checkout.

MI9's `Tools/Phase23/runtime-source.lock.json` pins runtime commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, target `guidexos-x64`, and ILC patch identity `guidexos-ilc-target-v1`. The pinned runtime source, private ILC, and Phase 23 pack were unavailable in the inspected MI9 tree. SDK `10.0.401`, VS 2026 x64 native tools (MSVC `14.52.37025`), EDK II, Python `3.12.14`, NASM, and LLVM objcopy were available. The build script pins SDK `10.0.401`; an unrelated installed default SDK `11.0.101` is not the selected SDK.

## 2. Reproduced build and audit failures

All full-build attempts used the isolated MI9 repro tree and output locations. No production image or guest was admitted.

### MI9 artifact audit

From the MI9 source tree, the read-only gate:

```powershell
python Tools\ManagedArtifacts\managed_artifacts.py --stage before --audit-only
```

exits 1 with `managed artifact identity error: Build record is missing: ...\out\dotnet\phase29-managed-notification\phase29-managed-notification-build.json`. MI9 also lacks `guideXOS\obj\ManagedArtifactIdentities.g.cs`, Phase 21/22/23 patch records, `out\rt`, private `ilc.exe` and its build record, a Phase 23 runtime pack manifest, and the `bin\Release\net7.0\win-x64\native\guideXOS.exe` candidate. The scripts that produce these files exist. This is missing generated output and upstream runtime/toolchain state, not evidence that the Phase 29 producer itself is absent.

No Phase 29 build was attempted: its producer removes its output root before rebuilding, and its required Phase 23 pack and valid generated identities do not exist. No Phase 29 record or identity was fabricated.

### Production build

On a fresh isolated checkout at MI9 commit `5adefe5d6b01e13f9461fc8841e0d24d7f931c0c`, the full-build reproducer is:

```powershell
Set-Location <fresh MI9 checkout root>
.\build.ps1
```

It selected SDK `10.0.401`, found the VS/EDK II/Python/NASM/objcopy prerequisites, and built the UEFI loader (about 52.5 KB). It staged Phase 25/26 work but stopped before kernel compilation. The first clean run failed in the Phase 19 baseline proof because `UserManagedProof\obj\project.assets.json` was absent (`NETSDK1004`): `build_phase19_runtime_pack.ps1` ran that publish with `-NoRestore`. Log: `D:\dev\guideXOSUEFI_MI9_R16_REPRO\out\build-infra-r16\production-build.log`, SHA-256 `329E0FA8620B99DAA8ED4E2F66C621AEC77D0FFCC3E017B76874525B0E3F0ADF`. The `MI9_R16_REPRO` worktree now contains preserved generated outputs; use a new checkout for a fresh reproduction rather than cleaning it.

For that second attempt, the proof project was restored with `dotnet restore .\UserManagedProof\guideXOS.UserManagedProof.csproj`, then `build.ps1` was rerun without a VS environment. It resolved `link.exe` to Git's Unix `link.exe` and failed with `link: extra operand '/DEF:...'`. This was a native-tool environment failure, not a source compile error. Log: `...\production-build-after-restore.log`, SHA-256 `878E5DA3DC6A8C52DCFECE9110B69AB2D9F65E738C2DB49A7CE26F2BEB693DE0`.

With the VS 2026 x64 environment loaded, the stock Windows `UserManagedProof` NativeAOT publish completed and emitted an EXE (886,272 bytes), manifest, loader probe, and Phase 19 PAL-contract archive. The locked Phase 19 audit then rejected the stock manifest: `Stock manifest changed: expected 131/11, got 132/11`. Log: `...\production-build-vsenv-pwsh.log`, SHA-256 `2E15F4F31ABA3819D9D2612E14969AC6F07A9FA98367C848B239A8B3B01214C1`. This EXE is a stock Windows proof artifact, not a guideXOS kernel or custom-target build.

The clean-checkout failure was also independently exercised by the Phase 19 integration in the isolated BUILD_INFRA worktree after the bounded repair below. Restore and genuine stock Windows NativeAOT compilation succeeded; the audit still rejected `132/11` versus `131/11`. Log: `D:\dev\guideXOSUEFI_BUILD_INFRA_R16\out\build-infra-r16\phase19-build-integration.log`, SHA-256 `E0D825F87EC860480A443AD47744CEDE4A4A45DAFBCC30D8BFCF0706A338C745`.

The early build log also shows the bootloader assembler was taken from `D:\dev\guideXOSUEFI_MODERN_INPUT\Tools\nasm.exe` because MSBuild used the caller's current directory. No Modern Input files were changed. The build's current-directory-dependent NASM lookup is a hermeticity defect to fix before accepting a reproducible build.

### Phase 23 runtime source gate

Calling `Tools\Phase23\apply_phase23_ilc_patch.ps1` with the isolated MI9 `out\rt` path fails immediately: `Runtime source is absent`. The runner's pinned runtime source prerequisite is therefore independently missing. It is not an unexplained compiler diagnostic.

## 3. Ordered production dependency graph

“Available” below refers to the inspected MI9 revision and this host. Generated build products were absent unless explicitly listed. Later stages must not be treated as satisfied by hosted tests or Windows proof binaries.

| Order | Required input or gate; producer | Availability and evidence | Dependency / disposition |
|---:|---|---|---|
| 1 | Source identity: MI9 commit `5adefe5d...`; BUILD_INFRA source for build scripts, Phase 23 overlay and PAL; Modern Input source identity | MI9 and Modern Input source identities verified; MI9 artifact audit fails closed. The BUILD_INFRA P23R15 report is evidence on BUILD_INFRA, not proof that its runtime overlay is already present in MI9. | Freeze and record all revisions before building. Do not transplant a different phase's runtime overlay without source matching and review. |
| 2 | SDK and native toolchain: SDK `10.0.401`, VS x64 linker/compiler, EDK II, Python, NASM, objcopy | Present on host. VS 2026/MSVC `14.52.37025` works for exercised Phase 19 build. Some Phase 23 runners pin absent MSVC `14.51.36231`. NASM lookup leaks to caller CWD. | Fix tool discovery/pinning; update stale runner pins with a reviewed change. Tool presence alone does not establish source or artifact provenance. |
| 3 | Runtime source and Phase 21/22/23 source patch records; `apply_phase23_ilc_patch.ps1` | Lock specifies runtime `9d5a6a9...` and ILC identity; MI9 `out\rt` and patch records absent. No matching pinned runtime checkout was found. | Recover a clean, isolated checkout at the locked commit, verify clean baseline and patch hashes, then apply/reverse-check patches. Required before private ILC or runtime archive build. |
| 4 | Private ILC host compiler: `Tools/Phase23/build_private_ilcompiler.ps1`; expected `ilc.exe` and `private-ilc-build.json` | Producer exists; generated private compiler and its record absent. Cached ILC 9.0.0 belongs to stock Phase 19/17 tooling and is not private GUIDEXOS ILC. | Build from the verified runtime/patch source with SDK and native host prerequisites; validate recorded source, patch, and package identities. |
| 5 | Phase 19 prerequisite baseline and PAL contract archive: `Tools/build_phase19_runtime_pack.ps1` | Clean restore/tool-environment defect repaired in this increment. Genuine stock Windows proof built, but import-count audit still fails (132/11 vs locked 131/11), so no accepted Phase 19 pack. | Resolve the import-set discrepancy from reviewed source/evidence; do not edit the expected count merely to pass. This gates later Phase 23 assembly. |
| 6 | Phase 23 runtime build and target pack: `Tools/Phase23` build/stage scripts and target PAL/compiler inputs | Missing pinned runtime source, private ILC, Phase 21/22 records and Phase 23 pack in MI9. P23R15 evidence reports host-compiled target GC archive but no production kernel link. | Build and audit real target runtime components; ensure runtime registration, code manager/unwind, thread, GC, EH, and imports have real providers. |
| 7 | Generated managed inputs: managed identity generator, Phase 29 producer, Phases 27–35 | Phase 29 record and generated identities unavailable. Their scripts exist. The managed identity audit fails at missing Phase 29 record. | Generate only from source-matched managed payloads after Phase 23 inputs pass. Produce genuine image hashes/records, then run complete artifact audit. This is downstream of the current Phase 19/23 blockers. |
| 8 | Production kernel target configuration and NativeAOT compile/link | `guideXOS.csproj` targets `net7.0`, hardcodes `RuntimeIdentifier=win-x64`, references `Microsoft.DotNet.ILCompiler` `7.0.0-alpha.1.22074.1`, and sets `/FORCE:UNRESOLVED`; `build.ps1` kernel publish does not pass `Phase23Guidexos=true` or `RuntimeIdentifier=guidexos-x64`. The custom target/pack properties are wired in the Phase 23 proof script, not this kernel project. | A required architecture/configuration integration phase: wire the kernel to the private target compiler and target pack; remove unresolved-link acceptance; define and verify native entry/ABI and output paths. No genuine MI9 NativeAOT compile has occurred. |
| 9 | Final binary audit and provenance verification | No production kernel executable, target link map, matched build record, or final audit output exists. | Audit format, machine, target, entry point, unresolved imports, and source/tool/package identities before calling the kernel structurally qualified. |
| 10 | Guest boot admission | Not attempted; no valid source-matched build, exclusive admission, or QEMU/QAC invocation. | Separate later gate after all build and binary audits pass. No synthetic kernel substitutes for MI9. |

The Phase 29 missing-record error is the first failing audit check, but it is not the root cause. The production pipeline reaches Phase 19 first. In the actual reproduction it failed before kernel publish due to missing restore assets; after restoring and fixing tool environment it reached a stricter Phase 19 audit failure. Independently, Phase 23 source, private ILC, and the kernel target integration are also missing or invalid. Creating a Phase 29 record would conceal none of these and would be invalid provenance.

## 4. Historical P23R15 unresolved-link evidence

The raw P23R15 standard-link log and map are not present in the inspected worktrees. The checked-in `docs/UEFI_P23R15_EXECUTION_CONTEXT_PAL.md` records their hashes and result: standard-link log SHA-256 `8049A95E294F3E531312C9C598810F0C75F4C933DC05B891BC9F36659B81E6B5`, forced diagnostic map SHA-256 `5C4008BBCCF558E112C56FDC764921636FC1A572F3FF07D11CC9BE50695E41DA`, `LNK1120` with 44 unresolved externals, and no ordinary bootstrap executable. This is checked-in historical report evidence, not a fresh R16 relink. The logged archive and objects were host-compiled; no production kernel was linked.

The report inventories the unresolved symbols as follows. Grouping is functional classification from the P23R15 record; it does not claim every later symbol blocks the earliest initialization call. None may be replaced with fake success providers or dismissed as incidental without a source-matched root/map analysis.

| Subsystem | Symbols | First-kernel relevance |
|---|---|---|
| Runtime registration / early PAL startup | `PalInit`, `PalGetModuleHandleFromPointer`, `InitializeGCEventLock`, `guidexos_pal_fail_fast` | The first three are called before `RuntimeInstance::Initialize` / `ThreadStore::Create`; they are immediate startup blockers. `guidexos_pal_fail_fast` is required by the target identity provider for invalid context and must preserve fatal semantics. |
| Thread initialization, wait and scheduling | `PalCompatibleWaitAny`, `PalSleep`, `PalSwitchToThread`, `PalStartBackgroundGCThread`, `PalStartFinalizerThread`, `PalCreateEventW`, `PalCreateLowMemoryResourceNotification` | Several are later than initial ThreadStore creation, but genuine kernel waits, threads and events are required before advertising those runtime capabilities. P23R15 rejects hijack callback registration; linking alone would not make ThreadStore operational. |
| Code manager, module and unwind/context | `PalGetModuleBounds`, `PalGetModuleFileName`, `PopulateControlSegmentRegisters`, `RhpCalculateStackTraceWorker`, `RhpCidResolve` | Needed for real module identity/bounds, control context, dispatch or stack walking when their code paths are used. Must be classified from current target roots and map. |
| Exception handling | `RhExceptionHandling_FailedAllocation`, `RhRethrow`, `RhThrowEx`, `RhThrowHwEx`, `RhpFailFastForPInvokeExceptionCoop`, `RhpFailFastForPInvokeExceptionPreemp` | Runtime EH/fail-fast services. Managed exception behavior cannot be claimed until real providers and target behavior exist. |
| Garbage collection / runtime imports | `PalGetProcessCpuCount`, `PalGetTickCount64`, `PalVirtualAlloc`, `PalVirtualFree`, `PalQueryPerformanceCounter`, `PalQueryPerformanceFrequency`, `PalPrintFatalError`, `PalCopyTCharAsChar`, `guidexos_pal_monotonic_frequency`, `guidexos_pal_monotonic_ticks`, `guidexos_pal_vm_commit`, `guidexos_pal_vm_release`, `guidexos_pal_vm_reserve`, `InitializeGCSelector`, `do_vxsort_avx2`, `do_vxsort_avx512`, `ProcessFinalizers` | Real target CPU, clock, VM, selector, algorithm and finalization providers. They belong to GC, diagnostics or later runtime execution; no GC success or executable safety follows from omitting them. |
| Generated NativeAOT inputs / CPU feature registration | `IsSupportedInstructionSet`, `InitSupportedInstructionSet`, `g_requiredCpuFeatures`, `g_compilerEmbeddedKnobsBlob`, `g_compilerEmbeddedSettingsBlob` | CPU support must reflect target capabilities; compiler blobs are generated from authentic ILC/application compilation. Their absence is not repaired by handwritten constants. |

P23R15 reports that `guidexos_pal_thread_id` was the single member resolved from the prior 45-symbol set, leaving these 44. `PalRegisterHijackCallback` resolves but returns false; hijack operations remain fail-closed. The report identifies `PalInit`, `PalGetModuleHandleFromPointer`, and `InitializeGCEventLock` as directly ahead of `RuntimeInstance::Initialize`/`ThreadStore::Create`; runtime initialization itself was not executed. Later GC/EH/finalizer/module services may be demand-dependent, but the available forced link is insufficient to prove them incidental. Required next evidence is a fresh, source-matched normal link with root/map and per-symbol provider attribution after the kernel target is wired to the right ILC.

## 5. Missing artifacts and actual producers

| Missing item | Producing step | Current interpretation |
|---|---|---|
| Phase 21/22 patch records and patched `out\rt` | Source checkout/recovery and ordered patch application | Missing source checkout/records; the patch scripts and lock exist. |
| Private `ilc.exe`, private ILC build record, GUIDEXOS runtime pack | `build_private_ilcompiler.ps1`, then pack staging/build scripts | Missing generated products; stock ILC 9.0.0 cache is not a substitute. |
| Accepted Phase 19 runtime pack | `build_phase19_runtime_pack.ps1` after stock proof restore/publish and locked audit | Producer runs after this fix, but fails audit at 132 imports vs 131. Do not update the lock without explaining the exact import delta and provenance. |
| `guideXOS\obj\ManagedArtifactIdentities.g.cs` and Phase 29 record | Managed artifact generator after valid Phase 23 payload build and Phase 29 script | Missing generated identities/record. Audit must remain fail-closed. |
| Production kernel native executable and link evidence | Correctly configured kernel `dotnet publish` with private GUIDEXOS ILC, runtime pack, and generated identities | Not produced. Existing `win-x64` paths are not production target evidence. |
| Final artifact-audit record | Managed artifact audit after all source-matched target outputs exist | Not produced; the present audit correctly stops on missing Phase 29 record. |

## 6. Bounded fix and qualification

`Tools/build_phase19_runtime_pack.ps1` previously invoked its stock baseline proof as a child PowerShell process with `-NoRestore`, outside `Invoke-NativeTools`. A clean checkout lacked `project.assets.json`; when restored manually, an uninitialized environment selected Git's GNU `link.exe`. The bounded fix invokes the baseline publish through the existing VS x64 `Invoke-NativeTools` wrapper and permits the proof script's normal restore. It changes neither runtime semantics nor the expected import audit.

Added `Tests/Phase19BuildPrerequisites/test_phase19_native_tools.py` with two focused static regressions: the baseline invocation must use `Invoke-NativeTools`, and must not pass `-NoRestore`.

| Check | Result | Evidence boundary |
|---|---:|---|
| Phase 19 prerequisite regression | 2 passed | Static script contract only. |
| Managed artifact tests | 45 passed | Audit/generator unit tests; not native build proof. |
| Hosted finalizer context tests | 20/20 assertions passed | Hosted Windows runtime behavior only. |
| x64 unwind suite | 69/69 passed, including 20 Windows-reference comparisons | Hosted unwind evaluator; not kernel unwind execution. |
| PowerShell parser and `git diff --check` | Passed | Syntax/patch hygiene. |
| Phase 19 integration | Stock Windows NativeAOT proof generated; then audit failed 132/11 vs 131/11 | Authentic NativeAOT for Windows user proof, not GUIDEXOS target or kernel. |
| Phase 23 execution-context capture runner | Not run | Runner pins missing MSVC `14.51.36231`; host has `14.52.37025`. This is a stale runner tool pin/configuration gate. |
| Runtime-dependent P23 link/GC/EH/stack tests | Not run | Pinned `out\rt` source, runtime objects and archive absent. No synthetic substitute was used. |
| Authentic GUIDEXOS NativeAOT kernel compile/link, final provenance audit, guest execution | Not achieved | No kernel executable was produced; no QEMU or QAC invocation occurred. |

The integration output also carries a NuGet vulnerability warning for cached `Microsoft.DotNet.ILCompiler` 9.0.0; this is recorded as toolchain information, not changed as part of this bounded prerequisite fix.

## 7. Preservation and evidence handling

The original MI9 and Modern Input worktrees remained clean. The MI9 ignored outputs were left intact. An audit invocation updated two tracked Python bytecode cache files in the original MI9 worktree; they were immediately restored to their pre-run bytes and MI9 was verified clean afterward. Future Python audits should use `python -B` to avoid writing bytecode caches. The isolated MI9 repro and BUILD_INFRA worktree build outputs are ignored evidence and must be preserved; do not clean them. No QEMU/QAC or physical hardware was used.

## 8. Remaining blockers and smallest next milestone

The smallest justified next engineering milestone is **BUILD_INFRA-R17: phase-gated kernel target integration and symbol/provider closure**. It should begin by resolving Phase 19's exact locked import delta with reviewed evidence, then recover and validate the pinned runtime checkout and patch records. Build and provenance-check the private ILC and target pack. Wire `guideXOS.csproj` and `build.ps1` to that target explicitly, remove `/FORCE:UNRESOLVED`, and prove the expected entry point and linker inputs. Only then generate managed identities/Phase 29 outputs and collect a normal-link map that attributes every unresolved symbol to a real provider or a demonstrably unreachable component. Keep callback registration fail-closed until allocator-backed stack lifetime, complete saved state, thread identity/TLS, suspension and restoration contracts are implemented and qualified.

MI9 can resume kernel qualification only after: (1) source revisions and runtime patches are matched and recorded; (2) private ILC and Phase 23 target pack pass provenance audit; (3) the Phase 19 locked baseline discrepancy is resolved without weakening its evidence; (4) kernel publish is explicitly `guidexos-x64` and links without unresolved externals or fake PAL services; (5) generated managed artifact identities and Phase 29 record are produced from those exact sources; (6) final executable structure, entry point, imports, hashes and source/toolchain record pass audit; and (7) the authorized guest-admission gate is available. The MI9 hosted results remain eligible, but they do not satisfy these production build gates.

**Status:** `BUILD_INFRA_DEPENDENCY_ADVANCED`. The clean restore/toolchain prerequisite is fixed and tested; authentic production NativeAOT kernel readiness is not established.
