# UEFI_INSTALLER1 — Native Installation Foundation

**Outcome: `UEFI_INSTALLER1_PARTIAL`**

This phase adds fail-closed installer behavior, conservative system-mode detection, and a host-only disposable GPT/ESP candidate preparer with an independent verifier. It does **not** produce or qualify an installed system. The production build stopped before it emitted a fresh kernel and ramdisk; the kernel also has no GPT partition mount or persistent root implementation.

## 1. Starting source, branch, and preflight

- Live GitHub `main` was verified with `git ls-remote` at `0126ecd315cc78e1b7f4678850e7bbae51dec8ff`. The requested published baseline is current `main`.
- The independent checkout `D:\dev\guideXOSUEFI_INSTALLER` was unused and was created at that SHA on local branch `UEFI_INSTALLER`.
- No remote branch named `UEFI` or `INSTALLER` was present. Related local checkouts included the pre-existing `FONT_SUPPORT` checkout at `451740b729a9a97398a34e482e260699680b1e37`, a local `main` checkout at `4b899bf080ac64e8698459524c79aef53e5a293c`, and a settings-promotion checkout at the requested baseline. Existing checkouts and the font-support checkout's untracked evidence were left untouched.
- HTTPS read access to the repository worked. No SSH identities, credentials, or repository settings were changed.
- The implementation and hosted tests are committed locally as `886662a501bcf51660542954d351647552093939` on `UEFI_INSTALLER`; the evidence document is committed separately after this section is finalized.
- Existing source/test areas were `guideXOS`, `guideXOSBootLoader`, `Kernel`, `Tests`, `Tools`, `ESP`, and `ISO`. Before the build, `ESP` contained only `startup.nsh`; it did not contain current `BOOTX64.EFI`, `kernel.elf`, or `ramdisk.img` build outputs.
- Visual Studio 18/MSBuild, Python 3.12, NASM, LLVM `objcopy`, QEMU, and OVMF x64 code were present. The global .NET SDK was 11.0.101, while the repository requires 10.0.401 with roll-forward disabled. SDK 10.0.401 was installed from Microsoft's pinned-version installer into `D:\dev\UEFI_INSTALLER1_TOOLCHAIN\dotnet-10.0.401`; the global SDK installation was not changed.
- QAC 2.0.0 was online before and after this work. The final census reported zero managed sessions, zero queued/blocked reservations, and zero QEMU processes.

## 2. Existing installer architecture map

```text
HDInstaller.ScanDisks
  -> IDE Disk.Instance and enumerated USB MSC devices
  -> user selects a displayed name/size
  -> PartitionDisk: writes an MBR and BIOS-style Stage 1 bytes
  -> FormatPartitions: writes FAT metadata at raw LBAs
  -> CopySystemFiles: swaps global Disk/File contexts and copies files
  -> CreateBootConfiguration: writes /boot/config.txt through active File.Instance
  -> InstallBootloader: checks only the MBR signature
  -> progress reaches 100% and UI reports completion/reboot
```

| Stage | Current implementation | Verified issue |
| --- | --- | --- |
| Discovery | `HDInstaller.ScanDisks()` | Lists an IDE disk and USB MSC devices by generic name and size. It has no canonical backing-image identity, stable installer authorization, or partition inventory. |
| Partitioning | `PartitionDisk()` | Writes an MBR, active FAT partition entry, and simplified BIOS Stage 1. It does not create GPT or verify the typed write result. |
| Formatting | `FormatPartitions()` / `FormatFAT32Partition()` | Writes FAT boot-sector metadata at fixed raw offsets. There is no partition-backed `Disk` view, and the displayed EXT2/3/4 choice is not implemented by this formatter. |
| Boot files | `CopyBootFiles()` | Copies `/boot/kernel.bin`, then writes GRUB `part_msdos` configuration. It does not place the accepted UEFI loader at `EFI/BOOT/BOOTX64.EFI` or copy the loader's `kernel.elf` and `ramdisk.img` contract. Exceptions are swallowed. |
| System copy | `CopySystemFiles()` | Switches global filesystem state and catches per-file read/write failures while continuing. It does not read back, verify, or sync the destination, and may still return success. |
| Configuration | `CreateBootConfiguration()` | Writes `/boot/config.txt` using the active global filesystem after copy contexts are restored. The contents hardcode `/dev/sda2`; write failures are swallowed. |
| Bootloader | `InstallBootloader()` | Verifies only the `55 AA` MBR signature. It does not install GRUB Stage 1.5/modules or the UEFI fallback loader. |
| Completion | `DrawInstallingStep()` / `DrawCompleteStep()` | Progress is phase-flag based; it can report completion without durable write results, required-file verification, or an independent boot. |
| Safety | selection and warning UI | Has no backing-image identity check. The old write path could select a physical or unrelated disk. |

### Reusable storage and boot pieces

- `Kernel/FS/Disk.cs` provides bounded typed block reads/writes and flush results. `Kernel/Drivers/SATA.cs` exposes AHCI devices, ATA serials, geometry, write capability, and flush capability.
- `Kernel/FS/FAT.cs` supports FAT12/16/32 and truthful write/sync results when mounted against a `Disk`. There is no GPT partition scanner or partition-offset `Disk` wrapper to mount ESP/root volumes.
- `Kernel/FS/EXT2.cs` is read-only. FAT is the only existing plausible writable root candidate, but it is currently opened as a whole-disk filesystem rather than through a discovered partition.
- `guideXOSBootLoader/main.cpp` opens the loaded EFI image's Simple File System and loads `kernel.elf` and `ramdisk.img` from that volume. `BootInfo` v1 passes memory, GOP, ACPI, input, and ramdisk data, but no EFI boot device path, ESP partition GUID, or physical block-device identity.
- `guideXOS/Program.cs` mounts the loader-provided ramdisk as `RdskFS` and assigns it to `File.Instance`. There is no writable installed-root mount. `PersistentFatBackend` is a fixed Phase 35 test-volume selector (`GX35Q0001`, fixed geometry/volume ID/label), not a general root-mount implementation.

## 3. Changes in this phase

- `guideXOS/DefaultApps/HDInstaller.cs`: installation now stops on the warning step before any write. The UI names the missing identity, GPT partition, and writable-root support, and no longer describes the legacy MBR path as an available installation.
- `guideXOS/OS/SystemMode.cs`: removed `/boot/config.txt` detection, `/dev/sda2` assumption, and the force-installed test hook. It now keeps the system in LiveMode until boot-source identity and a writable mounted root are verified.
- `Tools/UEFIInstaller1/create_candidate.py`: host-only candidate preparation. It accepts only the designated new `.img` path under an existing canonical `UEFI_INSTALLER1_ARTIFACTS` directory; opens it exclusively; validates AMD64 PE32+ loader and x86-64 ELF kernel sources; writes a protective MBR and primary/backup GPT with CRCs; and reuses the repository's FAT16 ESP writer.
- `Tools/UEFIInstaller1/inspect_candidate.py`: separate read-only GPT/FAT16 parser. It verifies primary/backup header and entry CRCs, geometry, alignment, bounds, overlap, ESP type, FAT copies, FAT chains, required file paths, and source hashes. It requires the pending root partition to remain blank.
- `Tests/UEFIInstaller1/`: 12 hosted file-image tests and 5 focused SystemMode fallback checks. The file-image tests use synthetic PE/ELF headers and a synthetic ramdisk fixture; they do not represent authentic installation content.

## 4. Candidate layout and disk safety

The host preparer defines a 512 MiB raw image with:

| Partition | Layout | State |
| --- | --- | --- |
| EFI System Partition | GPT ESP type, starts at LBA 2048 (1 MiB), 128 MiB FAT16, label `GXOSUEFI1` | Receives `EFI/BOOT/BOOTX64.EFI`, `kernel.elf`, and `ramdisk.img` only when all three files come from a fresh source build. |
| Pending root | Linux filesystem GPT type, starts at LBA 264192 and extends to the last usable GPT sector | Intentionally unformatted and empty. The kernel cannot discover or mount it. |

The loader contract requires the kernel and ramdisk at the root of the same EFI volume as `EFI/BOOT/BOOTX64.EFI`. No `/etc/guidexos/config.ini` is written because there is no supported installed root filesystem. An image produced by this tool would be a boot candidate pending guest verification, not an installation result.

All image-writing code accepts a file path, never a block-device identifier. It rejects noncanonical/output-alias paths and existing output/manifest paths, uses exclusive file creation, flushes and calls `fsync`, independently verifies the image, and writes the success manifest only after verification. A write, sync, interruption, or verification failure leaves a `.invalid.json` sidecar and no success manifest. Tests create only new file-backed images under the isolated artifact root. No physical disk, host partition table, disk passthrough, or existing VM image was accessed.

The actual image `D:\dev\UEFI_INSTALLER1_ARTIFACTS\guidexos-uefi-installer1.img` was **not created**: the authentic build did not produce a fresh kernel or ramdisk, and the test fixtures are not accepted as production assets.

## 5. Hosted verification

Results are retained under `D:\dev\UEFI_INSTALLER1_ARTIFACTS\test-logs`. The final candidate-image log is `installer-hosted-final.log` (SHA-256 `4CDFD16BBEC1B62A9CA5E7905567C26CF1FAD85828ACF697DE34B07FD025A9CF`). The SystemMode, Phase 19, TrueType, and desktop logs are retained alongside it.

- UEFI_INSTALLER1 candidate image tests: **12 passed**. Coverage includes GPT primary/backup CRCs and bounds, ESP type/alignment, FAT16 geometry/copies, loader and required-file paths, pending-root/config disposition, capacity rejection, path rejection, missing assets, write failure, sync failure, interruption, invalid partial-image reporting, and read-only idempotent verification.
- SystemMode fallback: **5 passed**. A config-file presence stub is never queried; unknown boot provenance remains `ramdisk` LiveMode; no public forced-installed hook exists.
- Phase 19 stock import regression: **passed**. Exact inventory 132 imports across 11 DLLs and all three negative cases passed; the guideXOS PAL remained at 20 symbols.
- Existing `TrueTypeRuntimeFoundation`: **passed**. The suite reported FONTS1 312, FONTS2 89, FONTS3 113, FONTS4 104, notification pipeline 13, provider 17, file-dialog ownership 2, and settings-save contract 18 checks with zero failures.
- Existing UEFI desktop interaction regression: **42 assertions passed** under the installed .NET 8 runtime.

The disk-image tests exercise the host-side candidate format and failure contract. They do not exercise a kernel GPT driver, production FAT copy, real boot configuration, or authentic build assets.

## 6. Authentic build and artifact evidence

The established `build.ps1` pipeline was run without `-Clean`. It used pinned SDK 10.0.401, Visual Studio/MSBuild 18, and the repository's strict Phase 19/NativeAOT source-build flow. The Phase 19 contract object/archive and manifest were generated, and the stock import regression passed. The UEFI bootloader C++ project compiled (intermediate `guideXOSBootLoader.exe`, 50,688 bytes; SHA-256 `0DBC165BFFEB4E31910B8D7A0691792E3B9F0DC7932A10622AA1102A270940E5`).

The full pipeline then stopped at the locked Phase 20 compiler gate:

```text
MSVC toolchain mismatch. Expected 19.52.37029, found 19.52.37032.
```

The check in `Tools/Phase20/build_pinned_runtime_source.ps1` was not relaxed. No new kernel ELF, ramdisk, staged `BOOTX64.EFI`, release ISO, or authentic install image was generated. The exact pinned runtime source checkout remains under the ignored `out/rt` directory, and the complete build log is retained at `D:\dev\UEFI_INSTALLER1_ARTIFACTS\authentic-build-rerun.log` (SHA-256 `E97F2DA10191D62CCF6149F16069314D344AB1A6CC3E5DFE6B542E923F0FB397`). The Phase 19 contract manifest is `out/dotnet/phase19-runtime-pack/phase19-manifest.json` (SHA-256 `D2B35BCBCA34DC00C5E963F051CFAAD030D7362D8FEEB0ED80397FAD5FA72BA2`).

## 7. QAC and acceptance gates

QAC was online, but no guest was started and no reservation was taken. The fresh production kernel/ramdisk artifacts required to boot the phase output do not exist after the compiler-gate failure. No historical or font-support binary was substituted. There are no guest logs or screenshots for this phase.

| Gate | Result |
| --- | --- |
| A — authentic installer execution | Not run: the authentic source build did not emit bootable media. |
| B — disposable disk preparation in guest | Not run. Hosted candidate-format tests passed, but no authentic image was assembled. |
| C — independent installed boot | Not attempted. There is no complete image, and GPT partition discovery, boot-source provenance, and writable root mounting are absent. |
| P — persistent settings | Deferred. Installed Mode is not asserted; Save Settings qualification requires Gate C and a writable installed root. |

## 8. Remaining blocker and UEFI_INSTALLER2 scope

The immediate build blocker is the unavailable exact MSVC 19.52.37029 compiler required by the repository lock. The smallest storage/boot implementation prerequisite is larger than a loader-file copy: the loader must pass verifiable EFI source-device/ESP identity in a versioned, checksummed `BootInfo` extension; the kernel must parse and validate GPT, expose bounded partition-backed `Disk` views, and mount a writable FAT root partition from the same physical disk. `SystemMode` may classify Installed Mode only after the loader ESP identity matches that disk and the mounted root reports successful writes and flushes.

Recommended UEFI_INSTALLER2 scope:

1. Resolve the pinned MSVC toolchain gate without changing the lock or bypassing its check.
2. Add a focused GPT parser/CRC validator and partition-backed block view with file-image fault tests.
3. Extend UEFI `BootInfo` with boot volume identity and the minimum physical-device path needed to match that ESP to a kernel-visible disk; preserve ABI size/version/checksum validation.
4. Mount a writable FAT root on the matching disk and wire configuration reads/writes to `/etc/guidexos/config.ini`; leave LiveMode as the fallback for missing or ambiguous evidence.
5. Replace the legacy writer with a native path that requires a QAC host-confirmed disposable image identity, creates GPT/ESP/root partitions, copies fresh authentic build assets with surfaced write/readback/sync errors, and never reports success before verification.
6. Re-run the pinned production build and hosted regressions, then execute QAC Gates A–C from the disposable image. Attempt Gate P only after a genuine installed boot with a writable mounted root.

No files were pushed, merged, tagged, or published. The font-support branch and its historical qualification evidence remain unchanged.
