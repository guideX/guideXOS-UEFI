# APP_MODEL RECOVERY4R1 — Managed Runtime Source Provenance

**Outcome: `RECOVERY4R1_PROVENANCE_PARTIAL`**

The file discrepancy is explained at the content level: the recovered `StartupCodeHelpers.cs` is the pinned upstream source with checkout line endings converted from LF to CRLF. Its logical content is unchanged, and retained Portable PDB records bind the recovered file’s exact raw SHA-256 to the source-built CoreLib. The recorded `2F344B...` identity has no supporting patch or build record. The complete 54-file audit still cannot pass safely because the cache-recovery lock is inconsistent across the wider source set. No trust lock or candidate artifact was changed.

## 1. Checkout baseline

| Item | Result |
|---|---|
| Checkout | `D:\dev\guideXOSUEFI_APP_MODEL` |
| Branch / upstream | `APP_MODEL` / `origin/APP_MODEL` |
| Starting HEAD | `8a548bf6990ded4d599ac7fc8284a9428251c88d` |
| Starting HEAD parent | `f98162b4f43a6268b5c9bccf1747225ed83e93a0` |
| Expected starting HEAD | `8a548bf` — exact match |
| Tracked working-tree changes at start | None |
| Pre-existing untracked item | `Tools/AMCONV2G/__pycache__/` — preserved |

The source/build verification began and ended at the same code HEAD. The only tracked change from this work is this report, committed locally after verification. No branch switch, reset, clean, merge, rebase, cherry-pick, or push was performed.

## 2. File identity and exact comparison

Recovered runtime source path:

`out/rt/src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs`

The retained snapshot `E:\CodexArtifacts\guideXOSUEFI_RC3_clean_20261108\out\rt` contains the same path and identical bytes. It was inspected read-only.

| Identity | SHA-256 | Size |
|---|---|---:|
| Cache-recovery lock expectation | `2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F` | Not recorded |
| Recovered `out/rt` file | `FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3` | 16,904 bytes |
| E: snapshot file | `FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3` | 16,904 bytes |
| Pinned upstream Git blob bytes | `D93AC7FF135842974A71A1F5BA87BA2D8CAB6E3878B7E1D9026071AE666BC427` | 16,561 bytes |

The recovered file is UTF-8 without a BOM. It contains 343 CRLF line endings and no LF-only line endings. The pinned Git blob is UTF-8 without a BOM and contains LF endings. Removing the CR byte from each recovered CRLF produces a byte-for-byte match to the pinned Git blob; the normalized unified content diff is empty. Thus the raw-size delta is 343 bytes, exactly one CR per line ending. No code, whitespace within lines, or final content differs.

The file is tracked by the runtime Git checkout. Its own Git status is clean because the runtime checkout’s `.gitattributes` normalizes text line endings; `git diff --ignore-space-at-eol` is empty. The file is neither generated nor a repository-owned patch template. The recovered and E: files match each other exactly.

## 3. Pinned source and patch provenance

The pinned upstream source is `dotnet/runtime` commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, path:

`src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs`

At that commit the Git blob is `039b586c01eccc5b390063b842d1bbc9db2afd27`, with the SHA-256 and size shown above. The exact file is independently available at [the pinned dotnet/runtime source](https://raw.githubusercontent.com/dotnet/runtime/9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3/src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs).

The tracked Phase21, Phase22, and Phase23 lock definitions and patch scripts do not list or modify this file:

- `Tools/Phase21/runtime-source.lock.json` lists 11 hashed source paths and its patch record documents the Phase21 changes; this file is absent from both.
- `Tools/Phase22/runtime-source.lock.json` and its patch record cover the Phase22 runtime changes; this file is absent from both.
- `Tools/Phase23/runtime-source.lock.json` lists 32 ILC changes; this file is absent. The Phase23 record’s 32 current file hashes were independently rechecked and matched 32/32.
- The Phase26 CoreLib adaptation record changes `InteropHelpers.cs`, not this file.

By contrast, `Tools/Phase23/runtime-source-cache-recovery.lock.json` includes `StartupCodeHelpers.cs` as one of 54 modified tracked files and assigns it the `2F344B...` hash. The lock was introduced in commit `b4af3c8fd92dcbd35ec594bd33e6b1d87d521d41`; no associated Phase21–23 patch operation or source/build record explains that hash. It matches neither the pinned source nor the recovered file, so it cannot be classified as authenticated pre-patch or post-patch content. The original cause of the `2F344B...` value is unresolved.

This makes the precise discrepancy: the cache-recovery lock treats the file as an authenticated modified source file with an unsupported identity, while the recovered file is the pinned upstream file with ordinary checkout EOL conversion. The file itself does not contain an authenticated guideXOS runtime patch.

## 4. Broader lock inconsistency and correction decision

The cache-recovery lock is not safe to repair by changing only this entry:

- Only 41 of its 54 raw file hashes match the current `out/rt` source or the E: snapshot; 13 entries disagree.
- Its required tracked-file set expects 54 modified files, while the runtime checkout has 53 modified tracked files. `StartupCodeHelpers.cs` is the extra expected path.
- Six allowlisted generated DLL/XML output paths in that lock are absent from both source trees.
- `Tools/Phase23/recover_source_patch_evidence.ps1` refused to write evidence because the tracked-file set did not match. No evidence records were written.

The Phase23 source lock is a patch-path definition, not a raw-hash manifest for every source file. The independently verified source identity supports classifying this file as unchanged pinned source (upstream blob SHA-256 `D93AC7...`; normalized checkout bytes are `FB29E5...`). However, replacing the cache-recovery lock’s `2F344B...` entry alone would falsely imply the remaining 53-file record is sound. No lock was edited. A broader reconciliation of that stale cache lock, with owner approval for any change to an authoritative source baseline, is still required.

## 5. Effect on runtime and candidate binaries

`System.Private.CoreLib.csproj` includes this exact file from `AotCommonPath` as `Internal\Runtime\CompilerHelpers\StartupCodeHelpers.cs`.

Retained build evidence binds the file bytes to the source-built CoreLib:

- Phase23 runtime-pack Portable PDB: `out/dotnet/phase23-runtime-pack/_work/runtime/sdk/System.Private.CoreLib.pdb`, SHA-256 `56DECF605776ABB93136EEB357574A2FCF73CA0405F1339065DB5CD0426CB33F`. Its source document checksum for this path is exactly the recovered raw hash `FB29E5...`.
- Phase26 CoreLib Portable PDB: `out/dotnet/phase26-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.pdb`, SHA-256 `02CF8873C4CFB432AAF1D405F9C02BBA452CE69E57BEF8CC17C96D9D81FFBADD`. It records the same `FB29E5...` checksum for the same source path. The associated CoreLib DLL SHA-256 is `36C86F292B446B129C367DBC5F2F3F04FA7B74E0013DD79931F2C17734525345`.
- All 41 retained Phase29–35 per-payload managed-proof records name that same CoreLib DLL hash.
- The Phase23 private target runtime package identity recorded by the proposal is `FFA86177BFF33A3070A3C7C81F4BAD1EAE7AC9A1AB2918A5CE30A7750A7C4B5F`.

This establishes that the exact recovered file bytes participated in the source-built managed runtime used for the managed artifact path. The kernel build used separate .NET 7 alpha NativeAOT packages, not this `out/rt` source tree. The line-ending-only discrepancy cannot change runtime behavior, and no source restoration or runtime rebuild is indicated for this file. No rebuild was performed.

The PDB/build links do not make the entire composite runtime source tree pass its source audit, and a source-lock edit would not by itself prove an earlier build. The file-level build connection is supported by the PDB checksums and retained package/build records; the wider runtime-cache provenance remains incomplete.

## 6. Candidate identities and approval boundary

The candidate files were rehashed in place. They still match the proposed identities:

| Candidate artifact | SHA-256 |
|---|---|
| Loader, both candidates (`EFI/BOOT/BOOTX64.EFI`) | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` |
| Kernel, both candidates (`kernel.elf`) | `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` |
| RDSK v1 (`ramdisk.img`) | `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` |
| RDSK v2 (`ramdisk.img`) | `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` |

No candidate binaries were rebuilt, so no candidate hash changed. The existing approval record remains `proposed` and its managed source status remains `blocked` at 53/54. The production keyring has an empty `keys` array. No key was created or enrolled, no candidate was approved or signed, and no authoritative package manifest was issued.

## 7. Verification executed

| Check | Result |
|---|---|
| Pinned upstream Git object and byte comparison | Pass: pinned blob SHA-256 `D93AC7...`; EOL-normalized recovered file matches byte-for-byte |
| Phase23 patch-record current hashes | Pass: 32/32 |
| `Tools/Phase23/recover_source_patch_evidence.ps1` | Blocked: tracked modified-file set mismatch (expected 54, actual 53); wrote no records |
| `Tools/Phase21/phase21_source_audit.ps1` on composite `out/rt` | Failed: later Phase22/23/26 changes are outside Phase21’s approved set |
| Phase20 source audit on composite tree | Ran, but result was Outcome E (source adaptation exceeds its bounded PAL boundary); not a passing composite-source audit |
| Candidate A managed-artifact audit | Pass: 41 artifacts; descriptor, build-staging, RDSK-staging, and compiled-allowlist agreement all 41/41 |
| Candidate B managed-artifact audit | Pass: 41 artifacts; descriptor, build-staging, RDSK-staging, and compiled-allowlist agreement all 41/41 |
| Phase35 verifier matrix | Pass: all nine modes (`success`, `failfast`, `stale-owner`, `cross-scope`, `malformed`, `no-read`, `one-read`, `two-read`, `not-found`) exited 0 |
| `python -B Tests/Phase35VerifierTests/test_verify_phase35_map.py` | Pass: 6 tests |
| `python -B Tools/AMCONV2G/test_candidate_approval.py` | Pass: 8 tests |
| Phase23 user-managed proof artifact | Not runnable: retained output has no published executable; historical build log records unresolved `RhRegisterOSModule` and `LNK1120` |

Across the available RECOVERY2/3/4 source and build records, the file-level comparison is: pinned source `D93AC7...`; Phase21–23 authorized patch lists do not include the file; recovered `out/rt` and E: snapshot raw bytes are `FB29E5...`; the cache-recovery lock alone expects `2F344B...`; and retained Phase23/26 PDBs record `FB29E5...` as the source checksum. The historical records do not provide provenance for the `2F344B...` value or evidence of a separate patched version being compiled.

Verification outputs were placed under ignored `out/recovery4r1/verification/`. No QEMU, QAC reservation, guest execution, or new runtime build was performed. The Phase23 proof executable and Phase23 source unit-test suite were unavailable, so they are not claimed as passing.

## 8. Remaining provenance gap and next decision

The precise raw `2F344B...` hash’s origin remains unknown. The current file is independently authenticated to the pinned upstream source modulo checkout EOL conversion, and the retained PDBs tie those recovered bytes to the built CoreLib. The complete source audit cannot yet certify all 54 identities because the cache-recovery lock has 13 hash discrepancies in total (including this file), an expected/actual path-count mismatch, and six absent generated outputs.

Formal approval preparation cannot proceed on the current source gate. The next technical step is to reconcile the complete Phase21–23 plus Phase26 cache record against independently verified source and patch inputs, then produce a supported source-lock correction for owner review. The separate project-owner decision to establish/enroll a production trust root is still required afterward. Candidate approval and package admission must remain closed until both source provenance and trust-root policy requirements pass.

No authoritative source-lock correction was applied in this recovery. Historical accepted hashes, proposed candidate identities, staged binaries, the E: snapshot, and prior acceptance evidence were preserved.
