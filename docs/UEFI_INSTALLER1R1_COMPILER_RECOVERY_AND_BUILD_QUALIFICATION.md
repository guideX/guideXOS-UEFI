# UEFI_INSTALLER1R1 — Compiler Recovery and Build Qualification

**Date:** 2026-12-15
**Outcome:** **C — INSTALLER1R1_BLOCKED**

The exact pinned compiler was not recoverable from the installed toolset or its local installer cache. The existing Phase 20 compiler check remains intact. The requested hosted regressions passed, but no fresh authentic production build, disposable disk image, or guest qualification was produced.

## 1. Repository and evidence preflight

- Repository: D:\dev\guideXOSUEFI_INSTALLER
- Branch: UEFI_INSTALLER
- Starting HEAD: a92c8ce342e6116409714f5a26bc04837cd09ee4
- Implementation commit: 886662a501bcf51660542954d351647552093939
- Report commit at preflight: a92c8ce342e6116409714f5a26bc04837cd09ee4
- Live origin/main, read with git ls-remote: 0126ecd315cc78e1b7f4678850e7bbae51dec8ff, matching the requested baseline.
- The starting tracked and untracked worktree was clean. The UEFI_INSTALLER1 code and prior report were preserved. This R1 adds no production-source changes.
- The existing artifact root was D:\dev\UEFI_INSTALLER1_ARTIFACTS. It contained the UEFI_INSTALLER1 manifest, previous build logs, and hosted-test logs. Those files were not overwritten. New rerun logs and a new R1 manifest use distinct names.
- The existing ESP contained only startup.nsh; ISO\guideXOS.iso was an older 28,303,360-byte file. Neither was used as a fresh build output. The designated candidate image guidexos-uefi-installer1.img does not exist.
- Existing build output directories under out and historical artifacts were left in place.

## 2. Compiler mismatch diagnosis

The expected compiler is specified by Tools/Phase20/runtime-source.lock.json as MSVC 19.52.37029. Tools/Phase20/build_pinned_runtime_source.ps1 calls the Visual Studio 18 Community vcvars64.bat, runs cl /Bv, parses the reported compiler version, and fails unless it exactly matches that lock. It does not turn off or loosen the check.

The selected environment is determined as follows:

1. The Phase 20 script calls C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat without a toolset-version argument.
2. The Visual Studio default file currently says 14.52.37025; vcvars64.bat sets VCToolsVersion=14.52.37025.
3. In that environment, where cl resolves to the x64-hosted, x64-targeting compiler under the selected MSVC directory. cl /Bv reports 19.52.37032.

The compiler revision and the toolset directory name are different version fields: the directory remains 14.52.37025, while Visual Studio servicing replaced the compiler binaries in that directory with revision 19.52.37032. The directory name therefore cannot establish that the pinned compiler revision is still installed.

| Check | Observed |
| --- | --- |
| Visual Studio instance | Community 18.13.1, build 18.13.12511.8 |
| Visual Studio update metadata | 2026-12-14 20:05:40.352 UTC |
| Compiler environment | VSCMD_VER=18.13.1; VCToolsVersion=14.52.37025 |
| Selected compiler | C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\cl.exe |
| Compiler identity | Microsoft-signed; file version 19.52.37032.0; SHA-256 D8C46A127D398EBA987CAECDA686EC54F8563774535D364A784AAFFAC7DAADEE |
| Selected linker | Same MSVC directory; file version 14.52.37032.0; SHA-256 5AAF9365FABD86EB2A7F3FCCD85C835E1453C462A93D44270058BA583414C276 |
| Windows SDK | 10.0.26100.0, under C:\Program Files (x86)\Windows Kits\10\ |
| Required .NET SDK | 10.0.401, available privately at D:\dev\UEFI_INSTALLER1_TOOLCHAIN\dotnet-10.0.401 |

Cause assessment:

- **Installed toolset:** The only installed x64 MSVC compiler revisions found were 19.44.35230, 19.51.36263, and 19.52.37032. The exact 19.52.37029 executable is absent.
- **Environment selection:** The starting shell did not set VCToolsVersion. The build initializes the intended Visual Studio installation, which then selects its current default. This is a default-selection policy gap, not a contaminated inherited variable.
- **PATH resolution:** cl.exe was not on the starting shell PATH. After vcvars64.bat, it resolves to the compiler in the selected MSVC directory. PATH is not selecting an unrelated compiler. The MSVC linker is first on the initialized PATH; Git’s link.exe appears only as a later fallback.
- **Visual Studio servicing:** The installed instance reports an update on Dec 14, after the retained accepted-build evidence recorded 19.52.37029. The selected compiler revision changed while the toolset directory name stayed the same. The local metadata establishes the update but does not establish whether its trigger was automatic or manual.
- **Pinned toolchain availability:** The local Visual Studio toolsets and cached MSVC compiler packages contain the current 14.52.37032 payload, not the expected compiler revision. No authenticated local archive containing 19.52.37029 was found. Prior accepted source/build evidence in docs/FONT_POSTPROMOTION2_SAVE_SETTINGS_RESULT_INTEGRITY.md records 19.52.37029.

Microsoft documents installing older supported MSVC toolsets through Visual Studio Installer’s Individual components. The current installed 14.52 compiler payload is still the wrong servicing revision, so selecting a generic latest 14.52 component does not satisfy this exact lock. The precise prerequisite is an owner-managed Visual Studio Installer recovery of the x64-host/x64-target MSVC v14.52 compiler payload whose cl /Bv output is exactly 19.52.37029, or an authenticated local archive of that payload. Verify it in the same environment used by Phase 20 before building. Microsoft’s [MSVC installation guidance](https://learn.microsoft.com/en-us/cpp/overview/acquire-msvc?view=msvc-180) describes restoring toolsets, and the [Visual Studio release history](https://learn.microsoft.com/en-us/visualstudio/releases/2026/release-history) documents release-specific rollback/install options. The installed instance’s previous-catalog metadata identifies Visual Studio 18.12.2+12430.321 as the prior release. Its retained catalog lists the x64-host/x64-target package Microsoft.VC.14.52.Tools.HostX64.TargetX64 version 14.52.37029 and the matching .base package at 14.52.37029. Those exact payload directories are absent from the local package cache. The concrete official recovery candidate is Visual Studio Installer’s “More > Rollback to previous version” for the installed Community instance, followed by checking cl /Bv. If rollback is unavailable or does not select 19.52.37029, use the official version-specific package graph. This changes the installed Visual Studio instance, so it was not performed without owner approval.

## 3. Authentic build result and artifact identities

The retained production pipeline run used build.ps1 without -Clean and stopped at the locked compiler gate:

    MSVC toolchain mismatch. Expected 19.52.37029, found 19.52.37032.

The full pre-existing log is D:\dev\UEFI_INSTALLER1_ARTIFACTS\authentic-build-rerun.log (421,823 bytes; SHA-256 E97F2DA10191D62CCF6149F16069314D344AB1A6CC3E5DFE6B542E923F0FB397). The older authentic-build.log was also preserved (SHA-256 06059FC399C976ADDFC9F7DFC90787EF00F42B30A2016BE9267D658DE3766C14). This R1 did not rerun the production build: the exact compiler was absent, and using 19.52.37032 would violate the pinned-toolchain requirement.

R1 evaluated product source at implementation commit 886662a501bcf51660542954d351647552093939; a direct comparison confirmed the product-source directories remained byte-identical through this documentation update. The retained failed-build log was created before the implementation commit and contains no Git HEAD or tree hash, so that historical build’s exact source tree is not independently attested. R1 produced no new production-build source revision.

The retained run built a bootloader intermediate before Phase 20 stopped. Its identity is recorded for diagnosis only: guideXOSBootLoader.exe, SHA-256 0DBC165BFFEB4E31910B8D7A0691792E3B9F0DC7932A10622AA1102A270940E5. It is not a fresh accepted BOOTX64.EFI and was not used for a candidate.

The retained Phase 19 manifest remains out/dotnet/phase19-runtime-pack/phase19-manifest.json, SHA-256 D2B35BCBCA34DC00C5E963F051CFAAD030D7362D8FEEB0ED80397FAD5FA72BA2. Its status is CONTRACT_BUILT_SOURCE_RUNTIME_REQUIRED. The independent Phase 19 import regression was rerun successfully below.

No fresh production kernel ELF, RAMDISK, staged ESP/EFI/BOOT/BOOTX64.EFI, or release ISO was produced. Accordingly, this report has no accepted fresh kernel, bootloader, RAMDISK, or ESP staging hashes. Existing or historical binaries were not substituted.

## 4. Hosted regressions

The requested hosted checks were rerun against the unchanged UEFI_INSTALLER1 source. Logs are under D:\dev\UEFI_INSTALLER1_ARTIFACTS\test-logs.

| Suite | Result | Log SHA-256 |
| --- | --- | --- |
| GPT/ESP candidate-image and file safety | 12 passed | E3D11E0D9DEAD2ACE604C6DC6C4A22C766F8B98AF7E119D9E97C4589477F41F1 |
| SystemMode fallback / LiveMode | 5 passed | 22F1F0E1203ADD95121259EFDA2717BE3C48A458D34B7D75B724E6418A23B708 |
| Phase 19 stock-import regression | Passed: 132 imports across 11 DLLs and all 3 negative cases | 4EF1D0910C38EECDAEA0FC72607DF35B1E9790BFD6242B85CDE5944798FB8BB1 |
| TrueType foundation and settings persistence | Passed; zero reported failures | 9CA319C612E0FAC07F8EBD19BF014403052BCF62F46E3B647393583F618B7690 |
| UEFI desktop interaction | 42 assertions passed | 9DEF533ECF088351B44AE7BD729826061D42260475FC51C912433F0C7D9CA1BE |

The TrueType run retained the established pixel hashes: Roboto warm draw 0xEC1A69C86C9C5CC6; bitmap shell title/taskbar/clock/start-menu 0x599B7282176E4F39, 0xA1E78F23185F50C1, 0x4F3982E609B742C1, 0x0C8FC1FFD90FE0F9; desktop labels Bitmap/TrueType 0x516CF4DDDD592FA5/0xCA072B25DA72092E; provider notification Bitmap/TrueType 0xD6B530CE181F1CF4/0xF0BC7E0EFCD0350D; dialog Bitmap/TrueType 0xD6B530CE181F1CF4/0xECA211AF908DE598. These match the retained UEFI_INSTALLER1 TrueType log. The default font provider was not changed.

The candidate-image tests use synthetic assets in isolated temporary files for hosted format and failure-path checks. They are not installation evidence. There is no separate hosted HDInstaller end-to-end test project. Source review confirms the current Format Warning step calls StartInstallation, which returns false with an explicit no-write status until native disk identity, GPT partition access, and writable-root support exist. The legacy writer is not entered through that UI path.

## 5. Disposable image feasibility

The existing host-side generator can prepare a **structural disposable UEFI boot candidate** from a freshly built ESP. It creates only the designated new image path in the existing artifact root, refuses an existing output or sidecar, validates AMD64 PE32+ and x86-64 ELF input formats, builds protective MBR and primary/backup GPT metadata with CRCs, stages the ESP as FAT16, flushes and syncs the new file, and runs a separate read-only GPT/FAT16 verifier. The verifier checks partition geometry and CRCs, required file paths, and staged file hashes against the supplied ESP source files. The 12 hosted tests passed those layout, safety, write-failure, sync-failure, and verification checks.

The fixed 512 MiB layout has a 128 MiB FAT16 EFI System Partition and a Linux-type pending root partition. The pending root is intentionally unformatted and empty because the kernel has no GPT partition mount or writable installed-root implementation. The generator’s manifest records the staged file hashes and explicitly reports that installation is incomplete and guest boot is unverified. The generator verifies copied files against its supplied ESP directory; the successful build record and source revision must separately establish that the supplied ESP came from the current production build.

No image was constructed because the authentic production build did not pass. Therefore, no independent host inspection or partition report exists for a newly created image. The structural generator result could establish host-side preparation only. It would not establish a guest installation, an installed root, or persistent settings.

## 6. Guest and acceptance gates

No QAC session or reservation was used. There is no authentic source-matched candidate image to qualify, so guest boot testing was not eligible.

| Gate | R1 result |
| --- | --- |
| Authentic production build | Blocked at exact MSVC version gate |
| Host-side disposable image | Not created; no fresh accepted artifacts |
| Independent host disk verification | Not applicable; no image |
| Guest installer execution | Not attempted |
| Independent installed boot | Not attempted |
| Installed writable root | Not implemented; existing SystemMode checks keep unknown provenance in LiveMode |
| Font persistence Gate P | Deferred; hosted Save Settings contract passes, but no installed writable root or cold-reboot restoration evidence exists |

## 7. Remaining prerequisite and UEFI_INSTALLER2 direction

The immediate prerequisite is the owner-managed Visual Studio recovery described above: provide an authenticated x64-host/x64-target compiler with exact cl /Bv version 19.52.37029 and the associated pinned toolchain components. The repo lock, check, SDK pin, and Phase 19 import policy must stay unchanged. Once that compiler is available, run the authentic build to a new log without cleaning prior evidence, capture the complete source/build records and new artifact hashes, and then decide whether the verified host-side image can be created.

Recommended UEFI_INSTALLER2 work remains:

1. Preserve and verify the exact pinned compiler across Visual Studio servicing, while keeping the check fail-closed.
2. Add GPT parsing and bounded partition-backed block views with file-image fault coverage.
3. Extend BootInfo with validated EFI boot-volume and physical-device identity so the kernel can match the boot ESP to a disk.
4. Mount and verify a writable FAT root on that disk; keep LiveMode when provenance or writes are ambiguous.
5. Connect installer image creation to a source-revision-bound production build record, then verify staged files, writes, and sync before reporting preparation success.
6. Qualify guest boot and the installed root only after a fresh authentic candidate exists. Attempt font persistence Gate P only after a genuine installed boot and cold-reboot restoration.

The result is **C — INSTALLER1R1_BLOCKED**. The exact action needed to resume is recovery of the pinned MSVC compiler revision through an owner-managed Visual Studio Installer operation or an authenticated local archive.
