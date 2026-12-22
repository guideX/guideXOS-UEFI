# UEFI_INSTALLER1R4 — QAC guest installation and persistence

**B — UEFI_INSTALLER_PARTIAL**

The authentic production candidate booted to the desktop in LiveMode. Bitmap was the initial font. TrueType 18 px rendered during that live session. Installation, an independent installed boot, writable root and durable font restoration remain unverified. Font Gate P stays open.

## Source and build

The starting HEAD was `7f40d35b604d9f20892268af1c95e5af304cb79f` on `UEFI_INSTALLER`. The requested baseline was an ancestor of HEAD and the checkout was clean. No other worktree was changed.

The accepted R3 build used MSVC 19.52.37032 and linker 14.52.37032.0. The installed compiler reported 19.52.37032 and both executable hashes matched R3. All 52 files in the R3 evidence manifest matched their recorded hashes. The production build evidence is retained under `D:\dev\UEFI_INSTALLER1_ARTIFACTS\R3-20261217\qualification-evidence`.

| Artifact | SHA-256 |
| --- | --- |
| BOOTX64.EFI | 108BB264B40725710CE5350905B94891967D9EE1C5140D7249941FCA7F9AF6B9 |
| kernel.elf | D70DB0889675AC5554828F11CB2AA4BABB765C83937D26CF8A90FD7A6E7FD7A1 |
| ramdisk.img | AB83CC54BA7B6F551A289683B809AEF2CEA61262AD08BED227026DB17B69727B |
| Production candidate | 29BDA534D8F023A109CA6B7450F88DC635C65F1FD4988CF5864C5D50C16DFE23 |

## Guest and disk evidence

The phase directory is `D:\dev\UEFI_INSTALLER1_ARTIFACTS\R4-20261222`. The machine-readable inventory and file hashes are in [the evidence manifest](UEFI_INSTALLER1R4_evidence.json).

QAC 2.0.0 initially reported zero managed sessions, queued or blocked requests, foreign QEMU processes and QEMU processes overall. The first exclusive grant, `0b098522f0e847d080dcecf43e3b9658`, exited with code 1 before boot because the IDE device rejected a read-only backend. QAC released it.

The second exclusive grant, `03edb71ba07a4ff3b3b95c7944c70691`, registered QEMU PID 28428. The direct QAC CLI child lifecycle verified exit and released the reservation. The final census was online with zero managed, queued, blocked, foreign and total QEMU processes. No foreign process was terminated.

QEMU used OVMF code, a dedicated writable variable store, a writable copy of the production candidate as boot media, and the new file-backed `install-target.img` as the only intended installation target. The target serial was `GXR4DISPOSABLE`. No physical disk was attached. The media copy retained the original SHA-256. Read-only inspection after exit found all 536870912 target bytes zero. Its SHA-256 was `9ACCA8E8C22201155389F65ABBF6BC9723EDC7384EAD80503839F49DCC56D767`.

The serial log records firmware boot from GXINSTALLMEDIA, the loader handoff, UEFI desktop entry, LiveMode and Bitmap use. `first.png` and `fonts-clean.png` show the initial desktop and font controls. `font18-confirm.png` shows the TrueType 18 px selection and rendered desktop labels. The serial log also reports TrueType rasterizations.

A guest power-down request did not stop the guest. QMP quit then exited QEMU with code 0. Guest shutdown and a cold boot were unconfirmed. No reset was counted as persistence evidence.

## Installation and Font Gate P

The UEFI desktop currently exposes four file tiles and did not expose the legacy installer icon. The installer could not be exercised through the visible guest UI. Source inspection found that `HDInstaller.StartInstallation` explicitly blocks writes because native disk identity, GPT partition access and writable root mounting are unimplemented. `SystemMode.DetectMode` unconditionally retains LiveMode. The loader does not pass verified boot-device identity and the kernel mounts the ramdisk.

No target selection, confirmation or install was completed. No GPT, ESP or installed root was created on the blank target. The existing GPT and ESP belong to the R3 boot candidate. No independent installed boot was attempted. Save Settings and restoration at a second size or with Bitmap remain unqualified. The live font selection is session-only.

The failure is architectural and exceeds a narrow repair. No source behavior was changed. The next implementation needs verified boot-source identity, bounded GPT partition access, a writable root mount and a native installer with target authorization and write verification. Installed mode must remain fail-closed until those checks succeed.

## Regressions

The isolated source archive passed 12 candidate tests, 5 SystemMode checks, 42 desktop assertions, the font and settings suite, and the exact compiler contract at 37032 with rejection of the two older versions. The Phase 19 comparison passed 132 imports across 11 DLLs with negative cases and the 20-symbol PAL boundary. The strict Phase 19 audit passed against the R3 stock manifest and compiled contract object and archive. The managed audit passed 41/41 for descriptor, build staging, RAMDISK staging and compiled allowlist agreement.

The first Phase 19 test used the wrong manifest and the first compiler test invocation failed before the gate. The corrected runs are recorded in `phase19-retry.log` and `compiler-contract-retry.log`. The original attempt logs are retained. Production build evidence remains the accepted R3 build. No source changes required a production rebuild.

## Existing dependency advisory

R3 reported NU1903 for Microsoft.DotNet.ILCompiler 9.0.0, with [GHSA-p3jp-9v83-76w9](https://github.com/advisories/GHSA-p3jp-9v83-76w9). This is a separate dependency review item. The pinned compiler package was unchanged.

Only this report and its evidence inventory are committed for R4. No push, merge or publication was performed.
