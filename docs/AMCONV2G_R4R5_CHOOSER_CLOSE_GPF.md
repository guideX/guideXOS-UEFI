# AMCONV2G R4R5 — Computer Files Chooser-Close GPF

**Outcome:** `AMCONV2G_R4R5_GPF_ATTRIBUTED_PARTIAL`

**Date:** 2026-11-08

**Checkout:** `D:\dev\guideXOSUEFI_APP_MODEL`

**Branch:** `APP_MODEL`

**Starting HEAD:** `3e33c49a2f6f512f629038cbe1b202113dab9d6f`

**Ending HEAD:** the local commit containing this report and the repair (full SHA is in the completion record).

## Result

Candidate A (RDSK v1) and Candidate B (RDSK v2) faulted at the same instruction in `ComputerFiles.Dispose()`. The fault is attributed to a second virtual `Dispose()` call entering the derived override after the first call had freed the chooser's owner allocations. The exact fault instruction dereferences the invalid backing-array pointer of the chooser's `_drives` list.

The production correction adds an `IsDisposed` return at the beginning of `ComputerFiles.Dispose()`. This preserves the first cleanup, including drive cleanup and filesystem-lease release, while making the later WindowManager cleanup call safe. The same corrected NativeAOT kernel was packaged independently with the retained v1 and v2 ramdisks. Both packages pass offline ELF, identity, and package validation.

The repair is not labeled fully hosted-verified: the new chooser regression checks retained machine evidence and production-source ordering, but does not dynamically execute the real GUI close path. The precise outcome is therefore **Attributed Partial** until targeted guest requalification verifies the new kernel. No QEMU was launched and no QAC reservation was requested.

## Baseline and preserved evidence

At investigation start, the checkout was on `APP_MODEL` at the required starting HEAD. The R4R4 serial logs, screenshots, QAC records, and candidate manifests under `out/amconv2g-r4r4-20261108/` were left intact. The historical R4R3/R4R4 packages and manifests were not replaced or relabeled. The new pipeline and packages are under `out/amconv2g-r4r5-20261108/`.

The two R4R4 guest kernel ELFs have the same SHA-256, `B4625386E177A0749D647E7FD3A18C06FCE7D5C5D82CE8E838100D56D9F8AE05`. That identity also matches the retained R4R3 package-pipeline ELF and its map, so that map is valid for symbolizing both R4R4 faults.

## Candidate A and Candidate B fault records

| Field | Candidate A — v1 | Candidate B — v2 |
|---|---|---|
| Last successful lifecycle work | Reached desktop and exercised typed Root flow; chooser close then began cleanup | Reached responsive desktop; opened and closed two independent Root windows, with both lease releases completing before chooser close |
| Faulting application/window | Ordinary `ComputerFiles`, owner 36, title `Computer Files` | Ordinary `ComputerFiles`, owner 36, title `Computer Files` |
| Application transition immediately before final cleanup | `instance-1-6`, transition 1, active 1, stale 0 | `instance-1-6`, transition 1, active 1, stale 0 |
| Window cleanup state | Selected and removed owner-36 chooser; diagnostic reports `disposed=1`; fault occurred during the cleanup `Dispose()` call | Selected and removed owner-36 chooser; diagnostic reports `disposed=1`; fault occurred during the cleanup `Dispose()` call |
| Exception | #GP, vector `0x0D`, error code `0` | #GP, vector `0x0D`, error code `0` |
| Instruction state | `RIP=0x100A3DD6`, `CS=0x8`, `RFLAGS=0x10246` | `RIP=0x100A3DD6`, `CS=0x8`, `RFLAGS=0x10246` |
| Stack state | `RSP=0x27F7C0`, `RBP=0x27FAD0` | `RSP=0x27F7C0`, `RBP=0x27FAD0` |
| Relevant registers | `RAX=0`, `RBX=0x4028000`, `RCX=0x0036003100000002`, `RDX=0xBD74000` | `RAX=0`, `RBX=0x4028000`, `RCX=0x0036003100000002`, `RDX=0x7941000` |
| Chooser filesystem lease | No chooser mount-release marker; the ordinary chooser had no retained Root mount lease | No chooser mount-release marker; the ordinary chooser had no retained Root mount lease |

Both logs retain the exception frame and stack window. In each, `STACK[-5]` is vector `0x0D`, `STACK[-4]` is error code `0`, and `STACK[-3]` is the faulting RIP. The frame-pointer scan starts with `RBP=0x27FAD0` and reports return addresses `0x1009B421`, `0x10008B91`, `0x100082D2`, `0x10006551`, `0x10005D59`, `0x1004F097`, and `0x1004E797`, then stops at a nonmonotonic frame. This is the kernel's bounded frame scan, not a verified unwind or a source-level stack trace.

The cleanup diagnostics show the window had already been removed from `WindowManager.Windows` before the exception. Application termination had begun and completed its single transition; the fault occurred before the final window cleanup returned. Candidate B's retained `qmp-actions.jsonl` ends with the click and screenshot for closing the final chooser. Candidate A retains `close-chooser.png` but no QMP action log, so its exact mouse-event sequence is not independently recorded. Neither serial log has a marker at each callback entry; the input-dispatch path below is established from source and the matching machine code.

## Symbolization and faulting operation

The matching retained map says the preferred load address is `0x10000000` and places `guideXOS_guideXOS_DefaultApps_ComputerFiles__Dispose` at `0x100A3D38`. The ELF is fixed-address `ET_EXEC`; the fault RIP is already an absolute virtual address, not an image-relative or source offset. Thus the fault is at `ComputerFiles.Dispose + 0x9E`.

Disassembly from the exact matching retained ELF around the fault:

```text
0x100A3DCB  mov rdi, [rsi+0x140]  ; this->_drives
0x100A3DD2  mov rcx, [rdi+0x08]  ; list backing-array reference
0x100A3DD6  cmp ecx, [rcx]       ; #GP: RCX is noncanonical
```

At the fault, `RCX=0x0036003100000002`, which is not a canonical x86-64 address. The instruction tries to read memory through that value. This directly attributes the guest exception to a stale/freed list backing-array reference reached from the chooser's `_drives` field.

## Close path and lifecycle comparison

The title-bar close path in `Window.OnInput` calls `BeginFadeOutClose()`. With fade animations disabled, `Window.BeginFadeOutClose()` sets the window invisible and synchronously calls virtual `Dispose()`. The ordinary chooser constructor calls `RefreshDrives()`, which creates the `_drives` list. The first `ComputerFiles.Dispose()` disposes its entries and list, then calls `Window.Dispose()`. The base method sets `_disposed` and frees allocations owned by the window, including the list's storage.

Later, `WindowManager.CleanupClosedWindowsCore()` removes the invisible window, detaches its application-instance ownership, and calls `w.Dispose()` again. `Window.Dispose()` has a `_disposed` guard, but virtual dispatch enters `ComputerFiles.Dispose()` before reaching that base guard. Before this repair, the override did not test `IsDisposed` before using `_drives`; it therefore dereferenced freed owner storage on the second call. The R4R4 diagnostics' `disposed=1` value, the cleanup ordering, the invalid `RCX`, and the exact instruction in the matching ELF all agree with this mechanism.

This is a duplicate-disposal use-after-free, not duplicate application termination, a stale application-instance identity, or a mount-release failure. Candidate B's two typed Root windows released their independent leases successfully. The typed folder constructor sets `_showDrives=false` and does not create the chooser's drive list; its disposal releases its mount lease before base disposal. Thus the already verified Root teardown did not execute the chooser-only `_drives` cleanup path. The ordinary chooser has no retained filesystem mount lease to release.

## Production repair and regression

At the top of `ComputerFiles.Dispose()`, before event unsubscription, cache cleanup, or any `_drives` access, the production code now checks `IsDisposed` and returns if the base window has already completed disposal. On the first call, all prior cleanup continues unchanged, including filesystem disposal where owned, lease release where present, and the final base call. The repair does not suppress close, leak the window, catch an invalid transition, change `MultiInstance` semantics, or alter the Root lease lifecycle.

`Tests/AMCONV2GChooserCloseTests/run_tests.py` passes **28/28** assertions. It verifies both retained fault contexts and their matching ELF/map evidence, plus source ordering and the corrected idempotence guard. It is a forensic and source-contract regression; it does not dynamically construct a production window or execute title-bar input, callback reentrancy, focus reassignment, or repeated termination. For that reason, the requested 16-case dynamic lifecycle matrix remains guest/production-integration work rather than a claimed hosted pass.

## Hosted and offline regression results

| Suite | Result |
|---|---|
| AMCONV1 compatibility source checks | 9/9 pass |
| AMCONV2B source checks | 25/25 pass |
| AMCONV2B folder/mount hosted tests | 71 assertions, 0 failures |
| AMCONV2D FAT inspection | 11 assertions, 0 failures (two existing CA2014 warnings) |
| AMCONV2E RDSK v1 inspection and typed-folder binding | 32 assertions, 0 failures |
| AMCONV2F source checks | 10/10 pass |
| AMCONV2F v2 generator, reader, mount binding, Candidate B wallpaper/PNG | 12 generator assertions; 69 reader assertions, 0 failures (two existing PngLoader compiler warnings) |
| Root UI routing source checks | 21/21 pass |
| AppRuntime services source regression | 11 assertions, 0 failures |
| Chooser-close forensic/source regression | 28/28 pass; source/evidence only |
| Desktop interaction hosted tests | 42 assertions pass |
| Phase 33 wire layout | pass; managed and kernel request size 2084 |
| Task Manager Memory Details | pass under PowerShell 7; Windows PowerShell's `[ulong]` type alias was unsupported |
| Managed ramdisk audit packaging tests | 4/4 pass |

All .NET test builds used output paths under `out/amconv2g-r4r5-20261108/hosted-artifacts/`; pre-existing untracked `bin/obj` trees were preserved. The AMCONV1 check read the separately authorized Server checkout and did not modify it.

## Release, NativeAOT, and package qualification

- Release/AppModel build: **137 warnings, 0 errors**.
- Release/AppRuntime build: **141 warnings, 0 errors**.
- Supported `build.ps1` NativeAOT AppRuntime pipeline completed in an isolated copy. An initial invocation reached the optional ISO step but could not find `boot/grub/i386-pc/eltorito.img`; the successful retry skipped ISO creation and completed NativeAOT publish, native link, PE-to-ELF conversion, and ESP staging.
- The generated link response uses `/base:0x10000000` and contains no `/FORCE:UNRESOLVED`. PE inspection reports image base `0x10000000`, NT Native subsystem, and no DLL import names. The converted ELF has no dynamic or interpreter segments.
- Both candidate manifests validate as ELF64 little-endian x86-64 `ET_EXEC`, entry `0x1004DF78`, eight `PT_LOAD` segments, and an entry point inside an executable load segment.
- Each candidate has 41 managed artifacts and passed descriptor agreement, build/staging agreement, ramdisk/staging agreement, and compiled-allowlist agreement at 41/41. `validate_candidate_packages.py --check-only` passed for both.

| Artifact | Candidate A — RDSK v1 | Candidate B — RDSK v2 |
|---|---|---|
| ESP package | `out/amconv2g-r4r5-20261108/packages/candidate-a/ESP/` | `out/amconv2g-r4r5-20261108/packages/candidate-b/ESP/` |
| Kernel ELF SHA-256 | `8B33DB59C2611DEC234C1CE3A3DFB6EAAC93A58CB599DA5600E940B7896F4D62` | `8B33DB59C2611DEC234C1CE3A3DFB6EAAC93A58CB599DA5600E940B7896F4D62` |
| Ramdisk SHA-256 | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` |
| Loader SHA-256 | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` |
| ESP tree SHA-256 | `DF124A83EFBFECB4DD584E6423B9581EE73800CCFF00CEB8D4D410B57232BDDF` | `7E8E0D0A4E78B26D6D94664C7D0236B19226A5E7BCA1AC1B07E97A22B46B6E5A` |

The kernel is fresh; these hashes do not reuse the R4R3/R4R4 kernel identity. RDSK v1 remains the default build mode, and v2 is selected explicitly for Candidate B.

## Remaining acceptance and recommended next run

These packages are **offline package ready**, not guest-confirmed. A separate explicit QAC authorization is required for the follow-up run. Keep the candidates in independent single-child reservations and clean up between them.

**Candidate A — RDSK v1**

1. Boot to desktop and confirm AppRuntime services diagnostics.
2. Open and close the ordinary Computer Files chooser; verify no GPF and confirm the chooser instance/window cleanup completes.
3. Reopen Computer Files, activate typed Root, navigate, and close it; verify its lease release and final owner counts.

**Candidate B — RDSK v2**

1. Boot to a responsive desktop and confirm the startup recovery still works.
2. Open and close the ordinary chooser; verify no GPF and no stale windows or instances.
3. Open two Root windows, navigate, close them in different orders, and confirm each lease releases once and final active/stale counts are zero.

Do not require guest mount replacement; no supported production replacement operation has been established. No guest execution of these new binaries is claimed in this report.
