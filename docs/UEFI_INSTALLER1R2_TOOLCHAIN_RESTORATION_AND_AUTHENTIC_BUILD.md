# UEFI_INSTALLER1R2 — Toolchain Restoration and Authentic Build

**Date:** 2026-12-15

**Outcome:** **C — INSTALLER1R2_BLOCKED**

## 1. Result

The required MSVC compiler is still unavailable. The authentic build environment reports MSVC **19.52.37032**, while `Tools/Phase20/runtime-source.lock.json` requires **19.52.37029**. The Phase 20 fail-closed compiler gate remains unchanged. Following the qualification instruction, work stopped at this preflight failure: no production build or R2 regression reruns were started, and no installation image or QAC reservation was created.

The missing component is the x64-host/x64-target MSVC v14.52 compiler payload at servicing revision **14.52.37029** (compiler `cl /Bv` version **19.52.37029**). No Visual Studio installation, rollback, or toolchain substitution was performed.

## 2. Repository preservation

| Item | Observed |
| --- | --- |
| Repository | `D:\dev\guideXOSUEFI_INSTALLER` |
| Branch | `UEFI_INSTALLER` |
| Starting HEAD | `28e877a37fb9943ee4744e3ba85b25191f846f69` |
| Starting Git tree | `d4e636ed0de0ca176303138aa2a0272e52efcbe7` |
| `main` and `origin/main` | `0126ecd315cc78e1b7f4678850e7bbae51dec8ff` |
| Starting tracked/untracked worktree | Clean |

The UEFI_INSTALLER1 source, R1 report, existing test logs, and generated artifacts were preserved. R2 adds only this report to the repository. No reset, rebase, clean, mainline change, push, merge, or tag was performed. The repository and artifact directories were inspected read-only except for the new toolchain probe records and this report.

## 3. Toolchain verification

The pinned build script selects `C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat`. That same environment was initialized for the probe saved as `D:\dev\UEFI_INSTALLER1_ARTIFACTS\toolchain-probe-20261215-r2b.log`.

| Component | Verified value |
| --- | --- |
| Selected Visual Studio | Community 18.13.1, build 18.13.12511.8 |
| Visual Studio update time | 2026-12-14 20:05:40.352 UTC |
| `VSCMD_VER` | `18.13.1` |
| `VSINSTALLDIR` | `C:\Program Files\Microsoft Visual Studio\18\Community\` |
| `VCToolsVersion` | `14.52.37025` |
| `VCToolsInstallDir` | `C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\` |
| Selected compiler | `...\14.52.37025\bin\Hostx64\x64\cl.exe` |
| `cl /Bv` | **19.52.37032**, x64 |
| Selected linker | `...\14.52.37025\bin\Hostx64\x64\link.exe` |
| Linker file version | **14.52.37032.0** |
| Windows SDK | `10.0.26100.0`, under `C:\Program Files (x86)\Windows Kits\10\` |
| Pinned product .NET SDK | **10.0.401**, `D:\dev\UEFI_INSTALLER1_TOOLCHAIN\dotnet-10.0.401\sdk` |
| System .NET SDK | **11.0.101**, `C:\Program Files\dotnet\sdk` |

`vcvars64.bat` sets `INCLUDE`, `LIB`, `LIBPATH`, and `PATH` for the selected x64 MSVC and Windows SDK. The MSVC `Hostx64\x64` bin directory is first on that initialized `PATH`; `where.exe cl.exe` resolved to the selected MSVC directory. `where.exe link.exe` found the MSVC linker first and Git's `link.exe` later, so the intended linker wins resolution.

Installed x64-host/x64-target compiler payloads were enumerated:

| MSVC directory | `cl.exe` file version |
| --- | --- |
| `14.44.35207` | `19.44.35230.0` |
| `14.51.36231` | `19.51.36263.0` |
| `14.52.37025` | `19.52.37032.0` |

The exact required compiler is absent. The directory name `14.52.37025` does not identify the compiler binary revision: the binary currently reports `19.52.37032`. No newer compiler was substituted, and no compiler gate or lock was changed.

## 4. Authentic build

The production build was **not run** because its exact compiler prerequisite failed. NativeAOT, strict Phase19 audit, managed artifact agreement, EFI bootloader, RAMDISK/proof payload source matching, and production output validation therefore remain unqualified for R2. There are no new accepted output hashes.

The retained R1 build log is `D:\dev\UEFI_INSTALLER1_ARTIFACTS\authentic-build-rerun.log` (SHA-256 `E97F2DA10191D62CCF6149F16069314D344AB1A6CC3E5DFE6B542E923F0FB397`). It records the earlier stop at the same compiler gate and is not a fresh R2 build. No fresh kernel, `EFI/BOOT/BOOTX64.EFI`, RAMDISK, or ISO was produced.

## 5. Hosted regressions

R2 did not rerun the requested suites because the missing compiler triggered the stop condition before build qualification. The most recent retained qualification logs are from 2026-12-15 and report these successful hosted results:

| Suite | Retained result | Log SHA-256 |
| --- | --- | --- |
| GPT/ESP candidate-image and file safety | 12 passed | `E3D11E0D9DEAD2ACE604C6DC6C4A22C766F8B98AF7E119D9E97C4589477F41F1` |
| SystemMode / LiveMode fallback | 5 passed | `22F1F0E1203ADD95121259EFDA2717BE3C48A458D34B7D75B724E6418A23B708` |
| Phase19 stock-import regression | 132 imports across 11 DLLs; 3 negative cases passed | `4EF1D0910C38EECDAEA0FC72607DF35B1E9790BFD6242B85CDE5944798FB8BB1` |
| TrueType and settings regression | Passed, zero reported failures | `9CA319C612E0FAC07F8EBD19BF014403052BCF62F46E3B647393583F618B7690` |
| Desktop interaction assertions | 42 passed | `9DEF533ECF088351B44AE7BD729826061D42260475FC51C912433F0C7D9CA1BE` |

These are retained R1 results, not new R2 executions. The TrueType log retains the accepted pixel hashes: Roboto warm draw `0xEC1A69C86C9C5CC6`; Bitmap shell title/taskbar/clock/start-menu `0x599B7282176E4F39`, `0xA1E78F23185F50C1`, `0x4F3982E609B742C1`, `0x0C8FC1FFD90FE0F9`; desktop labels Bitmap/TrueType `0x516CF4DDDD592FA5` / `0xCA072B25DA72092E`; provider notification Bitmap/TrueType `0xD6B530CE181F1CF4` / `0xF0BC7E0EFCD0350D`; dialog Bitmap/TrueType `0xD6B530CE181F1CF4` / `0xECA211AF908DE598`. The recorded production default remains Bitmap.

## 6. Installation image and QAC

The designated candidate `D:\dev\UEFI_INSTALLER1_ARTIFACTS\guidexos-uefi-installer1.img` does not exist. The previously reviewed host-side generator can prepare a structural GPT/FAT16 candidate when supplied a fresh build ESP, but without an accepted R2 build there are no source-matched boot files to stage. No image was created or overwritten. Independent partition verification and guest qualification were not run.

No QAC reservation was requested or used. EFI loader execution, kernel/desktop execution, installed-root mount, writable installed filesystem, Installed Mode verification, and settings restoration all remain unqualified. The generator's planned root partition remains unformatted and empty until writable installed-root support exists.

**Font persistence Gate P remains deferred.** Hosted Save Settings checks and the retained pixel hashes do not establish settings persistence across a cold reboot from a writable installed root.

## 7. Source and artifact hashes

| Evidence | SHA-256 or Git identity |
| --- | --- |
| Evaluated source revision | Git commit `28e877a37fb9943ee4744e3ba85b25191f846f69`; tree `d4e636ed0de0ca176303138aa2a0272e52efcbe7` |
| `Tools/Phase20/runtime-source.lock.json` | `9CC8B0A13823ED0B4DA16F360C7774718E8A35465D24599431555E0DF4CF4E0F` |
| `Tools/Phase20/build_pinned_runtime_source.ps1` | `9B1A983FB012F603B972BFF17387702FEE79721784E753AED190CF81AA759C99` |
| Selected `cl.exe` | `D8C46A127D398EBA987CAECDA686EC54F8563774535D364A784AAFFAC7DAADEE` |
| Selected MSVC `link.exe` | `5AAF9365FABD86EB2A7F3FCCD85C835E1453C462A93D44270058BA583414C276` |
| R2 toolchain probe command | `8D7456B35C6594184323869058FED48DEC4DF4F3581923DF1130E415DB3BAB73` |
| R2 toolchain probe log | `58991DFFEC542485FE9D82D96F6827B994E52840064A85E9696DDDA86F2652EF` |
| Retained R1 evidence manifest | `6D9BA8D93D9652BCA4D0CEAAB3D71A96099A5C0AC37F3C1D405F262A3C0FD1F3` |

No fresh production outputs or disk candidate exist to hash. The retained build and test log identities are listed in their sections above.

## 8. UEFI_INSTALLER2 scope

Resume installer development after the exact build environment is reproducible. Proposed scope remains:

1. Preserve and verify the pinned compiler across Visual Studio servicing while retaining the fail-closed version check.
2. Add bounded GPT parsing and partition-backed block views with file-image fault coverage.
3. Carry validated EFI boot-volume and physical-device identity into the kernel so the boot ESP can be matched to its disk.
4. Mount and verify a writable FAT root on that disk; retain LiveMode when device provenance or writes are ambiguous.
5. Bind image preparation to a source-revision-specific production build record and verify staged files, writes, and sync.
6. Qualify guest boot and installed-root gates only after a fresh authentic candidate exists; attempt Gate P only after cold-reboot restoration from a genuine installed boot.

**R2 outcome: C — INSTALLER1R2_BLOCKED.** The immediate prerequisite remains recovery of MSVC `19.52.37029` through the owner-managed Visual Studio process or an authenticated local toolchain archive.
