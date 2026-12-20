# UEFI_INSTALLER1R3 — MSVC 37032 requalification

## Decision

**A — MSVC_37032_QUALIFIED** for the tested UEFI_INSTALLER branch. The exact compiler, production build, Phase 19, managed artifact audit and hosted regressions passed. The branch adopts MSVC 19.52.37032. **A+ remains open** because QAC could not start the candidate guest. Installed-root verification and Font persistence Gate P remain unqualified.

## Source and preservation

- Starting revision 834ccac261b83cf369f018dacf3666b0fe024343 on UEFI_INSTALLER; the independent checkout was clean.
- Local and live mainline were 0126ecd315cc78e1b7f4678850e7bbae51dec8ff. Mainline and other branches were left unchanged.
- Existing R1/R2 evidence and outputs were inspected. The original checkout's ignored runtime cache and artifacts were preserved. Qualification used D:\dev\GX37032R3 and separate evidence under D:\dev\UEFI_INSTALLER1_ARTIFACTS\R3-20261217.
- Retarget source commit 984bab25a30883265838fba8760fcec4bc62e0d0; compiler contract test commit 552724b; package routing commit 9c737b7. Local commits only.

## Toolchain contract and changes

The original exact pin was MSVC 19.52.37029 for reproducible Windows NativeAOT source builds. Phase 20 and Phase 22 gates consume the Phase 20 lock, and build source-record checks preserve the selected identity. The retained source compatibility patch addresses two pointer-to-bool warnings with /W4 /WX. The 37032 build passed with that patch.

The lock and Phase 20 README now specify 19.52.37032. The EFI project selects v145 in Debug and Release and prefers x64 host tools. The previous v143 selection resolved to 14.44.35207 during the first probe. The Phase 23 NuGet configuration maps the three compiler package IDs to the private feed to prevent selection of the stock host compiler for one managed variant. The added compiler contract test exercises the live exact-version gate. Existing linker and SDK identity checks, source provenance checks and import checks remain in place.

Visual Studio 2026 Community 18.13.1 was active. VCToolsVersion was 14.52.37025, VCToolsInstallDir was C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\, and Windows SDK was 10.0.26100.0. The product .NET SDK was 10.0.401 and the pinned runtime SDK was 9.0.100-rc.2.24474.11.

The x64 compiler and linker were under the toolset's bin\Hostx64\x64 directory. The where.exe, cl /Bv and link /? probes report compiler 19.52.37032 and linker 14.52.37032.0. The toolset directory suffix differs from the executable version. The x86-target probe also recorded the selected compiler. The exact gate accepted 37032 and rejected 37029 and 19.51.36263.

| Executable | SHA-256 |
| --- | --- |
| cl.exe | D8C46A127D398EBA987CAECDA686EC54F8563774535D364A784AAFFAC7DAADEE |
| link.exe | 5AAF9365FABD86EB2A7F3FCCD85C835E1453C462A93D44270058BA583414C276 |

## Production build and audits

The authentic production build completed with exit 0. Phase 20 built the pinned Windows NativeAOT runtime from source, Phase 22 built GUIDEXOS native libraries, and the EFI loader, source-matched kernel, managed proofs, RAMDISK and EFI staging completed. The initial copied runtime cache failed its recovery-profile check; a clean pinned runtime checkout supplied the successful source stages. The isolated build resumed hash-verified completed Phase 27/28 outputs and built the remaining cohort. The isolated resume script and local package routing are recorded with the logs.

The successful isolated build used equivalent private compiler routing with the existing local cache for other packages. A separate restore using the committed mapping and real NuGet source passed, and all three restored compiler packages matched the private feed SHA-256. That restore reported NU1903 for the pinned Microsoft.DotNet.ILCompiler 9.0.0 package; review the advisory separately before any dependency change.

Phase 19 passed the exact 132-import, 11-DLL stock contract, including InitializeSListHead. A fresh stock comparison linked with 14.52.37032.0 matched the contract. Removing the CRT symbol, replacing a symbol at equal count and adding an unreviewed import all failed as expected. The 20-symbol GUIDEXOS PAL remained unchanged. The historical linker metadata in the reference manifest was retained; the fresh comparison is recorded in phase19-fresh-manifest.json.

The managed audit passed 41/41 for descriptor agreement, build staging, RAMDISK staging and compiled allowlist agreement. Runtime-pack and compiler identities were checked by the production gates. The hosted regressions passed 12 candidate-image checks, 5 SystemMode checks, disk-target and partition safety cases, Phase 19 positive and negative checks, TrueType and settings checks, 42 desktop assertions and notification boot-reset checks. Retained font pixel hashes matched. Bitmap remains the production default and unknown boot provenance remains LiveMode.

## Evidence and artifact identities

The evidence snapshot is D:\dev\UEFI_INSTALLER1_ARTIFACTS\R3-20261217\qualification-evidence. Its sha256-manifest.json records the individual file hashes. Manifest SHA-256:

394262282117415291B36ED2478F158CBBC1E87B103406BE2D022A554C0D39D3

| Artifact | SHA-256 |
| --- | --- |
| BOOTX64.EFI | 108BB264B40725710CE5350905B94891967D9EE1C5140D7249941FCA7F9AF6B9 |
| kernel.elf | D70DB0889675AC5554828F11CB2AA4BABB765C83937D26CF8A90FD7A6E7FD7A1 |
| ramdisk.img | AB83CC54BA7B6F551A289683B809AEF2CEA61262AD08BED227026DB17B69727B |
| guidexos-uefi-installer1.img | 29BDA534D8F023A109CA6B7450F88DC635C65F1FD4988CF5864C5D50C16DFE23 |

Complete build output is in production-resume.log. The managed audit CSV, tool probes, regression logs, fresh import manifest and independent candidate inspection are retained in the evidence directory. The final QAC status and queue logs and the separate restore check are in the parent R3 directory.

## Candidate and guest status

A new 512 MiB file-backed image was created at D:\dev\UEFI_INSTALLER1_ARTIFACTS\guidexos-uefi-installer1.img. Independent inspection verified primary and backup GPT headers and CRCs, partition entries, the FAT16 EFI System Partition, the authentic EFI loader, kernel and RAMDISK hashes, and successful write and sync. The second GPT partition is a pending root and is unformatted. No persistent configuration was prepared.

QAC returned a coordinator operation timeout. Subsequent status showed zero QEMU processes and an existing guideXOSServer reservation in Recovery Required with an exited owner. No reservation was acquired for this test and no guest was launched. The existing reservation was left untouched. Firmware recognition, loader execution, kernel startup and desktop launch therefore remain unverified in a guest.

Installed root is unmounted and Installed Mode is unverified. Font persistence Gate P is open. No physical disk was accessed.

## Next milestone

Have the reservation owner or QAC operator resolve the existing recovery state. Obtain an exclusive QAC reservation and boot a disposable copy of the candidate. Record firmware, loader, kernel and desktop milestones independently, then release the reservation and verify cleanup.

For installed-system qualification, implement and verify boot-device identity and a functional writable root filesystem. Once the guest genuinely enters Installed Mode, save font preferences and verify them after a cold reboot for Gate P. Keep fail-closed LiveMode behavior and the Bitmap default. Any shared toolchain policy change for other branches requires its own integration review.
