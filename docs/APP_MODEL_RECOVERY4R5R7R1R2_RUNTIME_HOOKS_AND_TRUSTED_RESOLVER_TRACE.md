# RECOVERY4R5R7R1R2 — Runtime Hooks and Resolver Trace

**Outcome: `RECOVERY4R5R7R1R2_RUNTIME_AND_TRACE_PARTIAL`**

This is a bounded experimental candidate with two additional NativeAOT hook
corrections, kernel-owned bounded observations, offline tests, and a rebuilt
unapproved package. It does not establish a complete runtime contract or
independently attest that the CoreLib resolver caused the observed traps.

## Checkout and scope

- Checkout: `D:\dev\guideXOSUEFI_APP_MODEL`
- Branch: `APP_MODEL`
- Starting HEAD: `a2d3626da8cd16c8f892394986ffce2d77bb2ba9`
- Ending verified implementation HEAD: `19623b892784c0a17dfbb5c9812421bc211ecb9d`.
  This report is added in a documentation-only child commit.
- `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` remains proposed and unapproved.
- No QEMU, QAC, signing, production approval, push, or hardware execution.

The earlier 145 folded-handler call-site and 22 GS unwind-record analyses were
not repeated. No new compiled evidence contradicted them.

## Runtime hook inventory

### Security and exception handlers

| Hook | Evidence and behavior | Reachability and disposition |
| --- | --- | --- |
| `__security_check_cookie`, `__report_rangecheckfailure`, `__GSHandlerCheck`, and GC fatal handling | The final workload includes the corrected cookie comparison and fail-fast path, non-returning range failure, and the genuine linked MSVC GS handler calling `__GSHandlerCheckCommon`. The final entry initializes the cookie. GC fatal handling calls the PAL fail-fast path. The compiled verifier checked these bodies and the absence of PE import directories. | These are compiled security and unwind handlers, not just symbol-presence checks. A hosted harness exercised the linked shim and GS object, but no GUIDEXOS exception delivery or unwind was executed. The prior 145/22 counts remain the applicable call-site evidence. |
| `PopulateControlSegmentRegisters` (`Tools/Phase23/guidexos_link_shim.cpp:482`; patched only in the private pack) | Replaced the empty body with AMD64 `CONTEXT` writes at offsets `0x38` and `0x42`: user `CS=0x1B`, `SS=0x23`. A null context enters fail-fast reason `0xC006`. The x64 ABI is one context pointer. | `RhpCopyContextFromExInfo` is linked and calls this helper. Its behavior was verified in the compiled workload and in a hosted harness. Actual exception dispatch, context restoration, and unwind on GUIDEXOS remain untested. |
| `GCToOSInterface::DebugBreak` (`out/recovery4r5r7/runtime-source/src/coreclr/gc/guidexos/gcenv.guidexos.cpp:221`) | The private runtime-pack build changes the empty body to PAL fail-fast reason `0x47584442`, then an infinite processor-yield loop if the PAL returns. Compiled bytes contain the call and non-returning loop. | Hosted execution of the extracted compiled body passed both the fail-fast exit and returning-PAL loop cases. This is not target execution. |

### Runtime services with remaining contract gaps

| Hook or group | Current implementation and callers | Status for this candidate |
| --- | --- | --- |
| `PalAttachThread` / `PalDetachThread` (`Tools/Phase23/guidexos_link_shim.cpp:205–206`) | Attach is empty; detach returns success. The final workload map has two static attach call sites from `ThreadStore::AttachCurrentThread`. The Windows PAL uses FLS/thread attachment bookkeeping; GUIDEXOS has no equivalent host fiber lifecycle. | Not closed. The target may reach attach during runtime startup. One intended process thread is not proof that the no-op meets attach/detach semantics or that FLS cleanup is unnecessary. |
| `PalSleep`, `PalSwitchToThread`, events, handles, and critical sections (`Tools/Phase23/guidexos_link_shim.cpp:133–225`) | `PalSleep` is empty and `PalSwitchToThread` returns false. `CloseHandle`, `SetEvent`, `ResetEvent`, and critical-section entry/exit report success or do nothing. Event and GC-thread constructors return sentinel handle `1`; they do not create an event or worker. | Unresolved wherever a caller depends on waiting, synchronization, real handle lifetime, or helper-thread execution. The selected workload intends one synchronous lifetime and no background worker, but no target run proves these paths are absent. |
| GC sleep and blocking operations (`out/recovery4r5r7/runtime-source/src/coreclr/gc/guidexos/gcenv.guidexos.cpp:119–122, 218, 306, 365`) | Nonzero GC sleep, process-write-buffer flush, blocking critical-section wait, and GC event wait call the non-returning `GuidexosUnsupported` fail-fast path. GC sources contain call sites for sleep and waits. | Fail-closed when reached, but reachability on ordinary resolver initialization, collection, and failure paths is not established. This may terminate otherwise valid runtime execution if the selected GC path needs these services. |
| `PalGetProcAddress` / `PalLoadLibrary` (`Tools/Phase23/guidexos_link_shim.cpp:251, 275`) | The resolver's intended name lookup is an in-image allowlist. `PalGetProcAddress` ignores its module argument, and `PalLoadLibrary` returns an opaque sentinel; this is not a general loader or module-ownership implementation. | The resolver directly calls the in-image `PalGetProcAddress`; that call does not cross the kernel ABI. No kernel event identifies its module, symbol, validation result, or return. The narrow workload contract is not independently established by these stubs. |
| FLS (`Kernel/Misc/Ring3Abi.cs:432–455`, `Kernel/Misc/ManagedImage.cs:1869–1910`) | FLS slots and values are stored in a user-writable process page. `FlsCleanup` returns success without running registered callbacks; the PAL allocator does not preserve or invoke the callback. Process cleanup frees the page. | Runtime cleanup semantics are unresolved. This FLS page is separate from the new trusted trace state; it cannot write the kernel-owned trace through a supported user pointer. |
| VM protection (`Kernel/Misc/ManagedImage.cs:1787–1804`) | `TryVmProtect` changes each page while walking the range, then updates metadata after all changes. A later missing page can leave earlier page permissions changed even though the call fails. | Partial-update behavior is unresolved for VM callers. The resolver trace does not use this API. It must be corrected or qualified before relying on multi-page protection changes. |
| Diagnostic and optional vector hooks | `NativeRuntimeEventSource_LogExceptionThrown` is empty in the shim (`Tools/Phase23/guidexos_link_shim.cpp:488`). Several `GCToEEInterface` diagnostics in `out/recovery4r5r7/runtime-source/src/coreclr/nativeaot/Runtime/gcenv.ee.cpp` are empty or compile-feature dependent. Optional Vxsort paths include no-op fallbacks. | These suppress telemetry or optional feature work. Static call presence does not establish selection. They were not expanded into unrelated feature implementations; the relevant runtime paths remain unqualified. |

The inventory separates security handlers from ordinary PAL/runtime services.
The corrected handlers have compiled and hosted evidence. Thread attachment,
wait/worker behavior, FLS callbacks, VM protection rollback, and target
exception delivery still prevent a complete runtime acceptance.

## Trace ownership and trust boundary

The R1R2 mode stores only scalar fields in `Ring3Process.ResolverTrace`:
owner handle, sequence, frequency-call count, and bound/invalid/overflow flags.
It is a kernel-owned process-object field, not a user-mapped buffer. The mode
adds no syscall, event submission API, user pointer, or shared trace page.
Cleanup clears the state before the process table entry is invalidated. The
historical R2 writable buffer and diagnostic are not compiled in this mode.

The experimental executable descriptor must match the generated full-image
identity and flags. A trap is accepted only for one of five generated addresses
inside the executable image, with an allowed event code and expected register
shape. The state machine accepts a fixed 14-event order: four site traps, two
kernel-observed `MonotonicFrequency` calls, and eight further site traps. A
wrong owner, identity, address, order, result register, or unsupported service
invalidates the trace. The sequence is bounded and an event after the bound
sets overflow and invalid state.

Evidence classes:

- **Kernel observed:** current process handle and descriptor identity; an
  `int3` trap at a specific address with supplied registers; actual dispatch of
  existing PAL operation `0x51`; its kernel return value `1,000,000,000`; and
  process dispatch, exit request, and cleanup state.
- **Runtime originated:** none is independently authenticated by this design.
  A trap at a compiled resolver site is an observed machine event, but does
  not attest the control-flow path that reached it.
- **Workload asserted:** bootstrap/result fields, any reported result, and the
  user-selected exit code. A kernel-observed exit with code zero proves only
  that the process requested that code.
- **Untrusted as origin claims:** site codes and register values that the
  process can supply, and printed resolver/event markers. Kernel storage
  protects the recorded observation after dispatch; it does not make the
  event's claimed cause trustworthy.

The observed PAL operation is `MonotonicFrequency`, not `PalGetProcAddress`.
It proves that the bound process invoked the existing frequency service and
received its fixed result. It does not establish a lookup name or module,
`PalGetProcAddress` validation, lookup return, or causal return to the resolver.
No syscall IDs or PAL ABI arguments were changed.

Most importantly, user code can jump directly to an allowlisted `int3` site
and set the expected registers. It can also issue the frequency service itself.
The kernel then observes the same addresses, register values, and operation
sequence. The synthetic contract explicitly demonstrates that a complete
sequence remains unqualified. `CanQualify` returns false and the diagnostic
always emits `RESOLVER_EVIDENCE_QUALIFIED=0`. The current architecture therefore
does not satisfy independent resolver-origin attestation. A kernel-controlled
instruction monitor or equivalent isolated execution boundary is required to
distinguish the resolver's actual control flow from direct jumps and calls.

## Negative tests and offline verification

The state-machine test uses simulated sequences; its passing result is not
evidence that a guest ran. The final test project passed **35/35 checks**:

- rejected an unallowlisted resolver-entry site and invalid result register;
- rejected PAL returns with an unexpected service or result;
- rejected wrong process, executable/runtime identity, duplicate and
  out-of-order events, missing PAL and resolver events, unsupported service,
  overflow, stale state, and invalid lifecycle completion;
- confirmed exit zero cannot qualify, the historical diagnostic is not
  selected, and no same-site sequence can qualify;
- checked trace state contains no public array/pointer event buffer.

The **11/11** static trace-boundary checks confirmed kernel-owned storage,
process/image binding, cleanup clearing, the existing `0x51` PAL boundary, no
old writable buffer in the R1R2 mode, explicit user mapping behavior, and
experimental-mode isolation. This is a source/binary-boundary check, not a
dynamic attempt to write kernel memory from a guest.

Other final offline results:

- Corrected compiled shim and genuine GS object hosted harness: **7/7** cases.
- Extracted compiled GC `DebugBreak` body with hosted PAL replacement: **2/2**.
- Compiled experimental identity predicate: **36/36**; production predicate:
  **37/37**.
- Mutated ESP members (loader, kernel, ramdisk, resolver config): **4/4
  rejected**; restored package passed verification.
- Existing Phase 26 Python regression suite: **15/15 passed**.
- Compiled runtime verification: cookie, range fail, GS handler, GC fatal and
  debug-break non-return, context selectors, and imports absent all passed.
- Experimental/production kernel isolation: passed; experimental and
  production-policy kernel PE hashes differ, experimental observer symbols
  are absent from production, and the qualified marker is zero.
- `git diff --check`: passed.

Commands used for the focused checks:

```text
dotnet run --project Tools/Recovery4R5R7R1R2/TraceContractTests/TraceContractTests.csproj -c Release
python -B -m unittest discover -s Tests/Phase26 -p test_*.py
python -B Tools/Recovery4R5R7R1R2/test_handlers.py
python -B Tools/Recovery4R5R7R1R2/test_compiled_debugbreak.py
python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py
python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py --production
python -B Tools/Recovery4R5R7R1R2/test_package_mutations.py
python -B Tools/Recovery4R5R7R1R2/verify_trace_boundary.py
python -B Tools/Recovery4R5R7R1R2/verify_compiled_runtime.py
python -B Tools/Recovery4R5R7R1R2/verify_kernel.py
git diff --check
```

Hosted results establish Windows-host behavior for the compiled native
functions. Static binary checks establish emitted code and package structure.
Neither establishes target scheduling, page isolation, PAL/runtime startup,
exception delivery, genuine resolver execution, or guest termination.

## Rebuilt experimental artifacts

The candidate was rebuilt under `out/recovery4r5r7r1r2/`. The private runtime
pack starts from the corrected R1R1 protected shim, SHA-256
`AB5CD5E301732BC8AE67271174C7F7EB8F1F11E6A65A5BC1049CDC1DF62230B1`, and
retained GUIDEXOS GC source SHA-256
`7156A75D08C166E552309EA389D1BD779837BE1D2A9114C8A1B50EF994D7E5B0`. The
recorded compiler was MSVC `14.52.37025` with Windows SDK `10.0.26100.0`.
The transformed pack hash is recorded as proposed/unapproved build evidence;
these local inputs and toolchain were not independently authenticated.

| Artifact | SHA-256 |
| --- | --- |
| Experimental resolver EXE | `5CBD136FAD4639DACA482B5F1A9DC6E5EDD40CD5863F3FB66B695034B352403D` |
| Experimental resolver GXMI | `6506E865DFA363099B26994C4794C08E4DA07732142E8363216ACD8F91224CF9` |
| Experimental kernel PE | `1233D43FB3A6BC42C514F3861C053EF360B2502635EC909E9E27502BBEC7B78E` |
| Production-policy comparison kernel PE | `B8FB20D7FF0FA392EA62F1C8605BC838A64479052102CB8804CDFAEBAEB323B9` |
| Kernel ELF | `747B341502C84E2C3653A423FF1D0214C79658560E95073C3E33B0431DBCD3CB` |
| RDSK v1 ramdisk | `D40A76E99F35DFC1FE0314CAC789F74A5B445BA8BC4E06A5AFE66764F5A188C9` |
| ESP tree | `739D2AD8A756817CCCF9A6DFA3837BA5CA6572827D05B14F19140AAABFBB3716` |

The ELF has eight load segments and entry `0x1004620c`. The staged RDSK has
595 inventoried files, and the managed-artifact audit has 41 rows. The package
record is `unapproved`; its member hashes, image identity, and mutations agree
with the candidate. Existing managed-proof images and accepted production
identity records were not replaced. The production-policy comparison contains
no R1R2 observer symbols. These results show local consistency, not independent
authority or production qualification.

## Remaining gates and next action

This candidate is **not ready for experimental admission approval**. It is
ready for owner review as a bounded partial implementation and blocker report.
The smallest trust-boundary correction is an independently reviewed
kernel-controlled execution boundary that can attest actual resolver entry,
the real `PalGetProcAddress` call/return, and result handling while preventing
same-site direct-jump substitution. In parallel, the remaining PAL thread,
wait, FLS, VM-protection, and exception/unwind contracts must be tied to actual
target call paths and implemented or explicitly rejected with compatible
failure behavior.

After those corrections, independently reproduce the source-to-artifact chain,
rebuild affected identities and dependent images, and repeat the offline
negative/package checks. Any QEMU/QAC or hardware run requires its separate
authorization. No production approval, signing permission, or QAC authorization
is implied here.
