# guideXOS UEFI APP_MODEL — RECOVERY4R5 Phase 26 Resolver Correction

**Outcome: `RECOVERY4R5_RESOLVER_CORRECTION_PARTIAL`**

**Status:** Proposed implementation ready for owner review; not production-authorized.

**Date:** 2026-12-14

## 1. Baseline and preservation

| Item | Result |
|---|---|
| Checkout / branch | `D:\dev\guideXOSUEFI_APP_MODEL` / `APP_MODEL` |
| Expected and observed starting HEAD | `d6f45b0f07b8f094579363a036554234d043e9de` |
| Ending HEAD at evidence capture, before the R4R5 local commit | `d6f45b0f07b8f094579363a036554234d043e9de` |
| Initial tracked worktree | Clean |
| Pre-existing untracked item | `Tools/AMCONV2G/__pycache__/`; preserved |
| Original runtime checkout | `out/rt` remained unchanged; pinned HEAD `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3` |
| Push, QEMU, QAC, signing, candidate approval | None |

R4R2, R4R3 and R4R4 reports and the historical Phase 26 source patch were retained. The corrected implementation is a new `phase26-resolver-correction-v2` transform; the rejected historical transform and source locks were not rewritten. Runtime build and binary outputs stayed under ignored `out/recovery4r5/`.

## 2. Defect and resolver contract

The R4R3 transform placed `ResolveGuidexosProcAddress` under `FEATURE_OBJCMARSHAL`. That feature is disabled in the Windows+GUIDEXOS target configuration, so the PAL dispatch was compiled out. The zero-result path could then use Windows `GetProcAddress`, even though GUIDEXOS has no Windows loader. The new implementation puts GUIDEXOS dispatch first under `#if TARGET_GUIDEXOS`, before the existing `#elif TARGET_WINDOWS`; it does not enable or depend on `FEATURE_OBJCMARSHAL`.

The target contract established from the pinned runtime, `PalRedhawk.h`, the Phase 23 shim and the Phase 26 build is:

- The CoreLib import is `[RuntimeImport("*", "PalGetProcAddress")]`, with `IntPtr`/`byte*` arguments. The PAL declaration is `void* PalGetProcAddress(HANDLE module, const char* functionName)`. On the x64 Windows-compatible ABI, `HANDLE` is pointer-sized and the mapped call uses the expected x64 argument registers.
- GUIDEXOS module cells use `1` as an explicit name-table sentinel. A zero cell is initialized with `Interlocked.CompareExchange`; a nonzero handle other than `1` fails with `InvalidOperationException`. No dynamic-library handle is opened, owned or released.
- Names come from runtime fixup metadata. The resolver rejects a null, empty or non-NUL-terminated-within-255-byte name before dispatch. As with the pre-existing unsafe runtime metadata contract, this bounds scanning but does not validate that an arbitrary address is mapped.
- The target PAL shim is a static table in `Tools/Phase23/guidexos_link_shim.cpp`. It ignores the opaque module argument, returns a linked in-image function address for known names, and returns null for a null or missing name. The target build links this shim; the map contains `PalGetProcAddress`.
- A missing PAL result reaches the common `EntryPointNotFoundException` path. It cannot fall through to Windows or Unix host loader APIs. GUIDEXOS error preservation uses `GetLastPInvokeError`/`SetLastPInvokeError` in a `finally`; the original Windows and Unix resolver branches and Windows system-error preservation remain selected for their host targets.
- The table is compiled into the image and requires no runtime module-table initialization. The target proof build has no native DLL imports.

The pinned runtime PAL header declares `PalGetProcAddress`, and its Windows and Unix PAL implementations exist. The pinned runtime has no GUIDEXOS PAL implementation; the already-used Phase 23 link shim supplies the target implementation as a Phase 26 native overlay. The Phase 26 linker map and hosted shim test verify that this concrete implementation is available. No always-success resolver or arbitrary fallback address was added.

## 3. Versioned transform and deterministic replay

The V2 transform is [phase26_resolver_v2.transform.json](../Tools/Phase26/phase26_resolver_v2.transform.json). The authenticated Phase 23 input, corrected complete source, and exact replacement output are retained as [InteropHelpers.phase23-input.cs](evidence/recovery4r5/phase26-resolver-v2/InteropHelpers.phase23-input.cs), [InteropHelpers.phase26-resolver-v2.cs](evidence/recovery4r5/phase26-resolver-v2/InteropHelpers.phase26-resolver-v2.cs), and [InteropHelpers.phase26-resolver-v2.patch](evidence/recovery4r5/phase26-resolver-v2/InteropHelpers.phase26-resolver-v2.patch). The replay and qualification tooling is in `Tools/Phase26/` and the focused tests are in `Tests/Phase26/`.

| Input or output | Identity |
|---|---|
| Pinned runtime commit | `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3` |
| Pinned Git blob for `InteropHelpers.cs` | `6b246e4ee4567e2ff813bf26de6fbaa89ac2b34e` |
| Pinned source SHA-256, LF bytes | `6C1BEB27D5BEB17A97A5A2B39F149C8131E0A254F7A845EFE7C6E059E0EDED50` |
| Phase 23 input SHA-256, CRLF bytes | `0B904E6C5720985A21DE7155D6DDB3DC84D6C8592A0FEDCCC2728395AE9B7274` |
| V2 transform instructions SHA-256 | `2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304` |
| Corrected `InteropHelpers.cs` SHA-256, CRLF bytes | `C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D` |
| Corrected source size | 29,959 bytes |
| Generated patch SHA-256 / size | `AA00E3ABF1D9424A7750160B04A41FE6A2B0C78B3B66FAF89CC001CA297C0BBC` / 4,922 bytes |

Replay reads the Git blob at the pinned commit, authenticates its bytes, converts its line endings to the recorded Phase 23 input representation, then applies exact single-hit V2 replacement instructions. This replay authenticates the `InteropHelpers.cs` input and the replacement; it does not replay or re-attest the other Phase 21–23 runtime source changes. It rejects wrong commit/blob/source/instructions, wrong line endings, missing or duplicate anchors, and failed post-transform invariants. Its stable output inventory is the Phase 23-formatted input, corrected source, patch and `replay.json`. The qualification wrapper compared the isolated source tree before and after build: the only changed runtime source file was `InteropHelpers.cs`, from `80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1` to the corrected hash above. The copied pre-build runtime tree itself remains subject to R4R2's 53/54 source-lock discrepancy and was not re-authenticated by this phase.

The four focused replay tests passed: deterministic replay; rejection of altered source; rejection of altered transform instructions; and rejection of a missing runtime source. Full replay output is in [replay.json](evidence/recovery4r5/phase26-resolver-v2/replay.json); the qualification source-change record is [qualification.json](evidence/recovery4r5/phase26-resolver-v2/qualification.json).

## 4. Isolated target and host build evidence

The Phase 26 qualification copied the pinned runtime into `out/recovery4r5/qualification-robocopy/runtime-source`, changed only the copied `InteropHelpers.cs`, and built from that copy. An initial attempt used archived compile commands naming MSVC 19.51 alongside the installed 19.52 headers and failed with `STL1001`. The isolated builder was adjusted to accept the runtime source and dotnet roots and to retarget recorded native compile commands to the selected installed compiler. The successful build used Visual Studio 18 Community, MSVC `14.52.37025` (`cl.exe` product version `14.52.37032.0`), Windows SDK `10.0.26100.0`, target `guidexos-x64`, Release. It did not use `/FORCE:UNRESOLVED`.

The build completed CoreLib with zero warnings and zero errors. The Phase 26 managed-proof link produced:

- Corrected target CoreLib assembly SHA-256: `31965F9CB55B396B37DF5F7799DD9F059A6298006D7181292E0C91E75EEC7941`.
- `guideXOS.UserManagedProof.exe`: 704,512 bytes; SHA-256 `9AE4C37508EE83E144E300C75AD4CFDC25DA7F214E2192B9E2840D1B7DE06B72`.
- GUIDEXOS map SHA-256: `CB670886D9049115AE68143BBC452A6D6539F985A464F22616AE37246B1ADCDB`.
- `PalGetProcAddress` resolved in the map at `0x0000401000001AF8`; `FixupMethodCell` at `0x0000401000060E30`; `ResolvePInvokeSlow` at `0x0000401000060D50`.
- PAL, link-shim and syscall object SHA-256 values: `8FE44BBD4B41CB27B1817FA6E72AF36F9E4247A105500A4A394F2BBB4DE5841E`, `2CE9E7FF209841F1ACBA72BCE380761F02E5783EA6158CD40BA28AA7FB7BB871`, and `67BC040CC6CFFEAA628132D2E9657639A49BB05189C127C7F9BABB7ADEA7820E`.

The linker map and binary disassembly were checked independently. `FixupMethodCell` calls the mapped PAL symbol directly; its emitted code compares the module handle with `1`, rejects a nonpositive validated name length, and sends a zero result to exception handling. The target call path does not call the Windows mangling/suffix helpers or `Kernel32.GetProcAddress`; the image has no native DLL imports. `ResolvePInvokeSlow` has separate normal and exception funclets that restore the saved P/Invoke error; two restore stores were observed. The verifier reported `compiledPathVerified: true`, no reachable Windows fallback, and no native DLL imports. The retained [link response file](evidence/recovery4r5/phase26-resolver-v2/phase26-link.rsp), SHA-256 `960D5763832EE57D58C74E053580DA4D04A6F4A60AD98F8CB98DCB0F45C07953`, contains no `/FORCE` option. The [Phase 26 build log](evidence/recovery4r5/phase26-resolver-v2/phase26-build.log) SHA-256 is `B8A4DC01DA06B2A08A1E706A24978F66234E197ED8D9417F0FA1DB9806FACC7B`. The full [map](evidence/recovery4r5/phase26-resolver-v2/guideXOS.UserManagedProof.guidexos.map), [FixupMethodCell disassembly](evidence/recovery4r5/phase26-resolver-v2/FixupMethodCell.disasm.txt), [ResolvePInvokeSlow disassembly](evidence/recovery4r5/phase26-resolver-v2/ResolvePInvokeSlow.disasm.txt), [compiled-path report](evidence/recovery4r5/phase26-resolver-v2/compiled-path.json), and [Phase 26 build record](evidence/recovery4r5/phase26-resolver-v2/phase26-managed-proof-build.json) are retained.

A separate Windows x64 CoreLib build using the same corrected source compiled with `TargetsWindows=true`, `TargetsGuidexos=false` and `TargetOS=windows`. Restore/build both exited 0. Its assembly SHA-256 is `C164034D932729B3BBF69B8065E195F5BC35A1D048E48631D8BA5976FA86C8F6` (5,468,672 bytes). This establishes host-configuration compile compatibility; it is not a dynamic Windows resolver test. See [host-qualification.json](evidence/recovery4r5/phase26-resolver-v2/host-qualification.json).

The target build log contains a `NU1903` warning for the pinned `Microsoft.DotNet.ILCompiler` 9.0.0 package and an `LNK4210` `.CRT` static initializer warning. These did not fail the isolated build and remain part of the broader toolchain/package review.

## 5. Dynamic checks and remaining gap

A hosted test linked the exact Phase 26 PAL, shim and syscall object files verified against the build record. It passed known-symbol lookup, missing-symbol returns null, null-name returns null, stable repeated lookup, and the target shim's documented module-argument handling. Its executable SHA-256 is `74C69ADED776BD99AF97429D9224063E0A5562A2367A50975BE7A6EE09CCEA35`; exit code was 0. It did not invoke any returned function pointer. See [pal-shim-host-test.json](evidence/recovery4r5/phase26-resolver-v2/pal-shim-host-test.json).

The full NativeAOT CoreLib resolver was not executed in a hosted runtime or under QEMU. Therefore its successful P/Invoke, missing-symbol exception propagation, invalid-handle exception, error-state behavior during a real exception, initialization timing and repeated fixup behavior have compiled-path/source evidence but not end-to-end dynamic evidence. No test invokes a mock resolver and claims production behavior. The dynamic CoreLib resolver gap is material, so this phase is Outcome B rather than Outcome A.

Relevant commands and results:

```powershell
python Tools/Phase26/replay_phase26_resolver_v2.py --runtime-source-root out/rt --output-dir out/recovery4r5/replay --instructions Tools/Phase26/phase26_resolver_v2.transform.json
python -m unittest discover -s Tests/Phase26 -v
python -m unittest discover -s Tests/Phase35VerifierTests -v
python Tools/AMCONV2G/test_candidate_approval.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File Tools/Phase26/qualify_phase26_resolver_v2.ps1 -RuntimeSourceRoot out/rt -ExistingRuntimeSourceCopy out/recovery4r5/qualification-robocopy/runtime-source -QualificationRoot out/recovery4r5/qualification-build3
powershell.exe -NoProfile -ExecutionPolicy Bypass -File Tools/Phase26/qualify_phase26_resolver_v2.ps1 -RuntimeSourceRoot out/rt -ExistingRuntimeSourceCopy out/recovery4r5/qualification-robocopy/runtime-source -ExistingBuildRoot out/recovery4r5/qualification-build3 -QualificationRoot out/recovery4r5/qualification-report
powershell.exe -NoProfile -ExecutionPolicy Bypass -File Tools/Phase26/qualify_phase26_host_resolver_v2.ps1 -RuntimeSourceRoot out/recovery4r5/qualification-robocopy/runtime-source -OutputRoot out/recovery4r5/qualification-report/host-corelib-v4
powershell.exe -NoProfile -ExecutionPolicy Bypass -File Tools/Phase26/run_phase26_pal_shim_host_test.ps1 -BuildRoot out/recovery4r5/qualification-build3/phase26-runtime-pack/_phase26-build -OutputRoot out/recovery4r5/qualification-report/pal-shim-host-test
python Tools/Phase26/verify_phase26_resolver_v2_binary.py --image out/recovery4r5/qualification-build3/managed-proof/publish/guideXOS.UserManagedProof.exe --map out/recovery4r5/qualification-build3/managed-proof/guidexos.map --objdump C:/mingw64/bin/objdump.exe --output-dir out/recovery4r5/qualification-report/compiled-path-v2
```

Replay completed with `sourceVerified: true`; the test suites passed 4/4, 6/6 and 8/8 respectively. The first qualification invocation created the isolated Phase 26 build under `qualification-build3`; the second checked that build record and source-change inventory into `qualification-report/qualification.json`. The independent host build, hosted shim test and binary verifier ran with the output paths shown. All three scripts exited 0; the binary verifier report records two error-restoration stores, no reachable host fallback and no native DLL imports. The existing `out/rt` source tree remains a historical modified cache, so rerunning these commands requires separate fresh output directories.

The earlier retained Phase 23 standalone proof log has no publish image because it ends at unresolved `RhRegisterOSModule` (`LNK2019`). R4R5's isolated Phase 26 overlay build did produce the target proof image above. The Phase 23 failure is not represented as a Phase 26 failure or a passing standalone Phase 23 proof.

## 6. Artifact, boot and provenance impact

The R4R4 dependency report establishes that all 41 packaged proof images are rebuilt through the Phase 26 CoreLib/runtime-pack path. This correction changes the CoreLib build input. It does not prove that every final EXE hash must change, so no prior digest can be carried forward without rebuilding and comparing actual bytes. Following owner authorization, requalify the Phase 26 pack and rebuild all 41 images; regenerate each GXMI descriptor and managed-artifact identity set from those actual images. The .NET 7 NativeAOT kernel must then be rebuilt because those 41 digests are compiled into its allowlist. Regenerate both Candidate A/B RDSKs and both ESP packages and rerun the package audits. The loader is not downstream of this resolver change, but the final package must still be revalidated. No candidate package generation was created during R4R5.

The corrected transform is only a proposed source input. Production source evidence must gain a distinct versioned contract that binds the pinned runtime commit/blob and source bytes, Phase 21/22 patch order, Phase 23 source transform, this V2 Phase 26 transform identity and its input/output hashes, the exact qualified build inputs and outputs, and the selected stage's generated artifacts. The historical cache lock and prior patch evidence remain immutable. R4R2's 53/54 source-lock discrepancy remains unresolved; V2 does not retroactively authenticate that lock.

Owner review of the V2 resolver transform and owner approval of a new source-evidence contract are separate gates. The existing detached Ed25519 policy remains in force; the production keyring remains empty. R4R5 generated no signatures, signed records, authoritative manifests, key enrollment, candidate approval, source approval, QAC activity, QEMU run or hardware result.

## 7. Qualification status and next step

| Evidence layer | Result |
|---|---|
| Source verified | Yes — pinned inputs, deterministic replay, full hashes, exact replacement anchors and negative mutation tests. |
| Compiled-path verified | Yes — target dispatch and PAL symbol in emitted image; no host fallback/import; error restoration visible in emitted code. |
| Dynamically verified | Partial — actual PAL name-table shim hosted test passed; full CoreLib resolver behavior was not executed. |
| Production authorized | No — requires separate owner decisions and source-evidence requalification. |

**Next requalification step:** have the owner review and approve (or reject) `phase26-resolver-correction-v2` as a production source transform and separately approve the versioned source-evidence contract scope. After those decisions, implement/run the authenticated source verifier, rebuild the Phase 26 pack and all 41 proof images, regenerate descriptors and hashes, rebuild the .NET 7 kernel allowlist/kernel, regenerate both RDSKs/ESPs, then perform the separately authorized guest and physical qualification stages. Do not approve or reuse current candidate identities on the basis of this isolated R4R5 proof.
