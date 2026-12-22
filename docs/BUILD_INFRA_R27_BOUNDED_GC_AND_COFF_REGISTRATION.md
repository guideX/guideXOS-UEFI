# BUILD_INFRA R27 — bounded GC and COFF registration

**Outcome B — R27_RUNTIME_PROVIDER_ADVANCED.** The bounded GC reader, target-compiled COFF preparation probe and transactional publication model advance the runtime provider. Genuine target registration and ordinary PE link closure remain incomplete. No boot authorization follows from these results.

## Baseline and provenance

The isolated branch `codex/build-infra-r27` starts at R26 `e0aba86136c3a3d374dbe2e7bc9b6ef20e454e59`. The complete [R26 report](BUILD_INFRA_R26_REGISTRATION_CONTRACT_QUALIFICATION.md) and pinned runtime source were inspected. The runtime remains at `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. An independent clone at `C:/Users/guideX/.codex/worktrees/build-infra-r27/runtime-source` received the 55 individually verified R26 overlay files and the staged R27 runtime changes. The R26 overlay manifest hash is `ADD700C218342D55CCC14B80850AC9311BF247FFA4498CA315609E2B6C61E64D`. [Identities](evidence/R27/identities.json) records the overlay and staged file hashes, tool hashes and checkout status.

The bootstrap calls C-linkage `RhRegisterOSModule` after `RhInitialize` and before `InitializeModules`. Microsoft x64 arguments are the module base, managed start and byte count, unboxing start and byte count, callback table and count. The pinned bootstrap has 14 callback slots without Objective-C marshalling, eight populated. The upstream COFF source hash is `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`. Its registration routine publishes manager and unboxing state separately. Its AMD64 walk also imports Windows `RtlVirtualUnwind` and uses the upstream unbounded GC decoder.

## Implementation and limits

- `bounded_gc_bits_r27.h` adds a bounded bit reader, header and slot descriptor decoding, safepoint live maps and interruptible chunk decoding. It rejects truncated streams and excessive counts. `gc_metadata_r27.h` locates root streams and validates descriptors during the staged R25 publication check.
- `pe_registration_r27.h` parses a caller-supplied mapped image span, checks section permissions, exception directory bounds and the pinned callback shape. It cannot establish the provenance, accessibility or lifetime of the supplied memory.
- `coff_registration_r27.h` constructs the actual pinned `CoffNativeCodeManager` in a target-compiled probe, copies the callback table into owned storage, validates its record and releases failed preparations. The probe excludes the upstream registration function. Its manager still uses upstream GC and Windows unwind paths.
- `registration_transaction_r27.h` stages allocation and validation before a single release/acquire registry publication. Failed preparations free their allocations. The caller retains ownership until successful publication, and release requires detachment and reader quiescence. Failure injection exercises a synthetic factory. The target COFF factory and runtime publication are not yet connected through this transaction.
- The staged `RuntimeInstance` validates GC descriptors before publication. The bounded live-map decoder and unwind evaluator are not wired into the target manager. No `RhRegisterOSModule` definition is enabled. GC suspension and finalization remain gated.

## Build and link results

The broad native build exited 1 after MSVC reported C1083, “Cannot open compiler generated file: '': Invalid argument” while compiling Brotli `compress_fragment_two_pass.c`. The focused WorkstationGC build and subsequent pack-target build succeeded, including `bootstrapper`, `Runtime.VxsortDisabled`, `standalonegc-disabled` and `zlibstatic`. The private ILC build succeeded. The retained managed inputs were used for the proof; the complete managed framework was not rebuilt.

| Artifact | SHA-256 |
| --- | --- |
| Rebuilt WorkstationGC | `39D3A90C4F55C74A20FFE87308EC9AC1406D3E32E7E199A8405D4E254F943B3A` |
| Rebuilt ILC executable | `6440FFC241AD0ABFBB5855616F779DBB081911D3F44CB59FBA972A96978BB740` |
| Recompiled AMD64 proof object | `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E` |
| Target COFF probe object | `A74D774D0537CFF0B7D17B5289501D26B7ABFE9487D41DCCED2E98EB205A0D65` |

The compiler is MSVC 19.52.37032.0, the linker 14.52.37032.0, and the Windows SDK 10.0.26100.0. The system .NET SDK resolves to 11.0.101 in the runtime checkout with its major roll-forward setting. The ILC is built from the pinned source plus the verified overlay, with host native tools supplied separately. [Tool output](evidence/R27/tool-identities.log) and [link results](evidence/R27/qualified-link-attempt__link-results.json) record identities and inputs.

Both fixed and relocatable ordinary links, using `/NODEFAULTLIB` without `/FORCE` or alternate-name substitution, exited 1120. The diagnostic link explicitly includes the target-compiled COFF probe. The complete unresolved set is `RhRegisterOSModule` from the bootstrap and `__imp_RtlVirtualUnwind` from the COFF manager. No PE was emitted, so AMD64 PE directory, relocation, import, TLS and metadata checks could not run. [Fixed](evidence/R27/qualified-link-attempt__fixed.log) and [relocatable](evidence/R27/qualified-link-attempt__relocatable.log) logs contain the errors.

The rebuilt proof object is byte-identical to the R25 object. The [lazy fixup inventory](evidence/R27/lazy-fixups.json) confirms 39 method and four module fixups. Ten lack shim name mappings. The remaining 29 name mappings require semantic qualification, and the four modules require a target-owned resolver. These fixups are not linker unresolved symbols. TLS initialization and unsupported imports remain gated.

## Qualification

| Check | Result |
| --- | --- |
| GC bit reader and transaction failure injection | Debug and Release passed. Synthetic allocation, preparation, validation and duplicate failures leave the registry empty or unchanged. |
| Mapped PE and callback validation | Debug and Release passed. Synthetic section, directory, callback and truncation cases. |
| Authentic hosted NativeAOT consumer | Passed five method descriptor checks and three safepoints with 7, 6 and 1 roots, including register comparisons. Hosted root writes, multi-frame walk and typed EH passed. No target execution or compacting GC. |
| R23 / R24 | 58/58 and 13/13 in Debug and Release after retrying the runners without PowerShell stderr handling. |
| R25 / R26 | Registry 56/56 per configuration; EH 1,284 method comparisons per configuration; R26 negative gap probe passed. |
| Bounded unwind | 69/69 in each run, including 20 Windows-reference comparisons. |
| R21 | 97/97 and 13/13 per configuration on simulated ownership models. |
| Managed artifacts / Phase 19 / Phase 22 | 54 tests passed across the selected suites. |
| PowerShell parsing | 93 files, zero errors at the time of the check. |

The first R23/R24 PowerShell runner attempts stopped on native stderr handling. The direct Debug/Release reruns passed; [retry results](evidence/R27/regression-retry__results.json) record their exit codes. The hosted consumer uses the pinned Windows NativeAOT archive and an authentic hosted fixture. Fully interruptible chunk decoding has synthetic coverage, and target GC root resolution, bounded stack unwind and EH failure propagation remain unqualified. No QEMU, QAC or physical test was run.

## Preservation and R28

MODERN_INPUT and BUILD_INFRA were clean at their recorded heads. APP_MODEL was already dirty and was inspected read-only. R26 remained clean. The pinned runtime retained its 53 status entries, with all 55 overlay hashes verified against the independent clone. The runtime status fingerprint and exact checkout entries are in [identities](evidence/R27/identities.json). No push or merge was performed.

R28 should connect loader-attested immutable image and callback ownership and walked-thread accessible stack bounds to the target COFF manager. Replace its Windows unwind calls with the bounded evaluator, route GC enumeration through the bounded decoder with fail-stop on incomplete roots, and propagate bounded EH errors. Then exercise the real transaction and reader lifetime under failure injection before enabling `RhRegisterOSModule`. Rebuild and retry the ordinary link, then inspect a PE if one exists. Keep suspension, finalization, imports and TLS gated until separately qualified.

The [artifact inventory](evidence/R27/artifacts.json) hashes the ignored R27 output snapshot, including diagnostic attempts and manifests. Committed log copies are normalized to UTF-8 with trailing whitespace removed. The inventory retains the hashes of the original outputs. The separate runtime library and rebuilt pack assets are identified in the link results and identities records.
