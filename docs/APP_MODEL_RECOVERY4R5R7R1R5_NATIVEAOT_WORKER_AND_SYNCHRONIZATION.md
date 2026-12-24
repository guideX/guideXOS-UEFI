# RECOVERY4R5R7R1R5 — NativeAOT Worker and Synchronization Foundation

**Outcome C — `RECOVERY4R5R7R1R5_SCHEDULER_ARCHITECTURE_BLOCKED`**

The kernel has a real IRQ0 context switcher, but it does not provide the
process-owned user-thread creation, blocked-thread state, event wait queues,
or wakeup path needed by NativeAOT. The finalizer and event PAL entries in the
retained resolver still report success without creating the services. No
worker implementation or guest readiness is claimed.

## 1. Checkout, starting state, and preservation

- Checkout: `D:\dev\guideXOSUEFI_APP_MODEL`
- Branch: `APP_MODEL`
- Starting HEAD: `7a1fa5d152f580fe7ed7f652d5a2024cedbdfc02`
- Ending code HEAD before this documentation commit:
  `7a1fa5d152f580fe7ed7f652d5a2024cedbdfc02`
- No branch switch, reset, clean, merge, rebase, or push.
- At entry, `Tools/Phase35/__pycache__/phase35_flags.cpython-312.pyc` was a
  tracked modification. Existing untracked Python bytecode and
  `Tools/Recovery4R5R7R1R2/TraceContractTests/{bin,obj,out}` outputs were also
  present. They remain untouched.
- Existing R1R4 `package-1` and `package-2` outputs were preserved. `package-1`
  is the earlier incomplete staging attempt; `package-2` is the previously
  qualified offline package. Package qualification was read-only in this
  review.
- No QEMU, QAC, hardware execution, signing, guest authorization, or production
  approval occurred.

The existing R1R4 package identities were re-read from
`out/recovery4r5r7r1r4/package-2/package-evidence.json` and verified by the
read-only package qualifier:

| Artifact | SHA-256 |
| --- | --- |
| Resolver EXE | `5CBD136FAD4639DACA482B5F1A9DC6E5EDD40CD5863F3FB66B695034B352403D` |
| Resolver GXMI | `6506E865DFA363099B26994C4794C08E4DA07732142E8363216ACD8F91224CF9` |
| Experimental kernel ELF | `9CE13B4F834F6C84E573E759A2CF0358D7EEC1C3E4FBE1EAD3F6A1B8F40084A9` |
| RDSK v1 | `D40A76E99F35DFC1FE0314CAC789F74A5B445BA8BC4E06A5AFE66764F5A188C9` |
| ESP tree | `710BB1F6BC9EBFD1366DFEEEFFAE4A41CB86A0FCD2529F77059A0F9719B67272` |

The package remains `unapproved`; its package record reports 595 RDSK entries.
The production-policy kernel identity and admission behavior are unchanged.
The experimental kernel evidence continues to report
`RESOLVER_EVIDENCE_QUALIFIED=0`.

## 2. Authentic NativeAOT finalizer contract

The retained runtime source under
`out/recovery4r5r7/runtime-source/src/coreclr/nativeaot` defines:

- `BackgroundCallback` as `uint32_t (__stdcall *)(void*)` in
  `Runtime/PalRedhawk.h`.
- `PalStartFinalizerThread(BackgroundCallback, void*)` as a Boolean PAL entry
  (`bool REDHAWK_PALAPI`), with two arguments. On this x64 target the Windows
  calling convention decoration does not change the register ABI.
- The callback context is the finalizer event handle. The API returns creation
  success, not a handle. False is the required result when no worker was
  created.

`Runtime/FinalizerHelpers.cpp` makes `RhInitializeFinalization` create an
unsignaled auto-reset finalizer event and an unsignaled manual-reset completion
event, then calls `PalStartFinalizerThread(FinalizerStart, event)`. Failure
returns false through `InitializeGC`, so runtime startup can fail normally.

`FinalizerStart(void*)` calls `ThreadStore::AttachCurrentThread`, obtains the
runtime `Thread`, marks it to suppress GC stress, publishes the finalizer
thread, waits indefinitely on the event, signals the auto-reset event again,
and enters `ProcessFinalizers`, which is expected never to return. This is a
long-lived managed runtime participant, not a notification registration or a
callback that can be skipped.

The Windows PAL reference implementation starts the callback using
`CreateThread` with a default stack, creates it suspended for the finalizer,
sets highest thread priority, resumes it, closes the OS handle, and returns a
Boolean. NativeAOT's interface does not expose a worker handle or thread name.
The GUIDEXOS implementation must instead create a schedulable thread in the
owning process with a valid user stack, callback/context startup frame, runtime
TLS/GS state, and worker lifetime tied to process teardown.

The same PAL header declares `PalStartBackgroundGCThread` with the same
callback and context ABI. `GCToEEInterface::CreateThread` in `Runtime/gcenv.ee.cpp`
uses it for GC workers. One path waits for the new thread's attach-complete
event before returning. Any runtime configuration that requests this path has
the same missing thread and event prerequisites.

## 3. Compiled evidence of the current false-success path

The existing resolver EXE hash above matches the image in
`out/recovery4r5r7r1r2/final-image-2`; its map is
`out/recovery4r5r7r1r2/workload-2/guidexos.map`. The actual map and emitted x64
instructions show:

- `PalCreateEventW`, `PalStartBackgroundGCThread`, and
  `PalStartFinalizerThread` are folded to `0x4010000018a0`, whose body is
  `mov eax, 1; ret`.
- `PalCompatibleWaitAny` at `0x401000001b24` is `mov eax, 0x102; ret`, or
  `WAIT_TIMEOUT` on every wait.
- `PalAttachThread` at `0x4010000018b0` is an immediate `ret`.
- Compiled `RhInitializeFinalization` at `0x4010000058b0` calls event creation
  twice, calls the finalizer entry, and tests `AL` as the Boolean result.
- Compiled `FinalizerStart` at `0x401000005830` calls
  `ThreadStore::AttachCurrentThread`, then the wait stub, then the event-set
  stub, then `ProcessFinalizers`.

Thus the retained x64 code has a real, compiled call chain, but its PAL
implementation returns success while creating neither event nor worker. The
worker entry cannot run through this PAL. A non-null sentinel is not an
acceptable implementation.

The current shim source in `Tools/Phase23/guidexos_link_shim.cpp` also declares
the two worker entries as `HANDLE` functions with four parameters. That does
not match the runtime's two-argument Boolean ABI. On x64 its current constant
return happens to set the low byte observed by the caller, but that does not
make the declaration or behavior correct.

## 4. Existing kernel scheduling capabilities

`Kernel/Misc/Threading.cs`, `Kernel/Misc/IDT.cs`, and the Phase 14 evidence in
`docs/PHASE12_RING3_PROCESS_BOUNDARY_DESIGN.md` establish genuine single-CPU
IRQ0 scheduling and context switching. The scheduler can save a context,
select another runnable kernel or user frame, switch CR3, update TSS RSP0, and
restore per-thread user GS state. `Thread` has a kernel stack, and the existing
managed process path has a user stack and a scheduler-owned process identity.

Those facilities do not implement the required worker contract:

1. `Thread.Start` publishes a kernel-mode thread. It does not create a
   user-mode thread in a specified `Ring3Process` or accept a user callback and
   context.
2. `Thread.CreateUser` is an internal bootstrap helper for the process's
   single `UserThread`; it does not publish a second managed runtime thread,
   provide a callback startup frame, or give that thread private NativeAOT
   thread state.
3. `ThreadPool.Schedule` selects every nonterminated thread as runnable. The
   state has no blocked value, wait queue, timeout queue, or signal-to-runnable
   transition.
4. There is no event handle table or process-owned event object in
   `Kernel/Misc/Ring3Abi.cs`. No syscall can atomically test an event, block the
   current thread, and enqueue it without a lost wakeup.
5. Process cleanup owns one user thread. There is no worker join/cancel protocol
   that prevents a finalizer or GC callback from running after its image,
   stack, event, or FLS state has been reclaimed.

The exact architectural prerequisites are a process-scoped user-thread create
and terminate lifecycle, scheduler blocked/runnable state transitions, and
waitable event objects with an atomic wait-enqueue/signal-wakeup path. Timeout,
handle close, process teardown, and ownership cancellation must be integrated
with that scheduler state. Existing timer preemption is not a substitute for a
blocked wait or a worker lifecycle.

## 5. Event and wait contract

NativeAOT's finalizer uses an auto-reset, initially unsignaled event and waits
with `INFINITE`. It signals the event before entering managed finalization.
The completion event is manual-reset and initially unsignaled. The runtime also
uses `PalCompatibleWaitAny(alertable, timeout, count, handles, allowReentrant)`
for one or more handles and expects the Windows-compatible result values,
including object signaled, timeout, and failure.

Current compiled behavior is false event creation success, unconditional
success for event set/reset/close operations in the shim, and unconditional
`WAIT_TIMEOUT` from the wait entry. There is no reset state, waiter ownership,
multiple-waiter policy, finite timeout, invalid-handle failure, or wakeup
behavior to qualify. Blocking a worker safely requires an event state update
and scheduler transition in one synchronization boundary; a polling loop
would not meet the contract.

## 6. Thread attachment and GC lifecycle

`ThreadStore::AttachCurrentThread` first associates its runtime `Thread*` with
the PAL, constructs runtime thread state, then registers it in the runtime
thread store. `DetachCurrentThread` checks the PAL association, executes the
runtime exit callback, removes the thread from the runtime store under its
lock, detaches GC state, and destroys the runtime thread object. The PAL
attachment hook is not a replacement for NativeAOT's own registration.

The Windows PAL allocates an FLS slot during `PalInit`, attaches the runtime
thread pointer to the current fiber, rejects duplicate or mismatched
attachment, and uses the fiber-exit callback to call `RuntimeThreadShutdown`.
The GUIDEXOS shim's `PalInit` reports success without registering this cleanup
callback; attach is empty and detach reports success unconditionally.

The kernel FLS ABI stores one process page of slots and values in
`ManagedImage.cs`. The PAL's callback argument is not stored by the kernel, the
values are not per-thread, and ABI operation `FlsCleanup` returns success
without invoking callbacks. Freeing this page on process cleanup does not
perform `RuntimeThreadShutdown`. A worker-safe implementation needs per-thread
runtime ownership and a teardown order that runs required callbacks while the
runtime image and state are still valid, then removes scheduler and GC
registration before reclamation.

## 7. FLS cleanup

The runtime's actual FLS use is the thread-to-runtime-`Thread*` association and
its fiber/thread exit callback. Windows calls `RuntimeThreadShutdown` when the
home fiber is destroyed; explicit `ThreadStore::DetachCurrentThread` clears the
PAL association before performing its own orderly runtime teardown. Callback
ordering and repeated cleanup therefore matter. The current GUIDEXOS FLS
surface cannot express these semantics: one process-global value page, no
retained destructor, and an unconditional cleanup result.

No callback was invoked from a stale or synthetic context. Failed-worker
rollback, repeated worker creation/destruction, and process shutdown callback
ordering remain unimplemented because there is no genuine worker lifecycle.

## 8. Memory, security, and GC guarantees

The R1R4 VM-protection preflight and rollback implementation remains unchanged.
Its offline checks passed again (9/9). No page permission, image identity,
stack-cookie, GS, fatal handler, or admission predicate was changed. The
retained resolver and R1R4 kernel identities above were not regenerated because
no executable or kernel source changed.

A future worker implementation must allocate a writable, non-executable user
stack in the owning process, a private kernel stack, and a valid ABI startup
frame. It must register runtime TLS/GS state before managed work can run and
coordinate worker attach, background-GC special status, GC suspension, and
detach with the actual NativeAOT ThreadStore. The current kernel's process
scheduler is not evidence that those GC obligations are met.

## 9. Missing-symbol exception and unwind prerequisite

The R1R4 resolver analysis remains applicable. The missing symbol path returns
no address from `PalGetProcAddress` and the managed V2 resolver throws and
catches `EntryPointNotFoundException`. The compiled image contains NativeAOT
throw and unwind code; this case requires the managed software-unwind path,
including the GS-aware unwind helpers, rather than kernel delivery of an
ordinary hardware fault.

GUIDEXOS target delivery and the complete managed catch/finally unwind path
remain unverified. Unexpected ring-3 hardware faults are contained as process
faults, which is not a substitute for the expected managed exception. The
negative resolver case remains blocked for target qualification.

## 10. Fatal/debug wrapper disposition

The R1R4 report's extracted fatal/debug wrapper timeout remains **inconclusive**.
This review changed none of the fatal/debug code or wrapper harnesses, and the
worker architecture stop made a new wrapper experiment irrelevant. No timeout
is relabeled as pass, failure, or target behavior.

## 11. Offline verification

Commands run in this review:

| Command | Result | Evidence limit |
| --- | --- | --- |
| `python -B -m unittest discover -s Tests/Phase26 -p 'test_*.py'` | 15/15 passed | Offline resolver unit tests; no target runtime execution |
| `python -B Tools/Recovery4R5R7R1R4/test_vm_protect_transaction.py` | 9/9 passed | Source checks and synthetic rollback model; no real PTE transaction |
| `dotnet run --project Tools/Recovery4R5R7R1R2/TraceContractTests/TraceContractTests.csproj -c Release --no-build` | 35/35 passed | Existing hosted trace contract binary; not guest execution or strong attribution |
| `python -B Tools/Recovery4R5R7R1R2/verify_compiled_runtime.py` | Passed | Static/disassembly checks for security handlers, context selectors, and absent imports; not worker execution |
| `python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py` | 36/36 passed | Hosted calls to existing compiled experimental identity predicate |
| `python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py --production` | 37/37 passed | Hosted production predicate; not package admission by a guest |
| `python -B Tools/Recovery4R5R6/qualify_package.py out/recovery4r5r7r1r4/package-2/ESP Tools/Recovery4R5R7R1R2/admission.json out/recovery4r5r7r1r4/package-2/package-evidence.json` | Passed | Read-only integrity check; package remains unapproved |

The NativeAOT source and resolver map were inspected, and the retained image was
disassembled at the finalizer/event PAL addresses listed above. No worker,
event, wait, FLS, or target exception lifecycle test was run: the target
facilities to test do not exist, and a hosted fake scheduler would not qualify
them. No output under an existing candidate directory was regenerated.

The previous R1R4 hosted fatal/debug timeout results remain inconclusive. No
new package-mutation scratch was created in the retained R1R4 output directory.

## 12. Readiness matrix

| Area | State | Basis |
| --- | --- | --- |
| Finalizer worker | **Blocked** | Compiled entry returns success without creating a thread; scheduler lacks process-owned user-thread creation and worker teardown |
| Synchronization | **Blocked** | Event entry returns sentinel success; wait always times out; no blocked state or wakeup path |
| Thread lifecycle | **Blocked** | No per-thread NativeAOT attach state, worker registration handshake, or orderly worker termination |
| FLS cleanup | **Blocked** | Callback is discarded, values are process-global, cleanup is an unconditional success |
| Memory protection | **Preserved / offline qualified** | R1R4 transaction correction unchanged; 9/9 checks passed |
| Exception delivery | **Blocked for target negative case** | Managed software unwind and catch path remain unqualified on GUIDEXOS |
| Trace integrity | **Kernel-owned observations; not strong attribution** | Existing `RESOLVER_EVIDENCE_QUALIFIED=0` gate unchanged |
| Provenance | **Unapproved** | Existing source evidence is provisional; no owner-approved experimental authority |

Experimental admission is withheld. Building the existing candidate and
passing offline package tests do not change this decision.

## 13. Provenance and authorization

The prior `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` record remains
`provisional-unapproved`; it is not an independently verified owner trust
root. The R1R4 package remains `unapproved`, and no experimental execution
authority was created. Production hashes, production acceptance, and the strong
resolver attribution contract were not changed. No signing keys were enrolled,
QAC was not reserved, and no guest or production run was authorized.

## 14. Smallest next engineering action

Add a process-owned user-thread lifecycle to the existing scheduler, including
an ABI-valid initial user frame and private stack/TLS ownership, plus a
scheduler-integrated blocked state and timeout-aware wait queue. Then add
process-owned auto/manual-reset event handles whose signal and waiter wakeup
are atomic with respect to scheduling, and whose close/teardown cancels waiters
before reclaiming the process.

Only after those kernel primitives exist should the PAL be wired to the exact
NativeAOT two-argument Boolean worker ABI, real event semantics, runtime thread
attachment, and `RuntimeThreadShutdown` callback lifecycle. Add executable
failure/interleaving tests against those production components before building
a new experimental package. Any later resolver run remains separately
unapproved, with `RESOLVER_EVIDENCE_QUALIFIED=0`.
