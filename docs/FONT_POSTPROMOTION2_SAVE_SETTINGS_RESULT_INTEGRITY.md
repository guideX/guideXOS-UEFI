# FONT_POSTPROMOTION2 — Save Settings Result Integrity

**Qualification branch:** `FONT_POSTPROMOTION_QUALIFICATION`
**Checkout:** `D:\dev\guideXOSUEFI_FONT_POSTPROMOTION`
**Starting HEAD:** `3257a0af70775459717a03904da5882044b3b6c6`
**Published mainline baseline:** `e87ceea4a17082e63855834417c23f8b38257314`

## Qualification result

**Outcome: SAVE_RESULT_INTEGRITY_ACCEPTED.** The save-result defect is corrected, hosted regressions pass, and the authentic production build and artifact gates pass. Installed-system save and reboot restoration remain unverified, and Gate P remains open.

The checkout began clean on the expected branch and commit. The starting commit descends from the published baseline, whose accepted TrueType implementation is present. No reset, clean, rebase, merge, push, installer change, or font-default change was made.

## Original failure mechanism

The Settings context-menu handler called `Configuration.SaveConfiguration()` and marked the action activated without receiving any result. `SaveConfiguration` returned `void`, discarded errors from `SaveUISettings`, and printed “Configuration saved to disk” after `SaveUISettings` returned even when that helper had swallowed a failed write.

The helper used `File.WriteAllBytes`, whose returned `FatOperationResult` was ignored. FAT reports missing parents and write/media/space errors through this result. The target `/etc/guidexos/config.ini` can fail if its parent directory is absent. The separate `SystemMode.CanWriteSettings` probe also ignored its write result and checked only that readback length was four bytes; it did not compare content and left its probe file behind. None of these paths could distinguish a successful operation from a failed or unsupported storage operation.

## Repair and result contract

`Configuration.SaveConfiguration` now returns a typed `SettingsSaveResult`. The save operation:

1. Reads the existing config through the new status-returning `File.TryReadAllBytes` contract. `NotFound` means a new config may be created; other read errors stop the save before touching existing data.
2. Replaces only guideXOS-owned settings keys. Existing comments, keys from other components, and other unrelated lines are retained.
3. Performs one existing storage write through `TryWriteAllBytes` and propagates its result. No probe write or duplicate write is used.
4. Calls the existing `TrySync` once only after a successful write. A success notification requires both operations to return `Success`.

Write errors and exceptions produce a failure notification. If the write succeeds but sync is unsupported, fails, or throws, the UI reports that the write completed while persistence remains unconfirmed; that state is not called success. A sync success supports only the operation result reported by the storage contract. It does not prove crash durability, same-volume boot restoration, or rendering after reboot. In-memory settings are not rolled back when a save fails.

The context menu continues to omit Save Settings in LiveMode. In installed mode it presents a success or error notification using the returned result. Bitmap/TrueType keys retain their existing names and value format; all six supported sizes remain `12, 14, 16, 18, 20, 24`. Existing parser behavior continues to normalize invalid/partial font values to Bitmap and to fall back to Bitmap if the TrueType resource cannot load.

## Files changed

- `guideXOS/OS/Configuration.cs` — return and propagate save outcomes; read existing settings; update owned keys without dropping unrelated settings.
- `guideXOS/GUI/RightMenu.cs` — show result notification; preserve LiveMode availability behavior.
- `guideXOS/OS/SystemMode.cs` — remove the unreliable write probe that ignored status and left a file behind.
- `Kernel/FS/FileSystem.cs`, `Kernel/FS/FAT.cs`, `Kernel/FS/AutoFS.cs` — expose and forward a result-bearing whole-file read so existing-file preservation does not confuse a missing file with a read error.
- `Kernel/Misc/SettingsSaveContract.cs` — shared save result and write/sync result policy.
- `Kernel/Misc/SharedSettingsConfig.cs` — preserve non-owned lines while updating guideXOS-owned keys.
- `Kernel/Kernel.projitems` — include the shared production helpers.
- `Tests/TrueTypeRuntimeFoundation/SettingsSaveContractChecks.cs`, `Program.cs`, and `TrueTypeRuntimeFoundation.csproj` — hosted fault-injection and serialization regression coverage.

The TrueType parser, renderer, and production default were not changed.

## Hosted regression results

`Tests/TrueTypeRuntimeFoundation` passed: **312 FONTS1 checks**, **89 FONTS2 checks**, existing provider/configuration checks, and **18 settings save contract checks**, with zero failures. Existing pixel hashes remained unchanged:

- Bitmap desktop label `0x516CF4DDDD592FA5`; TrueType desktop label `0xCA072B25DA72092E`.
- Notification Bitmap `0xD6B530CE181F1CF4`; TrueType `0xF0BC7E0EFCD0350D`.
- Dialog Bitmap `0xD6B530CE181F1CF4`; TrueType `0xECA211AF908DE598`.

The 18 new checks cover successful write plus sync, a single write and sync call, write result failures, thrown write errors, read-only storage, missing/unmounted/unsupported storage, incomplete-write failure results, sync failure/unsupported/exception, read failure, LiveMode availability, error/success messages, preservation of unrelated keys, Bitmap and TrueType serialization, all six font sizes, and invalid provider/size fallback.

The hosted success case uses an injected storage result and is **not** installed-system or guest persistence acceptance. `Tests/UefiDesktopInteractionTests` passed 42 assertions. `Tests/NotificationBootResetRegression.ps1` passed. The first invocation of the desktop interaction test could not launch because its net8 runtime was not installed in the selected x64 runtime; rerunning its built DLL with the installed x64 .NET 10 runtime roll-forward passed all 42 assertions. No QAC run was made.

## Authentic build qualification

The repository build used product .NET SDK **10.0.401**, Python **3.12.14**, MSVC **19.52.37029**, Windows SDK/UCRT **10.0.26100.0**, LLVM `llvm-objcopy`, and the retained EDK II header snapshot. The missing pinned runtime checkout was fetched at lockfile revision `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. Phase19 built its stock comparison baseline; the exact stock-import contract is **132 imports across 11 DLLs**. The Phase22 audit recorded GUIDEXOS GC and no Windows PAL/GC target sources. The private Phase23 ILCompiler/runtime pack completed with stock Windows target fallback forbidden.

The first `.\build.ps1` run rebuilt and staged the registered managed proof cohort through Phase35, then exposed two compatibility errors in the new shared helpers: this kernel Corlib does not provide `System.Text.StringBuilder` or a zero-input generic `Func<TResult>`. The implementation was changed to use a small local character buffer and a custom zero-argument result delegate. The focused hosted suite and direct production kernel publish then passed.

The resumed authentic pipeline command `.\build.ps1 -SkipManagedProofs` reused the proof artifacts built and validated in the preceding full run. It completed with exit code **0**, built the UEFI bootloader, published the NativeAOT kernel, converted it to ELF, rebuilt the RAMDISK, and assembled the ESP. The mandatory managed artifact audit passed with **41/41** descriptor, build-staging, RAMDISK-staging, and compiled-allowlist agreements. The generated RAMDISK SHA-256 was `9E36DAFF9A0934E8FB4C01D437AAA515C8E1AEA1891B676C5F63C9B5439CC049`; the staged kernel ELF SHA-256 was `9F5AA8E0AD776296D1D703C37F5F671178291B67D252F5CF7D9ACB35561AF7D9`; the staged bootloader SHA-256 was `330A9BFAD4D943374C8FCD38481947EB4DE91B0CF7D308A8166ACF5A3E241182`. Source and ESP copies matched.

The standalone Phase19 contract regression passed all five checks, including rejection of missing, same-count-replacement, and extra imports. Its report confirms exact comparison is enabled and keeps the host-only `InitializeSListHead` import outside the 20-symbol GUIDEXOS PAL. Existing compiler/toolchain warnings remain, including the ILCompiler 9.0.0 `NU1903` advisory and NativeAOT linker static-initializer warning; the completed pipeline reported no build errors. The rebuilt proof records specify `managedExecution: false`; this is hosted/build artifact work, not guest acceptance.

Tracked `ramdisk_src/Native` proof executables and `.gxmi` descriptors plus `ramdisk.img` were regenerated by the production pipeline and are retained with their passing 41-artifact audit. Python bytecode caches changed only as interpreter output and will not be included in the source commit.
## LiveMode and installed-system persistence

LiveMode behavior is unchanged: Save Settings is unavailable and preferences remain session-only. No repetitive LiveMode guest run was done.

The prior FONT_POSTPROMOTION1 review found that `HDInstaller` cannot create a supported UEFI-installed guest. Its current implementation follows an MBR/BIOS GRUB Stage1 path, expects missing GRUB components, copies `/boot/kernel.bin` instead of the accepted `EFI/BOOT/BOOTX64.EFI` path, and does not create a GPT EFI System Partition with a usable UEFI bootloader. This means no legitimate installed UEFI guest currently exists for Gate P. No disk was attached, partitioned, formatted, or modified, and no installed mode was forced in tests.

The smallest prerequisite is a supported UEFI install path that produces a GPT EFI System Partition and the accepted UEFI boot files, plus a writable system filesystem mounted by the normal production boot path. The existing mode heuristic treats `/boot/config.txt` as the installed marker; the existing settings location is `/etc/guidexos/config.ini` on the active filesystem. Installed qualification must confirm the same writable root filesystem across ordinary UEFI boots and that Save Settings is available there.

Future acceptance procedure:

1. Create an isolated disposable UEFI-installed guest using the completed installer workstream; boot the production UEFI path and confirm installed mode from normal detection.
2. Confirm `/etc/guidexos/config.ini` resides on the writable installed system filesystem. Select TrueType and one supported size, and save from the production Settings context-menu path.
3. Capture the success result and verify the guest reports the write and sync result. Shut down orderly, then reboot from the same persistent installed media.
4. Confirm the same provider and size restore at startup, then observe actual desktop text rendered with TrueType.
5. Record the guest image identity, boot mode, selected values, save result, orderly reboot, restored values, rendering evidence, and logs. Until all five checks pass, Gate P remains open.

## EDK II provenance closure

Gate E remains **E2**. Preserve the prior source-content integrity manifest and its classification: 628 archived header files, tree SHA-256 `760fce97e324d5d9a62434e45e15721b004f62f068819262bf140015eb48b8b6`. The exact upstream revision and local patch state remain unknown; no guessed revision or new EDK II investigation is introduced.

## Remaining release exceptions and next action

- Installed-system write, orderly reboot restoration, and actual restored TrueType rendering remain unqualified; Gate P stays open.
- A successful storage write/sync result does not establish crash durability or reboot restoration.
- The existing installer prerequisite remains unresolved and is outside this milestone.
- EDK II exact upstream revision and local patch state remain unknown under E2.
- Create a legitimate installed UEFI guest through the separate installer workstream, then complete the Gate P save, orderly reboot, preference restoration, and rendered TrueType acceptance procedure above.
