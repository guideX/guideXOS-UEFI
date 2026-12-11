# AMCONV3B — Server Root Alias Guest Acceptance

## Resumed qualification — 2026-12-11

**Current outcome:** `AMCONV3B_BLOCKED`

**Guest status:** `QAC_GUEST_PENDING`

The user explicitly authorized Candidate A and Candidate B guest runs on
2026-12-11. The guest run remains blocked by package identity and provenance:
the previously reported AMCONV3B candidate directory is absent, and the
available rebuilt candidates fail the production package validator. No QAC
reservation or QEMU child was requested. This entry supersedes the
authorization and admission status below; the dated 2026-11-14 results remain
historical evidence for that run.

### Checkout and current QAC state

| Item | Result |
| --- | --- |
| Checkout | `D:\dev\guideXOSUEFI_APP_MODEL` |
| Branch | `APP_MODEL`, tracking `origin/APP_MODEL` |
| Expected baseline | `d4864f799d1461aa93efecfba72f7843436c3b8d` is an ancestor of the current checkout |
| Starting HEAD for this resumption | `4827973661fa39b249fe858cb9599eb15ded2c60` |
| Starting worktree | Clean |
| Ending source HEAD | `4827973661fa39b249fe858cb9599eb15ded2c60` (no source changes; this closeout changes documentation only) |
| User authorization | Candidate A and Candidate B, if needed |
| QAC | Online, guideXOS QAC 2.0.0, PID `6916` |
| QAC status/list | 0 QEMU processes (0 foreign), 0 reservations, 0 sessions, 0 queued, 0 blocked |
| Reservation / guest | None requested or launched |

QAC was queried using its existing read-only `status` and `list` CLI commands.
The lane was clear, but no reservation was appropriate without a candidate
that passed the production package gate. No other project reservation or
process was touched.

### Candidate identity gate

The historical path `out/amconv3b-20261114/packages-final2/` and both
Candidate A/B manifests are absent in this checkout. The accepted R4R5
package manifests are also absent at their previously recorded path. The
current recovery packages remain under `out/recovery2/packages/`; they are
not substitutes for the accepted AMCONV3B inputs:

| Artifact | Candidate A, RDSK v1 | Candidate B, RDSK v2 | Recorded reference |
| --- | --- | --- | --- |
| Loader SHA-256 | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` | same | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` |
| Kernel SHA-256 | `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` | same | Historical AMCONV3B: `F0DB1AE06F85AA271C5575E3CF9C9CA76E22840EAA4D17B7C8AB408A4A3BC9CD` |
| Ramdisk SHA-256 | `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` | `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` | A: `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E`; B: `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` |

The kernel hash in the recorded-reference column is the historical AMCONV3B
manifest value, not a kernel allowlist pin in the production validator. The
recovered kernel has a different hash, and the provenance report does not
establish binary equivalence with that historical kernel.

The recovery candidate audit records valid AMD64 EFI and ELF structures and
41/41 managed-artifact agreement for each candidate. However,
`validate_candidate_packages.py --check-only` was run against those exact
staged files and rejected Candidate A with `EFI loader differs from accepted
loader`; the recorded Candidate B result is the same. The ramdisk hashes also
do not match the validator's pinned v1/v2 identities. These outputs therefore
are not guest-admissible packages. The production validator and its historical
pins were not modified, and no new trust identities or manifests were
invented.

### Reusable source and hosted evidence

No C# application source or build configuration changed after
`6a5106f838621e7c9b00d9f4ba592cb6df10bdcc`; the current-source diff from that
revision is empty for `guideXOS/`, `Tests/`, and the relevant AMCONV tools.
The following preserved checks were produced from that same source state in
`out/recovery3/regression/` and the 2026-11-14 AMCONV3B closeout, and remain
applicable. They are source or hosted evidence, not guest execution:

| Check | Result |
| --- | --- |
| AMCONV3A source contract | 11/11 |
| Production Server root adapter | 18 passed, 0 failed |
| Folder binding and mount lifetime | 71 assertions, 0 failures |
| FAT inspection | 11 assertions, 0 failures |
| RDSK v1 inspection and Root binding | 32 assertions, 0 failures |
| RDSK v2 generator and hosted reader | 12 generator assertions; 58 assertions, 0 failures |
| AppRuntime services diagnostic contract | 11 assertions, 0 failures |
| Root UI routing source checks | 21/21 |
| UEFI desktop interaction | 42 assertions |
| Managed package audit tests | 4/4 |
| Phase 35 map unit checks | 6/6 |

The AMCONV3B diagnostic source checker was also run during this resumption:
three aliases present, AppRuntime compile route present, and kernel-map
diagnostic symbol present. It explicitly reports `GUEST_EXECUTION=NOT_RUN`.
The source-matched build evidence remains Release/AppModel and Release/AppRuntime
with 0 errors and the previously recorded 135/139 warnings, plus an AppRuntime
NativeAOT publish without forced unresolved-symbol linking and an ELF structure
check. These builds and checks do not qualify the unavailable candidate
packages. RDSK tests do not assert matching C# and Server filesystem contents.

The accepted AMCONV2G R4R6 guest result remains separate historical evidence
for the C# Root and v1/v2 mount lifecycle. None of the three Server aliases
has been observed in a guest in this resumption. Their service, factory,
window/instance, enumeration, lease-release, and guest negative-case results
remain unverified.

### Next prerequisite

Resume guest execution only after either (a) the authentic accepted loader,
kernel, and v1/v2 ramdisk artifacts with their verified manifests are
restored, or (b) a release/security authority approves a separate,
versioned trust-identity and manifest workflow for the rebuilt binaries. Then
validate the complete candidate manifests and hashes before requesting the
authorized default single-child Candidate A reservation. Request a separate
Candidate B reservation only after Candidate A cleanup and only if still
needed. Keep the current historical package allowlist unchanged until that
prerequisite is resolved.

**Outcome:** `AMCONV3B_BLOCKED`

**Guest status:** `QAC_GUEST_PENDING`
**Date:** 2026-11-14

## Decision

The AppRuntime guest diagnostic and fresh Candidate A/RDSK v1 and Candidate
B/RDSK v2 packages are prepared and pass their compile, hosted, ELF, managed
artifact, and offline package checks. The alias-specific guest execution was
not started because this phase requires separate explicit user authorization
for AMCONV3B. No QAC health/ownership query, reservation, QEMU child, or guest
run was performed. This report makes no guest-pass claim for the three new
Server aliases.

The prior AMCONV2G R4R6 guest acceptance remains evidence for the existing C#
Root, Computer Files factory, multi-instance, and RDSK v1/v2 mount-lease
lifecycle. It is historical acceptance of that C# behavior; it does not prove
that the AMCONV3A Server aliases execute in a guest.

## Checkout and preservation

| Item | State |
| --- | --- |
| Checkout | `D:\dev\guideXOSUEFI_APP_MODEL` |
| Branch | `APP_MODEL` |
| Starting HEAD | `d4864f799d1461aa93efecfba72f7843436c3b8d` |
| Ending source implementation HEAD | `0c3841414fd4039c032adfc3ed0b97d3880db7a4` |
| Starting tracked worktree | Clean |
| Push | None |

The report is committed separately after the source implementation commit.
Build logs, ELF files, audits, packages, and test artifacts are under
`out/amconv3b-20261114/`. Pre-existing untracked test output directories were
left in place: `Tests/AMCONV2BFolderTargetTests/out/`,
`Tests/AMCONV2DFatInspectionTests/{bin,obj}/`,
`Tests/AMCONV2ERdskInspectionTests/{bin,obj}/`,
`Tests/AMCONV2FRdskV2Tests/{bin,obj}/`, and
`Tests/AMCONV3AServerRootTests/out/`.

The accepted R4R5 packages and historical guest evidence were not overwritten.
Their original Candidate A and Candidate B manifests pass the existing
validator in `--check-only` mode. The new candidate package root is separate.
No other checkout or QAC source was modified.

## Diagnostic route prepared for guest execution

The opt-in `UEFI_DIAGNOSTIC_APP_RUNTIME` startup path now runs
`ServerRootAliasGuestDiagnostic` after the existing AppRuntime shell-service
diagnostic. It creates a real requester through the desktop launcher, obtains
that instance's typed shell service context, and submits each alias through
`ApplicationShellService.Begin` and `Observe`. The alias requests therefore
use `ModernShellAdapter`, the existing folder binder, the registered
`ComputerFilesApplicationFactory`, the application-instance registry, and the
window manager. No test-only window or alias launcher was added to the normal
desktop.

For each positive alias, the harness checks that the compatibility adapter
preserves the original input and resolves to C# `gxos.shell.root`, typed
`OpenFolder` at `/`, and `gxos.builtin.files`. It checks the real
`ComputerFiles` instance/window ownership and `MultiInstance` policy, confirms
the current active mount and retained lease, forces root enumeration, closes
through `CloseForApplicationTermination` and normal window cleanup, and
compares instance/window/lease/request counts with baseline. It also opens two
Root windows simultaneously, closes one, and verifies the other remains
enumerable before closing it. Final diagnostic cleanup verifies the original
active C# filesystem object is still active; each rejected request also checks
that its active filesystem object is unchanged.

The negative matrix covers Server Documents, Pictures, Music, Network,
Settings, Control Panel, Desktop, and Trash; unknown and case-mismatched
identifiers; the Server `gxos.builtin.fileexplorer` app ID; and a Server root
request for `/Documents`. It checks that rejected requests do not create
instances or retain mount leases. Malformed adapter inputs retain
`MalformedRequest`; the typed shell service's existing public projection is
`InvalidRequest`. No directories are created and no active mount is changed.

These checks are compiled into AppRuntime but have **not** run in a guest.
Until QAC authorization is given, each alias result is:

| Server input | Expected C# route | Guest result |
| --- | --- | --- |
| `gxos.shell.this-system` | `gxos.shell.root` → `OpenFolder /` → `gxos.builtin.files` | Pending authorization; not run |
| `This System` | `gxos.shell.root` → `OpenFolder /` → `gxos.builtin.files` | Pending authorization; not run |
| `Computer` | `gxos.shell.root` → `OpenFolder /` → `gxos.builtin.files` | Pending authorization; not run |

If the diagnostics are run in QAC, classify the result as **guest-executed
production service acceptance**, not mouse-driven GUI acceptance. The C# and
Server roots are separate platform resources; no matching file contents are
asserted.

## Build and ELF qualification

| Configuration | Result | Comparison |
| --- | --- | --- |
| Release/AppModel | 135 warnings, 0 errors | Same as the accepted AMCONV3A result |
| Release/AppRuntime | 139 warnings, 0 errors | Same as the accepted AMCONV3A result |
| NativeAOT AppRuntime publish | Passed with `SkipISO=true`; no forced unresolved-symbol option | Completed through the installed VS 18 `vcvars64` environment |

An initial NativeAOT attempt without the Visual Studio C++ environment stopped
at `Platform linker not found`. Retrying through the repository's discovered
VS 18 `vcvars64.bat` completed successfully. The successful native link reports
the existing fixed-base `LNK4281` warning; the final publish log contains no
unresolved-symbol diagnostics. No global SDK setting was changed. The managed
compile warning counts match the AMCONV3A baselines, with no new warning count
or warning-code regression from this diagnostic change.

`Tools/pe_to_elf_v2.py` resolved `KMain` to `0x100510E8` and produced a
4,911,104-byte ELF. `check_elf.py` and the package validator verified ELF64,
little-endian x86-64 `ET_EXEC`, eight `PT_LOAD` segments, no dynamic or
interpreter segment, and an entry point inside an executable loaded segment.
The ELF structural result qualifies the offline artifact only; it does not
claim that firmware booted it.

## Hosted and source regressions

All listed results completed with zero failures unless stated otherwise.

| Check | Result | Evidence scope |
| --- | ---: | --- |
| AMCONV3A source contract | 11/11 | Source contract |
| AMCONV3A Server root adapter | 18/18 | Hosted production-adapter test |
| AMCONV2B source validator | 25/25 | Source contract |
| AMCONV2B folder target and mount lifetime | 71 assertions | Hosted production binding/factory regression |
| AMCONV2D FAT inspection | 11 assertions | Hosted filesystem regression |
| AMCONV2E RDSK v1 inspection | 32 assertions | Hosted filesystem/root/folder regression |
| AMCONV2F source validator | 10/10 | Source contract |
| AMCONV2F image generator | 12 assertions | Hosted generator and rejection checks |
| AMCONV2F RDSK v2 inspection and accepted Candidate B integration | 69 assertions | Hosted filesystem and retained-image regression |
| AMCONV2G AppRuntime services diagnostic contract | 11 assertions | Source/contract regression; not a guest service run |
| AMCONV2G package validator tests | 4 tests | Hosted package/audit regression |
| AMCONV2G root UI routing | 21/21 | Production-source wiring only |
| AMCONV2G chooser-close forensic/source checks | 28/28 | Historical guest evidence plus source checks; no new guest run |
| UEFI desktop interaction | 42 assertions | Hosted interaction regression |

The hosted suites exercise existing adapter, folder, filesystem, and lifecycle
contracts. They do not substitute for the pending guest execution of the new
Server aliases or the AppRuntime startup diagnostics.

## Managed artifacts and candidate identities

After the final build, both accepted ramdisk images passed audit-only checks:

- 41/41 descriptor agreement;
- 41/41 build/staging agreement;
- 41/41 ramdisk/staging agreement; and
- 41/41 compiled-allowlist agreement.

The fresh packages are at `out/amconv3b-20261114/packages-final2/`. Both use the
fresh AppRuntime kernel and the unchanged accepted EFI loader. Candidate A
retains the accepted RDSK v1 bytes; Candidate B retains the accepted RDSK v2
bytes. Full-file hashes and ELF entry metadata are recorded in each
`package-manifest.json`.

| Artifact | Candidate A — RDSK v1 | Candidate B — RDSK v2 |
| --- | --- | --- |
| Manifest | `packages-final2/candidate-a/package-manifest.json` | `packages-final2/candidate-b/package-manifest.json` |
| Kernel ELF SHA-256 | `F0DB1AE06F85AA271C5575E3CF9C9CA76E22840EAA4D17B7C8AB408A4A3BC9CD` | `F0DB1AE06F85AA271C5575E3CF9C9CA76E22840EAA4D17B7C8AB408A4A3BC9CD` |
| EFI loader SHA-256 | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` |
| Ramdisk SHA-256 | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` |
| ESP tree SHA-256 | `FFF1F0BCA8325BF3A4F060FC35EB2DBE6C7A2E7DB08DC737F574FF9A403F2E53` | `8AE93F8FDFABFBFE616AC89392BFEB964DD2A73E66132E0A55882C4986EC0E2A` |
| ELF entry | `0x00000000100510E8` | `0x00000000100510E8` |

The AMCONV3B package validator passed while writing each new manifest and
passed again in `--check-only` mode. The original R4R5 Candidate A and B
packages also passed their original read-only `--check-only` validation after
package assembly. No guest boot or QAC reservation is claimed for either new
candidate.

## Remaining unverified contracts and next milestone

Still unverified in this phase:

- Each of the three Server aliases traversing the production shell service
  inside a real UEFI guest;
- AppRuntime startup service and alias diagnostic results in the guest;
- C# Root enumeration, window ownership, and mount-lease cleanup from those
  alias requests in Candidate A and Candidate B; and
- QAC reservation admission, guest shutdown, and process/reservation cleanup
  for the new candidates.

The next milestone is the authorized AMCONV3B guest acceptance. Start with one
default single-child Candidate A reservation after explicit authorization and
a clear QAC lane. If Candidate A completes and RDSK v2 confirmation remains
useful and authorized, request a separate Candidate B reservation after
verifying Candidate A cleanup. Do not use retained-child mode or interfere
with another project's reservation.

## Local commits

- Source and diagnostic implementation: `087250dbd3b665bf82e5b048d4006924bad77d98`.
- Active-mount cleanup assertion: `0c3841414fd4039c032adfc3ed0b97d3880db7a4`.
- This report is committed separately on top of those implementation commits.
- Nothing was pushed.
