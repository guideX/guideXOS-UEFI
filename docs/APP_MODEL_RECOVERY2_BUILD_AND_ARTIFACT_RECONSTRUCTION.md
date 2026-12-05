# guideXOS UEFI APP_MODEL RECOVERY2

**Outcome: APP_MODEL_RECOVERY2_PARTIAL**

The pinned SDK, runtime inputs, 41 managed artifacts, Release/AppModel and Release/AppRuntime outputs, AppRuntime ELF, rebuilt EFI loader, and deterministic RDSK v1/v2 images were reconstructed under `out/recovery2`. The managed-artifact and structural checks pass. Candidate A and Candidate B are not offline-ready: the production package validator rejects the new loader hash, and both rebuilt ramdisks differ from their accepted historical hashes. It therefore did not create package manifests. The exact Phase 23 source and private-pack identities also do not match the surviving E: copies.

## 1. Baseline and repository state

- Working directory: `D:/dev/guideXOSUEFI_APP_MODEL`.
- Branch and upstream: `APP_MODEL` tracking `origin/APP_MODEL`.
- Starting source HEAD: `1939b316f54b2e9a2d038ad50b82444e6d5b9cce`.
- `git fsck --full --no-reflogs` completed with exit code 0 and no reported object errors.
- The source HEAD remained unchanged through artifact reconstruction. The only intended tracked addition is this report; the final report commit and ending HEAD are recorded in the completion message.
- The tracked source contains the AMCONV3A/3B implementations and diagnostic entry points. The historic R4R6 screenshots and traces were not recreated.
- Relevant AMCONV3A, AMCONV3B, AMCONV2G, BUILD1E, and external RECOVERY2 audit documents were read as source/history evidence. The E: snapshot and other checkouts were read-only.

Build logs, reconstructed outputs, audits, and repeatability evidence are under `out/recovery2`.

## 2. SDK and build environment

- .NET SDK `10.0.401` was already installed user-locally at `C:/Users/guideX/.dotnet`. It was selected with process-local `DOTNET_ROOT`, `DOTNET_ROOT_X64`, and `PATH`; no global SDK selection or machine-wide configuration was changed. The installed SDK signature was verified before use.
- Visual Studio `18.11.1`; MSVC toolset directory `14.51.36231`, compiler file version `19.51.36263.0`; Windows SDK `10.0.26100`.
- Runtime build tools recorded in the Phase 22 evidence: CMake `4.3.1`, Ninja `1.13.2`.
- Python `3.12.14` from the bundled Codex runtime was used for the recovery generator, validators, audits, and RDSK builds with bytecode writing disabled (`-B`).
- The repository NASM executable used by the kernel and loader builds is `Tools/nasm.exe`, version `2.15.05`.

The supported kernel publish ran with the selected SDK and VS 18 `vcvars64.bat`. `SkipISO=true` was supplied. No emulator was launched.

## 3. Runtime source provenance

The runtime checkout in `out/rt` is at the locked commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. It was reconstructed from the retained archive `E:/CodexArtifacts/guideXOSUEFI_runtime_9d5a6a9.zip`, SHA-256 `1CE90F2B84A7CAE421AF00DF6E1FF15C93EA36BE94BA6B90F0C94F3C10E089EC`. The E: source snapshot itself was not modified.

The Phase 22 native runtime build completed all 116 configured targets (2,056 compile commands). It produced the workstation GC library without Windows PAL/GC archive members. The Phase 19 PAL contract, Phase 21–23 patch records, and Phase 23 private ILC build records are retained under `out/recovery2/logs` and `out/dotnet`.

The project’s kernel NativeAOT reference remains the tracked `Microsoft.DotNet.ILCompiler` `7.0.0-alpha.1.22074.1` package, SHA-256 `D143C68E1600A53B4F4823A1BEBCA4A63859E6412CBCF8368C324B1610D10B54`, and tracked `runtime.win-x64.Microsoft.DotNet.ILCompiler` package of the same version, SHA-256 `D6EC10854A9D8507B872F4A90EF0DC32CFE9507AA7E651BF453AF432B657AFB8`. These identities match the tracked package provenance. The reconstructed 9.0.0 private pack below serves the separate Phase 23/26 proof path, not the main kernel project’s pinned compiler reference.

## 4. Phase 23 patch verification and CoreLib adaptation

The supported Phase 23 source-cache audit did not establish exact historical replay. It expected 54 modified tracked files but found 53. The only missing expected modification was `src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs`: expected SHA-256 `2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F`, actual and E: snapshot SHA-256 `FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3`. The snapshot file was read-only; the lock was not edited.

The Phase 23 manifest records source commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, patch identity `guidexos-ilc-target-v1`, 20 PAL symbols, and `managedCoreLibAdaptationComplete: false`.

The Phase 26 builder expects a CoreLib P/Invoke resolver adaptation but does not apply it. The exact historical transform from commit `5de2723` was recovered and applied only to ignored `out/rt` source. The resulting `InteropHelpers.cs` hash is `80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1`; the source lock expects `61CCB6826931C0E2B475D5E5D509A97782AF686A63CCCC950E4B2231515DFE8F`. The builder copy also needed a CRLF-tolerant startup-source regex in memory; the tracked builder was not changed.

The resulting CoreLib output SHA-256 is `36C86F292B446B129C367DBC5F2F3F04FA7B74E0013DD79931F2C17734525345`, compared with BUILD1E’s recorded `373893E91406AA9EE831CA3B6C42B29781FE18DB183AAB13855393B260466B98`. These differences remain provenance gaps.

## 5. Private 9.0.0 package identity reconciliation

All three Phase 23 packages identify as version `9.0.0`, but the reconstructed packages, retained E: packages, and current shared NuGet cache do not have byte-identical identities:

| Package | Retained E: SHA-256 | Rebuilt in `out/dotnet/phase23-runtime-pack` SHA-256 | Current shared NuGet cache SHA-256 |
| --- | --- | --- | --- |
| `Microsoft.DotNet.ILCompiler` | `83CC4A46B992B2E77AF07CFB3B73FCAC69B8443265980DB0623F11AAEF881B3E` | `57545AE891CBF760BFC0E34B0542C99FE03BB33B72CD8C701C70B23962B718E4` | `D434CE07E184783A1E87D1F5434F4E4777D71509F49678814D1C83B1537E8146` |
| `runtime.guidexos-x64.Microsoft.DotNet.ILCompiler` | `E8555908ADA0EFE3A278F8D312965FBE8B04E0FEEB8B31AAC30045D458B81915` | `FFA86177BFF33A3070A3C7C81F4BAD1EAE7AC9A1AB2918A5CE30A7750A7C4B5F` | `CAF960FFCDAE21A565A03748FAB201CD43C8A4AA5DA0BB7B6AF3D0FE09E8BE68` |
| `runtime.win-x64.Microsoft.DotNet.ILCompiler` | `9442C6E51366609DE9BC24A1AD5D3CD4257DF614D3DF18A5F7F459F76B0E147B` | `BD16433283A6A81EB2AB824ACD3468958AFCAA2D1D9E68BE6C6F845583981C18` | `4167135D3550705F51C214FC4BA061356CDBCDF59EDDD4BB3935554FC497DF4E` |

The corresponding sizes (E: copy / rebuilt / shared-cache copy) are 42,562,705 / 42,562,554 / 94,981 bytes; 5,963,685 / 5,962,146 / 50,779,716 bytes; and 81,802,274 / 81,802,123 / 50,803,315 bytes. The private pack manifest and runtime source explain the intended roles: host compiler/build targets, GUIDEXOS target runtime assets, and host-only Windows RID compiler support. The Phase 23 ILC build record uses the host JIT interface from the shared cache (SHA-256 `439A6189D1A20E6834319683ABD5442280F6A64BABFC3DD7A6B1CCFBDB904387`) and records private `ilc.exe` SHA-256 `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`.

The source-based pack rebuild completed and its manifest was retained. Its hashes differ from the E: packages, and the shared cache differs from both; matching names and versions were not treated as proof of identity. No shared cache was overwritten, no expected hash was edited, and no package was upgraded. The private proof build emitted NU1903 for `Microsoft.DotNet.ILCompiler` 9.0.0 (GHSA-p3jp-9v83-76w9); it was preserved without upgrading the package.

## 6. Forty-one managed artifacts

The supported phase builders produced and staged 41 variants: Phase 29 (5), Phase 30 (9), Phase 31 (5), Phase 32 (3), Phase 33 (5), Phase 34 (5), and Phase 35 (9). Their `.exe` and `.gxmi` files are in `out/recovery2/ramdisk_src/Native`. The branch-specific identity source was generated from these artifacts at the normal ignored build location `guideXOS/obj/ManagedArtifactIdentities.g.cs`; it was not copied from RC3 or manually edited.

Generator and candidate audits report descriptor agreement 41/41, build/staging agreement 41/41, ramdisk/staging agreement 41/41, and compiled allowlist agreement 41/41. All 41 PE images passed the static image inspector and four-cycle loader probe; the probe executed no managed code.

Phase 35’s normal staging script was not bypassed or modified. It stages each descriptor using the supported descriptor builder, but its static verifier rejects all nine modes: eight read modes fail `PAL_SERVICE_SYMBOL_MISSING` because the shared Phase 27 verifier requires the generic service symbol; the no-read mode fails `PERSISTENT_READ_PAL_SYMBOL_MISSING` because it intentionally performs no read. The Phase 35 modes expose their dedicated persistent-read helper. All nine were staged by the supported descriptor builder and audited, but Phase 35 verifier qualification remains failed. Logs are `out/recovery2/logs/phase35-verifier-matrix.log` and `phase35-descriptor-staging.log`.

## 7. Release/AppModel and Release/AppRuntime

Both final Release publishes completed with zero errors. The AppModel attempt initially reached the linker with 44 unresolved assembly symbols because the project’s `Exists(native_stubs.obj)` item condition was evaluated before its NASM target generated the object. The existing `guideXOS/native_stubs.asm` was assembled with the repository NASM, producing an ignored object; the final supported publish then linked without symbol stubs or `/FORCE:UNRESOLVED`.

| Configuration | Final PE | Size | SHA-256 | Final log warning lines |
| --- | --- | ---: | --- | ---: |
| Release/AppModel | `out/recovery2/kernel-appmodel/publish/guideXOS.exe` | 4,929,024 | `083D02D4AA0EF6FD7A1827C73FBCDF87B656DDC26D0F69E2E83237A93C981CB3` | 5 |
| Release/AppRuntime | `out/recovery2/kernel-appruntime/publish/guideXOS.exe` | 4,892,672 | `98731AB23C94E012E0BF21A7AB5B003C7E0CF01F94369C991AB5486D4377B8FB` | 142 |

The AppModel final log’s five warnings are three NETSDK1138, one NETSDK1201, and one LNK4281; its final C# pass was incremental and emitted no source warning lines. The AppRuntime log contains 135 CS warnings across the existing sources, two CA2014 analyzer warnings, three NETSDK1138, one NETSDK1201, and one LNK4281. Both publishes report zero errors. LNK4281 is the existing fixed image base at `0x10000000`.

The historical AMCONV3B accepted warning counts are 135 for AppModel and 139 for AppRuntime. The current full publish warning totals are not directly comparable to those managed-compile counts because they include repeated SDK messages and native-link output; the final AppModel pass was incremental. Historical raw build logs were not present to reconcile every code count. This report does not claim an exact historical warning-count match.

## 8. NativeAOT and ELF

The AppRuntime NativeAOT link succeeded. `Tools/pe_to_elf_v2.py` resolved `KMain` at `0x100510E8` and produced:

- ELF: `out/recovery2/kernel-appruntime/kernel.elf`, 4,911,104 bytes, SHA-256 `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84`.
- Linker map: `out/recovery2/kernel-appruntime/Kernel.map`.

The production package validator’s ELF structural routine accepts the image as ELF64 little-endian x86-64 ET_EXEC, with eight bounded PT_LOAD segments, no dynamic/interpreter segment, and entry `0x00000000100510E8` in an executable load segment. The historical kernel was also 4,911,104 bytes, but its accepted SHA-256 `F0DB1AE06F85AA271C5575E3CF9C9CA76E22840EAA4D17B7C8AB408A4A3BC9CD` differs.

The AppModel ELF is `out/recovery2/kernel-appmodel/kernel.elf`, 4,947,968 bytes, SHA-256 `84D0D87410F20A199A618B4F818363D2377466CCAF7A3324BE5CE62ADE23057D`; it also passes the same structural routine.

The AppRuntime publish and conversion were repeated in a second output directory. The PE, map, and ELF were not byte-identical. First/repeat SHA-256 values were respectively `98731AB23C94E012E0BF21A7AB5B003C7E0CF01F94369C991AB5486D4377B8FB` / `565ED5A111694614B9AA821D2DE4D2E89DB39014453BBFB79FF3E4284C3253FD`, `965E7C260A3A2DD4C478D42247ECAEB33791B48DF5A517A82C1A48EBCDE8CB01` / `42D78B0101E9D654B3ECBE9ED513152FC3812683C217DB9DA11D25D8CA0E6B06`, and `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` / `83D53845F5DF8F47BF93DEF334FD091206116988ECB87ACCE342DEC6E23C0779`. The `.text`, `.managed`, `.data`, `.modules`, and `.rsrc` hashes match. The CodeView PDB GUID/path and `.rdata`/`.pdata` contents differ across output directories; timestamp-only normalization of copies did not make the PE bytes identical. The converter carries PE section differences into the ELF. This is recorded as non-repeatable at the complete package-input level, not as a byte-stable kernel.

## 9. Loader and Candidate A/B ESPs

The bootloader was rebuilt from the checkout’s source into `out/recovery2/bootloader`. It passes the AMD64 PE32+ EFI application structure check: 49,664 bytes, SHA-256 `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628`. The retained E: snapshot loader hash `3532556FFFF783BE5F3B715FE17F7685C8520C74912260994356764E58D5BB4E` and the package validator’s accepted historical hash `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` both differ from this rebuild.

The candidate source was a private copy of tracked `ramdisk_src` under `out/recovery2/candidate-source`, with the 41 recovered pairs overlaid. All 595 original files remain present; 513 files are byte-identical and the 82 executable/descriptor paths for the managed variants carry the recovered builds. No tracked ramdisk source file was changed.

| Candidate | Image | Bytes | SHA-256 | Historical accepted SHA-256 | ESP tree SHA-256 |
| --- | --- | ---: | --- | --- | --- |
| A, RDSK v1 | `out/recovery2/packages/candidate-a/ESP/ramdisk.img` | 56,318,182 | `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | `A0CA5D6FC12682217238F15E4961F1265CFD8CFAADA5AFCFC3E22F7EC2A101E3` |
| B, RDSK v2 | `out/recovery2/packages/candidate-b/ESP/ramdisk.img` | 56,321,406 | `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` | `E51DD82D8094BE4CD17E8C123F6134ECB71A4770941616AE2264CC9496F57CDC` |

Both ESPs contain exactly `EFI/BOOT/BOOTX64.EFI`, `kernel.elf`, and `ramdisk.img`; Candidate B was selected explicitly as v2, while the production default remains v1. The loader and kernel hashes are common to both candidates. Each candidate’s managed-artifact and ramdisk audits pass 41/41.

The production `Tools/AMCONV2G/validate_candidate_packages.py` was invoked with both staged candidates. It validates Candidate A’s loader and ELF structure, then rejects the loader at its accepted-hash gate (`EFI loader differs from accepted loader`) before reaching Candidate B. Candidate B loader and ELF shape were checked independently with the validator structural routines. No official package manifest was created. Both reconstructed package directories are retained for review, but they are not declared offline-ready manifests.

## 10. Regression qualification

These checks ran locally without QEMU or QAC:

| Check | Result | Scope |
| --- | --- | --- |
| AMCONV1 source compatibility | Pass | Nine source-contract checks; protected Server checkout read-only |
| AMCONV2B/C folder binding and mount lifetime | Pass | Source contract and hosted .NET tests |
| AMCONV2D FAT inspection | Pass | Hosted .NET tests |
| AMCONV2E RDSK v1 inspection | Pass | Hosted .NET tests |
| AMCONV2F RDSK v2 source, generator, CRC, and reader | Pass | Source checks plus hosted generator/reader tests |
| AMCONV2G ramdisk packaging audit | Pass | Hosted Python tests |
| AMCONV2G AppRuntime service diagnostics | Pass | Source-contract checks only |
| AMCONV2G Root UI routing | Pass | Source-contract checks only |
| AMCONV2G chooser-close forensics | Blocked | Required retained R4R4 kernel missing at `out/amconv2g-r4r4-20261108/candidate-a/ESP/kernel.elf` |
| AMCONV3A Server Root contract and adapter | Pass | Source checks and hosted adapter tests |
| Phase 33 wire regression | Pass | Static wire-layout check |
| Task Manager Memory Details | Pass | Source regression script |
| UEFI desktop interaction | Pass | 42 hosted assertions; .NET 8 x64 was unavailable, so the test used process-local major-version roll-forward on .NET 10 |
| Phase 35 verifier matrix | Fail | Eight modes fail the shared generic service-symbol check; no-read fails the read-symbol check |
| Candidate package validator | Fail | New loader hash is not the accepted historical loader hash |

There is no separate AMCONV3B-only hosted test project in this checkout. The AMCONV3A contract/adapter tests and AppRuntime service source checks passed; the guest service acceptance remains pending. Detailed logs and `check-results.csv` are in `out/recovery2/regression`.

## 11. Repeatability

- RDSK v1 built twice to SHA-256 `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` both times.
- RDSK v2 built twice to SHA-256 `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` both times.
- Repeated ESP staging produced identical loader, ELF, and ramdisk hashes for each candidate.
- Both candidate audits report stable 41/41 descriptor, build, ramdisk, and compiled-allowlist agreement.
- Repeated AppRuntime publish/ELF output is not byte-stable across output paths, as detailed above. No claim of stable complete ELF/package inputs is made.
- Phase 34’s supported build cleanup removed 81 named intermediate directories from Phases 27–33. A high-value preservation audit, excluding those cache/obj/runtime-pack directories, compared 153 items before and after with zero differences. Phase 34 stage artifacts remain present.

## 12. Repository and external-resource protection

No branch switch, merge, rebase, cherry-pick, reset, clean, fetch, pull, push, or remote write occurred. The E: snapshot and protected checkouts were read-only. No QEMU, QAC reservation, or physical guest test occurred.

The three tracked Python bytecode files that had been changed during earlier tool execution were restored byte-for-byte from their HEAD blobs and verified with `git hash-object`. No tracked implementation, runtime, build-tool, or ramdisk source changes are included. Generated files and package outputs remain under ignored build/recovery paths.

## 13. Deliverable and evidence locations

This report is the only intentional tracked change. Key evidence:

- Managed artifact generator report: `out/recovery2/managed-artifacts-generated.csv`.
- Static managed PE inspection: `out/recovery2/logs/managed-image-static-inspection.csv`.
- AppModel and AppRuntime publish logs/maps/ELFs: `out/recovery2/kernel-appmodel` and `out/recovery2/kernel-appruntime`.
- Repeat AppRuntime artifacts and comparison: `out/recovery2/kernel-appruntime-repeat` and `out/recovery2/kernel-repeatability.json`.
- Candidate ESPs, images, tree hashes, and per-candidate audits: `out/recovery2/packages`, `candidate-a-v1-managed-artifacts.csv`, and `candidate-b-v2-managed-artifacts.csv`.
- Regression logs and status: `out/recovery2/regression`.
- Phase 23 package, source, and Phase 35 verifier evidence: `out/recovery2/logs` and `out/dotnet`.

## 14. Remaining missing or unaccepted artifacts

- No accepted Candidate A/B package manifests exist because the production validator rejects the loader hash.
- The rebuilt loader and both RDSK images differ from their validator-accepted historical identities.
- The AppRuntime ELF hash differs from the historical kernel SHA-256.
- Phase 23’s source-cache modification set and 9.0.0 package hashes do not exactly reconcile to the E: snapshot.
- Phase 26’s CoreLib adaptation hash differs from the lock.
- Historical R4R6 raw screenshots and serial traces remain unavailable; package reconstruction did not recreate them.

## 15. Historical evidence limits

The chooser-close regression depends on a retained R4R4 candidate kernel and associated serial forensics, neither of which is present at its expected path. It stopped at the missing kernel before making any guest claim. No historical visual evidence or trace was synthesized.

## 16. AMCONV3B guest readiness

Classification: **not ready for QAC guest acceptance**. The artifacts are genuine local builds and pass structural, staging, and managed-artifact checks, but the official candidate package validator rejects the new loader identity and no candidate manifest was produced. Hosted tests do not establish UEFI boot, service behavior in a guest, or AMCONV3B acceptance.

## 17. Recommended next step

Reconcile the approved historical source/package identity set and obtain a loader plus versioned RDSK inputs that satisfy the retained production package validator, or perform a separately reviewed new offline qualification that establishes new accepted hashes and provenance. Then rerun the package validator to create both manifests. Only after that offline gate passes should the candidates be scheduled for QAC guest acceptance; historical screenshot/trace recovery remains a separate evidence task.

**Local commit:** this report is committed locally on `APP_MODEL`; the exact report commit and ending HEAD are supplied in the completion message.
