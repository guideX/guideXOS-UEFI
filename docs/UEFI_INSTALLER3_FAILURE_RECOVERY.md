# UEFI_INSTALLER3 — Installation failure and recovery qualification

**Outcome: B — `INSTALLER_FAILURE_RECOVERY_PARTIAL`**

**Font Gate P: PASS (reported separately).** UEFI_INSTALLER2’s accepted install, cold boot, writable root and Font Gate P results remain accepted. The relevant installer, storage and boot-gate paths changed in this phase, so Font Gate P was repeated against the final production build and TrueType 18 px restored after cold boot.

## 1. Baseline and provenance

- Repository: `D:\dev\guideXOSUEFI_INSTALLER`
- Branch: `UEFI_INSTALLER`
- Starting HEAD: `6de4dfe07df965579dfd2cd26933af12d5a3b4b9`
- Requested baseline: `6de4dfe`; it was an ancestor of HEAD. The starting worktree was clean.
- No `AGENTS.md` was present in the checked repository or parent locations. The UEFI_INSTALLER1 foundation/QAC reports and UEFI_INSTALLER2 native-storage acceptance report and manifest were read. Existing UEFI2 evidence was preserved.
- QAC 2.0.0 was online before each guest launch. Exclusive acceptance reservations were used. All guest targets were newly created disposable 512 MiB file-backed QEMU disks carrying serial `GXIN2DISPOSABLE`; no host physical disk was attached.
- Production provenance is retained in `D:\dev\UEFI_INSTALLER3_ARTIFACTS\production-provenance.json`. The authentic build used MSVC 19.52.37032 and SDK 10.0.401. The full production build passed before the final journal retry repair; the final source was rebuilt with `build.ps1 -SkipBootloader -SkipManagedProofs` because the bootloader and managed proof artifacts were unchanged and had been rebuilt/hash-verified in the full build. Kernel, RAMDISK and ESP staging were rebuilt and the managed-artifact audit passed 41/41.
- The existing pinned advisory remains: `NU1903`, `Microsoft.DotNet.ILCompiler` 9.0.0, `GHSA-p3jp-9v83-76w9`. The pinned package was not changed.

## 2. Prior transaction and recovery behavior

UEFI_INSTALLER2 required a unique identified blank disposable disk, explicit destructive confirmation and identity checks before writing. It created GPT, formatted the ESP and root, copied and verified boot files, wrote installation markers and flushed. It did not persist an install transaction state before GPT creation. A failure after GPT or filesystem changes could leave a nonblank target that the installer would reject on retry. Boot verified install markers and probed writable root, but had no separate durable transaction-complete record to distinguish a fully committed install from a late interrupted write/flush.

The updated path persists an identity-bound in-progress record at LBA 34 before GPT changes. Recovery accepts only a valid in-progress record with matching GPT and partition identities. It replays formatting and copying from the beginning with the same disk/ESP/root IDs. Completion markers are written and synced, final GPT and disk flush are verified, then the journal is committed complete. Boot selects Installed mode only after the complete journal, matching ESP/root markers, disk identity and writable-root probe all pass; otherwise it keeps LiveMode.

A torn initial journal write exposed one retry edge: it left an invalid journal sector on an otherwise blank disk, which boot correctly rejected but which initially blocked retry. The repair allows that invalid journal to be reset only after both GPT metadata areas are proven blank. A torn journal with nonblank GPT remains rejected. A hosted regression covers both sides.

## 3. Failure-point results

| Failure point | Expected behavior | Observed result | Recovery / boot result |
| --- | --- | --- | --- |
| Target identity changes after confirmation | Stop before the next write and report identity change | Hosted transaction tests stop before GPT and at the first post-journal identity recheck | No later phase runs; incomplete state cannot pass the boot gate |
| GPT reads, writes or validation fail | Report GPT-stage failure; do not publish completion | Hosted sparse-disk faults cover GPT read boundaries, write boundaries and validation after a short write | Retry only from a validated in-progress identity; invalid or unrelated GPT is rejected |
| Filesystem format or mount fails | Stop at filesystem stage; do not mark complete | Hosted format-write, short-write and mount-read faults fail the stage | Incomplete install is rejected by the boot gate; retry restarts formatting |
| Short write, failed copy or copy sync failure | Fail copy/verification and do not commit | FAT sector readback detects short writes; hosted copy-stage interruption and flush error checks pass | No completion journal; retry replays from the beginning |
| Config, marker, final flush or journal commit fails | Report the matching stage and leave transaction uncommitted | Hosted phase interruption tests cover each durable stage through commit | Incomplete phase fails boot acceptance; retry preserves transaction IDs |
| Power loss after GPT, before formatting | Keep a durable in-progress record and allow deterministic retry | QAC guest was paused after GPT while serial showed `[INSTALL] Formatting ESP and root` had not run. Journal LBA 34 was CRC-valid `InProgress`; both GPT copies were valid | Installer offered restart for the same identified disk. Retry completed with the same disk/ESP/root IDs, and offline inspection found matching boot files, markers and complete journal |
| Repeated attempt against a complete install | Preserve the valid installation | Hosted completed-journal test rejects a new begin before GPT/filesystem/marker mutation | Existing valid install remains untouched |
| Incomplete/corrupt installation at boot | Reject Installed mode and retain LiveMode | Hosted boot-gate tests reject in-progress journal, corrupt journal and mismatched/missing markers | Only a matching complete journal plus both markers and writable-root probe enables Installed mode |
| First target write returns EIO | Report journal-start failure; leave the fresh target nonbootable and retryable | QAC `blkdebug` injected EIO on the target’s first `write_aio`. Guest serial showed the confirmed install start; the target’s post-run SHA-256 remained identical to its prelaunch blank hash | A fresh-variable post-failure cold boot showed the same target as blank and eligible for retry. GPT/journal bytes remained blank. QAC child exited 0 and reservation released |

The hosted suite passed **171 installer failure-recovery checks**, including identity change, GPT read/write/validation, FAT format/mount/short-write/sync, journal CRC and persistence faults, all transaction phases, deterministic retry IDs, incomplete boot rejection and preservation of an existing complete installation. The journal torn-write recovery regression also passed.

Durable interruption points exercised in the hosted transaction runner were: journal begin; GPT create and validation; ESP/root format and mount; directory creation; each of the three boot-file copies; configuration write/sync/readback; both completion markers; final GPT verification and disk flush; and complete-journal commit. At every injected interruption, the first run failed, the incomplete state did not satisfy the boot gate, and retry completed with the original IDs.

The guest EIO run proved that a storage error did not write partial state and that a later cold boot allowed safe retry. The guest failure screen text was not captured before the UI was closed, so the guest-visible wording for that exact error was not independently verified. The source maps journal-start failure to “Could not durably start or resume the installation”; hosted stage failure and boot-gate checks pass. This evidence gap is why the overall result is **PARTIAL**.

## 4. Guest recovery and preserved acceptance

- **Interrupted install:** QAC reservation `57a8880432b04c26a35ab12f0e5f3b02`, child exit 0 and clean release. The target was freshly created and hash-verified before launch. The guest showed `QEMU HARDDISK GXIN2DISPOSABLE`, 512 MiB; install was explicitly confirmed. QMP paused the guest after GPT and before filesystem format. Serial log, screenshots and target hash are in `guest-final\recovery`.
- **Recovery retry:** reservation `dc1cd11443a141b1bd2fe533478e72aa`, child exit 0 and release. The same disk was verified before launch. The recovery confirmation said it would restart from the beginning. The installer completed and flushed. Offline inspection confirmed a CRC-valid complete journal at LBA 34, matching GPT and marker IDs, and copied files matching the production ESP.
- **Independent installed boot:** reservation `1d7774dbec6e4827b55ee48690901b42`, child exit 0 and release. No installer media was attached. Serial reported `Installed (writable root verified)` and writable SATA storage.
- **Font Gate P:** reservation `402d4d54ef9446909fc118b29feb7ca6`, child exit 0 and release. TrueType 18 px was saved; after cold boot the options showed TrueType 18 px active and serial reported TrueType initialization and rasterization. The earlier UEFI_INSTALLER2 Font Gate P acceptance is retained as well.
- **EIO failure:** reservations `de0e3f85c03140e1b106f43f6ccba21b` and `feefb97d3c47453089fecbd53cd9ef54`, each child exit 0 and released. Both fresh targets remained at their initial blank SHA-256 `9ACCA8E8C22201155389F65ABBF6BC9723EDC7384EAD80503839F49DCC56D767`.
- **Post-failure cold boot:** reservation `a05646a7ac554a33b414ea9e00e575d0`, child exit 0 and released. Fresh UEFI variables and the installer media were used; the 512 MiB target was still shown as blank and eligible for a safe retry. The target hash remained unchanged.
- Final QAC census: coordinator online, 0 QEMU processes, 0 reservations, 0 managed sessions, 0 queued and 0 blocked reservations.

## 5. Builds and regressions

| Check | Result |
| --- | --- |
| Installer/GPT/FAT failure recovery | 171 checks passed |
| SystemMode fallback | 5 checks passed |
| Font preference/provider/FONTS2/Save Settings/FONTS1 | 9 / 17 / 89 / 18 / 312 checks passed |
| Desktop interactions | 42 assertions passed |
| Phase 19 stock-import audit | 132 imports, 11 DLLs, 3 negative cases passed |
| Authentic production build | Passed with MSVC 19.52.37032 and SDK 10.0.401; final kernel/ESP rebuild passed after journal repair |
| Managed artifact audit | 41/41 descriptor, staging and compiled-allowlist agreements |
| UEFI_INSTALLER2 acceptance | Retained; installed boot, writable root and Font Gate P were requalified after relevant source changes |

Evidence logs, build artifacts, disk hashes, screenshots and QAC lifecycle records are indexed in [the UEFI_INSTALLER3 evidence manifest](evidence/UEFI_INSTALLER3_MANIFEST.json). The full evidence directory is `D:\dev\UEFI_INSTALLER3_ARTIFACTS`.

## 6. Scope

Qualification covers the production build on QEMU 11.0.0, Q35/AHCI and fresh file-backed virtual disks. Physical disks and other storage controllers were not exercised. The failure-result screen for the QAC EIO case remains the documented evidence gap; no incomplete installation was accepted as an installed bootable system in hosted tests, and the post-failure guest cold boot confirmed safe retry eligibility.
