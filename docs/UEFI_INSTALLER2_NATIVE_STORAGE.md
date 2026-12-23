# UEFI_INSTALLER2 native installation qualification

**Outcome — A · NATIVE_UEFI_INSTALLATION_ACCEPTED**

**Font Gate P — PASS.** An installed-system save of TrueType 18 px was
followed by orderly shutdown and an independent cold boot. The restored UI
showed TrueType 18 px and serial output reported TrueType rasterizations and
cache hits.

## Scope and safety

The checkout began on `UEFI_INSTALLER` at
`408899e0aa9c2c9b0c3ad0d028bc3d6019f87d55`. HEAD and ancestry were checked
before changes. No physical host disk was attached or formatted. All guest
launches used QAC 2.0.0 acceptance reservations and new file-backed virtual
disks. The final three reservations exited with code 0 and were released.

The installer currently accepts only a unique QEMU HARDDISK with serial
`GXIN2DISPOSABLE`, 512-byte sectors and supported capacity. It excludes the
boot device, checks blank partition-table areas, presents the selected
identity for explicit confirmation and reissues ATA IDENTIFY before writes
and flushes. This qualification covers the Q35/AHCI virtual device.

## Implementation

The native path validates both GPT copies and CRCs, creates a 128 MiB FAT32
ESP and a writable FAT root, then copies the bootloader, kernel and RAMDISK.
It compares copied bytes with the source and with boot-time SHA-256 digests.
Those digests establish consistency with the boot volume and do not provide
independent publisher authentication. System resources remain in the copied
RAMDISK and are available through the mounted root's resource fallback.

The completion records bind the disk and partition identities. The kernel
resolves the ESP identity passed by UEFI, checks the matching root and both
records, and verifies a write, flush, readback and deletion before selecting
Installed mode. Failure retains LiveMode. Settings use the writable root.

Large-file allocation now reserves the kernel list capacity and updates FAT
sectors in batches. Configuration loading avoids the legacy substring
semantics and resolves FAT names through case-insensitive lookup.

## Qualification

| Check | Result |
| --- | --- |
| Hosted native storage | 66 checks passed |
| SystemMode fallback | 5 checks passed |
| Font and Save Settings regressions | Passed, including 18 save-contract checks |
| Desktop interactions | 42 assertions passed |
| Phase 19 stock import contract | 132 imports across 11 DLLs, negative cases passed |
| Production build | Passed with MSVC 19.52.37032, SDK 10.0.401 |
| Managed artifact audit | 41 of 41 descriptor, staging, RAMDISK and compiled allowlist agreements |
| Installer UI | Selected and confirmed the disposable disk, installation verified and flushed |
| Independent boot | Installer media absent, installed identity and writable root verified |
| Font Gate P | Saved TrueType 18 px, cold boot restored 18 px and rendered glyphs |
| Shutdown and QAC | Orderly guest shutdowns, zero QEMU processes and managed sessions |

The production bootloader and kernel were built from the changed source.
The initial full build rebuilt and staged managed proofs through Phase 33.
Phases 34 and 35 used source-matched, hash-verified artifacts from the
previous qualified R3 build, with fresh staging validation. The final
production invocation rebuilt the kernel, RAMDISK and ESP using those
staged proofs. The Phase 19 contract-only audit retains its historical
`CONTRACT_BUILT_SOURCE_RUNTIME_REQUIRED` status. The pinned source runtime
and Phase 23 target pack were built and used for production qualification.

The build reports the existing Microsoft.DotNet.ILCompiler 9.0.0
NU1903 advisory, GHSA-p3jp-9v83-76w9. The pinned compiler package was retained.

Earlier guest attempts exposed a fixed-capacity list failure, a
case-sensitive settings lookup and a legacy substring parsing fault. Those
attempts are retained with their logs under the external evidence directory.
The final successful run used a fresh target after all fixes.

## Evidence

The [evidence manifest](evidence/UEFI_INSTALLER2_MANIFEST.json) records hashes
and locations for the production artifacts, audit outputs, test logs and
guest evidence. The final target was independently inspected read-only after
shutdown. Both GPT copies, the boot files, matching completion records and
the saved settings were verified.

The result is qualified for the virtual device scope above. Physical disks,
other storage controllers and broader deployment configurations remain outside
this qualification.
