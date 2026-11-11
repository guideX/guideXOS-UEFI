# AMCONV2G R4R6 — Computer Files Chooser-Close Guest Acceptance

**Outcome:** `AMCONV2G_R4R6_BLOCKED`

**Detailed status:** `QAC_GUEST_PENDING; CANDIDATE_A_QEMU_START_FAILED; CANDIDATE_B_NOT_REQUESTED`

**Date:** 2026-11-11

## Decision

R4R6 guest acceptance did not run. The accepted R4R5 candidate packages passed read-only manifest validation, and static inspection confirmed the `IsDisposed` guard is present in the candidate kernel. The user explicitly authorized two sequential APP_MODEL QAC reservations.

Candidate A's first QAC reservation was granted and its direct QEMU child was registered, but QEMU exited before firmware startup because the QMP endpoint was supplied with a comma instead of the required colon between host and port. QAC verified the child exit and released the reservation. This is a host launch-configuration error, not a guest exception or candidate failure.

A different project's acceptance reservation was active in the latest post-launch QAC snapshot. No retry or Candidate B reservation was requested, and no other project's process was touched. The chooser-close repair therefore remains unverified in a UEFI guest.

## Checkout and preservation

- Checkout: `D:/dev/guideXOSUEFI_APP_MODEL`
- Branch: `APP_MODEL`
- Starting HEAD: `9fed1b172082e18e0fad50e95ff7539213adfc17`
- Ending source HEAD before this report commit: `9fed1b172082e18e0fad50e95ff7539213adfc17`
- No source files or accepted candidate packages were changed. No build was run.
- Pre-existing untracked outputs under `Tests/AMCONV2DFatInspectionTests/{bin,obj}`, `Tests/AMCONV2ERdskInspectionTests/{bin,obj}`, and `Tests/AMCONV2FRdskV2Tests/{bin,obj}` were preserved.
- Isolated writable staging copies and QAC snapshots are under ignored `out/amconv2g-r4r6-20261111/`. Historical R4R4 and R4R5 evidence was left intact.
- This report is committed locally; nothing is pushed. The report commit is the final checkout HEAD and is identified in the completion record.

## R4R5 candidate identity and package preflight

The exact manifests under `out/amconv2g-r4r5-20261108/packages/` declare `guest_boot_claimed: false` and `diagnostic_mode: AppRuntime`. The existing validator passed in read-only `--check-only` mode for both candidates. Each staged R4R6 ESP copy was also compared against the corresponding manifest file list and per-file hashes.

| Artifact | Candidate A — RDSK v1 | Candidate B — RDSK v2 |
|---|---|---|
| Manifest | `packages/candidate-a/package-manifest.json` | `packages/candidate-b/package-manifest.json` |
| Loader SHA-256 | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` |
| Kernel SHA-256 | `8B33DB59C2611DEC234C1CE3A3DFB6EAAC93A58CB599DA5600E940B7896F4D62` | `8B33DB59C2611DEC234C1CE3A3DFB6EAAC93A58CB599DA5600E940B7896F4D62` |
| Ramdisk SHA-256 | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` |
| ESP tree SHA-256 | `DF124A83EFBFECB4DD584E6423B9581EE73800CCFF00CEB8D4D410B57232BDDF` | `7E8E0D0A4E78B26D6D94664C7D0236B19226A5E7BCA1AC1B07E97A22B46B6E5A` |

The read-only command was `python Tools/AMCONV2G/validate_candidate_packages.py --output-root out/amconv2g-r4r5-20261108/packages --audit-a out/amconv2g-r4r5-20261108/package-pipeline/out/managed-artifacts-rdsk-candidate-a-v1.csv --audit-b out/amconv2g-r4r5-20261108/package-pipeline/out/managed-artifacts-rdsk-candidate-b-v2.csv --check-only`. It reported PASS for both candidates and the hashes above.

Fresh isolated run copies were staged under `out/amconv2g-r4r6-20261111/candidate-a/` and `candidate-b/`. The copied R4R5 ESP file hashes matched their manifests. Both runs used fresh OVMF inputs: code SHA-256 `33090CC07675BAA5190D9F1E84BF5176B33BCBFA9BACAC522961150CDB6DBB2A`; vars template SHA-256 `5D2AC383371B408398ACCEE7EC27C8C09EA5B74A0DE0CEEA6513388B15BE5D1E`.

## Compiled repair inspection

Source at `guideXOS/DefaultApps/ComputerFiles.cs` begins `ComputerFiles.Dispose()` with `if (IsDisposed) return;`, before cleanup and `_drives` access. The matching R4R5 map identifies `guideXOS_guideXOS_DefaultApps_ComputerFiles__Dispose` at `0x100A3D38`. The exact Candidate A ELF in the package was disassembled at that mapped virtual address; its entry checks the disposed byte and returns before the first `_drives` access:

```text
0x100A3D4F  cmpb $0x0,0xcf(%rsi)
0x100A3D56  je   0x100A3D60
0x100A3D58  ...
0x100A3D5F  ret
0x100A3D93  mov  0x140(%rsi),%rcx  ; first _drives field access
```

This confirms the guard is compiled into the shared kernel used by both candidates. It is static binary evidence only; it does not establish guest disposal, window removal, application-instance updates, focus transition, Root independence, or lease cleanup.

## Authorization, QAC admission, and cleanup

- Explicit authorization was received for two separate, sequential, exclusive default single-child APP_MODEL reservations, Candidate A followed by Candidate B, including QAC-managed QEMU launch/registration, guest interaction and evidence capture, QMP shutdown, and cleanup verification.
- Coordinator: guideXOS QAC 2.0.0, PID `8204`.
- During setup, an initial read-only snapshot showed another project's `guideXOSUEFI-FONTS7R1` acceptance reservation `e3c63e467b25453c976cdb4a77b3d40e` and an incomplete QEMU process census (PID `32392` had no verified executable identity). No request or process action was made. A later pre-launch snapshot at `2026-11-11T16:16:48.0750559Z` showed zero reservations, managed sessions, queued/blocked requests, and QEMU processes, so Candidate A admission was then requested.
- Candidate A reservation: `b5fd27d284f642fd9292530eee3a3350`; owner PID `2032`; registered direct QEMU child PID `11364`; QEMU launch time `2026-11-11T16:17:30.2370062Z`; QAC run mode `acceptance`, default non-retained child behavior.
- QEMU rejected `-qmp tcp:127.0.0.1,49992,server=on,wait=off` with `parse error`. The required endpoint syntax uses `tcp:127.0.0.1:49992,server=on,wait=off`. QEMU exited with code `1` at `2026-11-11T16:17:30.6773610Z`; QAC reported `Released`, reason `Managed child exited.`, `retainReservationOnChildExit=false`.
- Post-launch QAC snapshot at `2026-11-11T16:19:36.8048780Z` showed another active `guideXOSUEFI-FONTS7R1` acceptance reservation `72ff13635458464baec7a8b523629494`, owner PID `20144`, QEMU PID `33000`, state `Running`. The coordinator reported one managed session and no queued/blocked requests. No Candidate A retry or Candidate B reservation was requested.
- QAC status, list, reservation inspection, and process census snapshots are retained under `out/amconv2g-r4r6-20261111/`. The other project's reservation and process were left untouched. No `finishChild` or retained-child workflow was used.

## Guest evidence and lifecycle results

No R4R6 guest boot occurred. QEMU failed while parsing its command line, before firmware or the loader ran. No guest serial log, QMP interaction log, guest screenshot, panic frame, or guest lifecycle diagnostics were produced.

| Required observation | R4R6 result |
|---|---|
| Candidate A loader, kernel, RDSK v1, AppRuntime, services diagnostics, responsive desktop | Not run; QEMU exited before firmware startup |
| Candidate A Open Root then close original chooser | Not run |
| Candidate A chooser-only close, Root navigation, Root lease release | Not run |
| Candidate B RDSK v2 startup and CRC-stall regression | Not run; no reservation requested |
| Candidate B distinct Root instances, navigation, close order, and leases | Not run |
| Chooser close event, disposal calls/resource release, window removal, instance registry, focus | Not observed in a guest |
| Original R4R4 GPF recurrence and comparison | Not run; no guest RIP or exception |
| QMP shutdown of a booted guest | Not applicable; QEMU had already exited |

The historical R4R4 report records both candidates faulting at `RIP=0x100A3DD6` on a repeated `ComputerFiles.Dispose()` path after the chooser's `_drives` backing storage had been freed. That historical evidence is not R4R6 guest evidence. The existing R4R5 hosted/build/package evidence remains separate and was not rerun.

## Next milestone

Wait until QAC shows the other project's acceptance reservation released and its census complete. Correct the QMP endpoint separator in the launch arguments. The first Candidate A QAC reservation has been consumed and released before boot, so a fresh Candidate A reservation is needed; the original authorization still covers the Candidate B reservation after Candidate A cleanup. Obtain authorization for that additional Candidate A retry before requesting it, then run Candidate A and proceed to Candidate B only after verified release. Keep the R4R5 candidate packages unchanged.

## Outcome classification

**`AMCONV2G_R4R6_BLOCKED` — `QAC_GUEST_PENDING`.** The accepted candidates and compiled guard passed preflight, but no guest acceptance evidence exists. The primary objective remains unverified.
