# BUILD_INFRA R32 — source provenance and runtime link

**Outcome B — `R32_BUILD_CHAIN_ADVANCED`.** R32 rebuilt the source-pinned GUIDEXOS runtime library, private ILC, and runtime package, then reproduced the ordinary target link failure from both source and packaged assets. The supported Phase 29 producer compiled a source-derived GUIDEXOS CoreLib, then stopped because its required Windows NativeAOT compile database is absent. The runtime's supported Windows configure path cannot generate it on this machine: only Visual Studio 2026 is installed, while the pinned runtime build script requires Visual Studio 2022. No source-matched target PE was emitted.

## Baseline and isolation

R31's complete handoff and qualification evidence were read. The source checkout was verified at `25579c268ad6e20a18ec4163abedff6649425e6a` on `codex/build-infra-r31-pe`. R32 was created in `D:\dev\guideXOSUEFI_BUILD_INFRA_R32` on `codex/build-infra-r32-pe` from that commit. The MODERN_INPUT and APP_MODEL checkouts, R31 worktree, mainline, retained overlays, and existing artifacts were not edited.

The five retained runtime status snapshots still match R31 exactly:

| Runtime checkout | Status entries | Status SHA-256 | R32 check |
| --- | ---: | --- | --- |
| R27 `runtime-source` | 55 | `835E46C8C4B5284A30D285F641CD8EA001B5441E2E7A9DC2F62673B9AD04C6BE` | match |
| R28 `runtime-source` | 55 | `835E46C8C4B5284A30D285F641CD8EA001B5441E2E7A9DC2F62673B9AD04C6BE` | match |
| `D:\dev\BUILD_INFRA_R29_runtime` | 55 | `835E46C8C4B5284A30D285F641CD8EA001B5441E2E7A9DC2F62673B9AD04C6BE` | match |
| `D:\dev\BUILD_INFRA_R30_runtime` | 63 | `3ED0F6160852ABB9AC5BB2EC3D9B9796CB1DC0500DB9BAA3C277433653E9379A` | match |
| R18 `out\rt` | 53 | `536F12AB7BC60196633F468C03235AA59E6B873B334E1F07234B6B53AE9D0537` | match |

R32's new isolated runtime clone is pinned to `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. The Phase 26 producer's three temporary tracked CoreLib/thread edits were restored to that clone's pinned source after the build gate. Its independently staged runtime overlay remains recorded; the private ILC build output created inside that new clone is retained as a generated artifact.

## Reproduced provenance failures

The fresh R32 checkout reproduces both managed-artifact failures:

| Failure | Exact observation |
| --- | --- |
| Missing record | `managed_artifacts.py` exits 1 because `out\dotnet\phase29-managed-notification\phase29-managed-notification-build.json` does not exist. |
| Retained-record byte mismatch | The APP_MODEL record (`031DBDB0B96D8E98ACDA6B17434602AFEFD855B9AC4017DF45A674328AED7F43`) records its success output as 702,976 bytes / `93B3317AC31ABB71B5981BC40E004FE01AB14CA4C5ECA3624119E2D7BB84BE73`. That recorded build output still matches its record. The staged Phase 29 EXE in both APP_MODEL and R32 is 706,048 bytes / `275C4F166F6964478A68D08E61B22BAB23507CF2B07F32C1BB7EE90EE52B0F56`; it does not match the recorded build bytes. |

This is a producer/output mismatch, not a missing hash calculation. R32 did not copy the APP_MODEL record or claim that it describes the staged EXE. The exact commands and stderr are in [the reproduction evidence](evidence/R32/reproduce-missing-command.txt) and [the retained-record evidence](evidence/R32/reproduce-retained-command.txt).

## Supported producer chain and results

The supported chain is Phase 21/22/23 source preparation → private ILC and target runtime pack → Phase 26 managed-proof producer → Phase 29 five-variant builder → Phase 29 stager → the unmodified managed-identity generator. The generator reads build records for Phases 29–35 and requires 41 staged executable/descriptor pairs (5/9/5/3/5/5/9). It cannot produce `ManagedArtifactIdentities.g.cs` from a partial set.

| Order | Producer and pinned input | R32 result |
| ---: | --- | --- |
| 1 | `qualify_r29.py stage`: R28's verified overlay evidence plus runtime source commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, copied to the new R32 runtime clone | Passed; 62 staged file hashes recorded. A local copy of the R29 runtime `.dotnet` tool tree has 5,220 files; pinned `dotnet.exe` SHA-256 `D638BFFF33BF25528067A2EE80785888742B9CB9DEF0562296CDE9D76A2B5109`. |
| 2 | Authentic Phase 21, Phase 22, and Phase 23 source patch producers | Passed. The Phase 23 ILC patch identity is `guidexos-ilc-target-v1`; its source commit is `9d5a6a9...`; the staged source compatibility comparison has zero mismatches. |
| 3 | `build_runtime_r28.ps1` on the isolated R32 clone | Native build exit 2; focused pack exit 0; private ILC build exit 0. The native blockers are `src/coreclr/gc/vxsort/isa_detection.cpp(115)` (`DetermineSupportedISA` undeclared) and `src/native/watchdog/watchdog.cpp(17)` (`sys/wait.h` absent). The focused pack produced `Runtime.WorkstationGC.lib` despite those unrelated targets failing. |
| 4 | `build_private_ilcompiler.ps1`, using the R32 source patch and R28 host JIT/runtime tools | Passed. Private `ilc.exe` SHA-256 `6440FFC241AD0ABFBB5855616F779DBB081911D3F44CB59FBA972A96978BB740`; host `jitinterface_x64.dll` SHA-256 `439A6189D1A20E6834319683ABD5442280F6A64BABFC3DD7A6B1CCFBDB904387`. |
| 5 | `build_target_pack_r28.py`, with the R18 template archive and R32 native assets | Passed. Template archive SHA-256 `08AB1FFC429158A8022E38A39B2ED79E90B4CC85DE58D215374F7E754B39EC6D`; R32 archive SHA-256 `144348E044E5752C48A902BA7D3F478FCA6DC1FE25E8FB12480B20BF03EE4699`. Framework assets retained from the verified template; seven native assets replaced and rehashed. |
| 6 | `run_link_r28.ps1`, first against source assets and then against the R32 package | ILC exits 0 in both runs. Fixed and relocatable links each exit 1120 with exactly one unresolved symbol, `RhRegisterOSModule`. No force-link option was used. |
| 7 | `build_phase29_managed_notification.ps1` using the R32 Phase 23 pack | The Phase 26 CoreLib build succeeded (0 warnings, 0 errors; `System.Private.CoreLib.dll` 5,468,160 bytes / SHA-256 `D48FE7CCC6BC5167757B09823D1EBA3CCA7764503C22EEB6B1E94AEDF1561DF7`). The builder then failed at its required Windows compile-command record. No Phase 29 record or five-variant output was created. |
| 8 | `stage_phase29_image.ps1` and `managed_artifacts.py` identity generation | Not run past the missing Phase 29 record gate. No generated identity source is claimed. |

The Phase 26 producer now source-hash guards the GUIDEXOS P/Invoke resolver adaptation instead of accepting a marker-only match. Its pinned base CoreLib normalized hash is `6C1BEB27D5BEB17A97A5A2B39F149C8131E0A254F7A845EFE7C6E059E0EDED50`; its transformed normalized hash is `8C741B617DE88C1BED28126D98C96FFA2367EAF73733C0096BB8F43AB35A76CA`. The adaptation adds the `PalGetProcAddress` internal call, GUIDEXOS last-P/Invoke-error handling, and GUIDEXOS module/method fixups. It is a CoreLib P/Invoke prerequisite only; it does not provide or link `RhRegisterOSModule`. The CRLF-sensitive `TARGET_WINDOWS` guard was also corrected while preserving the pinned source line endings.

Phase 26 requires `out\rt\artifacts\obj\coreclr\windows.x64.Release\compile_commands.json`, including a `Runtime.WorkstationGC` command for `nativeaot\Runtime\windows\CoffNativeCodeManager.cpp`. The file is absent. R32 attempted its declared producer, `out\rt\src\coreclr\build-runtime.cmd -x64 -release -os windows -component nativeaot -configureonly`; it exited 1 with “Visual Studio 2022 with C++ tools required.” `vswhere` found Visual Studio Community 2026 (`18.13.12511.8`) / MSVC `14.52.37025`, and no VS2022 `[17.0,18.0)` instance. R32 did not fabricate a compile record or reuse a command from another checkout.

## Runtime link dependency and safety gate

The undefined symbol is in the actual R32 `bootstrapper.obj` (`ABEF58E2A7372488FCFAFA8CCC1C90191AC1C102AD5EA829DBE0080CBA3EFCE5`), referenced from `wmain`. The bootstrap calls `RhRegisterOSModule` after `RhInitialize` and before `InitializeModules`. Its C ABI is `bool(void*, void*, uint32_t, void*, uint32_t, void**, uint32_t)`: module base, managed start/size, unboxing start/size, callback table/count. On AMD64 these are RCX, RDX, R8D, R9, and stack slots +0x28, +0x30, +0x38. The call does not carry mapped-image length, callback-span ownership, a mapping lease, or walked-thread stack context.

The pinned upstream provider is the real `RhRegisterOSModule` in `src/coreclr/nativeaot/Runtime/windows/CoffNativeCodeManager.cpp:1179`. The Windows branch of `Runtime/CMakeLists.txt` includes that file; the GUIDEXOS branch does not. `dumpbin /linkermember:2` found no `RhRegisterOSModule` in the R32 `Runtime.WorkstationGC.lib` (`95466C4B387AA6B7A15B7E5466A054223DE762B8610C4DC697C908CB2723F47E`). The source and package link logs independently show `bootstrapper.obj : error LNK2019: unresolved external symbol RhRegisterOSModule referenced in function wmain` and `LNK1120: 1 unresolved externals` for both fixed and relocatable variants. See the [symbol provenance record](evidence/R32/symbol-provenance.json) for the COFF index, ABI slots, source selection, and archive search result.

R29's safe-registration prerequisites remain unqualified: loader-owned readable image/callback spans and immutable lifetime; retained stack bounds and saved-register locations for the walked thread; failure propagation for outgoing-argument bounds and GC/EH decoding; and failure-atomic manager publication, callback ownership, and retirement/quiescence. The registration path remains fail-closed. R32 adds no provider, alias, forced link, or success stub.

## Qualification and limits

| Qualification | Result |
| --- | --- |
| R21 contract tests | 97 debug and 97 release checks; 0 failures |
| R22 allocation/capture tests | 20 debug and 20 release checks; 0 failures |
| R30 ELF loader capture integration | 25 debug and 25 release checks; 0 failures; hosted simulated firmware |
| R23–R28 regressions | 15 component suites; all exit 0 |
| Authentic unwind | 5,255 debug and 5,255 release comparisons; 0 failures |
| Owned registration | Debug and release passed; hosted tests only |
| R29 source consumers | Debug and release passed; hosted tests only, no target execution |
| Hosted kernel verifier | Debug 38/38 and `UEFI_DIAGNOSTIC_BM1` release 38/38 |
| Bounded unwind and hosted PE preflight | 69 tests per configuration; 20 Windows-reference cases; 0 failures |

These hosted provider and simulated-loader results are separate from target-link evidence. No target PE exists, so machine/section/import/relocation/TLS/exception-directory/metadata-range checks, page-table ownership, and boot behavior are unqualified. No QEMU, QAC, physical, or production boot test was run. A full managed identity generation remains blocked by the absent seven current build records and staged set; the Phase 29 producer gate is specifically the missing Windows NativeAOT compile database/toolchain prerequisite.

## Artifact hashes

| Artifact | SHA-256 |
| --- | --- |
| R32 `Runtime.WorkstationGC.lib` | `95466C4B387AA6B7A15B7E5466A054223DE762B8610C4DC697C908CB2723F47E` |
| Private `ilc.exe` | `6440FFC241AD0ABFBB5855616F779DBB081911D3F44CB59FBA972A96978BB740` |
| R32 runtime package archive | `144348E044E5752C48A902BA7D3F478FCA6DC1FE25E8FB12480B20BF03EE4699` |
| R32 target proof object | `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E` |
| Phase 26 GUIDEXOS CoreLib output | `D48FE7CCC6BC5167757B09823D1EBA3CCA7764503C22EEB6B1E94AEDF1561DF7` |
| Staged Phase 29 success EXE (not build-record qualified) | `275C4F166F6964478A68D08E61B22BAB23507CF2B07F32C1BB7EE90EE52B0F56` |
| Source-matched GUIDEXOS target PE | **not emitted** |

The [R32 artifact manifest](evidence/R32/artifact-manifest.json) records hashes for the evidence files, producer inputs, logs, outputs, and the runtime package manifest.

## Recommended R33 objective

Generate the missing Windows NativeAOT compile database from the same `9d5a6a9` runtime source using the runtime build's supported Visual Studio 2022 toolchain (or a reviewed update to its supported toolset selection). Then rerun Phase 26/29, stage the five outputs, and verify each build-record/staged-byte pair. Keep `RhRegisterOSModule` unresolved in the ordinary target link until R29's loader-lifetime, stack/unwind, GC/EH, and publication contracts are directly qualified.
