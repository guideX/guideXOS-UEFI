# BUILD_INFRA R28 — registration and unwind integration

**Outcome B — R28_RUNTIME_PROVIDER_ADVANCED.** The focused runtime build, private ILC, target-compiled COFF preparation probe, and hosted comparisons succeeded. Ordinary GUIDEXOS linking still fails. No target PE was produced or boot-qualified.

## Baseline and preservation

The isolated branch `codex/build-infra-r28` starts at R27 `753c3c858e3a956598a762ff3e1aab425ba73ffe`. The full R27 qualification report and its evidence were reviewed. The independent runtime clone is pinned to `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. The staging script verified the 55-file R26 overlay against manifest SHA-256 `ADD700C218342D55CCC14B80850AC9311BF247FFA4498CA315609E2B6C61E64D` and the R27 staged files before copying them. R28 changes were applied only to the independent clone and this worktree.

The original runtime retained its 53 status entries. The [identity record](evidence/R28/identities.json) and [status snapshot](evidence/R28/original-runtime-status.txt) identify that state. Existing worktrees, runtime overlays and artifacts were retained. MODERN_INPUT, APP_MODEL and mainline were not edited.

## Dependency audit

The bootstrap calls C-linkage `RhRegisterOSModule` between `RhInitialize` and `InitializeModules`. On Microsoft x64 its arguments are the module base, managed start and byte count, unboxing start and byte count, callback table and count. The pinned bootstrap supplies 14 slots, eight populated. The return type is `bool`. The R27 registration source was a probe and was absent from the target archive's build graph. The rebuilt bootstrap still has the unresolved reference.

The pinned `windows/CoffNativeCodeManager.cpp` has AMD64 `RtlVirtualUnwind` calls in `GetConservativeUpperBoundForOutgoingArgs`, `UnwindStackFrame` and `GetReturnAddressHijackInfo`. The MSVC object references `__imp_RtlVirtualUnwind`. The first caller obtains a conservative outgoing-argument bound, the second advances the register display for stack walks, and the third locates the return-address hijack slot. These paths need accurate register and saved-location semantics. The upstream call contract also supplies Windows handler behavior where requested. R28's adapter performs virtual frame walking only and does not return or invoke a language handler. Native exception dispatch remains outside that contract.

The exact source SHA-256 is `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`. The [symbol inspection](evidence/R28/symbols-qualified__symbol-provenance.log) records the actual object references. The Windows import is not provided by the GUIDEXOS PAL.

## Implementation and remaining contract

- The runtime staging script installs an owned publication registry in `RuntimeInstance`. It prepares manager ownership and copies the callback table before a release publication. Readers acquire the published record. Failure retains caller ownership and leaves the registry unchanged. Detachment requires prior reader quiescence.
- A target-compiled COFF factory constructs the genuine `CoffNativeCodeManager`, validates the PE, managed unwind records, EH and GC descriptors, and destroys failed preparations. The factory is compiled in the diagnostic probe. It is not published or wired to `RhRegisterOSModule` in the ordinary runtime archive.
- Validation checks all exception-table ordering and ranges while restricting managed unwind validation to managed and unboxing code. Native chained records elsewhere in the hosted image no longer cause rejection. GC descriptor capacity was raised to 64 register descriptors after an authentic method exceeded the previous limit of 16.
- The bounded register-display adapter commits register locations, SP, IP, XMM and SSP only after a successful walk. It rejects missing function entries and unsupported unwind forms. The Windows-compatible mode rejects prefixed and immediate returns. Language-handler metadata can be validated without invoking a handler.

The loader has no connected contract that attests the mapped image, executable ranges and callback lifetime to the registration call. The current PAL module-base helper returns `__ImageBase` and its bounds helper returns zero. The loader contract research code is not connected to a production loader or boot information. The walked-thread stack descriptor also needs to reach each COFF walk caller. A bound from the currently executing thread cannot establish another thread's accessible stack lifetime.

The upstream manager still uses its Windows unwind calls and unbounded GC enumeration. The bounded adapter has not replaced those calls, and bounded EH/GC failure propagation has not been connected to the actual target manager. Publishing that manager would therefore be unsafe. GC suspension and finalization remain gated. No placeholder registration or Windows import provider was added.

## Build and ordinary links

The broad native build exited 1 on MSVC C1083 while compiling Brotli `compress_fragment_two_pass.c`. The focused native pack targets then built successfully. The first private ILC build lacked `jitinterface_x64.dll` in the supplied host tools. Retrying with the retained, hash-matched host tools succeeded. The managed framework inputs and two PAL/link shim objects were retained from the earlier build inputs and verified by hash. The full managed framework was not rebuilt.

The GUIDEXOS runtime package was rebuilt from the R18 package template using the R28 native outputs. The template's native assets and retained managed inputs were checked against their recorded hashes. The package CRC and extracted native asset hashes were verified. The final links used the extracted package assets. The [package record](evidence/R28/pack/runtime-pack__pack-r28.json) identifies every entry and the template.

| Artifact | SHA-256 |
| --- | --- |
| Rebuilt WorkstationGC | `4DBEA489B4A0A63C11A7B0F20F9BD22578B8C978D7D081EB7CECC03E5999C2CE` |
| Private ILC executable | `6440FFC241AD0ABFBB5855616F779DBB081911D3F44CB59FBA972A96978BB740` |
| Target proof object | `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E` |
| GUIDEXOS runtime package | `CA3818C06F59683DB49BB140E49E2482DDE2C30C336FE46EF29823C8BF0A28BE` |
| Target COFF probe | `C036ED5FF369EF793CA7E283BA14D8561293B03339BC7399562F4801E32B28EE` |

The [verified build identities](evidence/R28/pack/pack-build-identities.json) contain the remaining artifact and managed input hashes. The [ordinary link results](evidence/R28/pack/pack-link-ordinary__link-results.json) and [COFF diagnostic results](evidence/R28/pack/pack-link-coff__link-results.json) record the exact inputs and unresolved symbols. Both fixed and relocatable links used ordinary linking without `/FORCE` or alternate-name substitution. The ordinary archive link fails with `LNK2019 RhRegisterOSModule` and `LNK1120: 1`. Adding the target-compiled COFF object fails with `LNK2019 RhRegisterOSModule`, `LNK2019 __imp_RtlVirtualUnwind` and `LNK1120: 2`. See the [fixed](evidence/R28/pack/pack-link-coff__fixed.log) and [relocatable](evidence/R28/pack/pack-link-coff__relocatable.log) logs.

No PE exists to qualify its sections, imports, relocations, TLS, exception directory or metadata ranges. The target proof object remains byte-identical to R27. Its 39 lazy method and four module P/Invoke fixups remain as inventoried in [R27](evidence/R27/lazy-fixups.json). Ten names lack shim mappings. The other 29 mappings and the four module resolutions need target-owned semantic qualification. These fixups do not appear as ordinary linker errors.

## Qualification

| Evidence | Result |
| --- | --- |
| Hosted authentic NativeAOT metadata | 1,284 managed function records validate with synthetic callback addresses. EH decoding and bounded GC descriptor validation pass. |
| Hosted Windows unwind comparison | Debug and Release each pass 5,255 comparisons, including 1,163 terminal epilogues and 7,771 saved locations. The test also compares XMM state. The executable mapping is never called. See the final [Debug](evidence/R28/authentic-final__run-Debug.log) and [Release](evidence/R28/authentic-final__run-Release.log) logs. |
| Registration transaction | Debug and Release pass injected validation failures, duplicate publication, ownership transfer and reader quiescence tests using a synthetic manager. The real target factory is compile-tested only. |
| R23–R27 | R23 58 and R24 13 tests per configuration pass. R25 56 per configuration, EH 1,284 method comparisons per configuration, R26 negative probe and R27 bounded GC, transaction, PE and hosted consumer suites pass. |
| Hosted root locations | The pinned Windows NativeAOT manager reports 7, 6 and 1 roots at selected safepoints. Bounded live counts and register descriptors agree with the consumer. Stack roots and writable updates are exercised. This does not qualify target GC enumeration or compacting GC. |
| Other regressions | Bounded unwind 69 tests including 20 Windows comparisons. Managed artifacts 45, Phase 19 seven and Phase 22 two tests pass. PowerShell parsing covers 101 files with zero errors. `git diff --check` passes. |

The first epilogue scan sampled arbitrary byte offsets and produced false candidates inside instruction encodings. The final comparison restricts candidates to supported terminal sequences and rejects ambiguous return encodings. Unsupported chains, versions and epilogue forms remain explicit failures. The [fixture audit](evidence/R28/authentic-final__fixture-audit.json) identifies the hosted PE. No target code was executed. No QEMU, QAC or hardware test was performed.

## Recommended R29

Connect loader-attested image and callback ownership and walked-thread stack bounds to the genuine manager. Replace the three Windows unwind call sites with the bounded adapter and propagate failures through the GC and EH paths. Qualify the real publication transaction with failure injection and reader lifetime tests before enabling the registration export. Rebuild and retry ordinary linking, then inspect the PE and qualify lazy fixups, TLS and imports. Boot testing requires a qualified candidate and resource authorization.

The [artifact inventory](evidence/R28/artifacts.json) hashes the original selected outputs. Committed log copies are normalized to UTF-8. Build logs retain their last 200 lines. Full build outputs remain in the isolated worktree's ignored `out/r28` directory.
