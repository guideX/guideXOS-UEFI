# RECOVERY4R5R7R1R4 — Functional Test Safety and Readiness

**Outcome B — `RECOVERY4R5R7R1R4_RUNTIME_OR_PROVENANCE_PARTIAL`**

The experimental package cannot safely support the requested controlled
functional run yet. A required finalizer worker is reported as created although
the PAL does not create one. Thread attachment and FLS teardown are also
incomplete. The proposed experimental provenance record has no owner-approved
trust root. These blockers apply even when adversarial attribution is out of
scope.

## 1. Checkout and retained state

- Checkout: `D:\dev\guideXOSUEFI_APP_MODEL`
- Branch: `APP_MODEL`
- Starting HEAD: `61e494475354ac0f3b259110769ffc81a8b862fb`
- Ending implementation HEAD before this report commit:
  `c4bad26ca40b9018038d23241d946f3996c5463d`
- No branch switch, reset, clean, merge, rebase, or push.
- The modified Phase 35 bytecode and pre-existing untracked bytecode and R1R2
  `TraceContractTests` outputs remain present. The retained R1R2 package was
  verified before and after building the new candidate and was not rewritten.
- An incomplete `out/recovery4r5r7r1r4/package-1` staging attempt was left in
  place. It was created before PE-to-ELF conversion had completed and is not a
  candidate. Only `package-2` passed package verification.
- No QEMU, QAC, hardware execution, signing, production approval, or guest
  authorization occurred.

## 2. Two different qualification contracts

**Strong attribution** requires proof that a same-process spoof cannot qualify
as resolver execution. The existing traps and PAL calls remain reproducible by
arbitrary CPL3 code. The new kernel build retains
`RESOLVER_EVIDENCE_QUALIFIED=0`; no acceptance test or production predicate was
weakened.

**Controlled functional evidence** could report what one authenticated test
image returned in one controlled run. It would rely on exact binary identity,
compiled-path evidence, kernel observations of the existing PAL ABI, and
workload assertions. It would not establish resolver-origin attestation. No
new functional status flag was added.

The project records do not establish that strong attribution is mandatory for
every experimental functional run. They also do not establish an approved,
separate experimental evidence authority. This is Outcome B pending runtime
closure and an owner policy decision, not an automatic Outcome C.

## 3. Runtime-hook classification

| Hook | Caller and ABI / behavior | Resolver workload and lifecycle finding | Classification |
| --- | --- | --- | --- |
| Thread attach/detach | NativeAOT `ThreadStore::AttachCurrentThread` passes its runtime `Thread*` to `PalAttachThread(void*)`; `DetachCurrentThread` calls `PalDetachThread(void*)` and expects a Boolean. The Windows PAL binds the thread to its current fiber and rejects mismatched attachment. | The compiled map contains the attach hook and two `ThreadStore` attach call sites. The shim's attach is empty and detach always returns true. Normal managed entry attaches the main thread; clean teardown needs correct detach/exit notification. A one-thread workload does not remove that contract. | **Required and deficient** |
| Wait and worker services | `GCHelpers` calls `RhInitializeFinalization`, which creates events and calls `PalStartFinalizerThread(callback, context)`; the ABI returns a Boolean. GC background work also calls `PalStartBackgroundGCThread`. Wait, set/reset, sleep, and handle calls must act on real synchronization objects. | Finalizer initialization is on the runtime startup path. The shim returns handle `1` for event and worker creation without creating either; waits return `258` (`WAIT_TIMEOUT`), event operations claim success, and `PalSleep` is empty. The background-GC service has the same false-success behavior. Failure handling cannot distinguish a worker that was never started. The selected startup cannot legitimately avoid finalization under this build. | **Required and deficient** |
| FLS cleanup | Windows `PalInit` allocates an FLS slot with a fiber-detach callback; `PalAttachThread` stores the runtime thread there and the callback performs `RuntimeThreadShutdown`. GUIDEXOS exposes FLS allocate/get/set/cleanup operations. | GUIDEXOS `PalInit` returns success without registering the callback. Kernel `FlsCleanup` returns success without running callbacks, and process cleanup frees the FLS page. This leaves runtime thread cleanup unimplemented at teardown and on failure. | **Required and deficient** |
| VM protection rollback | `ManagedImage.TryVmProtect` services ABI operation `0x22`; the PAL wrapper propagates its status. The original loop changed pages before confirming the complete range. | The exact resolver image map has no `PalVirtualProtect`, `RhAllocateThunksMapping`, or CoreLib `VirtualProtect` call site. `GuidexosVirtualProtect` is present in the shim's name table, but the reviewed compiled map does not establish a call from this workload. The syscall is therefore not a demonstrated dependency of this bounded test. The shared syscall implementation was still corrected for its failure path. | **Proven unnecessary for this bounded test; syscall correction verified at source/build level** |
| Target exception delivery and managed unwind | A missing resolver symbol returns null from `PalGetProcAddress`, then the managed V2 path throws `EntryPointNotFoundException`; the workload catches it. The compiled image contains NativeAOT `RhpThrowEx` and `__imp_RtlVirtualUnwind`. | The expected managed exception is a NativeAOT software-unwind path, not a hardware exception that the kernel should resume. Unexpected ring-3 hardware faults are contained as process faults and fail the test. The GUIDEXOS software-unwind path has not been exercised end to end on target; the custom unwind helper and catch/finally behavior remain unverified for this workload. | **Unresolved** |

The resolver contract itself is otherwise narrow: the target `FixupMethodCell`
calls the in-image `PalGetProcAddress`; zero module cells become sentinel `1`,
and other module values are rejected. The ordinary generated imports in this
workload do not provide a way to inject an invalid module handle, so that case
is not dynamically supported by the retained workload.

## 4. Implemented runtime correction

`TryVmProtect` now preflights every page before changing permissions. If a PTE
change unexpectedly fails after preflight, it restores the previously changed
pages from their recorded permissions. If restoration itself fails, the
syscall boundary marks the process exiting with failure so it cannot continue
with partial protections. Metadata is updated only after the whole range
succeeds.

This does not repair the missing worker, event, thread-attachment, or FLS
services. The correction does not weaken permissions or change an admission
predicate. Both experimental and production-policy kernels were rebuilt from
the corrected source.

## 5. Functional cases and evidence contract

The retained workload's intended outputs are:

- **Positive lookup:** `QueryPerformanceFrequency` resolves through the actual
  V2 CoreLib path, returns success and `1,000,000,000`, and preserves the
  P/Invoke error value `1234`.
- **Repeated lookup:** the second call returns the same value and leaves error
  state intact.
- **Missing symbol:** `GuideXosResolverTestMissing` returns no PAL address;
  the V2 resolver throws `EntryPointNotFoundException` twice, with no Windows
  fallback, and preserves error state.
- **Invalid handle:** the current generated-import workload cannot supply a
  non-sentinel module handle. No target assertion is claimed for this case.
- **Lifecycle:** initialize the actual runtime, run the checks, report exit 0,
  observe no process fault, and complete thread/FLS cleanup. Current PAL
  behavior does not meet this contract.

Any future report must keep assertion origins separate:

| Evidence source | What it can establish |
| --- | --- |
| Kernel observation | Admitted process and image identity, dispatch of existing PAL operation `0x51` and its return value, process fault/exit state, and cleanup state. It does not identify the resolver lookup or authenticate a trap's caller. |
| Authenticated runtime instrumentation | Exact compiled resolver and PAL call path from the measured image. The current user-controlled sites do not attest that the path ran. |
| Workload-reported result | Return values, missing-symbol catches, repeated results, error restoration, and requested exit code. These originate in the same process and are not an independent control-flow witness. |
| Independent offline verification | Binary/source measurements, compiled-path inspection, identity checks, and package closure. These do not prove a target run. |

No target execution record or successful resolver result is claimed.

## 6. Trace limitation preserved

R1R2 trace storage remains in the kernel-owned `Ring3Process` state. Process
and executable identity checks, bounded sequencing, overflow invalidation,
invalid-sequence rejection, and historical diagnostic selection remain as
recorded. Offline spoof tests still show a direct jump to an allowlisted site
plus direct PAL calls can complete the observation sequence while
`CanQualify` remains false. The new experimental kernel still emits
`RESOLVER_EVIDENCE_QUALIFIED=0`; the production-policy kernel excludes the
observer symbols.

The 46/46 hosted trace contract checks are synthetic state-machine tests, not
guest executions. No additional trace system or marker was added.

## 7. Exact artifact identities

All hashes below were measured from the retained files. The R1R2 candidate is
unchanged; the R1R4 candidate changes only its kernel and ESP tree.

| Artifact | Retained R1R2 candidate | New R1R4 candidate |
| --- | --- | --- |
| Resolver EXE | `5CBD136FAD4639DACA482B5F1A9DC6E5EDD40CD5863F3FB66B695034B352403D` | same |
| Resolver GXMI | `6506E865DFA363099B26994C4794C08E4DA07732142E8363216ACD8F91224CF9` | same |
| Experimental kernel PE | `1233D43FB3A6BC42C514F3861C053EF360B2502635EC909E9E27502BBEC7B78E` | `B9DE67F3415FEE9555C304347465BF6BC7EE314D05AE7ADE1AD67537F9E1F30A` |
| Experimental kernel ELF | `747B341502C84E2C3653A423FF1D0214C79658560E95073C3E33B0431DBCD3CB` | `9CE13B4F834F6C84E573E759A2CF0358D7EEC1C3E4FBE1EAD3F6A1B8F40084A9` |
| Production-policy kernel PE | `B8FB20D7FF0FA392EA62F1C8605BC838A64479052102CB8804CDFAEBAEB323B9` | `AD2009BB83E41F1090F2C2C661ABCCA3D6B9D9229F07545F6B47353FC8F818FE` |
| Production-policy kernel ELF | not in R1R2 ESP | `44AD7B0E95AC8E71AC36B3C83C6021AB904512A43AB92B4A7C8A296523010DED` |
| EFI loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` | same |
| RDSK v1 | `D40A76E99F35DFC1FE0314CAC789F74A5B445BA8BC4E06A5AFE66764F5A188C9` | same |
| Experimental config | `3FD178FD7474A832A389C3677E89CC95E1DC6C54FE7E37522A7A7B541388C5A6` | same |
| ESP tree | `739D2AD8A756817CCCF9A6DFA3837BA5CA6572827D05B14F19140AAABFBB3716` | `710BB1F6BC9EBFD1366DFEEEFFAE4A41CB86A0FCD2529F77059A0F9719B67272` |

Additional identities:

- R1R4 package evidence JSON: `F0E5B7C219701AB07D882F0DB94995A9CC54938BCC5D3EA8E95660954C89C380`
- R1R2 admission identity JSON: `7D3DBBCDD953AD5B419265EBEB8B2AC2711B03F8A3EE3D55421B02C6463E3263`
- Experimental resolver config SHA-256: `3FD178FD7474A832A389C3677E89CC95E1DC6C54FE7E37522A7A7B541388C5A6`
- Package status: `unapproved`; diagnostic config status: `proposed-unapproved`; guest execution authorization: `false`.
- Managed audit: 41 rows. RDSK inventory: 595 entries. Package verification and
  all four ESP-member mutation rejections passed.

The upstream runtime revision recorded by the proposed source record is
`9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. The recorded Phase 26 V2 transform
hash is
`2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304`.
R1R4 rebuilt the .NET 7 experimental and `Ring3Phase26` production-policy
kernels, then converted each PE with `Tools/pe_to_elf_v2.py`. The private R1R2
.NET 9 resolver/runtime pack, resolver configuration, loader, and managed RDSK
inventory were reused unchanged. The kernel build used MSVC `14.52.37025` and
Windows SDK `10.0.26100.0`, selected from the installed host toolchain. These
local toolchain identities are measured, not independently authenticated.

## 8. Provenance and authorization status

`APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` remains `provisional-unapproved`. It
records the upstream commit and selected hashes for Phase 21–23 patch scripts,
the V2 source transform, selected CoreLib/runtime-pack outputs, and an earlier
resolver EXE/GXMI pair. It does not independently authenticate the upstream
selection or compiler, close all generated/runtime/native inputs, or prove an
independent source-to-binary rebuild. That record names the R7 resolver pair,
not the R1R2 pair measured above; it does not bind the updated R1R4 kernel,
admission, RDSK, and ESP as an approved experimental evidence baseline.

The historical runtime source lock remains unchanged and not passed. Its
recorded discrepancies remain: 14 hash mismatches, 54 listed versus 53
modified paths, six absent generated paths, and the `ObjectWriter.cs` encoding
difference.

The existing R4R4 review says there is no supported separately authorized
experimental-generation mechanism and that an independent owner-rooted record
and verifier do not yet exist. The exact policy decision is whether the owner
will establish such an experimental evidence baseline and permit it to support
a lower-assurance functional experiment. No trust exception was created here.

## 9. Focused offline checks

| Check | Result | Evidence kind |
| --- | --- | --- |
| VM protection preflight/rollback contract | 9/9 passed | Source-level checks and synthetic failure-state model; not a PTE execution test |
| Resolver spoof/ordering contract | 46/46 passed | Hosted synthetic state machine; not a target run |
| Phase 26 Python regressions | 15/15 passed | Offline unit tests |
| Compiled Phase 26 resolver path | Passed: direct `FixupMethodCell` to `PalGetProcAddress`, both error-state restore paths, no Windows fallback or DLL imports | Binary/disassembly verification |
| New experimental / production identity predicates | 36/36 and 37/37 passed | Hosted execution of the newly built predicates |
| New experimental/production kernel separation | Passed; production observer symbols absent; experimental qualification marker zero | Compiled map/PE verification |
| R1R4 package closure and RDSK consistency | Passed; 41 managed audit rows and 595 RDSK entries | Offline package verification |
| R1R4 ESP member mutation checks | 4/4 rejected | Offline package mutation test |
| Cookie, range, GS, GC fatal/debug-break instruction shape, selectors, imports | Passed | Compiled-image/static verification |
| Existing shim/context hosted harness | 7/7 passed | Hosted native functions and the linked GS object |
| Extracted `DebugBreak` and GC fatal exit wrappers | Exit case timed out in both legacy harnesses; no success claimed | Hosted trampoline tests; inconclusive, not target behavior |
| `git diff --check` | Passed | Repository check |

No offline check proves worker creation, target FLS callbacks, actual PTE
rollback, target managed exception handling, genuine resolver execution, or
guest teardown. The failing hosted exit wrappers are recorded rather than
counted as passing.

## 10. Readiness decision

**Outcome B — functional test remains blocked by concrete runtime and
provenance prerequisites.** The mandatory `PalStartFinalizerThread` service
reports success without starting a worker during normal runtime initialization.
Event and wait behavior is not real, and thread/FLS teardown is incomplete.
The managed exception path used by the missing-symbol case has not been
qualified end to end. Independently, the project has no approved experimental
provenance authority for this package.

This result does not require strong attribution as an engineering premise.
`RESOLVER_EVIDENCE_QUALIFIED=0` stays in force. Outcome A is unavailable until
runtime safety and applicable provenance policy are closed. Outcome C requires
an owner policy decision that strong attribution is mandatory for this
experiment; no such decision is inferred here.

## 11. Owner decision dossier

**Option 1 — authorize a controlled functional experiment later.** First
implement real startup worker/event/wait behavior, correct per-thread attach
and FLS teardown, and qualify the exact managed missing-symbol unwind path.
Then establish and independently verify an experimental provenance baseline
rooted outside the package. The lower assurance would remain explicit: the
package identity and workload results can be checked, but same-process spoofing
can still reproduce the observation sequence. A later report should require
positive lookup and repeated results, both missing-symbol catches, error-state
restoration, exit 0, no fault, real worker startup, and balanced teardown.
Invalid-handle behavior needs a supported workload path or an explicit
exclusion.

Any later run needs separate experimental admission and QAC execution
decisions. Immediately before that separately authorized run, rehash the exact
ESP and members, preserve the prior boot configuration, run one bounded
isolated lifetime, stop on mismatch/fault/timeout/unexpected output, shut down
the owned guest, verify process exit, restore the prior configuration, and
retain logs and exact identities. This report grants none of those permissions.

**Option 2 — require strong attribution first.** Keep experimental guest
execution blocked until a kernel-enforced resolver boundary can bind
nonforgeable resolver entry, the real PAL lookup/return, result handling, and
completion while rejecting direct jumps and direct PAL substitution. That
requires resolver/workload isolation or an equivalent enforced control-flow
capability, plus reviewed exception handling if the mechanism depends on
debug stepping. It is a separate architecture workstream; additional
observational markers do not satisfy it.

No option was selected by this engineering work.

## 12. Safety and minimum next action

The minimum runtime engineering action is a real NativeAOT finalizer-thread
and event/wait service with correct per-thread runtime registration and FLS
cleanup. The current kernel has no safe helper-thread lifecycle for this
service; implementing it requires thread creation, kernel/user stacks,
context scheduling, per-thread TLS/FLS ownership, and teardown. A
diagnostic-only sentinel is not an acceptable substitute. Then qualify the
software exception/unwind path used by the missing-symbol case and present the
experimental provenance-policy decision to the owner.

Production admission, the historical source lock, and strong attribution
acceptance remain unchanged. No signing, QAC reservation, guest execution, or
production approval was performed.
