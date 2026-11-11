# AMCONV2G R4R6 - Computer Files Chooser-Close Guest Acceptance

**Outcome:** `AMCONV2G_R4R6_ACCEPTED_GUEST`

**Detailed status:** `CANDIDATE_A_RDSK_V1_PASS; CANDIDATE_B_RDSK_V2_PASS; QMP_QAC_CLEANUP_PASS`

**Date:** 2026-11-11

## Decision

Both accepted R4R5 package candidates booted under QAC and completed the R4R6 Computer Files guest acceptance. Candidate A ran the RDSK v1 package and Candidate B ran the RDSK v2 package. The original chooser closed without taking down its Root window. Candidate B also proved that two Root instances were distinct: closing the second Root left the first usable, and closing the final Root released the last mount reference.

The first Candidate A reservation `b5fd27d284f642fd9292530eee3a3350` was consumed by QEMU rejecting `-qmp tcp:127.0.0.1,49992,server=on,wait=off` with `parse error`; it exited with code 1 before firmware startup. The earlier run also captured another project owner, including `guideXOSUEFI-FONTS7R1` reservation `72ff13635458464baec7a8b523629494` in the post-launch snapshot; the initial setup snapshot recorded reservation `e3c63e467b25453c976cdb4a77b3d40e`. No retry or Candidate B reservation was requested while another project owned QAC. Before the authorized replacement reservation, the complete QEMU argument vector and corrected endpoint were checked offline against the working QAC/QEMU configuration, and the replacement request followed a clear lane snapshot.

## Checkout and preservation

- Checkout: `D:/dev/guideXOSUEFI_APP_MODEL`
- Branch: `APP_MODEL`
- Source baseline: `9fed1b172082e18e0fad50e95ff7539213adfc17`
- HEAD before this retry: `b603be8` (`docs: record AMCONV2G R4R6 blocked guest run`)
- No source files, accepted R4R5 packages, or prior R4R4/R4R5 guest evidence were modified. No source build was run.
- The pre-existing untracked output directories under `Tests/AMCONV2DFatInspectionTests/{bin,obj}`, `Tests/AMCONV2ERdskInspectionTests/{bin,obj}`, and `Tests/AMCONV2FRdskV2Tests/{bin,obj}` were preserved.
- Fresh writable ESP and OVMF copies, QAC snapshots, guest serial logs, QMP logs, and screenshots are under ignored `out/amconv2g-r4r6-20261111/`.
- This report is committed locally after the acceptance run. Nothing is pushed.

## R4R5 candidate identity and package preflight

The accepted manifests under `out/amconv2g-r4r5-20261108/packages/` were left unchanged. The read-only validator passed in `--check-only` mode for both candidates, and the staged ESP copies matched the corresponding manifests and file hashes.

| Artifact | Candidate A - RDSK v1 | Candidate B - RDSK v2 |
|---|---|---|
| Manifest | `packages/candidate-a/package-manifest.json` | `packages/candidate-b/package-manifest.json` |
| Loader SHA-256 | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` |
| Kernel SHA-256 | `8B33DB59C2611DEC234C1CE3A3DFB6EAAC93A58CB599DA5600E940B7896F4D62` | `8B33DB59C2611DEC234C1CE3A3DFB6EAAC93A58CB599DA5600E940B7896F4D62` |
| Ramdisk SHA-256 | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` |
| ESP tree SHA-256 | `DF124A83EFBFECB4DD584E6423B9581EE73800CCFF00CEB8D4D410B57232BDDF` | `7E8E0D0A4E78B26D6D94664C7D0236B19226A5E7BCA1AC1B07E97A22B46B6E5A` |

The validator command was `python Tools/AMCONV2G/validate_candidate_packages.py --output-root out/amconv2g-r4r5-20261108/packages --audit-a out/amconv2g-r4r5-20261108/package-pipeline/out/managed-artifacts-rdsk-candidate-a-v1.csv --audit-b out/amconv2g-r4r5-20261108/package-pipeline/out/managed-artifacts-rdsk-candidate-b-v2.csv --check-only`. It reported PASS for Candidate A and Candidate B.

Both runs used fresh writable copies of the accepted packages and fresh OVMF inputs. OVMF code SHA-256: `33090CC07675BAA5190D9F1E84BF5176B33BCBFA9BACAC522961150CDB6DBB2A`. Vars template SHA-256: `5D2AC383371B408398ACCEE7EC27C8C09EA5B74A0DE0CEEA6513388B15BE5D1E`.

## Offline QMP and QEMU launch validation

The earlier failed argument used `tcp:127.0.0.1,49992,server=on,wait=off`, which QEMU rejects because the host and port are separated by a comma. Before requesting the replacement Candidate A reservation, the endpoint was corrected and validated offline against the working launch record `out/amconv2g-r4r4-20261108/candidate-a/qemu-process-running.json` and `Scripts/run_phase35q_storage_validation.ps1:174`. Both use `tcp:127.0.0.1:<port>,server=on,wait=off` with a colon between host and port.

The exact QAC and QEMU argument vectors are saved in each `launch-preflight.json`. Both passed offline validation with `pc-q35-8.2,usb=off`, fresh OVMF pflash inputs, the staged FAT ESP, `-m 1024M`, serial-to-file logging, `-nic none`, a free loopback QMP port, and a listed QEMU machine profile. Each preflight records `PASS_OFFLINE_NO_GUEST_OR_RESERVATION_STARTED`.

| Candidate | Correct endpoint | Offline preflight | QAC lane clear before request |
|---|---|---|---|
| A replacement | `tcp:127.0.0.1:52544,server=on,wait=off` | `candidate-a-replacement/launch-preflight.json` at `2026-11-11T19:43:36.4876624Z` | `candidate-a-replacement/qac-preflight-snapshot.json` at `2026-11-11T19:43:55.1726159Z` |
| B existing authorization | `tcp:127.0.0.1:52545,server=on,wait=off` | `candidate-b-acceptance/launch-preflight.json` at `2026-11-11T19:54:41.6399496Z` | `candidate-b-acceptance/qac-preflight-snapshot.json` at `2026-11-11T19:54:57.0208164Z` |

Both lane-clear snapshots showed QAC online, zero reservations, zero managed sessions, zero queued or blocked requests, and zero QEMU processes. The Candidate B snapshot was taken after Candidate A cleanup had been verified clean.

## Authorization and QAC reservations

The original Candidate A reservation `b5fd27d284f642fd9292530eee3a3350` was consumed by the QMP formatting error before firmware startup and was released by QAC. The prior report also records another project's reservation at that time; no retry was requested while that project owned QAC, and no other project's process was touched.

This retry used the user's explicit authorization for one additional exclusive default single-child Candidate A reservation. The existing Candidate B authorization remained valid and was used without requesting another authorization.

| Candidate | Reservation | QAC run | Owner PID | QEMU PID | Grant time UTC | Final state |
|---|---|---|---:|---:|---|---|
| A replacement | `ae0799ade14644099c016988516211cd` | `acceptance`, default non-retained child | 1952 | 20620 | `2026-11-11T19:44:21.8181738Z` | Released, exit code 0 |
| B | `91bf7ae486504a83b176dd97b0994ba9` | `acceptance`, default non-retained child | 1280 | 29916 | `2026-11-11T19:55:08.3564003Z` | Released, exit code 0 |

Both live runs used exclusive default single-child QAC acceptance reservations. Owner liveness was `Verified` for both, and `retainReservationOnChildExit` was `false`. Candidate A completed and passed the clean QAC/process/listener check before Candidate B was requested.

## Candidate A guest results - RDSK v1

Candidate A reached the UEFI bootloader, initialized KMAIN and the RDSK filesystem, entered the AppRuntime, reported `APP_RUNTIME_SERVICES_RESULT=PASS`, `APP_RUNTIME_MODEL_READY=apps=12`, and reached a continuous desktop with real text rendering and a valid graphics heartbeat. The initial desktop screenshot is `candidate-a-replacement/desktop-initial.png`.

The original Computer Files chooser was open when Root was opened. The acceptance Root instance `instance-2-5` remained usable after chooser instance `instance-1-6` closed. It navigated into `Programs/` and back, then closed cleanly. The serial evidence records chooser termination, `FILES_DIR_OPEN=path=Programs/`, mount release for `instance-2-5` with generation 4 and `valid=0`, and instance termination with `active=0`. Screenshots include `candidate-a-replacement/close-chooser-root-survives.png`, `candidate-a-replacement/candidate-a-programs.png`, and `candidate-a-replacement/close-final-root.png`.

The serial trace contains no guest panic, GPF, or exception during the acceptance flow. The historical R4R4 fault at `RIP=0x100A3DD6` was not reproduced.

## Candidate B guest results - RDSK v2

Candidate B reached KMAIN, loaded `Backgrounds/dinos.png`, loaded the wallpaper thumbnails, reported `APP_RUNTIME_SERVICES_RESULT=PASS`, `APP_RUNTIME_MODEL_READY=apps=12`, and reached the responsive continuous desktop. The earlier RDSK v2 wallpaper stall did not recur. The initial screenshot is `candidate-b-acceptance/desktop-initial.png`.

The first Root instance `instance-2-4` remained usable after original chooser instance `instance-1-6` closed. The following directory checks were observed:

| Path | Guest result | Evidence |
|---|---|---|
| `WithFiles/` | Listed `Child/` and `inside.bin` | `candidate-b-acceptance/withfiles-directory.png` |
| `WithFiles/Child/` | Listed `leaf.txt` | `candidate-b-acceptance/withfiles-child-retry.png` |
| Return to `WithFiles/` | Parent contents returned | `candidate-b-acceptance/withfiles-after-child-up-retry.png` |
| `Empty/` | Empty listing | `candidate-b-acceptance/empty-directory-confirmed.png` |
| `Nested/` | Listed `DeepEmpty/` | `candidate-b-acceptance/nested-directory.png` |
| `Nested/DeepEmpty/` | Empty listing | `candidate-b-acceptance/nested-deepempty.png` |

A distinct second Root, instance `instance-3-4`, was opened while `instance-2-4` remained. Closing `instance-3-4` released its generation 6 mount reference (`leases=2` to `leases=1`, `valid=0`) and terminated it while the other Root remained active (`active=2`). The additional chooser instance `instance-1-7` was then closed and terminated. The surviving `instance-2-4` navigated to `Nested/DeepEmpty/` afterward, proving it remained usable; see `candidate-b-acceptance/remaining-root-still-usable.png`. Closing that final Root released its generation 4 mount reference (`leases=2` to `leases=1`, `valid=0`), terminated the instance with `active=0`, and left no Computer Files taskbar entries. The final desktop screenshot is `candidate-b-acceptance/final-root-closed.png`.

No GPF, panic, or exception marker appeared in the Candidate B guest trace. `APP_RUNTIME_NOTEPAD_SAVE_PERSISTENCE=NOT_TESTED` remains a separate AppRuntime diagnostic; save selection and cancel markers were PASS and persistence is outside this chooser-close acceptance.

## QMP shutdown and cleanup

Each guest received QMP `quit`. QEMU then exited with code 0, and QAC released the exact managed-child reservation. The post-run snapshots also confirmed zero QAC reservations and sessions, zero queued or blocked requests, zero host QEMU processes, and zero listeners on the candidate QMP port.

| Candidate | QMP port | QEMU exit UTC | Reservation state | Cleanup result |
|---|---:|---|---|---|
| A replacement | 52544 | `2026-11-11T19:53:23.6411924Z` | `ae0799ade14644099c016988516211cd`: Released | `CLEAN` at `19:53:49.0070660Z` |
| B | 52545 | `2026-11-11T20:39:20.2112607Z` | `91bf7ae486504a83b176dd97b0994ba9`: Released | `CLEAN` at `20:40:54.9090588Z` |

QMP acknowledgments are in each `qmp-shutdown.log`. Full serial transcripts are in `serial-before-shutdown.log`; filtered lifecycle and boot markers are in `serial-milestones-final.txt`. Exact reservation inspections and post-release checks are in each candidate folder's `qac-cleanup-verification.json`.

## Compiled repair inspection

Source at `guideXOS/DefaultApps/ComputerFiles.cs` still begins `ComputerFiles.Dispose()` with `if (IsDisposed) return;`, before cleanup and `_drives` access. The R4R5 map identifies `guideXOS_guideXOS_DefaultApps_ComputerFiles__Dispose` at `0x100A3D38`. The exact Candidate A ELF disassembly at that mapped address showed the disposed-byte check returning before the first `_drives` field access:

```text
0x100A3D4F  cmpb $0x0,0xcf(%rsi)
0x100A3D56  je   0x100A3D60
0x100A3D58  ...
0x100A3D5F  ret
0x100A3D93  mov  0x140(%rsi),%rcx  ; first _drives field access
```

This remains static binary evidence. The R4R6 guest results now independently verify chooser closure, Root survival, Root navigation, distinct Root instance closure, and final mount cleanup.

## Outcome classification

**`AMCONV2G_R4R6_ACCEPTED_GUEST`** - Candidate A RDSK v1 and Candidate B RDSK v2 both completed the required guest acceptance. Both QMP sessions shut down cleanly; both QAC reservations reached `Released`; QAC and host process cleanup checks were `CLEAN`.

No R4R6 guest milestone remains. The report is committed locally and has not been pushed.
