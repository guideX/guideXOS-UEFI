# guideXOS UEFI APP_MODEL — RECOVERY4R5R2 Resolver Qualification Decision

**Outcome: `RECOVERY4R5R2_REVIEW_READY_WITH_DYNAMIC_GAP`**

**Disposition:** Phase 26 V2 has no identified material source or compiled-path defect and is ready for owner review as a proposed transform. The actual CoreLib resolver has not executed in a representative target runtime. This is not production acceptance, source authorization, or boot-candidate approval.

**Date:** 2026-12-15

## 1. Baseline, scope, and preservation

| Item | Result |
|---|---|
| Checkout / branch | `D:\dev\guideXOSUEFI_APP_MODEL` / `APP_MODEL` |
| Expected and observed starting HEAD | `250a4e36802de0c90172b0ca41f760e8fa95e27b` |
| Technical qualification ending HEAD, before this report commit | `250a4e36802de0c90172b0ca41f760e8fa95e27b` |
| Branch relation | Two commits ahead of `origin/APP_MODEL` at start |
| Pre-existing worktree items | Preserved modified `Tools/Phase35/__pycache__/phase35_flags.cpython-312.pyc` and untracked bytecode under `Tests/Phase26`, `Tests/Phase35VerifierTests`, `Tools/AMCONV2G`, `Tools/Phase26`, and `Tools/Phase35` |
| Existing R4R5 source, evidence, and ignored build outputs | Preserved; no cleanup or production package rebuild |
| Historical runtime checkout | `out/rt` at pinned commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`; its Phase 21–23 cache is modified and was not treated as a clean authenticated V2 input |
| QEMU, QAC, physical UEFI, signing, candidate approval, push | None |

The review covered the R4R5 and R4R5R1 reports, the R4R4 trust-boundary report, the R4R2 lock reconciliation, the V2 transform and replay tests, retained compiled-path and PAL-shim evidence, and the corrected source snapshot. No prior accepted replay, binary, or PAL-shim test was repeated.

## 2. Evidence inherited from R4R5 and R4R5R1

The accepted offline evidence establishes these facts:

- V2 replays deterministically from the pinned .NET runtime commit and authenticated Phase 23 `InteropHelpers.cs` input. The corrected complete source is 29,959 bytes with SHA-256 `C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D`; the transform instructions hash is `2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304`. The focused replay/regression suite passed 5/5 in R4R5R1, including deterministic output and rejection of wrong revision, changed source, changed transform, and missing source.
- The Phase 26 GUIDEXOS CoreLib and proof image compiled from the isolated corrected source. The target CoreLib assembly SHA-256 is `31965F9CB55B396B37DF5F7799DD9F059A6298006D7181292E0C91E75EEC7941`; the linked `guideXOS.UserManagedProof.exe` is `9AE4C37508EE83E144E300C75AD4CFDC25DA7F214E2192B9E2840D1B7DE06B72`. Retained target build properties select `TARGET_GUIDEXOS` and `TARGET_WINDOWS` while `FEATURE_OBJCMARSHAL=false`. The separate Windows host build selects `TARGET_WINDOWS` without GUIDEXOS and is compile compatibility evidence only.
- The target map SHA-256 is `CB670886D9049115AE68143BBC452A6D6539F985A464F22616AE37246B1ADCDB`; `PalGetProcAddress` is at `0x0000401000001AF8`. The map and disassembly show `FixupMethodCell` calling that symbol. The checked target image has no reachable Windows resolver fallback and no native DLL imports. The emitted `ResolvePInvokeSlow` has distinct normal and exceptional P/Invoke-error restoration paths. The verifier and original build records are preserved under `docs/evidence/recovery4r5/phase26-resolver-v2/` and `out/recovery4r5/`.
- The hosted PAL-shim test passed its five name-table checks using the target PAL/shim/syscall objects: known symbol, missing symbol, null name, repeat lookup, and documented opaque-module handling. Its executable SHA-256 is `74C69ADED776BD99AF97429D9224063E0A5562A2367A50975BE7A6EE09CCEA35`. It compared addresses and did not invoke one. It did not enter CoreLib.
- The build logs include the pinned ILCompiler `NU1903` package warning and `LNK4210` CRT initializer warning. They are not resolver-specific defects, but remain toolchain/package review items.

These are replay, build, compiled-path, and PAL-shim results. None is evidence that the managed CoreLib resolver executed. The original R4R5/R4R5R1 reports remain the detailed evidence records; this report does not reassert a new build or test run.

## 3. Real resolver boundary and callers

The production method is `InteropHelpers.ResolvePInvokeSlow` in the transformed .NET 9 `System.Private.CoreLib`. NativeAOT-generated P/Invoke stubs call `InteropHelpers.ResolvePInvoke`; that method uses a cached method-cell target when present and otherwise enters `ResolvePInvokeSlow`, which fixes the module cell and calls `FixupMethodCell`. The production V2 source and transform are retained at [InteropHelpers.phase26-resolver-v2.cs](evidence/recovery4r5/phase26-resolver-v2/InteropHelpers.phase26-resolver-v2.cs) and [phase26_resolver_v2.transform.json](../Tools/Phase26/phase26_resolver_v2.transform.json).

The 41 Phase 29–35 proof images are built against Phase 26 runtime packs. Their `GuideXos.User` APIs declare `DllImport("*")` calls for PAL entry points, and successful native-backed operations reach generated P/Invoke stubs and therefore this resolver. Some negative-input variants reject input in managed code before making the native call, so reachability depends on the operation and variant. R4R4/R4R5R1 build records say `managedExecution: false`; the 41 images were not run. The standalone Phase 26 `UserManagedProof` returns `42` and makes no P/Invoke. Thus the 41 images exercise the resolver in their intended call graph, but retained evidence does not establish that any of them actually exercised it at runtime.

The target's actual call boundary is:

```text
generated NativeAOT P/Invoke stub
  -> ResolvePInvoke(MethodFixupCell*)
  -> ResolvePInvokeSlow(MethodFixupCell*)
  -> FixupModuleCell(ModuleFixupCell*)
       zero handle -> atomic sentinel 1
  -> FixupMethodCell(handle, MethodFixupCell*)
  -> RuntimeImport("*", "PalGetProcAddress")
  -> target PAL name table -> in-image function address or null
```

The CoreLib import uses `IntPtr`/`byte*` arguments and an `IntPtr` result, matching the x64 pointer-sized `HANDLE`/`const char*`/`void*` PAL signature under the selected Windows-compatible x64 ABI. The GUIDEXOS shim ignores the opaque module slot and returns statically linked in-image function addresses. It does not open, own, or release dynamic library handles. `FixupModuleCell` sets a zero handle to sentinel `1`; `FixupMethodCell` rejects any other handle. A null PAL result becomes `EntryPointNotFoundException`. The V2 target branch precedes `#elif TARGET_WINDOWS` and does not depend on `FEATURE_OBJCMARSHAL`, so the resolver failure path cannot select the Windows fallback in the target build.

V2 bounds scanning to 256 readable bytes and accepts a nonempty name up to 255 bytes. This prevents an unbounded scan for trusted generated fixup metadata; it does not establish that an arbitrary non-null pointer is mapped memory. The normal runtime metadata contract supplies readable names. `ResolvePInvokeSlow` saves and restores the P/Invoke error state in `finally` for GUIDEXOS. CoreLib implements that state with a thread-static field, so a live invocation also depends on initialized thread state and working NativeAOT exception handling.

## 4. Dynamic execution feasibility and bounded attempt

**No authentic dynamic CoreLib-resolver test was performed.** No technically credible offline route is available from the retained artifacts and current host:

1. The production image is a GUIDEXOS NativeAOT image, not a hosted CoreCLR app. The GUIDEXOS PAL syscall veneer uses the target `int 0x80` ABI. A Windows executable header does not supply that target execution environment.
2. The available Windows CoreLib build compiles the Windows resolver branch (`TARGET_GUIDEXOS=false`). Calling it cannot establish the GUIDEXOS dispatch behavior.
3. The resolver is managed CoreLib code and relies on NativeAOT thread state, GC, exception support, and generated fixup cells. Linking or extracting its logic into a host C++ harness would not invoke the production resolver through its real managed-to-native call path.
4. A genuine host route would require a supported hosted GUIDEXOS runtime/PAL adapter that keeps the exact target CoreLib source and target compile definitions, initializes authentic runtime state, and enters through an ordinary generated P/Invoke stub. No such runtime host or adapter is present in the retained toolchain. Producing one here would require inventing a runtime environment or modifying the resolver boundary, which would not be representative evidence.

The prior PAL-only hosted test was not rerun or relabeled. This phase did not use QEMU, QAC, or hardware, as expressly excluded. The investigation stops at the architectural boundary above.

### Exact dynamic qualification still required

Before an Outcome A claim, run a bounded test in a supported GUIDEXOS target runtime or independently authenticated hosted target runtime/PAL adapter. It must use the actual production V2 CoreLib source and target compile flags, invoke the resolver through generated P/Invoke cells, and retain a source/build identity link between the tested binary and production CoreLib. Exercise:

1. A known symbol lookup and invocation of its returned in-image function pointer.
2. Missing symbol returning through the real CoreLib path as the expected `EntryPointNotFoundException`, with no Windows or host-loader fallback.
3. Invalid module handle rejection; null, empty, and over-255-byte names through the real resolver; and failure propagation without leaving a nonzero method-cell target.
4. Repeated successful lookup/cell use and the expected cached target behavior.
5. Correct x64 argument/result pointer width and calling convention, including actually calling the known target address.
6. P/Invoke error-state restoration on successful resolution and on a thrown resolution failure, after runtime thread and exception facilities are initialized.

The existing compiled map already establishes that the Windows fallback is absent from the inspected target resolver path; dynamic testing should verify the real target call reaches the PAL for both success and failure and that failure propagates without a state-corrupting side effect. If this supported environment remains unavailable, the result remains Outcome B. No resolver-only evidence justifies reusing existing candidate identities.

## 5. Independent architectural review

An independent coding-agent review was obtained from a reviewer who did not author the V2 correction. The reviewer read the corrected source, V2 transform, PAL declaration/shim, and CoreLib P/Invoke error-state implementation. No files were changed and no tests were run as part of that review.

**Findings:** no concrete material defect was identified in the stated GUIDEXOS x64 static in-image resolver contract. The reviewer confirmed the target branch ordering and independence from `FEATURE_OBJCMARSHAL`; pointer-sized ABI agreement; sentinel initialization and invalid-handle rejection; bounded name behavior; missing-symbol exception; and `try/finally` restoration of thread-local P/Invoke error state. No source-level failure-propagation defect or evidence of runtime-state corruption was found. This supports a review-ready technical disposition, not a claim of dynamic correctness.

**Unresolved objections:** actual managed-to-native invocation and returned-pointer calling behavior; thread-local state and exception readiness during first fixup; error restoration across a live exception; missing-symbol propagation; invalid handle and malformed-name behavior; repeated/cached or concurrent first-fixup behavior; and actual runtime initialization ordering. The pointer scan assumes normal generated metadata points to readable storage and cannot safely probe arbitrary invalid addresses. These are runtime verification gaps, not observed failures.

## 6. Technical disposition

**Selected conclusion: B — Compiled qualification sufficient for owner review, with a documented dynamic gap.**

The available offline evidence is complete for the bounded source-replay, target-build, emitted-call-path, fallback-exclusion, and PAL-shim scope established in R4R5/R4R5R1. Independent review found no concrete material resolver defect. Authentic dynamic CoreLib execution is unavailable without a supported target runtime/PAL host, QEMU, or hardware; the latter execution routes were excluded. The gap and the test needed to close it are explicit above.

This disposition does not authorize Phase 26 V2 for production. If the owner authorizes advancement without dynamic execution, the accepted risk is that real CoreLib exception, TLS/error-state, initialization, invalid-input, and function-pointer behavior remains unproven despite source and compiled-path evidence. It does not authorize production source status, candidate rebuilds, candidate approval, signing, or boot acceptance.

## 7. Proposed source-evidence contract: `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1`

This is a versioned contract proposal for owner review, not a generated or accepted record. It is intended to replace no historical lock. A conforming record and independent verifier must bind these layers:

| Contract section | Required content and verification |
|---|---|
| Pinned upstream | Repository identity and pinned .NET 9 runtime commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`; Git tree/blob identities; exact raw source bytes and line-ending representation for every source input. The complete clean source inventory, including unchanged upstream inputs consumed by the build, must be content addressed. |
| Ordered source construction | Exact Phase 21 script SHA-256 `069F38F74C5CC47D465701D5A83D47C8DA7496EC45FF3C1D04DA69744E0064EB`, Phase 22 script `573C6E35D43C7151B6EEBE137B1805F35F21FC7A2DF01697F8FB45E546B4672E`, and Phase 23 script `A40664B56853F4D6795BE215CF16DB50315DA37DDF5BDDE9C93A8FEB1D78169D`, applied in that order with each stage's input and complete output inventory; Phase 23's 32-file result; then Phase 26 V2 instruction, replay-tool, input, output, and patch identities. The current replay tool SHA-256 is `0F499F0EDD5526F492CB83F906BC42C6E62D9FBEE7C92F74F651E349EA59D34D`; V2 instruction hash is `2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304`, corrected source hash is `C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D`, and generated patch hash is `AA00E3ABF1D9424A7750160B04A41FE6A2B0C78B3B66FAF89CC001CA297C0BBC`. Include the applicable Phase 26 thread/startup transformations and their exact source identities, not only the resolver file. |
| Complete source inventory and templates | Per-path raw SHA-256, byte length, source stage, upstream blob or transform ownership, and EOL representation for the complete resulting source tree used by the selected build. Explicitly inventory these five source templates and their retained lock hashes: `src/coreclr/gc/env/gcenv.guidexos.inl` — `5CDA443C594151A0B5F2AAE4B5C942C62907AC2E343A74FE72A93786DB466032`; `src/coreclr/gc/guidexos/gcenv.guidexos.cpp` — `5EC86639BFEDE33F2334BF47F1CDBB63A4AD4D0C13BD8B5F522DFD1746261817`; `src/coreclr/nativeaot/Runtime/guidexos/AsmOffsets.cpp` — `9FD182583152263AD42C85AC215584AC616C3CBC5EE537FBDFCB152CF9DA2625`; `src/coreclr/nativeaot/Runtime/guidexos/GuidexosGcPal.h` — `6941FA435D25E44F981321C21DBBE1B50366AD9F38900F7E274D8321144FD881`; and `src/coreclr/nativeaot/Runtime/guidexos/PalRedhawkInline.h` — `13E5E76C97816E215487B20B55FCB587E2298DAE7495B16A4F4565808FCC6500`. Missing, extra, changed, or substituted paths fail closed. |
| Generated outputs | For each generated file that is an actual build input, record its generator/tool identity, complete inputs, output path, size, and content hash. Do not accept a path merely because it exists. The six generated paths in the old cache lock have no hashes and are absent: `.../phase27-managed-service-proof/success-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll` and `.xml`; `.../phase28-managed-sdk/success-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll` and `.xml`; and `.../phase30-managed-clipboard/oversize-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll` and `.xml` (all prefixed by `src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/`). They remain unresolved legacy entries, not promoted into this contract by assumption. |
| Private runtime pack and toolchain | Per-file hashes and package identities for the Phase 23 private inputs, corrected Phase 26 runtime pack, CoreLib and PDB, ILCompiler/NativeAOT packages, SDK, compiler, linker, Windows SDK, native PAL/shim/syscall objects, response files, build scripts, environment/configuration, and any post-link operation. Bind exact commands and tool versions to the outputs. A missing runtime pack or package input fails closed. |
| Source-to-CoreLib build edge | Bind corrected CoreLib source/document checksum and the complete source manifest to the exact CoreLib DLL/PDB and runtime-pack content manifest. Bind the target properties (`TargetOS=guidexos`, x64, both `TargetsWindows=true` and `TargetsGuidexos=true`, Release) and exact native link inputs/map/image. Record host compatibility build separately; do not treat it as target runtime evidence. |
| Forty-one managed proof identities | Include one explicit row for each Phase 29–35 proof image (phase totals 5, 9, 5, 3, 5, 5, and 9 respectively): project/source revision; runtime-pack identity; compiler/build record; final EXE SHA-256; matching GXMI descriptor hash; and exact stage/RDSK path. Existing candidate audits/build records contain prior identities, but those rows point to the earlier Phase 26 CoreLib, not V2. The contract must record measured rebuilt outputs and cannot inherit those old digests. |
| Kernel allowlist dependency | Bind the exact set of 41 EXE identities and generated identity-source hash to the .NET 7 kernel build, compiled allowlist, kernel output hash, and verifier results. Prove set equality between the 41 rebuilt EXEs, descriptors, both RDSK payload sets, and the kernel allowlist; reject missing, duplicate, or substituted identities. Keep the separate .NET 7 kernel NativeAOT lineage explicit. |
| RDSK and package closure | Hash every file in each full RDSK source tree, including resources outside the 41-image overlay; bind staging/generator commands, RDSK v1/v2 outputs, loader and kernel inputs, exact ESP files, audits, and final package hashes. The old count of 595 files (41 EXE/GXMI pairs plus 513 preserved paths) is a comparison clue, not source authentication. |
| Independent replay and trust anchor | A verifier independent of the record generator must reconstruct from the pinned upstream and ordered reviewed changes, hash every input/output, verify all dependency edges, and fail on missing/extra/substituted data. The proposed record cannot establish its own trust from generated outputs: its authority must come from owner-approved source/transform identities and an independently verified clean replay. Any signature authenticates a digest chosen by an authorized external key; output hashes alone do not authorize the source contract or production candidates. |

The historical cache-recovery lock remains byte-for-byte unchanged (SHA-256 `2B9C3ADE7DEF3FB11CEB7D8627859E622F83ECFD81BF90475D279257B211A659`). Its original discrepancies remain explicit: **14** mismatched hashes, **54** listed tracked entries versus **53** actual modified tracked source files, and **six** missing generated paths with no content hashes. The five templates are tracked separately by the old lock; none of these counts is silently rewritten to make the old lock pass.

### Authorization and activation gates

To activate this contract as a production source gate, the owner must separately:

1. Accept or reject `phase26-resolver-correction-v2` as a proposed source transformation.
2. Approve the `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` fields, trust anchor, fail-closed rules, and the verifier's role in the production source gate. The new record remains `proposed` until the verifier validates a clean replay.
3. Authorize a clean reconstruction from the pinned upstream and ordered Phases 21–26 inputs, with an independent reviewer verifying the source inventory, private toolchain/runtime-pack identities, and every source-to-output dependency above.
4. Separately authorize a representative hosted/target runtime execution if one becomes available. This test result does not follow from source-contract activation.
5. After all source and rebuild gates pass, make separate production candidate and signing decisions. No historical hash pin, production Ed25519 key, or candidate approval is changed by this proposal.

## 8. Minimum remaining rebuild and qualification sequence

1. Obtain owner decisions on the V2 transformation and contract proposal. Keep the original cache lock and candidate pins unchanged.
2. Reconstruct the .NET 9 runtime from the pinned clean source using the ordered Phase 21–23 changes, Phase 26 V2, and the exact applicable thread/startup changes. Generate the full content-addressed source, template, private runtime-pack, and toolchain record; have an independent verifier replay it.
3. Build the corrected target CoreLib/runtime pack from those authenticated inputs. Run the exact dynamic resolver qualification in §4 on a supported target or hosted target runtime when available; otherwise report the dynamic gap and retain Outcome B.
4. Rebuild all 41 Phase 29–35 managed proof images against that exact runtime pack; measure each EXE and GXMI identity and run managed-artifact closure checks.
5. Regenerate the 41-entry managed-artifact identity source and rebuild the .NET 7 kernel/allowlist. Verify exact identity-set equality.
6. Reconstruct and hash every RDSK source path, regenerate Candidate A/B RDSK v1/v2 and ESP packages, and rerun package, audit, and provenance verification. Do not reuse current kernel/RDSK/ESP identities unless an independently verified rebuild proves byte identity.
7. Only after source and package gates pass, request the separately authorized candidate approval/signature and downstream guest or hardware qualification. No such step was run here.

## 9. Final decision

**`RECOVERY4R5R2_REVIEW_READY_WITH_DYNAMIC_GAP`** — V2 is source- and compiled-path qualified for owner review, and an independent architectural review found no material defect. The actual CoreLib resolver remains dynamically unexecuted because no representative offline target runtime/PAL host is available. The exact test needed to close that gap is specified above. The proposed provenance contract preserves the historical lock and makes its discrepancies explicit; owner authorization and independent clean reconstruction remain required. V2 is not approved for production, and no candidate is approved.
