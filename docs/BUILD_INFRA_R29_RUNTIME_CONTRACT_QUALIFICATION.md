# BUILD_INFRA R29 — genuine COFF preparation and dependency qualification

**Outcome C — R29_RUNTIME_CONTRACT_BLOCKED.** The source-matched native pack targets, private ILC, runtime package, real-manager preparation tests and hosted consumers build successfully. Ordinary linking still fails on `RhRegisterOSModule`. Safe production registration requires contracts that the current bootstrap, PAL and code-manager consumers do not supply. No registration export or unwind import replacement was added. No target PE or boot-qualified candidate exists.

## Baseline, scope and preservation

The supplied directory is the independent MODERN_INPUT repository at `f41a59f3ee3f84d361cd25910398579ab91463d7`; it does not contain the R28 object. The BUILD_INFRA repository and R28 worktree were located and verified. R28 is `6fd111d52b601d2deb6050f133b5a34f4e018b11`, branch `codex/build-infra-r28`, clean. The full [R28 report](BUILD_INFRA_R28_REGISTRATION_AND_UNWIND.md), link responses, logs, identities, package manifest and test evidence were inspected. All **67 original files** in the two R28 evidence inventories were rehashed successfully; see [verification](evidence/R29/audit-final/r28-evidence-verification.json).

Before implementation, branch `codex/build-infra-r29` and worktree `C:/Users/guideX/.codex/worktrees/build-infra-r29/guideXOSUEFI_BUILD_INFRA_R29` were created from the verified R28 commit. Runtime work uses a new independent clone, `D:/dev/BUILD_INFRA_R29_runtime`, pinned to `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. Its **62 overlay files** were verified against the combined R28 staging, ownership and refreshed-header records before copying, and verified again after building. No retained runtime source was edited.

The [preservation comparison](evidence/R29/preservation-comparison.json) covers **25 retained checkouts**, including every registered worktree in BUILD_INFRA, MODERN_INPUT and APP_MODEL, mainline, and the original/R27/R28 runtime clones. HEAD, branch, status and hashes of modified/untracked files agree before and after qualification. The original runtime retains its **53 status entries**, status SHA-256 `536F12AB7BC60196633F468C03235AA59E6B873B334E1F07234B6B53AE9D0537`, matching R28. Existing overlays, ignored outputs, artifacts and untracked files were retained. Only R29-created Python bytecode was removed. The change is committed locally; no push or merge is part of R29.

## Separate symbol findings

| Finding | Exact owner and ABI | Dependency and conclusion |
| --- | --- | --- |
| `RhRegisterOSModule` | Rebuilt `bootstrapper.obj`, undefined COFF external `033`; C linkage, Microsoft x64, returns `bool` | `wmain` incorporates `InitializeRuntime`: `RhInitialize` → module lookup → registration → `InitializeModules`. No definition exists in the ordinary packaged inputs. |
| `__imp_RtlVirtualUnwind` | Target-compiled `CoffNativeCodeManager.obj`, undefined import-pointer external `1E1` | Three real AMD64 manager methods call through it. It is absent from all current ordinary inputs because the manager is excluded from the GUIDEXOS CMake source list. It is also used by hosted Windows reference tests. |

The pinned registration definition is at `windows/CoffNativeCodeManager.cpp:1179`; the GUIDEXOS CMake branch does not include that file. There is therefore **no archive member providing registration** in the ordinary runtime. R28's diagnostic explicitly removes this definition and appends preparation/walk probes. R29 reproduced that diagnostic without treating its object as a production provider. [Symbol provenance](evidence/R29/audit-final/symbol-provenance.json), [source contracts](evidence/R29/audit-final/runtime-contracts.json) and [library search](evidence/R29/audit-final/verbose-ordinary.log) record the distinction.

The exact bootstrap arguments are module base, managed start, `uint32_t` managed byte count, unboxing start, `uint32_t` unboxing byte count, callback-table pointer and `uint32_t` callback count. At the x64 callee entry these occupy RCX, RDX, R8D, R9, then stack slots +0x28, +0x30 and +0x38. The pinned non-ObjC bootstrap supplies **14 slots, eight populated**: 0, 1, 3 and 5–9. Registration failure returns -1 from initialization before module initialization. This ABI does not convey a mapped-image length, callback-span ownership, a mapping lease or thread-stack context.

[Disassembly](evidence/R29/audit-final/unwind-callers.json) identifies these actual target-macro calls, rather than inferring them from hosted source:

| Method | Indirect call offset | Required semantics and downstream consumer |
| --- | --- | --- |
| `GetConservativeUpperBoundForOutgoingArgs` | `0x14E` | Recover caller SP and subtract eight for the outgoing-argument bound. `StackFrameIterator.cpp:1862` consumes an address without a status channel. An invented bound could produce an invalid conservative scan. |
| `GetReturnAddressHijackInfo` | `0x12B` | Recover the writable return-address slot and decode return kind. `thread.cpp:792` uses this for hijacking. A fabricated slot could corrupt the stack. |
| `UnwindStackFrame` | `0x28C` | Advance SP/IP, preserved-register **locations**, XMM6–15 and applicable SSP state. `StackFrameIterator.cpp:1565` requires success or fail-fast. Retaining register values without their writable save locations is insufficient for root updates. |

`RtlVirtualUnwind` uses the Microsoft x64 eight-argument Windows contract: handler type, image base, control PC, function entry, mutable CONTEXT, handler-data output, establisher-frame output and optional nonvolatile-context-pointer output. Its return is a language-handler pointer, not an operation status. **All three pinned AMD64 call sites pass handler type zero and ignore that return**; none requests language-handler invocation. The frame-walk call supplies context pointers; the other two pass null. This narrows the required operation but does not supply bounded stack access or a failure channel for the outgoing-argument bound.

Thus `__imp_RtlVirtualUnwind` is absent from the **current** production link graph, but is **not merely a hosted-test dependency that can be ignored when adding the genuine manager**. Including the unchanged manager would introduce it into production. R29 leaves the Windows implementation in hosted reference executables and adds no no-op, imported-pointer alias, forced link or failure-discarding adapter.

## Why production registration remains blocked

1. **Readable mapping and lifetime:** `PalGetModuleHandleFromPointer` returns `__ImageBase` without checking the pointer; `PalGetModuleBounds` reports identical low/high pointers. Reading `SizeOfImage` from the PE cannot independently establish that those bytes are mapped. `loader_image_contract.h` is explicitly an R21 research ABI, unconnected to BootInfo or a production PE loader. Neither it nor a protected allocation/mapping lease reaches the bootstrap registration call. Section flags in a PE are not proof of the installed page permissions.
2. **Walked-thread context:** the actual 304-byte AMD64 `REGDISPLAY` contains register locations, SP/IP/SSP and XMM state, but no attested readable stack span or ownership lease. The bounded adapter requires these inputs, including valid non-null register locations. Looking up the executing thread's stack cannot establish another walked thread's accessible memory lifetime.
3. **Consumer failures:** the real COFF manager still invokes the Windows unwinder and returns success after committing its results. `IsUnwindable` unconditionally returns true. Its GC decoder is pointer based; R27 validation bounds descriptor prefixes and slot tables, **not the complete live map**. GC enumeration returns `void`; EH enumeration returns `bool`, which does not distinguish malformed metadata from end of enumeration. The bounded helpers' explicit failures are not connected through these production consumers.
4. **Legacy publication:** simply enabling upstream `RhRegisterOSModule` is unsafe and ineffective here. It invokes `RegisterCodeManager` before fallible unboxing registration. GUIDEXOS deliberately fail-fasts the separate manager publication and rejects separate unboxing registration. Re-enabling the Windows sequence would bypass the combined ownership transaction and could leave stale publication on a later failure.

These are missing inputs and consumer contracts, not unresolved names with interchangeable fixes. GC suspension, relocation, exception propagation and finalization receive no new target enablement. Registration remains unavailable at link time. R29 does not convert missing contracts into successful startup.

## Implementation and qualification

[coff_preparation_r29.h](../Tools/Phase23/coff_preparation_r29.h) implements a status-bearing **qualification factory**, without an exported provider. It validates the PE/range/callback description, allocates owned callback storage and the genuine `CoffNativeCodeManager`, validates function records plus EH roots and GC descriptors, and completes the final fallible preparation before returning a candidate. Every failed preparation destroys temporary ownership. Allocation/final-preparation policies allow deterministic failure injection at the real sites.

The existing R28 registry publishes that complete candidate with one release compare/exchange; readers acquire the same immutable record containing both managed and unboxing ranges. A losing publisher retains ownership. The registry owns the manager and copied callback table; the caller must retain the immutable image. Shutdown requires all readers to stop and join before detach/destruction. R29 tests this model with real manager readers and competing publishers. It does **not** claim that hosted thread joins implement target scheduler quiescence.

[run_source_consumers_r29.py](../Tools/Phase23/run_source_consumers_r29.py) compiles the hash-pinned manager implementation and the existing authentic consumer harness in **one translation unit with the actual target headers**. It removes the harness's copied class/ABI declarations and excludes the upstream registration definition. The inherited build command retains `TARGET_GUIDEXOS`, `TARGET_AMD64`, runtime feature flags and Release defines. “Debug” and “Release” output directories select `/Od /Zi` and `/O2` for this hosted harness; they are not two rebuilt runtime configurations. Hosted `ntdll.lib` supplies Windows unwind reference behavior. The hosted fixture is mapped as data, callback addresses are synthetic addresses in its declared code section, and neither managed code nor callbacks are invoked.

| Qualification | Observed result |
| --- | --- |
| Real-manager preparation, both optimization settings | **24 failed preparations per run**: state allocation, manager allocation, final preparation, empty/overflow/overlapping ranges, invalid callback range/count, invalid unwind, empty function entry, corrupt GC descriptors and corrupt EH RVA; each repeated against empty and already-published registries. Published manager and unboxing lookup remain unchanged. |
| Ownership and concurrency | Valid preparation/publication, owned callback copy, duplicate rejection, live genuine-manager reader, shutdown after reader join, and two simultaneous publishers pass. **14 managers constructed and 14 destroyed** per run. |
| Authentic source-built target-macro consumers | Five named methods identified; GC root counts **7, 6 and 1** at selected safepoints; six writable root slots updated; Inner → Outer unwind/root walk; one typed EH clause and associated catch funclet; writable R13 save location recovered. Callback failure, invalid-root and failed-prior-unwind guards pass in the hosted wrapper. |
| R28 authentic bounded unwind | Per optimization setting: **5,255 comparisons**, 1,163 terminal epilogues, 7,771 saved locations, 145 handler-data comparisons; zero mismatches. Explicit unsupported-case rejection and failure atomicity pass. |
| Bounded unwind suite | **69 tests**, including 20 Windows reference cases, pass. The bounded-only executable also passes without Windows reference linkage. |
| R23–R27 regressions | R23 58 and R24 13 per configuration; R25 56 per configuration; EH 1,284 method comparisons per configuration; R26 negative envelope probe; R27 bounded bits, transaction, PE and hosted consumer suites all pass. |
| Managed/build prerequisites | Managed artifacts **45**, Phase 19 **7**, Phase 22 **2** pass. PowerShell parsing: **40 files, zero errors**. `git diff --check` passes. |

The [final source-consumer results](evidence/R29/source-consumers-qualified/results.json), [Debug log](evidence/R29/source-consumers-qualified/run-Debug.log), [Release log](evidence/R29/source-consumers-qualified/run-Release.log), [regression results](evidence/R29/regressions/results.json), [authentic comparisons](evidence/R29/authentic/run-Release.log) and [bounded suite](evidence/R29/bounded-unwind.log) distinguish hosted execution from target compilation. The root writes are relocation-shaped tests, not moving GC. EH decoding is not exception propagation. Full native callback semantics, target GC enumeration and the target thread/loader synchronization remain unqualified.

## Rebuild, package and links

The broad native build exits **2**, with failures in Vxsort `DetermineSupportedISA` and watchdog `sys/wait.h`. The focused `Runtime.WorkstationGC`, bootstrapper, Vxsort-disabled, standalone-GC-disabled and zlib targets then exit **0**. The private ILC build exits **0**. No complete managed framework rebuild is claimed. The first host-tools selection was rejected before building because it lacked `jitinterface_x64.dll`; the successful build uses the retained hash-matched R28 host tools.

Compiler/linker hashes match R27. The native compiler reports MSVC **19.52.37032.0**, tool-directory version **14.52.37025**; Windows SDK is **10.0.26100.0**. PowerShell's actual ILC invoker is `C:/Program Files/dotnet/dotnet.exe`, SDK **11.0.101**, selected by the pinned `global.json` major-roll-forward policy. [Toolchain evidence](evidence/R29/audit-final/toolchain.log) and [hashes](evidence/R29/audit-final/toolchain-hashes.json) record the executable, MSBuild, Roslyn, compiler/linker, Windows headers and reference libraries. An initial post-build audit invoked the runtime's `dotnet.cmd --info` and installed the pinned 9.0 RC SDK **only in the isolated clone**; that SDK was not the private ILC build's SDK. Its separate audit log is retained.

The R18 template archive is checked by SHA-256 before repacking. Its native asset set and retained managed inputs are verified, all seven native assets are replaced from recorded inputs, package CRC is tested, and extracted native assets are rehashed. Final links consume those extracted assets. The pack helper gains an explicit template-hash guard and selectable manifest filename; the link helper gains a manifest-name option, preserving R28 defaults.

| Link input/variant | Linker exit | Exact unresolved symbols |
| --- | --- | --- |
| Rebuilt source assets, fixed and relocatable | 1120 each | `RhRegisterOSModule` |
| Rebuilt package assets, fixed and relocatable | 1120 each | `RhRegisterOSModule` |
| Package assets + target-compiled diagnostic COFF object, fixed and relocatable | 1120 each | `RhRegisterOSModule`, `__imp_RtlVirtualUnwind` |

All ILC invocations producing these links exit 0. The trace helper itself returns 0 after recording a failed linker; the audit asserts the real exit codes and exact symbol sets. No `/FORCE:UNRESOLVED`, `/ALTERNATENAME` or fabricated provider is used. See [ordinary](evidence/R29/pack-link-ordinary/link-results.json), [diagnostic](evidence/R29/pack-link-coff/link-results.json), their response files and logs, and [audit commands](evidence/R29/audit-final/commands.json).

No target image exists, so PE machine/section/import/relocation/TLS/exception-directory and NativeAOT-range **qualification of a resulting target PE was not possible**. The proof object remains byte-identical to R27/R28. A new symbol audit confirms its **39 lazy method fixups and four module fixups** exactly match R27. Ten method names still lack shim mappings; the other mappings/module resolutions lack target semantic qualification. [Special-symbol evidence](evidence/R29/audit-final/coff-special-symbols.json) also records `_tls_index` requirements and the existing shim's statically defined import pointers. These COFF definitions are not proof of supported PE imports or target TLS initialization. No candidate is declared eligible for execution. No QEMU, QAC or hardware test was run.

## Hashes and reproducibility

| Artifact | SHA-256 |
| --- | --- |
| Verified 62-file runtime overlay record | `307BCB95409734D7761B50FB81217CF167B31E42D1590739DEDE42D99B28CA89` |
| Rebuilt `Runtime.WorkstationGC.lib` | `376597D89BBBD229F425E77AD00D56D64A875C43B57E2AC9C6A11E4DB1B958DB` |
| Rebuilt bootstrap object | `510E238B999A9E554E74CDC020E6619E15DA25A9C4496AF991C3F4D6B8B3DC92` |
| Private `ilc.exe` | `6440FFC241AD0ABFBB5855616F779DBB081911D3F44CB59FBA972A96978BB740` |
| Private `ilc.dll` | `EC2857B9351525051FF1E576D64DFCB2C5AF5FDB41FB9E641C44811B711A648A` |
| Retained host `jitinterface_x64.dll` | `439A6189D1A20E6834319683ABD5442280F6A64BABFC3DD7A6B1CCFBDB904387` |
| Runtime package | `80E324FE34584E96CED8F72A5FD3A783378D824F14D3A0BC6453A85D44EBD655` |
| Package manifest `pack-r29.json` | `32A30D95A25146C8A8BCEA1400AE04FBC64636E03C73885D14BF8E0E9A8E2FD8` |
| Target COFF diagnostic object | `A46B8B4F2B117E11B1D227550A826B419195A7D9BECD364B791BFB2AB3C116B7` |
| Recompiled target proof object | `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E` |

The [package manifest](evidence/R29/runtime-pack/pack-r29.json) hashes every package entry. [Build identities](evidence/R29/build-identities.json) verify native/managed/ILC inputs; [artifact hashes](evidence/R29/artifact-hashes.json) include generated binaries; the [evidence inventory](evidence/R29/inventory.json) records original and normalized-copy hashes. Table hashes refer to original build files; normalized evidence copies have their own inventory hashes. Commands and outcomes are in [qualification-commands.txt](evidence/R29/qualification-commands.txt). Native/pack and hosted compilation batches, linker responses and full build/test logs are included. Large raw symbol/disassembly dumps and binaries remain in ignored `out/r29`; their hashes and extracted findings are committed. Nothing is reconstructed or represented as a successful target build.

## Recommended R30

Establish the minimum production contracts before attempting export integration: connect loader-owned readable/executable image and callback spans with immutable lifetime; carry the walked `Thread`'s stack/register-location lease into all manager consumers; give outgoing-argument bounds and GC/EH decoding explicit failure propagation. Then connect the existing bounded unwind adapter at the three audited call sites, preserving writable saved-register locations and failure atomicity. Reuse the real-manager preparation/failure-injection harness to qualify the combined publication path before enabling `RhRegisterOSModule`. The next ordinary link must still expose unsupported lazy imports and TLS requirements as qualification blockers; target execution requires a structurally and semantically qualified PE plus resource authorization.
