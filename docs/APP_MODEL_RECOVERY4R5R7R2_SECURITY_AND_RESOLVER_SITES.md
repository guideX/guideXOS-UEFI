# RECOVERY4R5R7R2 security and resolver sites

**Outcome — security hardening partial.** The isolated experimental image has
working compiler failure paths and the kernel can observe bounded, ordered
resolver instruction-site hits. Full resolver execution qualification remains
disabled. Neither this package nor Phase 26 V2 is approved for production.

## Baseline and preservation

The checkout was `D:\dev\guideXOSUEFI_APP_MODEL` on `APP_MODEL`. The starting
HEAD was `8ebcdbc4dfcb5fb6a3c07f1e40c4b2e12643d594`. The requested older
`2d1cc3189c0be948ecaacfb8b015be9bdd736fbf` is an ancestor. The linked-handler
audit commit `471d473b59e566130226ecf99e1d5dbfd28a9f52` was present during this
work and is preserved. The ending HEAD is the local commit containing this
report.

The pre-existing modified and untracked Python bytecode was left in place and
excluded from the commit. Earlier packages, source records and intermediate
builds remain intact. New outputs are under `out/recovery4r5r7r2/` to preserve
the existing R1 evidence. No guest, hardware, QAC, signing, production
approval or push was used.

## Security handlers

The inherited compiler handlers belong to the user-image runtime shim. The
kernel uses a separate toolchain. The private R2 shim and package feed leave
the Phase 23 shim and production feed unchanged.

| Handler | Contract and correction | Remaining limit |
| --- | --- | --- |
| `ExperimentalEntry` and `__security_check_cookie` | The PE entry initializes a nonzero hardware RDRAND cookie before calling `wmain`. Unsupported hardware or repeated failure stops the process. The check compares the supplied value and fails on mismatch or an uninitialized cookie. | Hardware entropy and actual fault delivery remain untested in the guest. |
| `__GSHandlerCheck` | The inherited handler returned without validation. The experimental handler terminates the calling process on invocation. | This is a fail-closed placeholder, not an implementation of Windows unwind semantics. |
| `__report_rangecheckfailure` | The inherited handler returned. The experimental handler terminates the calling process. | Actual fault delivery remains untested. |
| `_purecall` and fail-fast PAL | Forward to the existing current-process fail-fast service. | Scheduler termination and cleanup need guest verification. |

The shim is `Tools/Recovery4R5R7R2/guidexos_experimental_shim.cpp`, with the
compiler handlers near lines 78–107. The linked entry, cookie comparison and
failure paths were inspected in the final PE. Disassembly is retained in the
output directory. Static inspection establishes linked behavior and call
targets, including runtime references, without establishing execution.

Other inherited contracts remain unresolved. The R1 inventory records their
callers and risks. In particular, critical-section and write-buffer functions
at lines 172–178 claim success or do nothing, thread and hijack operations
at lines 240–260 use placeholders, and module bounds, loading and lookup at
lines 265–310 lack a general module-ownership contract. Event and handle
sentinels can report success without performing the operation. These can affect
runtime integrity even if this workload does not intentionally invoke them.
The process-local VM protection path reports an assumed old protection, and
the previously identified partial-update failure in `TryVmProtect` remains
unresolved. FLS cleanup callbacks and the suitability of the PAL random-byte
implementation also remain unqualified. The changes do not establish complete
process isolation or safe general module access. The experimental admission
must remain unapproved.

## Evidence ownership and classification

The historical runtime log is allocated by the kernel as a per-process physical
page and mapped user-writable and non-executable at `0x0000401100010000`.
The workload and resolver share its header and records. The workload can
overwrite records, reset overflow or fabricate ordering. Reading the physical
page from the kernel does not authenticate its contents. It is freed during
image cleanup. Isolation of separate mappings and disposal under adversarial
conditions remain untested.

R2 replaces the five observation calls in the compiled
`FixupMethodCell` with five-byte breakpoint sequences. The image is then
hashed and its descriptor and compiled admission identity regenerated. The
generator verifies the sites are in file-backed, read-only executable sections.
The kernel handles user breakpoints only for the admitted identity and
recognized site and code pairs. It records progress in kernel-owned
per-process state, with a fixed 14-event sequence and a sticky invalid flag.
There is no user-writable accepted-record buffer, allocation or wrapping
counter. An unexpected recognized event invalidates the sequence. Other
breakpoints follow the normal exception path. The existing frequency service
is observed separately in the kernel. The two result sites also check the
saved register against the mapped frequency target or zero, as appropriate.
No new syscall or arbitrary kernel write interface was introduced.

| Evidence | What it establishes |
| --- | --- |
| Admission, dispatch, fault, exit and cleanup state | Kernel observations of the corresponding operations. |
| Recognized breakpoint and frequency service | The identified process reached an exact instruction address with the observed register value or entered the real service. |
| Resolver intent | The sites are located in the compiled resolver, but control can jump directly to them. A process can fabricate register values and invoke the frequency service itself. |
| Workload result assertions | Untrusted claims. The writable historical log cannot establish their truth. |

The kernel therefore always emits `RESOLVER_EVIDENCE_QUALIFIED=0`. A complete
site sequence, a zero exit and successful cleanup cannot authorize acceptance.
The channel protects observed progress from later user modification and rejects
missing, duplicate and out-of-order recognized events. It does not prove
unbroken resolver control flow or PAL call and return causality. A privileged
execution monitor or equivalent isolated execution boundary is still required.
The historical Phase 26 exit code 42 and four-lifetime contract are unchanged.

## Build and package identities

All hashes below are SHA-256. The package is `out/recovery4r5r7r2/package-3/ESP`.

| Artifact | Identity |
| --- | --- |
| Experimental EXE | `B1DCF09950819A2C7D9158E496F147DB97D0DF98376B054B81A959A9487FA98A` |
| GXMI | `0B4E65989F7DFCC9FF6742BA7E4C8BC417BB84522EDD6B01EB4CC90FB7D10D4A` |
| Experimental kernel ELF | `AEA40507418F4684279014E62A04844C9428F3FE28D9508FE9440DE293A520DB` |
| Experimental kernel PE | `13CF827D5BFE276BAFC879F797B776F82CAE5BEB9CAA0A517131D90FFD4C0705` |
| Production-policy Phase 26 kernel PE | `0485FCD19DED6F900E1AA4C7D47944A01146C449467CB711E8C0B8C56BABD4C3` |
| RDSK | `764F29508769CE0B3E04B58D53E242C9C4DF014CB260B307C0034DA2947961EA` |
| Loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` |
| Diagnostic configuration | `B96105E2388E05B4F4EEE09680EA416570A88E10A830499F069A67F6F6C67968` |
| ESP tree | `11CEF5044658EBDFCB7890423596A44433B2FE2548FC27A985A512B61A60A56D` |
| RDSK tree | `B9B3D5CFEEFC5397DC82BEC6991522D5CE2CFAC58294BCF9E1EAB97F9ECF0EEB` |
| Private shim object | `2DA7CC290E06067923B60D6719AE5DA59B68CE21DFAD42DBBF2ADE90C5469FFC` |

NativeAOT produced a GUIDEXOS PE32+ workload with the experimental entry.
The ELF entry is `0x10045f84` with eight load segments. The package audit
verified 595 RDSK entries and 41 of 41 managed descriptor, build, staging and
compiled allowlist agreements. Package evidence and the managed audit CSV
are retained in `package-3`.

## Offline verification

| Check | Result |
| --- | --- |
| Compiled entry and security failure paths | Passed static inspection |
| Compiled experimental and production identity predicates | 36 synthetic cases each passed, including rejection of the new digest by production |
| Compiled isolation | Experimental site symbols and diagnostic marker present only in the experimental build |
| Hosted site contract | 31 synthetic checks passed |
| Phase 26 focused tests | 15 passed |
| Package validation | Passed, including repeated verification |

The hosted checks exercise sequence mutation, ordering, duplicates and empty
input. They do not exercise real interrupt delivery, executable identity
switching, process lifetime, register restoration, attempted user writes to
kernel state, faults, disposal or guest resolver execution. There is no
record buffer to overflow in the site state machine. Fabricated control flow
and result assertions remain unqualified. Wrong diagnostic selection and
historical lifecycle behavior still need guest validation. No actual CoreLib
resolver execution is claimed.

## Independent provenance

The proposed `APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` remains unapproved.
The pinned .NET 9 source, Phase 21–23 authenticated patches and Phase 26 V2
transform need an independently verified chain through the resulting source
inventory and private runtime inputs. The new private shim source, object and
package hashes are recorded in the private runtime manifest. These records
do not establish independent source-to-binary correspondence for the runtime,
workload, kernel, loader or managed proof images. The generated admission
identity, managed identities and package inventories establish consistency
within this build only. The historical 53/54 source audit remains incomplete.
The build reported an ILCompiler 9.0.0 NU1903 advisory and linker warnings,
which remain open for provenance review.

## Next bounded phase

Resolve the remaining runtime contracts and VM protection failure behavior,
then establish an execution observer that validates control flow and binds
PAL entry and return to the resolver. Add adversarial tests for direct jumps,
forged registers, wrong identities, lifetime reuse and cleanup. Independently
reproduce the source and native input closure before requesting owner review.
The current package is suitable for offline inspection only. Experimental
admission is not ready for owner approval.

The build scripts in `Tools/Recovery4R5R7R2` retain existing outputs. To
reproduce, use a fresh output location in a separate checkout and run
`prepare_pack.py`, `build_workload.py` and `finish_build.py` in order.
Build the production-policy comparison with `build_kernel.py --production`.
The scripts use the installed Windows toolchain and prior retained R7
inputs. Run `verify_binary.py`, `verify_kernel.py` and
`test_compiled_identity.py` with and without `--production` for the latter.
