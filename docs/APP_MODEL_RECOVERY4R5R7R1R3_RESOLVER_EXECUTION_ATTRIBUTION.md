# RECOVERY4R5R7R1R3 — Resolver Execution Attribution

**Outcome C — `RECOVERY4R5R7R1R3_ATTRIBUTION_ARCHITECTURE_BLOCKED`**

`RESOLVER_EVIDENCE_QUALIFIED=0` remains the only supported result. The current
kernel can protect recorded observations from later user writes, but cannot
authenticate that the Phase 26 V2 resolver caused them. This checkout has no
nonforgeable resolver boundary against arbitrary code in the same process.

## Checkout and retained state

- Checkout: `D:\dev\guideXOSUEFI_APP_MODEL`
- Branch: `APP_MODEL`
- Starting HEAD: `c5c126e12030b2183605b2c2d2ade2672cf6c4c5`
- Ending implementation and test HEAD before this report commit:
  `53c941553c28081ef38891cd929154c167bff3df`
- The report is a documentation-only child commit of that implementation
  commit. The final report commit hash is recorded in the completion summary.
- No kernel, runtime, resolver image, admission policy, or retained package was
  changed or rebuilt. The R1R2 package remains proposed and unapproved.
- No QEMU, QAC, hardware execution, signing, production approval, or push.

The initial modified Phase 35 bytecode and all pre-existing untracked bytecode
and build outputs remain present. The additional test build and compiled-path
disassembly were placed under `out/recovery4r5r7r1r3/`. No cleanup was run.

## Execution-attribution contract

The requested proof needs to establish, separately:

1. The kernel admitted the exact test executable and expected runtime image.
2. The processor entered the genuine V2 resolver implementation.
3. That resolver performed the requested lookup and invoked the real PAL.
4. The PAL returned the observed value and the resolver handled that value.
5. The workload independently checked the result and the process ended with the
   expected status.

The R1R2 implementation establishes only part of this list:

| Evidence class | What the current implementation establishes | What remains unproved |
| --- | --- | --- |
| Artifact identity | The admitted EXE digest, GXMI digest, and flags match the experimental identity. The resolver/CoreLib code is part of that executable image. | Independent source-to-binary provenance remains unapproved. A digest does not identify the control-flow path that ran. |
| Control-flow observation | The kernel receives a ring-3 breakpoint at one of five allowlisted executable addresses and stores bounded state in the kernel-owned `Ring3Process`. | The process controls its registers and can jump directly to those addresses. No call-chain provenance is captured. The trace binds a process handle, not a user thread identity. |
| PAL observation | The kernel sees operation `0x51` (`MonotonicFrequency`) and returns `1,000,000,000`. | The resolver lookup `PalGetProcAddress` is an in-image call; it does not cross this kernel ABI. The kernel does not observe its name, module, return value, or resolver result handling. |
| Functional result | The workload contains checks for the expected resolver outcomes. The kernel observes terminal state and the requested exit code. | Workload state and exit status originate in the same user address space. No target run has independently demonstrated those checks. |
| Adversarial attribution | The kernel-owned trace cannot be overwritten through a user event-buffer pointer. | Arbitrary code in the admitted process can generate equivalent traps and PAL operations. Same-address-space callers are indistinguishable under this design. |

The threat model assumes a trusted kernel and asks whether an adversary with
arbitrary CPL3 execution in the admitted process can fabricate resolver
evidence. It can. Such code can set registers, branch to executable addresses,
invoke `int 0x80`, call in-image functions, and request an exit status. The
current architecture has no protected CoreLib compartment, kernel-enforced
resolver call token, or authenticated shadow call stack that separates the
resolver from the workload. Hash identity and protected event storage do not
close that gap.

## Exact spoofing path and negative cases

`ResolverSites.TryTrap` receives vector 3 from ring 3, computes the reported
site as `RIP - 1`, checks it against the generated five-address table, reads
the event code from saved `RCX`, and checks selected saved `R14` values. The
recognized breakpoint is resumed. These checks constrain the shape and order
of observations, not the branch that reached the breakpoint. User code can
place the expected code and value in its own registers and jump to the same
address.

The state machine also receives frequency events from the existing PAL
operation `0x51`. Any code in the bound process can issue that operation. Its
event is not coupled to the in-image `PalGetProcAddress` call. The expected
14-event sequence can therefore be reproduced without a resolver lookup.

| Negative case | Offline finding | Qualification result |
| --- | --- | --- |
| Direct jump to a diagnostic trap site | The compiled site is a five-byte `int3` sequence. The saved instruction address and registers have no caller provenance. The hosted contract accepts a synthetic sequence with these same fields. | `Complete` can be true; `CanQualify` is false. |
| Direct PAL service without entering the resolver | Operation `0x51` is callable through the existing user ABI and the kernel records it without checking a resolver return address. | Same expected sequence can be represented; qualification remains false. |
| Expected sequence without resolver completion | There is no user event buffer or event submission syscall, but direct jumps and direct PAL calls generate the same kernel observations. The pure state-machine test accepts that supplied sequence as complete. | The diagnostic does not qualify it. `RESOLVER_TRACE_SEQUENCE_COMPLETE=1` alone is not acceptance. |
| Misleading return or result | Wrong service/result values and invalid register shapes poison the state. A caller can instead supply the expected `R14` value at the trap site; this value is not authenticated as a PAL return. | Wrong values are rejected by the contract; matching fabricated values remain unqualified. |
| Correct executable identity with resolver-path bypass | Identity binding checks the exact process image but does not enforce a call path within that image. The complete synthetic sequence remains possible with `Identity=true`. | Qualification remains false. |

These are offline demonstrations and source/binary analysis. No workload was
run to execute the spoof cases on a target. The new hosted checks deliberately
record that a spoof can complete the observational state machine while never
passing the qualification gate.

## Mechanism decision

| Candidate | Feasibility in the current kernel/runtime | Decision |
| --- | --- | --- |
| Kernel-controlled instruction observation | The existing IDT has a narrow vector-3 path for these sites. It sees an address and registers, which a same-process caller controls. No resolver call-chain observation is present. There is no qualified debug-register/single-step service; other user exceptions are handled as process faults rather than delivered through a general runtime exception dispatcher. | Cannot authenticate resolver causality. A captured instruction address is insufficient. |
| Verified runtime entry/exit observation | The compiled V2 image directly calls `PalGetProcAddress`, but current markers are user-triggerable breakpoints. The PAL call and return are not a kernel boundary, and the user process can issue the frequency service itself. | No nonforgeable entry, operation, return, or completion token exists. More user markers would not fix the boundary. |
| Stronger runtime isolation | The resolver and workload share one user process and address space. The loader/runtime has no protected subdomain for CoreLib code or isolated PAL call capability. | Not available without a new isolation architecture, which is outside this bounded change. |
| Limited functional qualification | Exact binary identity, compiled call-path inspection, and workload checks can support a controlled functional test after authentic target execution and independent result checking. They cannot resist arbitrary code in the same process. | This lower assurance level is documented for owner review only. It is not adopted and does not set the qualification flag. |

**Selected result:** architecture blocked. No new tracing protocol or marker
was added. The smallest legitimate prerequisite for adversarial attribution is
a kernel-enforced boundary that gives the resolver nonforgeable entry and
completion state and binds the actual PAL lookup and result to that state.
That requires resolver/workload isolation or an equivalent enforced control
flow capability; the present process model supplies neither. If an observation
design depends on debug stepping, a reviewed debug-exception dispatcher and
safe target exception delivery are prerequisites as well.

## Runtime prerequisite classification

No unresolved hook is declared safe based on a hosted test or the intended
single-thread workload. There was no target execution to prove its call path.

| Hook | Classification for the bounded resolver test | Current behavior and evidence |
| --- | --- | --- |
| Thread attach/detach | Required for ordinary startup if the static `ThreadStore::AttachCurrentThread` call sites are reached; reachability and contract compliance remain unresolved. | Two static attach call sites exist. `PalAttachThread` is empty and `PalDetachThread` returns success. The Windows PAL has thread/FLS bookkeeping that this shim does not reproduce. |
| Wait and worker services | Unresolved; potential ordinary runtime/GC and failure-path dependency. No proof supports classifying them as unreachable. | The test intends one synchronous lifetime, but event/worker constructors return sentinels, waits and synchronization are stubs, `PalSleep` is empty, and several GC waits fail fast. A target call path has not been observed. |
| FLS cleanup | Required for termination/failure safety if callbacks are registered; unresolved. | FLS values reside in user-writable process storage. `FlsCleanup` reports success without invoking registered callbacks, and process cleanup frees the page. |
| VM protection rollback | Required for failure-path safety of multi-page protection changes; not part of the attribution state machine. | `TryVmProtect` changes permissions page by page and does not roll back earlier pages if a later page fails. No correction was made because this mechanism is not selected. |
| Target exception delivery | Required for any future debug-step observer or runtime exception/unwind path; unresolved. | The current exact-site breakpoint path can resume recognized vector-3 traps. Other user faults route to process fault handling/termination; a general NativeAOT exception dispatcher and target unwind were not demonstrated. |

No runtime hook was changed. The current one-thread test plan does not establish
that attach, FLS, worker, wait, VM rollback, or exception paths are absent.

## Offline evidence and exact commands

Commands run for this decision:

```text
dotnet run --project Tools/Recovery4R5R7R1R2/TraceContractTests/TraceContractTests.csproj -c Release --artifacts-path out/recovery4r5r7r1r3/trace-tests
python -B -m unittest discover -s Tests/Phase26 -p test_*.py
python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py
python -B Tools/Recovery4R5R7R1R2/test_compiled_identity.py --production
python -B Tools/Phase26/verify_phase26_resolver_v2_binary.py --image out/recovery4r5r7r1r2/final-image-2/guideXOS.ExperimentalResolver.exe --map out/recovery4r5r7r1r2/workload-2/guidexos.map --objdump C:\mingw64\bin\objdump.exe --output-dir out/recovery4r5r7r1r3/phase26-compiled-path
python -B Tools/Recovery4R5R7R1R2/verify_trace_boundary.py
python -B Tools/Recovery4R5R7R1R2/verify_compiled_runtime.py
python -B Tools/Recovery4R5R7R1R2/verify_kernel.py
python -B Tools/Recovery4R5R6/qualify_package.py out/recovery4r5r7r1r2/package-2/ESP Tools/Recovery4R5R7R1R2/admission.json out/recovery4r5r7r1r2/package-2/package-evidence.json
git diff --check
```

Results:

- Attribution contract and spoof cases: **46/46 checks passed**. These are
  hosted state-machine tests, not a target execution.
- Phase 26 resolver regressions: **15/15 passed**.
- Compiled identity predicates: **36/36 experimental** and **37/37
  production-policy** cases passed.
- Compiled Phase 26 V2 path: direct `FixupMethodCell` to `PalGetProcAddress`
  call verified; two P/Invoke error restore stores found; Windows fallback
  reachability empty; native DLL imports empty.
- Trace storage/boundary: **11/11 checks passed**. Compiled runtime checks
  passed for cookie, range failure, GS handler, GC fatal/debug-break, context
  selectors, and absent import directories.
- Production isolation: experimental and production-policy PE hashes differ;
  observer symbols are absent from the production-policy kernel; the compiled
  experimental marker remains `RESOLVER_EVIDENCE_QUALIFIED=0`.
- Retained R1R2 hosted handler and DebugBreak results: **7/7** and **2/2**.
  Retained package mutation evidence: **4/4** members rejected when changed.
  Those harnesses were not rerun because their runtime/package inputs did not
  change; the recorded mutation result file was checked.
- Final R1R2 package verification passed against its existing evidence record:
  **41** managed audit rows and **595** RDSK entries. This verifies offline
  package consistency only.

### Retained artifact identities

These full hashes were rechecked against the final R1R2 candidate at
`out/recovery4r5r7r1r2/package-2/ESP` and its source image files:

| Artifact | SHA-256 |
| --- | --- |
| Resolver EXE | `5CBD136FAD4639DACA482B5F1A9DC6E5EDD40CD5863F3FB66B695034B352403D` |
| Resolver GXMI | `6506E865DFA363099B26994C4794C08E4DA07732142E8363216ACD8F91224CF9` |
| Experimental kernel PE | `1233D43FB3A6BC42C514F3861C053EF360B2502635EC909E9E27502BBEC7B78E` |
| Production-policy kernel PE | `B8FB20D7FF0FA392EA62F1C8605BC838A64479052102CB8804CDFAEBAEB323B9` |
| Kernel ELF | `747B341502C84E2C3653A423FF1D0214C79658560E95073C3E33B0431DBCD3CB` |
| RDSK v1 | `D40A76E99F35DFC1FE0314CAC789F74A5B445BA8BC4E06A5AFE66764F5A188C9` |
| EFI loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` |
| ESP tree | `739D2AD8A756817CCCF9A6DFA3837BA5CA6572827D05B14F19140AAABFBB3716` |
| Experimental configuration file | `3FD178FD7474A832A389C3677E89CC95E1DC6C54FE7E37522A7A7B541388C5A6` |
| Admission identity file | `7D3DBBCDD953AD5B419265EBEB8B2AC2711B03F8A3EE3D55421B02C6463E3263` |

`out/recovery4r5r7r1r2/package/` is an earlier intermediate package and has
different kernel, RDSK, and resolver hashes. The final candidate is
`package-2`; its member hashes, tree digest, admission record, and package
evidence match the R1R2 report. Both directories were preserved.

## Qualification state, provenance, and stopping rule

| State | Result |
| --- | --- |
| Instrumentation compiled | Yes, in the retained R1R2 experimental image. |
| Kernel observation implemented | Yes, for bounded trap-site and frequency events only. |
| Offline negative tests passed | Yes; spoofed equivalent sequences remain unqualified. |
| Actual target execution demonstrated | No. |
| Adversarial attribution established | No. |
| Experimental admission approved | No. |
| Production resolver approved | No. |

`APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` remains proposed and unapproved. The
historical source-lock discrepancies remain intact, including 14 mismatches,
54 listed versus 53 modified paths, six absent generated paths, and the
previously recorded `ObjectWriter.cs` encoding difference. No source lock,
production identity, or approval record was changed. The experimental and
production configurations remain isolated.

Authentic target execution is **not technically ready for this qualification**:
there is no trustworthy origin attribution, several runtime services are
unresolved, provenance is unapproved, and no guest execution was performed.
The lower-assurance functional option remains an owner decision. The smallest
next engineering action is for the owner to choose whether to require a
protected resolver execution domain or to review a separate, explicitly
non-adversarial functional-test proposal. Neither choice is adopted here.

