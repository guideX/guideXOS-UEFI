# APP_MODEL RECOVERY3 — Build Identity and Package Provenance

**Outcome: `APP_MODEL_RECOVERY3_PROVENANCE_PARTIAL`**  
**Date:** 2026-12-06  
**Branch:** `APP_MODEL`  
**Starting HEAD:** `b76604f20fc85832ce33d1cb66f0a349035aa14f`  
**Ending implementation HEAD before this report-only commit:** `6a5106f838621e7c9b00d9f4ba592cb6df10bdcc`

The RECOVERY2 baseline and outputs were preserved. AppRuntime repeat-build differences and current RDSK generation are attributed with byte-level evidence. The Phase 35 static verifier defect is corrected and its full nine-mode matrix passes. The reconstructed kernel and loader are structurally valid, and both retained candidate staging trees pass the 41-row managed-artifact audit. The production package validator still rejects both candidates at its pinned historical loader hash. Its versioned RDSK pins also do not authorize the reconstructed images. No authoritative RECOVERY3 package manifests were created, and the packages are **not offline-ready**.

## 1. Baseline and preservation

The checkout was `D:\dev\guideXOSUEFI_APP_MODEL`, on `APP_MODEL`, at the expected starting HEAD. The initial working tree was clean, `origin/APP_MODEL` matched exactly (ahead/behind 0/0), and the initial record is `out/recovery3/initial-status.txt`. RECOVERY2 outputs and `docs/APP_MODEL_RECOVERY2_BUILD_AND_ARTIFACT_RECONSTRUCTION.md` were present and left intact. The historical AMCONV3B acceptance report was also reviewed.

The Phase 35 verifier correction and its regression tests were committed locally as `6a5106f838621e7c9b00d9f4ba592cb6df10bdcc`. This report is a follow-on documentation commit. Nothing was pushed. The branch was not switched, reset, rebased, or cleaned. No QEMU, QAC, or physical test was run.

The historical binary search was limited to the checkout and the justified read-only recovery locations `E:\CodexArtifacts\guideXOSUEFI_RECOVERY2R1_20261129` and `E:\guideXOSUEFI_APP_MODEL_BUILD1E`. The accepted original loader, kernel, and RDSK files were not found there. Their hashes remain immutable references; no hashes were synthesized or substituted.

## 2. Artifact identities observed

| Artifact | Historical accepted identity | RECOVERY2 reconstructed identity | RECOVERY3 controlled output / disposition |
|---|---|---|---|
| AppRuntime kernel ELF | `F0DB1AE06F85AA271C5575E3CF9C9CA76E22840EAA4D17B7C8AB408A4A3BC9CD` | `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` | Repeat build `83D53845F5DF8F47BF93DEF334FD091206116988ECB87ACCE342DEC6E23C0779`; both are 4,911,104 bytes. Historical raw bytes unavailable. |
| EFI loader | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` | Same current identity and size, 49,664 bytes; structurally valid but rejected by the historical loader pin. |
| RDSK v1 | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | Candidate A: `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` (56,318,182 bytes) | Tracked-source repeat: `2AB08D7364736B8F9A1008B8DAD6C631ABC8A58CD5E8EC6D269D67735719CA4F` (56,431,334 bytes), byte-identical across two generations. |
| RDSK v2 | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` | Candidate B: `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` (56,321,406 bytes) | Tracked-source repeat: `64806A036DCABC12BB75FA96539B52FE916F934FF54408859412E2D82911DC84` (56,434,558 bytes), byte-identical across two generations. |

The RECOVERY2 candidate ESP tree hashes were recomputed read-only with the production tree-hash routine: Candidate A `A0CA5D6FC12682217238F15E4961F1265CFD8CFAADA5AFCFC3E22F7EC2A101E3`; Candidate B `E51DD82D8094BE4CD17E8C123F6134ECB71A4770941616AE2264CC9496F57CDC`. These are observed hashes of the retained RECOVERY2 staging trees, **not** RECOVERY3 release identities or manifests. The complete read-only result is `out/recovery3/candidate-validation-summary.json`.

## 3. AppRuntime repeat-build attribution

The two complete AppRuntime build outputs and logs already preserved in RECOVERY2 were compared. Both used the same checked-out source, SDK 10.0.401, `Release`, `UefiDiagnosticMode=AppRuntime`, pinned NativeAOT references, VS 18 `vcvars64`, `SkipISO=true`, and the same converter. The preserved publish command is `out/recovery2/kernel-appruntime/publish-appruntime.cmd`; the repeat command changes only the isolated output and map paths. No source edits occurred between the two builds.

Both PE outputs are 4,892,672 bytes. Their SHA-256 identities are `98731AB23C94E012E0BF21A7AB5B003C7E0CF01F94369C991AB5486D4377B8FB` and `565ED5A111694614B9AA821D2DE4D2E89DB39014453BBFB79FF3E4284C3253FD`. The converted ELF outputs are both 4,911,104 bytes with identities `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` and `83D53845F5DF8F47BF93DEF334FD091206116988ECB87ACCE342DEC6E23C0779`.

The mismatch is concentrated in read-only/debug and unwind layout:

| Image range | Difference |
|---|---|
| PE `.rdata` | 139,280 bytes differ across 4,575 sparse ranges; affected file-offset envelope `0xED68C–0x110CDB` (end exclusive). |
| PE `.pdata` | 2,782 bytes differ across 2,742 ranges; affected file-offset envelope `0x4A1E08–0x4A9E85` (end exclusive). |
| Other PE bytes | PE-wide total is 142,068 differing bytes. The COFF/debug timestamps, CodeView record, and section metadata also differ. Normalizing timestamp fields leaves 142,060 differing bytes. |
| Converted ELF | 142,062 bytes differ across 7,317 sparse ranges, file-offset envelope `0xEF48C–0x4AC085` (end exclusive), in mapped `.rdata` and `.pdata` data. |

The executable `.text` hash is identical (`B2214555B484CB942E496B1917A9B55A90064C0FACAB2C339AACB6B32035D8FC`). `.unbox`, `.managed`, `.data`, `.modules`, and `.rsrc` are also byte-identical. Both PE images have eight sections, entry RVA `0x18B8`, image base `0x10000000`, and no PE relocation directory. Their COFF/debug timestamps are `1796502120` and `1796503116`. Both converted ELFs are ELF64 little-endian `ET_EXEC` for x86-64, with eight `PT_LOAD` segments, entry `0x100510E8`, and no dynamic or interpreter segment.

The CodeView records name different native PDB output paths and contain different GUIDs and timestamps. The first build records GUID `1476B85D-169B-4FA0-AE36-7F0CAD18E5A6`, timestamp `1796502120`, and PDB path `D:\dev\guideXOSUEFI_APP_MODEL\out\recovery2\kernel-appruntime\bin\x64\Release\net7.0\win-x64\native\guideXOS.pdb`; the repeat records GUID `167BB2C7-0369-4BD7-8BB4-09B730A6437D`, timestamp `1796503116`, and the corresponding `kernel-appruntime-repeat` path. The native PDBs are both 3,035,136 bytes but differ in SHA-256 (`DAF14693397BFB91EF221A0990CE3BF30410179A5A4EF328DFE87A0F4E6494CE` and `2658E2C20BC1ECCD2FB31F19812D139E9EA0A2B8D3E3B20DA14B7939F06C883F`); each publish copy matches its own native PDB. The `.rdata$zzzdbg` contribution grows by four aligned bytes (`0x19C` to `0x1A0`); the subsequent `.xdata` and `.edata` layout moves by four bytes. `.xdata` bytes compare exactly after applying that offset. All 2,773 runtime-function entries retain the same begin/end RVAs; 2,742 unwind-info RVAs move by exactly four. The 2,742 changed map addresses are all in map segment `0004`; no executable function address changes. The managed `guideXOS.dll` and its managed PDB in the build outputs have identical hashes and sizes.

This is classification **B — equivalent code with layout differences**, with a limitation: the section and unwind metadata comparison supports equivalent code layout, but there was no guest execution or semantic equivalence proof. The differing bytes are present in the NativeAOT PE before conversion; the converter carries them into the ELF. The evidence identifies the output-specific CodeView/debug metadata and the resulting unwind-pointer shift, but the NativeAOT-generated native object files and linker response files were not retained, so the exact point at which the RSDS record is created cannot be isolated further. No metadata was normalized or ignored. No small supported deterministic-build option could be established from the retained inputs, so no linker/runtime configuration was changed.

Detailed parser output is in `out/recovery3/kernel-repeatability-details.json`, `out/recovery3/kernel-layout-attribution.json`, and `out/recovery3/native-pdb-hashes.json`.

## 4. Historical kernel and runtime provenance

The AMCONV3B report records source implementation HEAD `0c3841414fd4039c032adfc3ed0b97d3880db7a4`. The current checked-in source includes that implementation and the AppRuntime map contains `ServerRootAliasGuestDiagnostic__Run` and `ComputerFiles__Dispose`. The current project keeps the fixed kernel image base at `0x10000000`; the rebuilt entry is `0x100510E8`. This establishes source and layout inputs, not byte equivalence with the missing historical kernel. The historical kernel hash cannot be reproduced or binary-compared from the available evidence; that historical comparison remains **D — unattributed**.

The tracked kernel NativeAOT package references remain `Microsoft.DotNet.ILCompiler` and `runtime.win-x64.Microsoft.DotNet.ILCompiler`, version `7.0.0-alpha.1.22074.1`, with tracked package hashes `D143C68E1600A53B4F4823A1BEBCA4A63859E6412CBCF8368C324B1610D10B54` and `D6EC10854A9D8507B872F4A90EF0DC32CFE9507AA7E651BF453AF432B657AFB8`. The RECOVERY2 environment was .NET SDK 10.0.401, VS 18.11.1, MSVC toolset directory 14.51.36231, compiler 19.51.36263.0, and linker 14.51.36263.0. Exact historical kernel compiler/linker and environment properties are not retained, so a historical toolchain match is not established.

The Phase 23 private 9.0 pack is a separate managed-proof path, not the kernel's pinned NativeAOT compiler. Its source lock names `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, but the recovered source-cache audit expected 54 modified tracked files and found 53. The unmatched `StartupCodeHelpers.cs` expected hash was `2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F`; the recovered/E: file hash was `FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3`. The three reconstructed private NuGet package identities also differ from the E: copies and shared cache. These facts leave exact Phase 23 app-artifact provenance unresolved; they do not establish that the two kernel instruction streams differ.

The rebuilt kernel is a valid current ELF with the intended fixed-base entry and no forced unresolved-symbol link. Equal historical/current lengths do not prove equivalence. A qualified new kernel identity would be required if the current recovered source and pinned toolchain are authorized for a new release.

## 5. EFI loader identity and trust boundary

`Tools/AMCONV2G/validate_candidate_packages.py` hardcodes `ACCEPTED_LOADER=C185...` and separate accepted RDSK v1/v2 hashes. It checks the exact ESP file set, AMD64 PE32+ EFI Application structure, kernel ELF64 `ET_EXEC`/x86-64 structure and executable entry, fresh-kernel staging equality, stale-kernel rejection, exact versioned RDSK identity/version, and presence of a managed-artifact audit CSV. Its hash checks are a release-integrity allowlist, not a general PE compatibility check. The script has no supported workflow for adding an authorized new loader or RDSK version. Its local JSON manifest is unsigned and does not by itself make self-generated hashes authoritative.

The current rebuilt loader is 49,664 bytes and hashes to `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628`. `dumpbin` confirms AMD64 (`0x8664`), PE32+ (`0x20B`), EFI Application subsystem 10, entry RVA `0x54E0` in `.text`, five sections (`.text`, `.rdata`, `.data`, `.pdata`, `.rsrc`), and no import table. The historical R1 report records the accepted loader as 49,664 bytes with the same reported architecture, subsystem, entry RVA, sections, and no imports.

Tracked loader source and `build.ps1` are unchanged between the historical R1 technical source HEAD `5fcbd8841ae715772a963b35a6d377cf5e63247e` and this checkout. The current binary is therefore a rebuild from the same checked-in loader source lineage. The historical loader bytes and exact historical compiler/linker patch version are unavailable, while the current loader's CodeView data records the RECOVERY2 output path and timestamp. Thus the exact byte cause of `C185...` versus `611...` is **unattributed**; structure and source lineage do not prove binary equivalence. The rebuilt loader is not accepted, and its hash was not inserted into the validator.

The current build uses the supported EFI loader project and handoff trampoline. No independent loader protocol behavior test or guest handoff was run in this offline phase. Reuse requires either recovery of the authentic complete `C185...` binary with verified provenance or the separate release/security decision required to establish a new loader identity.

## 6. RDSK v1/v2 difference attribution

The supported generator was run twice for each format from the same checked-in `ramdisk_src` tree. Each pair matched byte-for-byte:

| Format | Size | SHA-256 | Repeat result |
|---|---:|---|---|
| v1 | 56,431,334 | `2AB08D7364736B8F9A1008B8DAD6C631ABC8A58CD5E8EC6D269D67735719CA4F` | identical |
| v2 | 56,434,558 | `64806A036DCABC12BB75FA96539B52FE916F934FF54408859412E2D82911DC84` | identical |

The deterministic repeats rule out generator nondeterminism for those inputs. The candidate images retained from RECOVERY2 were built from a 595-file tree after overlaying 82 regenerated managed files (41 `.exe` and 41 `.gxmi`); the other 513 files remained byte-identical to the recorded base. Comparing the checked-in managed files to the regenerated set found 0/41 `.exe` and 0/41 `.gxmi` byte-identity matches. The tracked executables total 28,997,632 bytes versus 28,884,480 bytes for the regenerated set. The RECOVERY2 RDSK images contain the regenerated set and pass the managed-artifact image audit. The RECOVERY3 `tracked-source` images contain the checked-in set and are diagnostic generator outputs, not candidate packages.

The supported builder's output is reproducible across repeats; the RDSK v2 reader rejects a payload mutation with a bad CRC. Hosted reader/generator checks also validate the v1 and v2 format behaviors and the v2 record/CRC rules. The loader reads the kernel and RDSK as separate ESP files; the kernel ELF is not embedded inside either RDSK image.

Format and ordering review: v1 has a packed 12-byte header and sequential path/length/payload records; it has no timestamp or alignment padding. Its current builder uses `os.walk` enumeration without an explicit sort, so the byte-identical v1 repeats establish repeatability for this fixed tree and filesystem, not order stability across different directory enumeration orders. V2 has a fixed 64-byte header, explicit directory records, sorted ASCII names within each directory, and a CRC-32 at offset 60. Its record table and payload are contiguous with no alignment or padding requirement; the generator writes the checksum after the image content. Neither format records timestamps. V2 repeatability is independent of host directory enumeration order because names are sorted before records are emitted.

No accepted historical RDSK raw image was available for block-by-block comparison of its old ordering, directory records, padding, or stored bytes. The available evidence attributes the rebuilt-image mismatch to changed managed inputs and confirms deterministic generation of the current inputs. It does not fabricate a byte-level comparison to missing historical files. The fresh RDSK identities are legitimate outputs but remain outside the validator's accepted versioned hashes.

Repeat hashes are recorded in `out/recovery3/rdsk/repeats/repeat-summary.json`; RECOVERY2's 595-file overlay inventory is `out/recovery2/candidate-source-preservation.json`.

## 7. Candidate audit and production validator result

The read-only audit of both retained ESPs found exactly `EFI/BOOT/BOOTX64.EFI`, `kernel.elf`, and `ramdisk.img`. The loader is a valid AMD64 PE32+ EFI application; the kernel is valid ELF64 little-endian `ET_EXEC`/`EM_X86_64`, with eight load segments and entry `0x00000000100510E8`. RDSK headers identify the expected v1 and v2 formats. The separate managed-artifact audits each report 41 artifacts and 41/41 for descriptor/executable, build/staging, ramdisk/staging, and compiled-allowlist agreement.

The exact production validator failure was reproduced without writing manifests. `build_manifest` rejects Candidate A and Candidate B independently with `EFI loader differs from accepted loader`. The full CLI failure retained from RECOVERY2 is the same Candidate A error. Both candidates stop before the validator reaches their RDSK hash gate. Therefore the current rejection is specifically an unaccepted loader identity; independently, both RDSK hashes also differ from their accepted pins. Neither is an RDSK-format or ELF-structure failure, and neither is a missing-audit-CSV failure.

No package manifest exists under `out/recovery3`. No accepted hash, manifest, or validator rule was modified. The RECOVERY2 candidate trees were not relabeled as RECOVERY3 official candidates. The full read-only structural/hash check is `out/recovery3/candidate-validation-summary.json`.

The validator is not a general new-build qualification workflow: adding a new candidate would require an approved versioned trust process and authoritative provenance for the new identities, including inputs, runtime/toolchain, build configuration, kernel, loader, RDSK, exact ESP inventory/tree hash, and corruption rejection. Simply writing a manifest containing locally computed hashes would not establish that authority.

## 8. Phase 35 verifier failure and correction

The RECOVERY2 static matrix failure predates RECOVERY2: `verify_phase35.py` was introduced in commit `5fac894f3b70ab10491710fd8ea414a4d1f6a4ca` on 2026-10-04. For the `success` artifact, the failing invocation was:

```text
python -B Tools/Phase35/verify_phase35.py D:\dev\guideXOSUEFI_APP_MODEL\out\recovery2\ramdisk_src\Native\guideXOS.Phase35ManagedPersistentReadProof.exe D:\dev\guideXOSUEFI_APP_MODEL\out\recovery2\ramdisk_src\Native\guideXOS.Phase35ManagedPersistentReadProof.gxmi D:\dev\guideXOSUEFI_APP_MODEL\out\dotnet\phase35-managed-persistent-read\payloads\success\guidexos.map D:\dev\guideXOSUEFI_APP_MODEL\out\dotnet\phase35-managed-persistent-read\payloads\success\obj\Release\net9.0\guidexos-x64\native\link.rsp --mode success
```

The actual error was `verify_phase27.py: Rejected("PAL_SERVICE_SYMBOL_MISSING")`: the Phase 27 verifier required `guidexos_pal_service_request`, which is not the Phase 35 contract. The `no-read` mode failed as `PERSISTENT_READ_PAL_SYMBOL_MISSING` even though its correct contract has no persistent-read call or symbol. All image, descriptor, map, and response inputs existed; this was not a missing historical binary. The verifier is an artifact qualification tool and is not called by the production package validator, so its failure was not the cause of the loader/RDSK package rejection.

The narrow correction gives Phase 35 its own map contract: read modes require `guidexos_pal_persistent_storage_read` at an address in the kernel range; `no-read` requires that symbol to be absent; all modes continue to reject forbidden Windows link inputs. Six unit tests cover both valid cases and missing, out-of-range, unexpected, or forbidden inputs. The current staged artifacts pass all nine modes (`success`, `failfast`, `stale-owner`, `cross-scope`, `malformed`, `no-read`, `one-read`, `two-read`, `not-found`) and reject all 27 deliberate descriptor/image mutations. `no-read` reports no read PAL symbol. The six tests pass. Results are under `out/recovery3/phase35/` and the test log is `out/recovery3/regression/phase35-map-unit.log`.

This closes the Phase 35 **static artifact-verifier** failure for the reconstructed files. No new guest execution occurred; the static result is not presented as a new guest acceptance result. The package validator remains independently blocked by its pinned loader and RDSK identities.

## 9. Historical chooser-close forensic evidence

`Tests/AMCONV2GChooserCloseTests/run_tests.py` was run. It stopped at the missing retained kernel `out/amconv2g-r4r4-20261108/candidate-a/ESP/kernel.elf`; the test expects SHA-256 `B4625386E177A0749D647E7FD3A18C06FCE7D5C5D82CE8E838100D56D9F8AE05`. Its R4R4 serial and the original matching Candidate B kernel are also unavailable. The result is **`HISTORICAL_FORENSICS_UNAVAILABLE`**, not a pass. The current rebuilt kernel was not substituted for historical evidence.

The retained source explanation remains that a second virtual `ComputerFiles.Dispose()` call reached freed `_drives` before the base-class guard. The current source checks `IsDisposed` at line 1025 before event, cache, or `_drives` access. The AppRuntime map contains `ComputerFiles__Dispose`; disassembly at `0x100A6FB0` shows an early branch-and-return on the disposed byte before entering cleanup. Current folder/mount lifecycle hosted tests pass 71/71. This confirms the current guard is compiled and related mount-lifetime regressions pass; it does not recreate the historical guest fault evidence.

## 10. AMCONV3B diagnostic and focused regressions

The current AppRuntime source includes `gxos.shell.this-system`, `This System`, and `Computer`. `guideXOS.csproj` defines `UEFI_DIAGNOSTIC_APP_RUNTIME`, `Program.cs` calls `ServerRootAliasGuestDiagnostic.Run()`, and the AppRuntime map contains that compiled method. The source route targets the established C# Root shell identity and Computer Files path. These source/compile checks pass; guest behavior remains untested as required by this offline phase.

| Check | Result |
|---|---|
| AMCONV3A source contract | 11/11 |
| AMCONV3A hosted adapter | 18 passed, 0 failed |
| AMCONV3B source aliases, AppRuntime route, map symbol | pass; no guest run |
| AppRuntime service diagnostic source assertions | 11 passed, 0 failed |
| Root UI shell-service routing source contract | 21/21 |
| Folder binding and mount lease hosted tests | 71 assertions, 0 failures |
| RDSK v1 inspection/reader hosted tests | 32 assertions, 0 failures |
| RDSK v2 reader, CRC, corruption, directory and lease tests | 58 assertions, 0 failures |
| RDSK v2 generator | 12 assertions; repeat output identical; invalid names/paths rejected |
| Managed RDSK audit tests | 4/4, including expected-version and CRC mismatch rejection |
| RECOVERY2 Candidate A managed-artifact audit | 41/41 across four identity/staging dimensions |
| RECOVERY2 Candidate B managed-artifact audit | 41/41 across four identity/staging dimensions |
| Current loader/kernel structure | pass; exact hashes remain subject to the gates above |
| Production package validation | Candidate A and B rejected at the pinned loader identity; no manifest written |
| Historical chooser forensic | `HISTORICAL_FORENSICS_UNAVAILABLE` |
| Phase 35 verifier map tests | 6/6 |
| Phase 35 static matrix | 9/9 modes; 27/27 deliberate mutations rejected |

Test logs for the fresh hosted/source checks are in `out/recovery3/regression/`. The user-requested focused checks were run without QEMU, QAC, or physical hardware.

## 11. Qualification result and next step

The recovered source and toolchain produce a structurally valid current kernel and loader, repeatable current RDSK v1/v2 outputs, consistent 41-artifact candidate audits, and passing static Phase 35 verification. The remaining blockers are trust/provenance gates, not successful-link or RDSK generator nondeterminism:

1. The authentic historical `C185...` loader bytes are missing. The rebuilt loader `61109...` is valid but unaccepted.
2. The authentic historical RDSK v1/v2 bytes and their exact old managed payload inputs are missing. The current candidates use new managed payload identities and new RDSK hashes.
3. The production validator only accepts the historical loader and RDSK constants and has no approved new-identity manifest workflow. Its local manifest is not an authority source.
4. Exact Phase 23 source/private-pack provenance and historical kernel binary identity remain unresolved. The current kernel must not be represented as the historical `F0DB...` image.

**Smallest next step:** a release/security authority must either provide the authenticated original loader and approve a versioned process for the current RDSK identities, or approve new loader/RDSK trust identities and the authoritative manifest workflow that binds their exact inputs and build provenance. If a new identity is authorized, implement that workflow separately with independent validation and tamper-rejection tests; do not edit the historical constants in place. Until that prerequisite is met, Candidate A/B are not offline-ready and AMCONV3B guest testing is not admissible.

Historical AMCONV3B guest authorization remains separate even after offline package qualification.
