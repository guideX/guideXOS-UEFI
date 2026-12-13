# APP_MODEL RECOVERY4R3 — Phase 26 Resolver Provenance and Trust Authorization Readiness

**Outcome: `RECOVERY4R3_PHASE26_RESOLVER_HOLD`**
**Date:** 2026-12-13
**Disposition:** Reject the `5de2723` resolver hunk as currently implemented for production authorization. Hold any corrected transform for a new review. No owner approval is requested or granted here.

## 1. Checkout and preservation

| Item | Finding |
|---|---|
| Checkout / branch | `D:\dev\guideXOSUEFI_APP_MODEL` / `APP_MODEL` |
| Expected and observed starting HEAD | `736635c34800b4ffb0df9c98786c362a2594a53b` |
| Starting tracked worktree | Clean |
| Pre-existing untracked file | `Tools/AMCONV2G/__pycache__/validate_candidate_packages.cpython-312.pyc`; preserved |
| Nested pinned runtime | `out/rt`, HEAD `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`; its recovered edits were read-only in this phase |
| Final scope | Documentation and exact patch/replay evidence only; local commit, no push |

Derived replay artifacts are under ignored `out/recovery4r3/resolver/`. The committed evidence bundle is under `docs/evidence/recovery4r3/`. No source lock, package, keyring, approval record, candidate, or binary was changed.

## 2. Resolver patch provenance and authoring history

The newly identified source transform is in the Phase 26 builder hunk from commit `5de2723caa96c9de444f94343b1de99d36215f99`, parent `a239589403d277adf8d089d714dbfc4e450e0c76`. The commit author and committer are Leon Aiossa (`guide_X@live.com`), timestamp `2026-11-08T15:27:56-08:00`; subject: “Integrate RC3 production framebuffer and build fixes.” Git reports signature status `N` (unsigned). The commit is reachable from the existing local `origin/main` ref at `4b899bf080ac64e8698459524c79aef53e5a293c`, and is not an ancestor of `APP_MODEL` or `origin/APP_MODEL`. No fetch was performed.

`git log -S ResolveGuidexosProcAddress` finds the resolver hunk only in that broad 31-file commit. Its subject does not identify the resolver work, and the transform was not a separately signed or owner-approved commit. The exact builder source at that commit is 55,414 bytes, SHA-256 `3958A2A5287226C85771C28E2CA3C4A2C745F1D4647392FC4AC641201DF16AE3`, Git blob `7da058f7001d0d9f1fe9a4335b61d24e39ef282b`. The commit’s exact patch for `Tools/Phase26/build_phase26_managed_proof.ps1` is 8,032 bytes, SHA-256 `284A6482A481A40CA2B55995B24FC625146434656F317D788317776CECC23734`.

The tracked APP_MODEL builder at the starting HEAD is a different 50,401-byte file (SHA-256 `6AF691A13EC5EC02D5A38BEFCE001E4B49DE62E7BECAD959F3BB69BD5E548F5E`). It does not contain the resolver transform, but it retains a check that requires `TARGET_GUIDEXOS`, `Marshal.GetLastPInvokeError()`, and `Marshal.SetLastPInvokeError(...)` to already exist in the runtime source. Treat this as an unresolved reproducibility gap, not a proven deliberate revert: the ignored `out/rt` cache was already patched when the retained Phase 26 build ran.

## 3. Why the patch was introduced and whether Phase 26 inclusion was intentional

The builder comments describe the intended failure: the stock NativeAOT resolver saves `Marshal.GetLastSystemError()` before resolving a P/Invoke cell. The pinned Windows CoreLib implementation calls `Interop.Kernel32.GetLastError()` for that value. GUIDEXOS has no Windows TEB/system-error slot, so the first unresolved import can recurse into the same resolver. The transform changes the save/restore pair to `GetLastPInvokeError` / `SetLastPInvokeError`, which access `PInvokeMarshal.t_lastError` in the managed thread block.

It also gives each module cell a stable sentinel handle of `1` instead of invoking the Windows loader. The Phase 26 link shim uses a name-based `PalGetProcAddress` table and ignores that module argument. This is a coherent target-adaptation goal. The builder comment, Phase 26 manifest, transformed source, and Phase 26 CoreLib PDB show that inclusion in the retained Phase 26 source build was deliberate. That does not establish production authorization: the transform arrived bundled in an unsigned commit outside APP_MODEL ancestry.

## 4. Reproduction and exact source identities

The isolated replay starts from the raw pinned Git blob, converts its LF checkout representation to CRLF, then executes only the CoreLib source-edit block extracted from the exact builder bytes at `5de2723`. No Phase 21–23 transform touches this path; the CRLF input matches the Phase 23 PDB document checksum. The semantic source patch is committed as `docs/evidence/recovery4r3/APP_MODEL_RECOVERY4R3_PHASE26_RESOLVER_SOURCE.patch` (2,997 bytes, SHA-256 `857DA632FD276F25E666E130ED224EE10135F7B99BCFD7C1B88FB5FD5EBC980F`).

| Stage | Bytes | SHA-256 | Evidence |
|---|---:|---|---|
| Pinned runtime Git blob, LF | 26,960 | `6C1BEB27D5BEB17A97A5A2B39F149C8131E0A254F7A845EFE7C6E059E0EDED50` | Blob `6b246e4ee4567e2ff813bf26de6fbaa89ac2b34e` at runtime commit `9d5a6a9...` |
| Phase 23 input, CRLF checkout bytes | 27,666 | `0B904E6C5720985A21DE7155D6DDB3DC84D6C8592A0FEDCCC2728395AE9B7274` | Matches retained Phase 23 CoreLib PDB checksum |
| Retained Phase 26 transformed source | 29,082 | `80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1` | Matches Phase 26 PDB document checksum; PDB SHA-256 `02CF8873C4CFB432AAF1D405F9C02BBA452CE69E57BEF8CC17C96D9D81FFBADD` |
| Isolated replay output in this session | 29,051 | `359E88995CDDC5474D2AF5D2189EE1AC0FB8320CAD4E407B8F2D7601EF594EFD` | PowerShell 7.7.0 raw bytes; normalized source content matches the retained output |
| Replay and retained output after full EOL normalization | 28,343 each | `8C741B617DE88C1BED28126D98C96FFA2367EAF73733C0096BB8F43AB35A76CA` | Exact normalized-content match |

The retained build records PowerShell 7.6.9. The replay used 7.7.0, so its raw line-ending representation differs; the PDB independently binds the actual retained Phase 26 build to raw source hash `80FCE...`. This is a confirmed content replay with an explicit raw-EOL limitation, not a claim that the replay’s raw bytes equal the build input.

The exact builder commit patch is committed as `docs/evidence/recovery4r3/APP_MODEL_RECOVERY4R3_PHASE26_RESOLVER_BUILDER.patch`. Machine-readable source and binary identities are in `APP_MODEL_RECOVERY4R3_PHASE26_RESOLVER_REPLAY.json` beside it.

## 5. NativeAOT dispatch and safety review

### Dispatch defect

The historical builder inserts the new GUIDEXOS dispatch immediately after the existing `#if FEATURE_OBJCMARSHAL` line. The generated source therefore nests the `#if TARGET_GUIDEXOS` call to `ResolveGuidexosProcAddress` inside `FEATURE_OBJCMARSHAL`.

The Phase 26 builder sets `TargetsWindows=true` and `TargetsGuidexos=true`; it does not set an Apple target. `Directory.Build.props` enables `FEATURE_OBJCMARSHAL` only for OS X, Mac Catalyst, iOS, or tvOS. Thus this Phase 26 build does not compile the resolver dispatch. `TARGET_WINDOWS` and `TARGET_GUIDEXOS` are both defined, so the Windows `Interop.Kernel32.GetProcAddress` route remains compiled in `FixupMethodCell`.

The linked Phase 26 proof map corroborates the source analysis: it contains `InteropHelpers.GetProcAddressWithSuffix`, `Interop.Kernel32.GetProcAddress`, and a `kernel32.dll` `GetProcAddress` P/Invoke fixup cell. It contains no mapped GUIDEXOS resolver path. The patch’s goal was to avoid that Windows route, but its compile guard prevents the target call from reaching it.

There is a second failure-path defect: even if the new branch were moved outside the Objective-C guard, a zero result from `PalGetProcAddress` falls through to the existing Windows resolver. On GUIDEXOS, a missing name must produce a bounded, typed failure (such as `EntryPointNotFoundException`) without trying a Windows loader/import. The current fall-through can re-enter unresolved `Kernel32.GetProcAddress` resolution.

### Memory, ABI, and error handling

- `FixupModuleCell` uses `Interlocked.CompareExchange` for the sentinel, which is suitable for concurrent first-cell initialization if the `ModuleFixupCell` pointer and alignment are valid. The stock cell metadata is compiler-generated, but this patch adds no validation of the cell or its name pointer.
- `PalGetProcAddress` has a source-level x64 signature compatible with the C shim: `IntPtr` / `void*` return and `IntPtr, byte*` / `HANDLE, const char*` arguments. The Windows x64 default ABI is shared by the NativeAOT internal call and the C++ PAL function. The direct call is compiled out in the retained build, so the binary does not verify that call or its relocation.
- The shim checks for a null name, then `shim_name_is` scans until NUL with no explicit maximum. The “bounded native entrypoint name” comment is not enforced in code. This relies on intact, NUL-terminated generated fixup metadata; document and validate that trust boundary or add a bound before production authorization.
- `GetLastPInvokeError` / `SetLastPInvokeError` avoid the `Kernel32.GetLastError` recursion and preserve the managed thread’s P/Invoke error value on normal resolver return. If target resolution throws, the restore call is skipped, as in the inherited straight-line stock logic; the corrected target path should define the required exceptional-exit semantics.

The underlying adaptation goal is technically reasonable, but this exact implementation is not technically ready for production source authorization. The retained Phase 26 build record says `managedExecution: false`; there is no runtime proof that a successful or missing native symbol takes the intended path.

## 6. Does the current rebuilt kernel contain this transformation?

No. The latest retained AppRuntime kernel, the standalone package kernel, and both Candidate A/B ESP kernel copies have the same SHA-256, `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` (4,911,104 bytes). Its build log and PE-to-ELF record are `out/recovery2/kernel-appruntime/build.log` and `pe-to-elf.log`; `Kernel.map` is also retained.

`guideXOS/guideXOS.csproj` pins the kernel compiler/runtime to `7.0.0-alpha.1.22074.1`. The resolver transform is in the separate `.NET 9.0.0` source-built `System.Private.CoreLib` used by the Phase 26 managed-proof pipeline. That pipeline’s CoreLib DLL hash is `36C86F292B446B129C367DBC5F2F3F04FA7B74E0013DD79931F2C17734525345`; its separate managed-proof PE is 701,952 bytes, SHA-256 `060FBD8A5DD684584E847E05CF9AEA326299B40C94627A6A1D218D59810D2632`. The PDB links the transformed source to that CoreLib build. The PE is not the kernel ELF, and its build record sets `managedExecution: false`.

The current kernel therefore does not incorporate the Phase 26 source transformation. The transformed CoreLib belongs to the managed-proof/user-image pipeline. The current kernel’s exact NativeAOT package inputs are separate and must stay separately represented in the production provenance contract.

## 7. Owner disposition and authorization boundary

**Disposition:** Reject commit `5de2723...`’s current resolver hunk for production authorization. Do not ask the owner to approve this revision. A corrected implementation should return for review with (1) the GUIDEXOS resolver outside unrelated feature guards, (2) fail-closed handling when the PAL lookup returns zero, (3) a bounded-name or explicit generated-metadata trust contract, and (4) a build/map or hosted proof showing the intended direct PAL call and both success and not-found behavior.

The exact source commit, parent, builder patch, source patch, before/after identities, retained PDB identities, and binary findings are captured above and in the committed evidence bundle. This bundle is review material, not an approval. No source transformation was approved here.

Keep the decisions separate:

1. **Source transformation authorization:** not granted; current revision rejected pending correction.
2. **Ed25519 trust-root enrollment:** no key generated or enrolled; existing keyring remains empty.
3. **Final boot-candidate identity approval:** not granted; existing candidate record remains `proposed`, with managed source status `blocked`.

## 8. Remaining production provenance gates

The RECOVERY4R2 cache reconciliation is complete with outcome `RECOVERY4R2_RECONCILIATION_PARTIAL`. This phase did not repeat its 14-hash investigation. The historical cache lock is unchanged (SHA-256 `2B9C3ADE7DEF3FB11CEB7D8627859E622F83ECFD81BF90475D279257B211A659`) and its discrepancies remain: 14/54 hash mismatches (40 match), 54 locked modified paths versus 53 actual modified tracked paths (with unchanged upstream `StartupCodeHelpers.cs` as the extra entry), and six absent generated paths without locked content hashes.

After correction and eventual owner approval of the Phase 26 transformation, these production gates remain:

1. **Approve a distinct, versioned source-evidence contract.** Bind the pinned runtime commit, ordered Phase 21/22 transforms, Phase 23 `guidexos-ilc-target-v1` patch, corrected Phase 26 CoreLib/thread transforms, 53 actual modified tracked outputs, five repository templates, and only required generated outputs with exact identities. Keep the historical cache lock immutable.
2. **Close complete build/package provenance.** Authenticate the compiler, SDK, NativeAOT packages, private runtime packages, generator inputs, and generated outputs for both the kernel and managed-artifact pipelines. The old cache lock does not hash generated outputs or toolchains; R4R2 also records reconstructed package identities differing from the E: snapshot/shared cache.
3. **Implement and run the approved independent verifier.** It must reproduce the authorized patch outputs from clean pinned inputs and evaluate the production candidate source gate. The current candidate record cannot pass by changing `54` to `53` or weakening its existing validator; it remains blocked until a supported contract and verifier replace that recovery-only assumption.
4. **Make the Phase 26 tracked builder self-contained.** Reconcile the APP_MODEL builder, which currently checks for a transform it does not apply, with the corrected and approved source contract so clean builds do not depend on ignored pre-edited `out/rt` files.
5. **Obtain separate production trust-root authorization.** The project owner must decide whether to enroll an Ed25519 public key through the established workflow. This is not implied by source-patch authorization.
6. **Approve exact candidate identities only after the source gate passes.** Review and sign the specific loader/kernel/RDSK candidate identities and issue an authoritative manifest/package admission decision. This remains separate from both transformation authorization and trust-root enrollment.

No tests or full build were run in this phase. No QEMU, QAC, key generation, candidate approval, authoritative manifest, or GitHub push occurred. Source replay and read-only source/build/binary inspection were performed locally.
