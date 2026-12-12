# FONT_POSTPROMOTION1 — Persistence and EDK II Provenance

**Date:** 2026-12-12

**Qualification branch:** `FONT_POSTPROMOTION_QUALIFICATION`

**Qualification checkout:** `D:\dev\guideXOSUEFI_FONT_POSTPROMOTION`

**Published mainline:** [`e87ceea4a17082e63855834417c23f8b38257314`](https://github.com/guideX/guideXOS-UEFI/commit/e87ceea4a17082e63855834417c23f8b38257314)
**Accepted production source revision:** `28b3f7da215e38c7bf13319684d4ddb863b0c310`

## Qualification result

**Overall: `POSTPROMOTION_PARTIAL`**

| Gate | Result | Finding |
| --- | --- | --- |
| P — installed settings persistence | **`P-BLOCKED`** | No legitimate installed-system guest can be created through the current guideXOS UEFI installation workflow. LiveMode behavior was separately verified. |
| E — EDK II source provenance | **`E2`** | The retained header snapshot is authenticated by per-file and tree hashes. Its exact upstream revision and local patch state cannot be established. |

The qualification checkout started at the published mainline revision above. The accepted production source revision is an ancestor of that mainline revision, and the difference between them contains only historical documentation additions; no production source or build input changed. The implementation and accepted production binary were preserved. No fresh production build or hosted regression suite was run because this qualification made no production source changes; the accepted build evidence remains applicable.

## Gate P — installed settings persistence

### Architecture review

- [`SystemMode.cs`](../guideXOS/OS/SystemMode.cs#L38) decides mode by checking whether `/boot/config.txt` exists. If it is absent or detection errors, the system assumes LiveMode. This is a file-presence heuristic rather than verification of the boot device or writable system volume.
- [`Configuration.cs`](../guideXOS/OS/Configuration.cs#L12) stores settings in `/etc/guidexos/config.ini` using the active `guideXOS.FS.File` filesystem. It does not use UEFI variables. LiveMode skips configuration load and save. The intended installed lifetime is therefore the mounted root filesystem's lifetime; an installed persistence claim requires that this path resolve to the same writable system volume across normal boots.
- The serialized font keys are appended to the existing settings text by [`SharedFontPreferenceConfig`](../Kernel/Misc/SharedFontPreferenceConfig.cs#L8). On load, `TryRead` validates the provider and supported size; malformed or partial values normalize to Bitmap and a supported size. The six accepted sizes remain `12, 14, 16, 18, 20, 24`. If the TTF asset cannot be loaded, the selection falls back to Bitmap.
- Startup loads the preferences and applies them after bitmap font initialization. [`WindowManager.cs`](../guideXOS/GUI/WindowManager.cs#L77) loads `Fonts/roboto/Roboto-Regular.ttf`; [`Configuration.cs`](../guideXOS/OS/Configuration.cs#L181) applies the validated preference through the same production shell-font selector used by the desktop. `DisplayOptions` changes the active selector immediately and updates the in-memory preference.
- LiveMode intentionally displays a session-only note, and the Save Settings entry is omitted from its desktop context menu. This behavior is not a defect.

### Save-reporting defect found

The persistent save path is not currently sufficient to prove a successful write. [`File.WriteAllBytes`](../Kernel/FS/FileSystem.cs#L107) returns a `FatOperationResult`, but `SaveUISettings` discards that result. The FAT implementation returns `NotFound` when the parent directory does not exist ([`FAT.cs`](../Kernel/FS/FAT.cs#L1380)); `Configuration` does not create `/etc/guidexos` before writing. `SaveUISettings` then logs “UI settings saved” even if the write returned an error, and the caller logs “Configuration saved to disk” because that helper has no success result. The context-menu handler also marks Save Settings activated regardless of the write result ([`RightMenu.cs`](../guideXOS/GUI/RightMenu.cs#L176)).

`SystemMode.CanWriteSettings` has a related weakness: it ignores the test write's returned status and checks only that the readback has length four, not that it equals the bytes written ([`SystemMode.cs`](../guideXOS/OS/SystemMode.cs#L81)). A failed save can therefore be reported as successful, and the current success messages are not persistence evidence.

**Narrow repair proposed, not applied:** ensure `/etc/guidexos` exists; require successful write and sync results; read back and compare the exact serialized bytes; return a success/failure result through `SaveConfiguration`; and show that result to the user. Correct the writability probe to check the returned status and exact bytes, then remove its probe file. This needs a separate local source change, hosted regression, authentic build, and installed guest qualification.

### Supported installed guest unavailable

The existing [`HDInstaller.cs`](../guideXOS/DefaultApps/HDInstaller.cs#L709) does not provide a functional UEFI installation path. Its inspected implementation writes an MBR and BIOS-style GRUB Stage1, expects GRUB components that are not supplied, copies `/boot/kernel.bin` rather than the accepted `EFI/BOOT/BOOTX64.EFI` boot path ([`HDInstaller.cs`](../guideXOS/DefaultApps/HDInstaller.cs#L1090)), and swallows per-file copy errors. Its boot-configuration flow also restores the original filesystem context before the later `/boot/config.txt` write. It does not create a GPT EFI System Partition with a usable UEFI bootloader. These are prerequisites to a valid installed-mode test, not gaps that can be bypassed by forcing the mode flag.

No existing authorized disposable installed guest was present. Because the supported workflow is not functional, no virtual disk was created or formatted and no installed guest was claimed. No physical disk, SPARE_CAR_PC disk, existing guest image, or other workstream's media was touched. **Installed save, restoration, update, and negative behavior tests were not run.**

### LiveMode regression — passed

QAC-managed QEMU runs used a copied, directory-backed FAT LiveMode ESP and an isolated copy of the UEFI variable store under `out/qualification-artifacts/FONT_POSTPROMOTION1_LIVEMODE`. QEMU used `q35,accel=tcg`, 1024 MiB, disabled networking, and no physical host drives. The accepted boot files were copied from the accepted ESP; the guest did not use a test-only font override.

| Check | Result |
| --- | --- |
| Fresh default | **PASS** — serial and Settings showed LiveMode, Bitmap, and 20 px. |
| Save Settings unavailable | **PASS** — the LiveMode context menu omitted Save Settings. |
| Immediate TrueType selection | **PASS** — TrueType 18 px became active; serial recorded Roboto-Regular.ttf loading and TrueType draws/rasterizations. |
| LiveMode cold restart | **PASS** — after clean QEMU exit, a second QAC-reserved launch used the same copied ESP and variable-store paths; it returned to Bitmap 20 px in LiveMode. |
| QMP `system_reset` attempt | **NOT COUNTED** — QMP accepted the command, but the display stayed cyan and serial had no new boot markers. It is not used as reboot evidence. |

The two QAC acceptance reservations both reached `Released`, with QEMU exit code 0 and release verification. The final coordinator check reported Online (QAC 2.0.0), zero QEMU processes, reservations, managed sessions, queued items, and blocked items; QMP port 45878 was free. The copied ESP files remained unchanged. The isolated firmware variable store changed as expected during firmware operation; its final SHA-256 is recorded in the evidence JSON. No guest setting is claimed to have been stored there.

Evidence:

- [LiveMode machine-readable results](evidence/FONT_POSTPROMOTION1_LIVEMODE_RESULTS.json)
- [Pre-restart default settings screenshot](../out/qualification-artifacts/FONT_POSTPROMOTION1_LIVEMODE/04-fonts-default.png)
- [LiveMode context menu screenshot](../out/qualification-artifacts/FONT_POSTPROMOTION1_LIVEMODE/06-live-context-menu-full.png)
- [TrueType 18 px active screenshot](../out/qualification-artifacts/FONT_POSTPROMOTION1_LIVEMODE/09-truetype-current.png)
- [Post-cold-restart settings screenshot](../out/qualification-artifacts/FONT_POSTPROMOTION1_LIVEMODE/13-font-settings-after-reboot.png)
- Serial logs, QMP log, QAC reservation inspections, final coordinator status, and media preflight manifest are retained in the same artifact directory and listed with hashes in the machine-readable results.

## Gate E — EDK II provenance

**Classification: `E2` — content verified, original upstream revision unknown.**

The archived build input is a directory tree containing `MdePkg/Include` headers only, not a complete EDK II checkout. The accepted build log identifies the build-time path and compiler diagnostics reference `MdePkg/Include/Base.h`. The retained copies at the build-time path, integration evidence archive, integration checkout, and promotion checkout contain the same 628 files and 9,370,395 bytes. The enclosing accepted archive contains 742 files with file-set SHA-256 `788A37E09FFAA83563D83158EE4C2783329461AAA95A0E94D9B556EE77200AE1`.

The source snapshot has no `.git` metadata, original upstream URL, commit SHA, tag, or branch. No patch bundle establishes whether local modifications were made. Timestamps do not identify a unique revision, so no upstream SHA is inferred. The build record identifies the EDK header snapshot as compile-time input to `guideXOSBootLoader`; the accepted `BOOTX64.EFI` is 50,688 bytes with SHA-256 `6a74affb69fa0ec332362b2f63a834d40736755485398781ab8be1e5b8d30895`. OVMF code is retained as a separate firmware binary, with no evidence associating its build to this header snapshot. [TianoCore EDK II](https://github.com/tianocore/edk2) is provided as an upstream reference only, not as proof of the snapshot's identity.

The reproducible tree hash is `760fce97e324d5d9a62434e45e15721b004f62f068819262bf140015eb48b8b6`, calculated as SHA-256 over UTF-8 rows sorted by ordinal relative POSIX path: `path + TAB + lowercase per-file SHA-256 + LF`. The manifest lists each relative path, byte length, and SHA-256. It also records the build log hash, accepted artifact hash, toolchain identities, four verified copy paths, and provenance limits.

- [Complete EDK II snapshot manifest](evidence/FONT_POSTPROMOTION1_EDKII_SOURCE_MANIFEST.json)
- Accepted build log: `recovered-FONT_INTEGRATION2R1/logs/production-build-candidate-28b3f7d.log`, SHA-256 `82d257e4a94f2132d87c923f5aef64cdfb1a16c21ad4ba588cfa6865fbdb50e6` (retained in the existing promotion evidence archive).
- Recorded toolchain: .NET SDK 10.0.401; MSVC 14.52.37025; Windows SDK/UCRT 10.0.26100.0; Python 3.12.14; LLVM `llvm-objcopy`; Microsoft.DotNet.ILCompiler 9.0.0.

## Test, build, and repository record

- Mainline was checked against live GitHub and matched `e87ceea4a17082e63855834417c23f8b38257314`; no mainline advance was found.
- The accepted production source revision `28b3f7da215e38c7bf13319684d4ddb863b0c310` is an ancestor of the qualification baseline. No production source, default, or production binary was changed.
- The QAC LiveMode acceptance regression above was run. No installed-system test was run because the supported installation prerequisite is unavailable.
- No new production build or broad hosted suite was run; prior accepted build evidence remains applicable because production inputs are unchanged.
- `git fsck --full --no-reflogs` found no missing or corrupt objects. It reported dangling historical blobs, trees, and commits; they were left untouched.
- Only this report and the two machine-readable evidence manifests are intended as additions on the qualification branch. Generated guest screenshots, logs, firmware copies, and disposable boot media remain under the ignored `out/qualification-artifacts/FONT_POSTPROMOTION1_LIVEMODE` directory. Other checkouts and branches were left untouched. Nothing was pushed or merged.

## Remaining blockers

1. A supported UEFI installation path and authentic disposable writable installed guest are required to complete Gate P's save and reboot restoration procedure.
2. The save path must report actual write status and verify readback before a successful-save message can support persistence claims.
3. Exact EDK II upstream revision and local patch state remain unknown; the content manifest is the defensible E2 closure.
