# guideXOS UEFI APP_MODEL — RECOVERY4R5R1 CoreLib Resolver Integration

**Outcome: `RECOVERY4R5R1_COMPILED_QUALIFICATION_PARTIAL`**

**Status:** Source replay and target compiled-path checks pass. The actual CoreLib resolver was not dynamically invoked. The V2 transform remains proposed and unauthorized.

**Date:** 2026-12-15

## 1. Baseline and preservation

| Item | Result |
|---|---|
| Checkout / branch | `D:\dev\guideXOSUEFI_APP_MODEL` / `APP_MODEL` |
| Starting HEAD | `97610a274c2a6f0249cde258e1de3b8ad8aa4b4e` |
| Ending qualification HEAD (before this local deliverable commit) | `97610a274c2a6f0249cde258e1de3b8ad8aa4b4e` |
| Relation to remote tracking branch | One local commit ahead of `origin/APP_MODEL` at start and evidence capture |
| Existing bytecode changes | Preserved: modified `Tools/Phase35/__pycache__/phase35_flags.cpython-312.pyc` and untracked Python cache paths |
| Existing R4R5 source, patches, and build outputs | Preserved; no cleanup or production package rebuild |
| Branch/reset/clean/merge/rebase/push | None |
| QEMU, QAC, physical UEFI, signing, candidate approval | None |

The starting worktree also contained untracked bytecode under `Tests/Phase26`, `Tests/Phase35VerifierTests`, `Tools/AMCONV2G`, `Tools/Phase26`, and `Tools/Phase35`. Those files were left intact. Test commands disabled new Python bytecode writes.

The four requested recovery records were reviewed: [R4R5 resolver correction](APP_MODEL_RECOVERY4R5_PHASE26_RESOLVER_CORRECTION.md), [R4R4 boot dependency and trust boundary](APP_MODEL_RECOVERY4R4_BOOT_DEPENDENCY_AND_TRUST_BOUNDARY.md), [R4R3 resolver provenance](APP_MODEL_RECOVERY4R3_PHASE26_RESOLVER_PROVENANCE.md), and [R4R2 cache lock reconciliation](APP_MODEL_RECOVERY4R2_CACHE_LOCK_RECONCILIATION.md). The historical lock discrepancies were not re-investigated.

## 2. Resolver call graph and contract

The NativeAOT compiler emits P/Invoke stubs through `src/coreclr/tools/Common/TypeSystem/IL/Stubs/PInvokeILEmitter.cs`; that emitter requests `InteropHelpers.ResolvePInvoke` for a P/Invoke cell. The call path is:

```text
generated P/Invoke call stub
  -> InteropHelpers.ResolvePInvoke(MethodFixupCell*)
     -> cached MethodFixupCell.Target, or
     -> ResolvePInvokeSlow(MethodFixupCell*)
        -> FixupModuleCell(ModuleFixupCell*)
           -> atomically set handle 0 to sentinel 1
        -> FixupMethodCell(handle, MethodFixupCell*)
           -> ResolveGuidexosProcAddress(handle, methodName)
              -> PAL PalGetProcAddress
```

The selected implementation is in the .NET 9 `System.Private.CoreLib` source file `Internal/Runtime/CompilerHelpers/InteropHelpers.cs`. `ResolvePInvoke` is reached lazily when an unresolved generated P/Invoke cell is used; successful resolution stores the function address in the cell, so subsequent calls reuse it. The entry-point method does not itself open or own a module handle.

The corrected target contract is:

- `ResolveGuidexosProcAddress` is a `RuntimeImport("*", "PalGetProcAddress")` with `IntPtr, byte* -> IntPtr`. On x64, this matches the PAL `HANDLE, const char* -> void*` contract under the Windows-compatible ABI. The link map contains the concrete `PalGetProcAddress` implementation.
- A zero module cell is atomically changed to sentinel `1`. The target PAL table is name based and ignores that opaque handle. Other nonzero values fail with `InvalidOperationException`.
- Before dispatch, a null name or a name without a NUL within the first 256 readable bytes is rejected. Empty names are rejected. The method assumes generated fixup metadata points to readable storage; it does not validate arbitrary memory addresses.
- A null PAL result follows the common `EntryPointNotFoundException` path. The GUIDEXOS branch is selected before `#elif TARGET_WINDOWS`; it cannot retry through `Kernel32.GetProcAddress` or the Unix loader.
- The target error state is saved with `Marshal.GetLastPInvokeError()` and restored in `finally` using `Marshal.SetLastPInvokeError()`, including when resolution throws. These APIs use CoreLib's `[ThreadStatic] PInvokeMarshal.t_lastError` slot rather than the Windows TEB. A fully initialized runtime thread and exception machinery are therefore prerequisites for invocation.
- A function pointer is written to `MethodFixupCell.Target` only after a nonzero lookup result. The caller cannot proceed to invoke a null target through this path. This is source and emitted-code evidence; no live invalid-pointer test was run.

The Phase 23 shim has a static name table and no runtime table initialization requirement. Runtime startup, TLS/thread state, GC, and exception support are still required before managed code can safely run. The resolver's initialization timing and its behavior during concurrent first fixups remain dynamically untested.

## 3. Actual callers and reachability in the proof pipeline

The minimal Phase 26 `UserManagedProof/Program.cs` used in R4R5 only returns `42`; it does not make a P/Invoke. Its build proves that the corrected CoreLib is compiled and linked, not that its resolver runs.

The 41 managed-proof images in Phases 29–35 are a different set. Their projects reference `GuideXos.User`, whose `GuideXosInternalAbi` declares `DllImport("*", EntryPoint=...)` methods such as `guidexos_pal_abi_version`, `guidexos_pal_service_request`, and `guidexos_pal_persistent_storage_read`. The phase programs call SDK methods for notifications, clipboard, shell, documents, resources, and persistent storage. The phase build scripts add the corresponding names to the static PAL shim. A valid operation reaches the generated P/Invoke stub and therefore makes the resolver reachable. Some negative-input variants reject arguments in managed code before making a native call, so reachability is operation and variant specific.

R4R4 establishes that all 41 payload builds consume the Phase 26 runtime-pack path. Their existing records identify the earlier Phase 26 CoreLib, not the new R4R5 test CoreLib. No one of the 41 packaged images was rebuilt or executed here, and no per-image runtime call is claimed.

## 4. Target and host compile configuration

The retained Phase 26 CoreLib build command sets `TargetOS=guidexos`, `TargetArchitecture=x64`, `TargetsWindows=true`, `TargetsGuidexos=true`, `BuildArchitecture=x64`, `HostOS=windows`, `Platform=x64`, and `CoreCLRConfiguration=Release`. Evaluating the same project with those properties returned:

```text
DefineConstants = INPLACE_RUNTIME;SYSTEM_PRIVATE_CORELIB;_LOGGING;DEBUG;
                 TARGET_GUIDEXOS;TARGET_WINDOWS;TARGET_64BIT;TARGET_AMD64;
                 FEATURE_PERFTRACING;FEATURE_COMWRAPPERS;FEATURE_COMINTEROP;
                 NATIVEAOT;NETCOREAPP;TRACE;TARGET_64BIT;TARGET_WINDOWS
FeatureObjCMarshal = false
TargetOS = guidexos
TargetsWindows = true
TargetsGuidexos = true
```

Thus the selected conditional branch is `#if TARGET_GUIDEXOS`, before the Windows `#elif`, and is independent of `FEATURE_OBJCMARSHAL`. The C# build did not retain a compiler-produced preprocessed source file; branch selection is established from the evaluated constants, the corrected source, and the emitted binary checks below.

The host compatibility build used the same corrected source with `TargetOS=windows`, `TargetsWindows=true`, and `TargetsGuidexos=false`. Its recorded CoreLib hash is `C164034D932729B3BBF69B8065E195F5BC35A1D048E48631D8BA5976FA86C8F6` and it compiled successfully. This verifies compile separation only; it is not a host runtime test of the GUIDEXOS resolver.

## 5. Source replay and build identities

The fresh replay used the pinned .NET runtime commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, Git blob `6b246e4ee4567e2ff813bf26de6fbaa89ac2b34e`, and authenticated Phase 23 input SHA-256 `0B904E6C5720985A21DE7155D6DDB3DC84D6C8592A0FEDCCC2728395AE9B7274`.

| Item | Identity |
|---|---|
| V2 transform instructions | SHA-256 `2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304` |
| Corrected `InteropHelpers.cs` | 29,959 bytes; SHA-256 `C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D` |
| Generated patch | 4,922 bytes; SHA-256 `AA00E3ABF1D9424A7750160B04A41FE6A2B0C78B3B66FAF89CC001CA297C0BBC` |
| Target CoreLib DLL | 5,469,184 bytes; SHA-256 `31965F9CB55B396B37DF5F7799DD9F059A6298006D7181292E0C91E75EEC7941` |
| Target CoreLib PDB | SHA-256 `9323D49E4BD3C1808070AB67833A9760222C0AA9B8BB341E639273EB9C280D83` |
| Phase 26 proof image | 704,512 bytes; SHA-256 `9AE4C37508EE83E144E300C75AD4CFDC25DA7F214E2192B9E2840D1B7DE06B72` |

The qualification source-change record binds the isolated corrected source path and hash to the target CoreLib build record and output DLL hash. It does not make the old cache lock pass or establish the complete provenance of the private package/toolchain chain.

## 6. Compiled target path, PAL linkage, and host separation

The existing target image and map were rechecked with `verify_phase26_resolver_v2_binary.py`:

- `FixupMethodCell` is at `0x0000401000060E30`, `ResolvePInvokeSlow` at `0x0000401000060D50`, and the mapped `PalGetProcAddress` at `0x0000401000001AF8`.
- The emitted `FixupMethodCell` directly calls the mapped PAL symbol. No reachable Windows resolver helper was found. The target image has no native DLL imports.
- `ResolvePInvokeSlow` disassembly contains separate normal and exceptional error-restore stores (two total).
- The existing link response file contains no `/FORCE` option. The PAL object, link shim object, and syscall veneer object are the recorded target build inputs; their hashes remain as in R4R5.
- The target PE header is Windows CUI, but its PAL uses the GUIDEXOS syscall veneer, which executes `int 0x80`. A Windows subsystem label does not provide those target services.

The target CoreLib source and executable came from the isolated Phase 26 build, while the separate host CoreLib build selects the Windows resolver branch. A host-only compile therefore cannot establish the target branch's behavior. The target binary verifier establishes the compiled call path and fallback exclusion, not execution.

## 7. Dynamic execution strategy and behavior checks

**Selected strategy: C — compiled-path qualification only.**

Strategy A is not available in the current environment: the production configuration is a GUIDEXOS NativeAOT runtime, not a hosted CoreCLR application, and its PAL syscall veneer uses the target `int 0x80` interface. Strategy B is not legitimate with the existing artifacts: the resolver is a managed CoreLib method whose call path requires the target NativeAOT runtime's TLS, error state, GC, and exception support. Extracting or reimplementing that method in a host C++ harness would no longer execute the compiled production implementation. A valid harness prerequisite is a hosted GUIDEXOS runtime/PAL adapter that preserves the exact target CoreLib source and compile configuration and enters the resolver through a real generated P/Invoke stub.

The hosted PAL shim test was rerun against the exact PAL, shim, and syscall object hashes from the target build. It passed five checks: known symbol, missing symbol returns null, null name returns null, stable repeated lookup, and target shim module-argument handling. The test compared returned pointers; it did **not** call a returned pointer and records `dynamicCoreLibResolverExecution: false`.

Consequently, the following resolver behavior remains unexecuted: actual successful P/Invoke and target invocation; missing-symbol exception propagation through CoreLib; invalid module handle; null, empty, or overlong name through the actual resolver; P/Invoke error preservation across a real exception; repeated cell fixup/cache behavior; runtime initialization ordering; and proof that failure never reaches a Windows fallback at runtime. The compiled path proves no Windows fallback is linked from `FixupMethodCell`; it does not replace dynamic failure-path coverage.

## 8. Managed-proof rebuild boundary

The Phase 26 V2 transform is a source input to the Phase 26 runtime pack. If an owner later authorizes it, the minimum qualification rebuild is:

1. Reconstruct and authenticate the pinned runtime source through Phases 21–23, apply the accepted Phase 26 V2 transform and thread/startup edits, then build the CoreLib/runtime pack.
2. Rebuild all 41 Phase 29–35 managed-proof images against that exact pack and record actual EXE hashes.
3. Regenerate all 41 GXMI descriptors and managed-artifact identity sources from those images.
4. Rebuild the .NET 7 kernel because the 41 digests are compiled into its allowlist.
5. Regenerate Candidate A/B RDSK v1/v2 and ESP packages, then rerun package and identity audits.

No proof-image package, compiled allowlist, kernel, RDSK, ESP, or candidate identity was regenerated in R4R5R1. A changed CoreLib input does not prove every final EXE digest changes; each rebuilt byte sequence must be measured.

## 9. Proposed versioned source-evidence contract

The historical cache lock remains unchanged (SHA-256 `2B9C3ADE7DEF3FB11CEB7D8627859E622F83ECFD81BF90475D279257B211A659`). R4R2 records 14 mismatched hashes among 54 entries, an expected 54 versus actual 53 modified-file inventory, and six absent generated paths without hashes. This phase did not repeat that reconciliation. The following is a proposal for a separate record, not a replacement baseline and not an automatic input to the production verifier.

An independently reviewable `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` record should bind:

| Contract section | Proposed content and current support |
|---|---|
| Upstream source | Pinned runtime commit, repository identity, relevant Git blob IDs, raw source hashes, and normalized line-ending representation. R4R2/R4R3 independently support the pinned commit and the CoreLib blob/input identity. |
| Ordered transforms | Phase 21 `apply_phase21_patch.ps1` SHA-256 `069F38F74C5CC47D465701D5A83D47C8DA7496EC45FF3C1D04DA69744E0064EB`; Phase 22 `apply_phase22_patch.ps1` SHA-256 `573C6E35D43C7151B6EEBE137B1805F35F21FC7A2DF01697F8FB45E546B4672E`; Phase 23 `apply_phase23_ilc_patch.ps1` SHA-256 `A40664B56853F4D6795BE215CF16DB50315DA37DDF5BDDE9C93A8FEB1D78169D`; exact order and Phase 23's 32-file output record; Phase 26 V2 transform instructions hash, exact input/output hashes, and generated patch hash. Current V2 identities are replayed; owner authorization is absent. |
| Constructed source tree | Exact inventory and raw hashes for the supported 53 modified tracked source files and five repository templates, with upstream/patch ownership and EOL representation. R4R2's independent replay supports those counts and templates; it does not authorize the old 54-entry lock. |
| Generated build inputs | Only generated files proven necessary for the selected build stage, with generator identity, inputs, outputs, and hashes. The six old lock paths have no hashes and are not accepted as evidence by existence alone. |
| Runtime package | Per-file package manifest and exact hashes for CoreLib/ILCompiler/private runtime packages, native PAL and shim inputs, plus compiler, SDK, linker, and environment identities. The complete package/toolchain chain remains missing. |
| Source-to-build binding | CoreLib source hash and PDB document checksum bound to CoreLib DLL/PDB hashes; pack manifest bound to exact package contents; each of the 41 build records bound to that pack and final executable hash. R4R5 records the test CoreLib source/output hashes, but the complete independent chain and all 41 updated records do not exist. |
| Rejection rules | Reject wrong upstream revision/blob, changed transform, wrong order, missing/extra/substituted files, unexpected EOL, absent generated input, package mismatch, and output not bound to the recorded source/build. The replay tests exercise several source/transform/revision rejection cases; a full independent verifier remains to be implemented. |

The contract must be generated from authenticated inputs and replayed cleanly by an independent verifier. It must leave the old lock byte-for-byte intact and must not change the production verifier to accept the proposal automatically.

## 10. Exact provenance gaps and owner decisions

Still missing before production source verification:

1. Independent owner acceptance of `phase26-resolver-correction-v2` as a source transform.
2. Separate owner selection of a new versioned source-evidence baseline.
3. Clean replay of the complete ordered Phase 21–26 source construction, including the 53-file inventory, five templates, thread/startup changes, and any build-generated inputs.
4. Content hashes and provenance for the runtime package, toolchain, and only-required generated outputs; a complete source-to-build link for CoreLib and each of the 41 images.
5. An independent verifier that rejects missing, substituted, or unexpected inputs and then feeds the existing production source gate without weakening it.
6. A supported hosted target runtime/PAL test environment for dynamic resolver integration.

These are separate owner decisions: accept/reject the code transform; select a replacement provenance contract; and approve a hosted test boundary. None is granted by this report. Production source authorization, signing-key enrollment, candidate approval, and guest acceptance remain unapproved.

## 11. Qualification commands and results

| Check | Command/result |
|---|---|
| Deterministic V2 replay | `python Tools/Phase26/replay_phase26_resolver_v2.py --runtime-source-root out/rt --output-dir out/recovery4r5/qualification-report-r4r5r1/replay --instructions Tools/Phase26/phase26_resolver_v2.transform.json` — exit 0, `sourceVerified: true`; corrected source hash `C257C30E…4623D4D`. |
| Phase 26 replay/regression tests | `python -m unittest discover -s Tests/Phase26 -v` — 5/5 pass. Added fixed expected output hash and wrong-runtime-revision rejection coverage. |
| Phase 35 map regressions | `python -m unittest discover -s Tests/Phase35VerifierTests -v` — 6/6 pass. |
| Ed25519 candidate-approval workflow | `python Tools/AMCONV2G/test_candidate_approval.py` — 8/8 pass. |
| Target binary verification | `python Tools/Phase26/verify_phase26_resolver_v2_binary.py --image out/recovery4r5/qualification-build3/managed-proof/publish/guideXOS.UserManagedProof.exe --map out/recovery4r5/qualification-build3/managed-proof/guidexos.map --objdump C:/mingw64/bin/objdump.exe --output-dir out/recovery4r5/qualification-report-r4r5r1/compiled-path` — exit 0; direct PAL call, no reachable Windows fallback, no native DLL imports, two error-restore stores. |
| Hosted PAL shim | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File Tools/Phase26/run_phase26_pal_shim_host_test.ps1 -BuildRoot out/recovery4r5/qualification-build3/phase26-runtime-pack/_phase26-build -OutputRoot out/recovery4r5/qualification-report-r4r5r1/pal-shim-host-test` — exit 0; five PAL-table checks; no CoreLib resolver execution. |
| Target compile properties | `dotnet msbuild <isolated runtime>/src/coreclr/nativeaot/System.Private.CoreLib/src/System.Private.CoreLib.csproj -getProperty:DefineConstants,FeatureObjCMarshal,TargetOS,TargetsWindows,TargetsGuidexos` with the Phase 26 properties — GUIDEXOS and Windows symbols present; `FeatureObjCMarshal=false`. |
| Host compatibility | Existing R4R5 host CoreLib build record — restore/build exit 0 with `TargetsWindows=true`, `TargetsGuidexos=false`; compile compatibility only. |

No 41-image rebuild, dynamic CoreLib resolver execution, QEMU, QAC, hardware run, package approval, signing, or push occurred.

## 12. Separate qualification states

| Qualification state | Result |
|---|---|
| Source replay verified | Yes — pinned source, V2 transform and output hash replayed; five focused tests pass. |
| Target compiled path verified | Yes — direct PAL call, no Windows fallback/import, error restore in emitted code. |
| PAL shim dynamically executed | Yes — standalone exact target PAL/shim/syscall objects passed the hosted shim test. |
| CoreLib resolver dynamically executed | **No** — no real managed call reached the corrected resolver. |
| Runtime integration verified | **No** — full startup, exception, failure and target invocation paths remain untested. |
| Production provenance authorized | **No** — historical lock remains discrepant; proposed contract is not selected or implemented. |
| Production boot candidate approved | **No** — none was rebuilt or approved. |

## 13. Recommended next qualification phase

Create a separately reviewed hosted GUIDEXOS test runtime that uses the exact corrected CoreLib source and target compile definitions, enters resolution through ordinary generated `[DllImport("*")]` cells, and supplies only the documented host PAL services needed for initialization and exception handling. It must exercise successful lookup and invoke the returned function, missing symbol, invalid handle, supported malformed-name cases, error preservation on normal and exceptional exits, and repeated cell use while proving no Windows fallback. The harness must retain the production resolver and fail if its source or compile flags change. If a representative hosted PAL cannot be provided, keep this result at compiled qualification until a separately authorized runtime environment exists.

In parallel, prepare the proposed versioned source-evidence record and independent verifier for owner review. Do not authorize the transform or use this evidence to rebuild/approve AMCONV3B candidates.
