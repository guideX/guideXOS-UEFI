# BUILD_INFRA R26 — registration contract qualification

## Outcome: C — R26_RUNTIME_CONTRACT_BLOCKED

Genuine target registration and a GUIDEXOS NativeAOT PE were not achieved. A new hosted probe demonstrates that the R25 preparation checks accept a managed root with no GC metadata bytes in the mapped image, whereas the pinned COFF manager passes that location to an unbounded decoder that reads immediately. Consequently the existing bounded EH and registration checks are insufficient to safely publish the upstream manager. Image identity and accessible stack ownership are also unestablished. These are missing contracts and integration work, not proof that the architecture can never support registration.

No `RhRegisterOSModule` implementation was added, and no target registration, allocation-failure injection, GC suspension or finalization was qualified. No forced link or dummy provider was introduced. Hosted results below do not authorize a boot or establish target behavior. No QEMU, QAC or hardware test was performed.

## Provenance and scope

R26 branch `codex/build-infra-r26` was created in `C:/Users/guideX/.codex/worktrees/build-infra-r26/guideXOSUEFI_BUILD_INFRA_R26` from verified R25 `f7be166f8264c448b7f40009861591986691259a`. The entire [R25 report](BUILD_INFRA_R25_NATIVEAOT_RUNTIME_PROVIDER_IMPLEMENTATION_AND_TARGET_LINK_CLOSURE.md) was read. Its stated staged integration was verified against the scripts and pinned runtime source. It publishes an immutable R25 record through release/acquire; the caller must keep the manager, image and callbacks alive until readers quiesce, and shutdown detachment requires quiescent readers. The staged `RegisterPreparedCodeManager` validates the record and EH roots before publishing; no genuine target caller or manager exists. The separate legacy paths fail closed. This is not a full bounded GC or unwind implementation.

Pinned runtime HEAD is `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. `CoffNativeCodeManager.cpp` SHA-256 is `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`; `Bootstrap/main.cpp` is `0148E453929A19B85AB2B5777F1A3B452DEAF8E0251C5455AFCF85765A53F21B`; the unchanged upstream `RuntimeInstance.cpp` and `.h` match the hard-coded R25 staging identities `E65306D911B9BFA4C89AB007581EC26D5E30B08D31536D69ABBD84A6AB6E769A` and `508592AE383F9DD32A332B480E21ED0C30ED840C69536EBA35FA6F3E2304B883`. The [runtime overlay file inventory](evidence/R26/runtime-overlay-files.json) hashes all 55 modified or untracked files enumerated individually; its SHA-256 is `ADD700C218342D55CCC14B80850AC9311BF247FFA4498CA315609E2B6C61E64D`. It is a snapshot, not proof of historical equivalence to the original R18 build.

## Exact dependency and demonstrated gap

The pinned `Bootstrap/main.cpp:191–203` calls `RhInitialize`, obtains `osModule` from `PalGetModuleHandleFromPointer(&__managed__Main)`, then calls `RhRegisterOSModule` before `InitializeModules`. The C-linkage Microsoft x64 ABI returns `bool` and takes module base, managed start and `uint32_t` byte size, unboxing start and `uint32_t` byte size, `void **` callback table and `uint32_t` count. With Objective-C marshalling disabled the table has 14 slots, eight populated. Failure returns startup failure. The original Windows implementation parses the PE exception directory, constructs `CoffNativeCodeManager`, publishes the manager and then separately registers unboxing; an allocation failure in the second operation can leave publication inconsistent. It cannot be substituted for the R25 combined publication.

The manager consumes the mapped PE exception table, AMD64 unwind blobs and NativeAOT per-method flags, associated data, EH and GC payloads. The GUIDEXOS CMake branch omits `windows/CoffNativeCodeManager.cpp`. The upstream manager uses `RtlVirtualUnwind`, while the target bounded evaluator requires explicit image and walked-thread stack bounds and is not connected to it. `GetCodeOffset` computes a GC token immediately following the root flags and optional RVAs; `GcInfoDecoder` constructs its reader from that pointer and calls `ReadOneFast()` without receiving an end bound. `EnumGcRefs` has a void callback-facing interface and only asserts when enumeration fails. The target needs bounded decoder semantics and a fail-stop policy for incomplete enumeration, not just callback validation. Likewise target EH and associated-data access must use bounded consumers; hosted comparisons alone do not retrofit those consumers into the manager.

The new [probe](../Tests/NativeAotUnwind/r26_gc_envelope_gap.cpp) builds an in-memory, synthetic record with a valid structural table and root flag as the final byte of the declared image. Both `registration25::Validate` and `eh25::ValidateRoots` accept it, while the would-be GC token is exactly one past that image. The probe deliberately does not call the unsafe decoder. [Debug](evidence/R26/gc-gap-debug.log) and [Release](evidence/R26/gc-gap-release.log) pass. This is a negative demonstration of the existing contract, not a valid NativeAOT metadata fixture and not a target test. Checking for a single extra byte would not bound the variable-length decoder.

Before safe publication, the loader must supply authenticated, immutable mapped-image extent and permissions, executable managed/unboxing and callback ranges, and image lifetime. The existing `PalGetModuleHandleFromPointer` shim returns `__ImageBase` regardless of its argument, so it does not establish ownership. Thread-specific accessible stack bounds and lifetime are also necessary. Prepare a real manager, callback state and record, complete every fallible operation before one publication, free them on every failure, and keep all published objects alive until readers quiesce. Those requirements remain unimplemented and untested for actual registration.

## Build, link and import frontier

The R25 trace recompiled the target object with the existing private ILC and verified all seven assets in the retained pack manifest against their recorded hashes. The existing ILC identity `guidexos-ilc-target-v1` has SHA-256 `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`; pack manifest SHA-256 is `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`; recompiled target object SHA-256 is `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E`. Asset hash agreement with a retained manifest does not independently prove source correspondence for all assets. The R25 `RuntimeInstance` overlay was freshly target-compiled using the retained GUIDEXOS compile command, producing object SHA-256 `116354C3B37C0C9C76152CAF75E64F8E3045ED8BA02ABB2CAA51BC45307DAB85`.

Both baseline links and both links including that object failed with exit 1120 and exactly one unresolved symbol: `RhRegisterOSModule`, referenced by `bootstrapper.obj`. [Results](evidence/R26/link-results.json), [fixed log](evidence/R26/fixed.log), and [relocatable log](evidence/R26/relocatable.log) record the latter attempts. The link scripts reject `/FORCE` and alternate-name substitution. No target PE was emitted; its relocation, import, TLS, exception and metadata directories and multi-base loading therefore could not be inspected.

An independent source-matched rebuild of the complete runtime and private ILC was **not performed**. The supplied runtime build script uses `--clean-first` under the pinned checkout and the private ILC build uses that source tree's build paths. Running either there would risk the expressly preserved runtime artifacts; an independently prepared source and overlay build tree is still needed. The link is therefore a reproduction using verified retained pack inputs and a fresh staged object, not the requested new full build.

The existing R25 ILC inventory records 39 lazy method fixups and four module fixups. Twenty-nine have shim name mappings with unqualified semantics; ten have no name mapping: `CoGetApartmentType`, `CoInitializeEx`, `CoUninitialize`, `DeregisterEventSource`, `DuplicateHandle`, `GetTickCount64`, `RaiseFailFastException`, `RegisterEventSourceW`, `ReportEventW`, and `SetThreadErrorMode`. Their modules are BCrypt, advapi32, kernel32 and ole32. These are lazy compiler dependencies, not the one linker unresolved symbol, and inventory does not prove reachability or safe service semantics. TLS anchor `_tls_index` and the claimed GS-vector model do not demonstrate initialized target TLS. Imports and TLS remain fail-closed.

Compiler: MSVC 19.52.37032 x64, `cl.exe` SHA-256 `D8C46A127D398EBA987CAECDA686EC54F8563774535D364A784AAFFAC7DAADEE`; linker 14.52.37032.0, SHA-256 `5AAF9365FABD86EB2A7F3FCCD85C835E1453C462A93D44270058BA583414C276`; retained target compile configuration uses Windows SDK 10.0.26100.0. The available command-line SDK is 11.0.101; the pinned runtime `global.json` requests 9.0.100-rc.2.24474.11 with major roll-forward. Neither is claimed as the SDK of a new ILC build.

All 95 files under the fresh `out/r26-evidence` at inventory time, including executable fixtures, objects and manifests, are hashed in [artifacts.json](evidence/R26/artifacts.json), SHA-256 `413BFEC715A19445FE3118635089C4E9CA5E3731036E5426E26238FA31F3DB99`. Paths refer to this R26 worktree's ignored output directory. The unrelated PE relocation fixture is not a GUIDEXOS target candidate.

## Qualification and regressions

| Check | Result and scope |
| --- | --- |
| New GC envelope gap | Debug and Release pass; synthetic hosted negative probe only. |
| R25 registry | 56/56 each Debug and Release; opaque manager, malformed records and concurrent single publication. Not allocation-failure injection for genuine registration. |
| R25 EH | 1,284 authentic hosted root comparisons in each configuration; authentic typed clause and truncation checks pass. |
| R24 preflight | 13/13 each configuration. |
| R23 PE contract | 58/58 each configuration; fixture is not a target image. |
| Bounded unwind | 69/69 in each of two hosted runs; second includes 20 Windows-reference comparisons. |
| Authentic GC/EH consumer | Passed against pinned Windows manager archive and hosted NativeAOT fixture; roots and typed EH observed, no target integration, compacting GC or full propagation. [Result](evidence/R26/code-manager-consumer-result.json). |
| R21 image and stack models | 97/97 and 13/13 each configuration; simulated ownership and mappings. |
| ELF capture / loader | 20/20 and 15/15 each configuration, hosted/simulated firmware; compiler warnings in loader tests. |
| Finalizer context | 20/20 hosted Windows ownership tests; no target finalization claim. |
| Managed-artifact, Phase 19, Phase 22 | 45/45, 7/7 and 2/2 respectively. |
| Bootstrap target contract | Blocked: `D:/dev/guideXOSUEFI_P23R8_RUNTIME_STAGING` is absent. |
| PowerShell parsing | 88 tracked/new scripts, zero parser errors. |

Registration allocation/preparation-failure injection and target execution tests were not run because the genuine path does not exist. Other R25 suites not listed above were not rerun; their historical results remain in the R25 report. `git diff --check` was run before commit. No target PE structural qualification is possible.

## Preservation and next objective

The R25 worktree was clean at the specified commit; MODERN_INPUT was clean at `f41a59f3ee3f84d361cd25910398579ab91463d7`; BUILD_INFRA was clean at `6c3e8e5645787f30f015dbbc111289d41f067147`, and `origin/main` was `4b899bf080ac64e8698459524c79aef53e5a293c`. APP_MODEL was already dirty at `2d1cc3189c0be948ecaacfb8b015be9bdd736fbf`; it was inspected only. The R18 trace compared the runtime's 53 porcelain status entries before and after its link probe and found them unchanged. No other worktree, pinned runtime overlay or existing artifacts were deliberately modified. No push or merge.

R27 should first create an isolated, source-matched runtime/ILC build with a verified overlay snapshot and a loader-owned immutable image/stack contract. Implement a bounded NativeAOT GC metadata reader with explicit failure propagation and tests against authentic metadata plus truncation at every boundary; connect bounded unwind and EH to an actual target-compatible COFF manager. Then implement transactional real registration with allocation/preparation fault injection and reader-lifetime tests, rebuild the full pack and private ILC, retry ordinary fixed and relocatable links, and only inspect and qualify the resulting PE if one exists. Keep suspension, finalization, imports and TLS gated until separately qualified.
