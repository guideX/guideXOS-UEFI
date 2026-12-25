# RECOVERY4R5R7R1R6 — Scheduler, Thread, and Wakeup Foundation

**Outcome: `RECOVERY4R5R7R1R6_SCHEDULER_FOUNDATION_PARTIAL`**

The kernel now has process-owned worker contexts, blocked and runnable state
transitions, bounded process-owned event queues, signal wakeups, timeout wakeups,
and worker reclamation in the existing IRQ scheduler. The implementation and
both kernel configurations compile, and hosted tests exercise the shared
thread-state and event-wait core.

The foundation is not yet an authentic NativeAOT worker service. The scheduler
is BSP-only; there is no NativeAOT thread attach, per-worker TLS/FLS/runtime
state initialization, or runtime shutdown callback. PAL worker and event
entries therefore fail closed and do not report that a worker or event exists.
No target worker was executed.

## Repository and commits

- Branch: `APP_MODEL`
- Starting HEAD: `d8261d6bcc0a8c469368b190e8ff3738f365cfc1`
- Ending implementation HEAD: `7431521413530d82cc63d7ffab4f2967934c078c`
- The implementation commit is local. This report is a docs-only follow-up
  commit. No push was performed.
- Existing working-tree bytecode and `TraceContractTests/{bin,obj,out}` outputs
  were left in place. New build artifacts are under `out/recovery4r5r7r1r6/`.
- The preserved R1R4 package record remains `unapproved`: image SHA-256
  `5CBD136FAD4639DACA482B5F1A9DC6E5EDD40CD5863F3FB66B695034B352403D`,
  descriptor SHA-256
  `6506E865DFA363099B26994C4794C08E4DA07732142E8363216ACD8F91224CF9`,
  and ESP tree SHA-256
  `710BB1F6BC9EBFD1366DFEEEFFAE4A41CB86A0FCD2529F77059A0F9719B67272`.

## Existing scheduling architecture

`ThreadPool` owns the run list. A scheduling unit is a `Thread` with a saved
IDT frame and a kernel stack; user threads also carry an owning
`Ring3Process`, user stack bounds, address space, and user GS base. IRQ0 arrives
at 1000 Hz, advances `Timer.Ticks`, and invokes `ThreadPool.Schedule`. A switch
restores the selected thread's frame, CR3, TSS RSP0, and user GS value. It is
not a process-only scheduler: the existing list can hold multiple contexts for
one process, but the prior user-process path only published one user thread.

The configured scheduler index array is single-CPU. The new wait and event
operations explicitly reject AP use. The scheduler lock prevents timer-side
transitions while held, and blocking is rejected while locked or in direct-user
mode. On the BSP, the `int 0x80` handler disables interrupts while it processes
the syscall, so event state inspection, wait registration, and the transition
to `Blocked` cannot be interrupted by a timer or another CPU. This is the
current lost-wakeup protection; no SMP synchronization is claimed.

## Thread and worker design

`KernelThreadState` now distinguishes `Created`, `Runnable`, `Running`,
`Blocked`, `Terminating`, and `Terminated`. The scheduler only selects runnable
or current running threads. A wake changes a blocked thread to runnable once;
terminal threads cannot be awakened. Thread IDs are monotonically allocated
and are not reused.

`Ring3Process.TryCreateWorker` checks that the owner is live and ready/running,
the scheduler is enabled and unlocked, and the entry maps as executable user
code. Managed workers must point into the admitted Phase 26 image and pass its
runtime scaffold check. The worker receives a private 1 MiB RW/NX user stack,
a private kernel stack and saved user frame, RCX context argument, 32-byte
Windows x64 shadow space, and a return stub that requests worker termination.
There are at most eight workers per process. Mapping and allocation failures
roll back created resources.

This establishes a real execution context and scheduler insertion path. It
does not establish a NativeAOT runtime thread. The syscall currently accepts a
caller-supplied, distinct writable user GS address for a managed worker; it
does not clone or initialize the NativeAOT TLS block, FLS values, current
runtime `Thread*`, or GC registration. Consequently, actual callback execution
and managed worker safety remain unqualified.

When a worker becomes terminal, the scheduler reaps it only after switching
away from its saved frame. Reclamation removes its user stack mappings, frees
the user and kernel stack allocations, and removes the thread from the run
list. Process exit marks owned threads terminal-in-progress and closes owned
event queues. Process cleanup refuses to reclaim an address space while one of
its threads or CR3 is still active.

## Blocking, events, and timeouts

Each process owns a 16-slot generation-checked event table. Each event has a
bounded queue of at most 32 thread IDs, an owner, a reset mode, and signaled
and closed state. Auto-reset events release one waiter or retain one signal;
manual-reset events release all waiters and stay signaled until reset. Closing
an event invalidates its handle and wakes its waiters with failure. Process
teardown closes its queues and prevents stale workers from returning to the
run queue.

`EventWaitOne` returns immediately for a signaled event or zero timeout. A
pending wait registers the current thread and changes it to `Blocked` in the
same BSP interrupt-disabled syscall path. Signal, close, and timeout remove
the event registration before making a waiter runnable. Timeout polling runs
from the existing timer scheduler path. The timer is configured for 1000 Hz,
so the internal wait timeout is in milliseconds with 1 ms timer resolution;
time spent while the scheduler lock freezes `Timer.Ticks` can extend a wait.
Infinite wait is represented separately from a finite deadline, and deadline
comparison handles counter rollover.

The kernel ABI currently supplies single-event wait only. Atomic wait-any over
multiple handles is not implemented. The event core expects its caller to
serialize operations; hosted tests call the same production core, while the
kernel currently provides serialization through its BSP interrupt boundary.

## NativeAOT PAL boundary

| Facility | Current result |
| --- | --- |
| Kernel worker creation | Internal `ThreadCreate` path builds a process-owned context; managed runtime startup is incomplete. |
| Finalizer/background worker PAL calls | Return `false`; they do not claim a worker was started. |
| Thread attach/detach | Attach fails fast; detach returns failure. No runtime registration or shutdown is implemented. |
| Kernel event create/set/reset/close | Process-owned internal ABI exists. It is not mapped to the NativeAOT PAL. |
| PAL event calls | Creation returns null; set/reset/close fail. |
| Wait | Kernel supports one event and finite/infinite timeout. PAL wait-any returns `WAIT_FAILED`; multi-handle atomic semantics are absent. |
| TLS/FLS and cleanup | Worker ABI rejects the main thread's runtime TLS/FLS state. Per-worker storage and cleanup callbacks are absent. |
| Process termination | Owned scheduler threads are terminated and event queues closed; NativeAOT thread shutdown callbacks are absent. |

These fail-closed PAL changes prevent false-success results. They do not disable
GC intentionally or qualify a working finalizer; NativeAOT startup that needs a
finalizer worker remains unsupported until the runtime lifecycle is wired.
Target exception and unwind qualification remains a separate gate.

## Offline verification

The new hosted test links the production `KernelEventWaitCore.cs` directly and
checks actual transition methods, including pre-signaled events, manual and
auto reset, multiple waiters, signal cancellation, immediate/finite/infinite
timeouts, rollover, capacity, duplicate registration, close, and terminal
thread transitions.

| Command | Result |
| --- | --- |
| `dotnet run --project Tools/Recovery4R5R7R1R6/SchedulerTests/SchedulerTests.csproj -c Release` | 26/26 checks passed |
| `python -B -m unittest discover -s Tests/Phase26 -p 'test_*.py'` | 15 tests passed |
| `python -B Tools/Recovery4R5R7R1R4/test_vm_protect_transaction.py` | 9/9 passed |
| `dotnet run --project Tools/Recovery4R5R7R1R2/TraceContractTests/TraceContractTests.csproj -c Release --no-build` | 35/35 passed |
| `python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py` | 36/36 passed |
| `python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py --production` | 37/37 passed |
| `python -B Tools/Recovery4R5R7R1R1/test_handlers.py --existing` | 7/7 passed using the preserved existing protected-handler harness |
| `python -B Tools/Recovery4R5R6/qualify_package.py out/recovery4r5r7r1r4/package-2/ESP Tools/Recovery4R5R7R1R2/admission.json out/recovery4r5r7r1r4/package-2/package-evidence.json` | Passed; package remains unapproved and unchanged |
| `python -B check_pe.py out/recovery4r5r7r1r6/build-5/production-policy/bin/Release/net7.0/win-x64/publish/guideXOS.exe` | Passed |
| `python -B check_pe.py out/recovery4r5r7r1r6/build-5/experimental-r1r2/bin/Release/net7.0/win-x64/publish/guideXOS.exe` | Passed |
| `python -B check_elf.py out/recovery4r5r7r1r6/build-5/production-policy/kernel.elf` | Passed |
| `python -B check_elf.py out/recovery4r5r7r1r6/build-5/experimental-r1r2/kernel.elf` | Passed |
| `git diff --check` | Passed before commit |

These tests do not execute the actual `ThreadPool.Schedule` context switch or a
user callback. Hosted transition tests cannot establish target interrupt
interleavings, worker TLS correctness, or NativeAOT finalizer execution. There
is no hosted process-level test for rollback under actual kernel allocation
failure in this phase.

## Compiled kernel evidence and isolation

`python -B Tools/Recovery4R5R7R1R6/build_kernels.py` built both configurations
in the fresh `out/recovery4r5r7r1r6/build-5/` directory. The PE and ELF checks
passed for both images. Both PE import and delay-import directories are zero;
both ELF files are x86-64 `ET_EXEC` images with three load segments and entry
`0x100018B8` inside the executable segment. Linked maps retain
`Ring3Process.TryCreateWorker`, `KernelEventObject.Wait`, and
`ThreadPool.Schedule` in both configurations.

| Configuration | PE SHA-256 | ELF SHA-256 | Resolver observer symbols |
| --- | --- | --- | --- |
| Production policy (`Ring3Phase26`) | `319EFA079F70A60D07ABD73410BBD42DA7351A6DB98FA7FA23DF9F8E6EAF3ECC` | `27B62945693557388A7E6C28C5AB488C5A712575984351E2F92AF5571711109A` | Absent |
| Experimental (`ExperimentalResolverEvidenceR1R2`) | `EEA0E4E95E643AD5083748D8CAF2466B9FCCBE57E5BB4F8E1DC7180D15D9B679` | `2B8B6C05352919A104BF7FE9970779A2615EA44739AEC6D3FC595E0FCD423D30` | Present only in experimental image |

The experimental PE retains the UTF-16 `RESOLVER_EVIDENCE_QUALIFIED=0` marker;
the production PE does not contain the experimental observer. Existing
production and experimental identity predicate suites passed. No admission
predicate, accepted production configuration, package hash, or approval state
was changed. These static and hosted results are not guest admission evidence.

The separately built fail-closed PAL shim object is
`out/recovery4r5r7r1r6/pal-shim-3/guidexos_link_shim.obj`, SHA-256
`74EA51E8C686C1E37A0683E6B7A499C001CB88FE2EA415520361139B2C7D7249`.
It has no object imports. The kernel PE and ELF files were retained only under
the new output directory and were not promoted into a boot package.

## Smallest next implementation step

Add an explicit NativeAOT worker startup contract that allocates and
initializes per-thread TLS/FLS and runtime `Thread*` state, calls the proper
attach path before managed callback execution, and performs the runtime
shutdown/detach callbacks before scheduler reclamation. Then map process-owned
event handles to the exact PAL semantics, including atomic multi-handle wait,
alertability, and close/termination behavior. Keep PAL calls failing until
these paths are exercised by target tests. A later approved target phase must
execute workers and waits in UEFI before claiming runtime integration.

`RESOLVER_EVIDENCE_QUALIFIED=0` remains unchanged. No QEMU, QAC, physical
hardware, signing, production approval, or push was performed.
