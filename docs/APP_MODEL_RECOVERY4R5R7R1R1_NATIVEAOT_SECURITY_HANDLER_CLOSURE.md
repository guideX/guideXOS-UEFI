# RECOVERY4R5R7R1R1 NativeAOT security handlers

**Outcome B â€” `RECOVERY4R5R7R1R1_HANDLER_CORRECTION_PARTIAL`.** The rebuilt
workload uses the MSVC x64 GS implementation, checks cookies and terminates
on range and GC fatal errors. Other folded runtime operations remain
unqualified. Guest exception delivery and process termination have not been
executed. No approval is granted.

## Baseline and preservation

The requested `471d473` resolves to
`471d473b59e566130226ecf99e1d5dbfd28a9f52`. It is an ancestor of the
actual starting HEAD `7fbb77ff02b19310c8ee84657dd24fb755599a59` on `APP_MODEL`.
The checkout already contained R2 work. The implementation commit is
`ed93dfe23cc18d6e4fb87a80b1b681ad8dd17dfa`. The protected-shim build
enables `/GS`. The final commit containing that build and this report is
the ending HEAD.

The pre-existing modified Phase 35 bytecode and untracked bytecode were
preserved and excluded from the commits. Historical source locks, candidates,
and production runtime inputs were left unchanged. The intermediate R1R1
candidate is retained alongside the GS candidate. No branch switch, reset,
clean, merge, rebase, push, signing, QAC reservation, QEMU launch or physical
target test occurred.

## Original contracts and folding

The R7 workload map places `__security_check_cookie` and
`__report_rangecheckfailure` at `0x4010000018b0`, whose bytes are `c2 00 00`.
Identical-code folding also merged many unrelated empty routines there. The
original shim, `Tools/Phase23/guidexos_link_shim.cpp`, initialized the cookie
to zero and returned from both checks. Its variadic `__GSHandlerCheck`
returned without processing the frame. These are user-image runtime symbols.
The kernel has its own NativeAOT build and does not link that shim.

[The call inventory](evidence/recovery4r5r7r1r1/r7-handler-inventory-v4.json)
binds the retained image and map hashes to the COFF input members, originating
functions, relocations and actual PE call destinations. It accounts for all
145 direct calls. The one site at `0x401000045fc7` has two equivalent caller
aliases and is counted once.

| Original destination contract | Sites | Disposition |
|---|---:|---|
| `__security_check_cookie` | 23 | Unsafe no-op. Compare the compiler-supplied cookie with the initialized image cookie and terminate on mismatch. These checks occur on ordinary protected returns. |
| `__report_rangecheckfailure` | 1 | Unsafe no-op. The `FireDynamicEvent` range-failure branch must not return. |
| `GCToEEInterface::HandleFatalError` | 38 | Unsafe no-op. The NativeAOT source invokes `EEPOLICY_HANDLE_FATAL_ERROR`, which expands to an assertion in `gcenv.base.h`. The retail build removes the assertion. These are GC fatal paths. |
| `GCToOSInterface::DebugBreak` | 45 | Unresolved. The GUIDEXOS adapter has an empty body. These are debugger requests, whose required behavior and reachability need review. |
| Other folded functions | 38 | Mixed contracts. The empty iterator destructor is consistent with its implementation. Diagnostic hooks, disabled vector-sort entry points, thread attachment, sleep and context population need the individual reviews recorded in the table. |

[Symbol contracts](evidence/recovery4r5r7r1r1/symbol-contracts-v2.csv) lists
the symbols, original link inputs, counts, dispositions, proposed tests and
uncertainties. The [map excerpts](evidence/recovery4r5r7r1r1/protected/original-map-excerpt.txt)
and [rebuilt comparison](evidence/recovery4r5r7r1r1/protected/rebuilt-site-comparison.json)
retain the underlying attribution. Static call sites establish potential
paths. They do not establish execution by the resolver workload. In particular,
the remaining diagnostic hooks have not all been proven harmless under the
selected feature configuration.

## GS unwind and ABI

All 22 original and rebuilt GS entries have version 1 unwind information and
both exception-handler and unwind-handler flags. The PE exception directory
contains three 32-bit RVAs per `RUNTIME_FUNCTION`. The handler RVA follows the
aligned unwind-code slots. [The recorded headers](evidence/recovery4r5r7r1r1/protected/unwind-records.json)
include the following bytes as an unparsed prefix. The [comparison](evidence/recovery4r5r7r1r1/protected/rebuilt-site-comparison.json)
matches all 22 functions to rebuilt GS records.

The Windows x64 language-handler ABI supplies the exception record in RCX,
establisher frame in RDX, context in R8 and dispatcher context in R9. The
handler returns an exception disposition in EAX. The caller provides the
32-byte home area and maintains 16-byte stack alignment at calls. The original
variadic shim saved argument registers and returned without validating the
cookie or defining the disposition. A plain return cannot implement this ABI.

The rebuilt image links `gshandler.obj` from the installed MSVC 14.52.37025
`libcmt.lib`. Its external references are `__security_check_cookie` and
`__ImageBase`. The object supplies `__GSHandlerCheck` and
`__GSHandlerCheckCommon`. The former passes the establisher frame, dispatcher
context and handler data to the latter, then returns `ExceptionContinueSearch`
after successful validation. The common routine interprets compiler unwind
information and reaches the cookie check. The exact linked instructions are in
[compiled handlers](evidence/recovery4r5r7r1r1/protected/compiled-handlers.json).
The selected handler is the plain GS handler, not the C++ EH variants.

Microsoft documents the [x64 exception-handler ABI](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64?view=msvc-170)
and [/GS behavior](https://learn.microsoft.com/en-us/cpp/build/reference/gs-buffer-security-check?view=msvc-170).
The installed CRT object and generated PE establish the selected implementation.
Its library and object hashes are recorded in the [pack record](evidence/recovery4r5r7r1r1/protected/gs-pack-record.json).
Those measurements do not independently authenticate the compiler or CRT.

## Corrections and target verification

The private experimental shim retains the R2 entry wrapper. It initializes the
image cookie before `wmain` using CPUID-checked RDRAND, rejecting zero and the
MSVC default value. It stops after ten unsuccessful attempts or when the
instruction is unavailable. The check compares RCX with the nonzero cookie and
calls the PAL fail-fast path on mismatch. The range handler uses the same
non-returning path. The fallback loops if the PAL returns. The new shim omits
the former GS stub so the genuine MSVC object resolves the symbol.

The private GC translation unit changes the fatal policy to call
`guidexos_pal_fail_fast(exitCode, nullptr)` and loop if it returns. Its build
uses the retained compiler invocation with `/GS` enabled. The compiler's
security checks and unwind metadata remain present. The private shim is
compiled with `/GS`. Only `ExperimentalEntry` uses `__declspec(safebuffers)`
so it can initialize the cookie before entering protected code. The earlier
intermediate shim used `/GS-` and is retained for comparison. No shared
production shim was changed.

The [compiled evidence](evidence/recovery4r5r7r1r1/protected/compiled-handlers.json)
shows distinct cookie, range, GS and fatal destinations, 23 cookie calls,
one range call, 38 fatal calls and 22 GS records. GS is reached through unwind
metadata. The comparison matches all 145 original calls by originating
function and instruction offset to the rebuilt target. The other folded
operations remain visible in the comparison. The verifier rejects Windows
import and delay-import directories. Normal linking succeeded with the
existing `LNK4210` warning and the ILCompiler `NU1903` advisory.

## Negative tests

| Command | Result |
|---|---|
| `python -B Tools/Recovery4R5R7R1R1Protected/test_handlers.py --existing` | 6/6 hosted checks passed using the actual `/GS`-enabled shim object. Valid, invalid and zero cookies, range failure, initialization and a returning PAL were exercised. The PAL exit is replaced. |
| `python -B Tools/Recovery4R5R7R1R1Protected/test_compiled_fatal.py` | 2/2 passed using the linked fatal instructions and a hosted PAL trampoline. A returning PAL entered the bounded loop. |
| `python -B Tools/Recovery4R5R7R1R1Protected/test_gs_harness.py` | 2/2 passed. Windows dispatch used the exact selected GS object. A valid frame reached the outer handler; a corrupted cookie terminated with `0xC0000409`. The fixture uses the host CRT cookie check. The runner verifies the cookie slot and unwind destination before execution. |
| `python -B Tools/Recovery4R5R7R1R1Protected/verify_handlers.py` | Compiled destinations, cookie instructions, GS common path and import checks passed. |
| `python -B Tools/Recovery4R5R7R1R1Protected/compare_sites.py` | 145/145 calls and 22/22 GS functions matched. |
| `python -B Tools/Recovery4R5R7R1R1Protected/verify_binary.py` | Entry and failure-path checks passed. |
| `python -B Tools/Recovery4R5R7R1R1Protected/test_compiled_identity.py` and the same command with `--production` | 36/36 cases each passed. Production rejected the new experimental digest. These are hosted calls to compiled predicates with synthetic array layout. |
| `python -B Tools/Recovery4R5R7R1R1Protected/verify_kernel.py` | Experimental and production symbol isolation passed. |
| `python -B -m unittest discover -s Tests/Phase26 -p 'test_*.py'` | 15/15 passed. |
| `python -B Tools/Recovery4R5R7R1R1Protected/test_package_mutations.py` | 4/4 modified ESP members rejected in a scratch copy. |
| `python -B Tools/Recovery4R5R7R1R1Protected/unwind_evidence.py` | 22/22 original and 22/22 rebuilt GS records verified. |

The hosted tests exercise the indicated components. They do not establish
target PAL termination, guest exception delivery or full managed execution.

## Package and production isolation

The unapproved candidate is `out/recovery4r5r7r1r1/gs-protected/package-3/ESP`.
The real RDSK builder and package verifier passed with 595 entries and 41/41
managed identity audit rows. The separate production-policy build retained
the historical Phase 26 predicate and excluded experimental diagnostic symbols.
The Phase 26 four-lifetime, exit-42 contract and managed identity enforcement
were unchanged. The new build mode selects the experimental identities only.

| Artifact | SHA-256 |
|---|---|
| Resolver EXE | `4DFD2B772D9D7A3BF55C9CBE9AE9DCEEC037E0CB60825AD4D041AB167F7F508E` |
| GXMI | `AD74AA0E41E1747B0AE05B0AC46D271135F425DCE383DBF88FD367B643B8A336` |
| Kernel PE | `40FF514C4CC94A5F84A062F0ACA74656E4CACBECB00875332355EB3A1BDB3E44` |
| Kernel ELF | `8ACB5A67670E4794BBF5A6530E06D1A6E9D27F2885839CBC458C49DC06596504` |
| Production-policy PE | `3751725A03CBAFE63B3C67C8D6263447678025741462A17986CCAECE4B87E3F5` |
| RDSK | `D3A34070F4FF53166154EC09880E397C37EA023A0F87C6CF866DAD2BAAB97983` |
| ESP tree | `716FEA84F96861EBE6D35994A638FC22312828A27DA46D41F59FA584354F5724` |

See [package evidence](evidence/recovery4r5r7r1r1/protected/package-evidence.json),
[identities](evidence/recovery4r5r7r1r1/protected/identities.json) and
[managed audit](evidence/recovery4r5r7r1r1/protected/managed-audit.csv).
Build logs, full maps, native objects and binaries remain under
`out/recovery4r5r7r1r1/`. The earlier candidate has a distinct kernel hash.

## Remaining boundaries

The R2 kernel observes recognized instruction sites and the frequency service
in kernel-owned state. A workload can still jump to those sites and forge
registers or invoke the service directly. Security handlers do not authenticate
resolver control flow or PAL call and return causality. The diagnostic keeps
`RESOLVER_EVIDENCE_QUALIFIED=0`.

A trusted observer needs kernel-controlled storage, a trusted event origin,
process and executable identity binding, protection against workload
fabrication, real PAL observation, genuine CoreLib resolver execution evidence,
and defined ordering, overflow and failure handling. A privileged execution
monitor or equivalent isolated boundary remains necessary.

| Gate | State |
|---|---|
| NativeAOT handler correctness | Partial. Cookie, range, fatal and GS paths have compiled evidence and bounded hosted tests. Debug break, thread/context operations and other folded hooks remain unresolved. |
| Experimental kernel integrity | Offline package and identity checks passed. Guest isolation and termination remain untested. |
| Authentic resolver instrumentation | Unresolved. Site observations can be forged. |
| Independent source-to-artifact provenance | Unresolved. `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` remains unapproved. Compiler, CRT, loader and transitive inputs require independent verification. |
| Experimental owner admission | Withheld. |
| QAC guest execution | Not authorized. |
| Production Phase 26 V2 | Not approved. |

The historical source-lock discrepancies remain unchanged, including 14
mismatches, 54 listed versus 53 modified paths and six absent generated paths.
No source-lock audit is claimed to pass.

## Next implementation step

Review the remaining folded hooks against the selected runtime features,
starting with `GCToOSInterface::DebugBreak`, `PalAttachThread`, `PalSleep` and
`PopulateControlSegmentRegisters`. Define the missing thread, wait and
exception services and test their failure paths. The kernel needs a reviewed
user exception dispatcher to exercise the linked GS handler in the target.
Then establish the trusted resolver boundary and independently reproduce the
source-to-artifact chain before requesting any owner decision.

## Reproduction

On a fresh workspace with the retained R7/R2 outputs and the recorded Windows
toolchain, run `python -B` on the following scripts in order.
`Tools/Recovery4R5R7R1R1/inventory.py`, `build_fatal_pack.py` and
`build_gs_protected_pack.py` create the attribution and private pack. Then run
`Tools/Recovery4R5R7R1R1Protected/build_workload.py`, followed by
`Tools/Recovery4R5R7R1R1Protected/finish_build.py`. Run the verification commands
above and `Tools/Recovery4R5R7R1R1Protected/capture_evidence.py` with `python -B`.
Build the hosted GS fixture with `Tools/Recovery4R5R7R1R1Protected/build_harness.py`
before running its test. The `test_handlers.py` build step creates its fixture
when run without `--existing`. Build the production-policy comparison with
`Tools/Recovery4R5R7R1R1Protected/build_kernel.py --production`.
Build scripts refuse existing output directories. Reproduction may produce
different hashes and requires fresh identity review. The retained records are
measurements of this build, with no approval authority.
