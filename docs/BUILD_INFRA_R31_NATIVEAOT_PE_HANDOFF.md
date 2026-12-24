# BUILD_INFRA R31 NativeAOT PE handoff

**Outcome C — `R31_PE_ARCHITECTURE_BLOCKED`.** The current EFI loader and paging path cannot safely load and retain a separate NativeAOT PE. R31 records the production boundary and stops the PE-loader implementation path. It does not add an unsupported descriptor, PE loader, paging changes, or a runtime registration provider.

## Verified base and preservation

The supplied checkout was `D:\dev\guideXOSUEFI_MODERN_INPUT`, clean on `MODERN_INPUT` at `f41a59f3ee3f84d361cd25910398579ab91463d7`. That separate repository did not contain R30 commit `7cedeed961fbed4272b545d5be63a8d765029870`. The exact commit was verified in the clean R30 worktree `D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER`, branch `codex/build-infra-r30-loader-ownership`.

R31 was created as `D:\dev\guideXOSUEFI_BUILD_INFRA_R31_PE`, branch `codex/build-infra-r31-pe`, directly from the verified R30 commit. The existing R30 worktree and the separately modified `codex/build-infra-r30` worktree were preserved.

The post-run snapshot compared all 29 checkouts inventoried by R30 and found no differences. The supplied `MODERN_INPUT` checkout remains clean. Existing APP_MODEL and runtime status entries remain intact: APP_MODEL has 6 entries; retained runtime checkouts have 55, 55, 55, 63, and 53 entries. Their heads and status hashes are in [retained-runtime-status.json](evidence/R31/retained-runtime-status.json). The comparison is in [preservation-comparison.json](evidence/R31/preservation-comparison.json). Tests wrote only under the new R31 worktree's ignored `out\r31-regressions` directory. No runtime overlay or evidence artifact was restored over or modified.

## Loader and paging findings

The smallest current production path is not a PE module path. `main.cpp` opens `kernel.elf` and calls `LoadElf`. `LoadElf` reads ELF program headers, allocates one `EfiLoaderData` span, copies `PT_LOAD` bytes, and stages an ELF descriptor. The build pipeline publishes the kernel as PE and converts it with `pe_to_elf_v2.py`; the loaded image therefore no longer has its DOS/NT headers, `SizeOfImage`, section table, or data-directory locators. See [loader entry](../guideXOSBootLoader/main.cpp), [ELF loader](../guideXOSBootLoader/elf.cpp), and [conversion pipeline](../build.ps1).

R30's handoff ABI is version 1 and identifies ELF64. It describes the allocation and ELF segments, requires `MetadataCount == 0`, and carries no bounded PE header, section, exception, managed-code, unboxing, or metadata locator ranges. It cannot attest the PE properties required by the pinned COFF manager. See [staging ABI](../guideXOSBootLoader/boot_image_staging.h) and [kernel verifier](../Kernel/Misc/BootImageStaging.cs).

The paging implementation cannot meet the requested page policy. `MapIdentityRangeFlags` writes present+writable PTEs without NX, and `MapRange` does the same for the linked alias. The physical identity (allocator-visible) alias and linked image alias are therefore writable and executable. The existing R30 verifier checks the two recorded aliases through the entry CR3, but R30 explicitly records that production permissions disagree and that later address spaces copy the root while the scheduler switches CR3. There is no PE alias inventory or reader-quiescence/retirement contract across those roots. See [paging code](../guideXOSBootLoader/paging.cpp), [entry verifier call](../Kernel/Misc/EntryPoint.cs), and the [R30 report](BUILD_INFRA_R30_LOADER_IMAGE_OWNERSHIP.md).

These are production blockers, not missing test cases: a descriptor alone cannot repair the loader's loss of PE locators, the RWX aliases, or the lack of cross-root image retention. No PE loading implementation was started without a target artifact whose real layout could bound the contract.

## Target build provenance

No source-matched separate NativeAOT PE was produced. R30's supported generated-artifact check failed first because the Phase 29 managed-notification build record was missing. A read-only retry using the retained APP_MODEL record failed because the staged Phase 29 executable differed byte-for-byte from the recorded final output. The dependent full-kernel publish was gated before invocation.

The R30 focused ILC and pack steps succeeded, but both ordinary NativeAOT link variants stopped with exit 1120 on unresolved `RhRegisterOSModule`; neither emitted an image. The broad runtime build stopped with exit 2 on Vxsort `DetermineSupportedISA` and watchdog `sys/wait.h`. R30's [link record](evidence/R30/pack-link/link-results.json), [runtime results](evidence/R30/runtime-build/build-results.json), and [qualification commands](evidence/R30/qualification-commands.txt) retain the exact evidence. No synthetic identity record or substitute payload was used in R31.

Consequently, machine, section table, actual preferred base, relocations, imports/IAT, TLS, exception data, managed/unboxing bounds, and metadata ranges for a target PE are **not established**. R30's hosted PE fixture is not target evidence and was not used to infer any of those values. The next PE build must use source-matched inputs and a real supported runtime provider; registration remains gated.

## Qualification run

R31 reran the inherited production-loader simulation and hosted regression suites. Results are separated from target evidence in [qualification-results.json](evidence/R31/qualification-results.json); exact invocations are in [qualification-commands.txt](evidence/R31/qualification-commands.txt).

| Evidence class | Result |
| --- | --- |
| Production `LoadElf` with simulated EFI services | Debug and Release: 25 checks passed each. This tests the existing ELF loader, not PE loading. |
| Kernel descriptor verifier with hosted EFI map and page-table bytes | Debug and BM1 Release: 38 checks passed each, including overflow, overlap, missing/reclaimed ownership, stale lifetime, alias mismatch, RWX/NX, and inherited NX cases. This is hosted verification, not live CR3 evidence. |
| R21/R22 regressions | R21: 97 checks passed per configuration. R22: 20 checks passed per configuration. |
| R23–R28 regressions | All 15 recorded suite results exited 0. Authentic unwind compared 5,255 cases per configuration with zero failures. Ownership tests passed in Debug and Release. |
| R29 source consumers | Debug and Release passed with the pinned target manager source; each recorded 24 failed preparations and 14 manager constructions/destructions. Target execution remained disabled. |
| Bounded x64 unwind / PE preflight | 69 hosted tests passed, with 20 Windows-reference cases. This remains hosted fixture evidence. |
| Live page tables, final EFI map, and boot | Not tested. There is no qualified source-matched target PE and no admitted loader/kernel pair. No QEMU, QAC, or physical run was made. |

## Runtime registration gate

`RhRegisterOSModule` remains unresolved and gated. Its remaining requirements stay separate:

- bounds for the thread whose stack is being walked;
- GC and EH failure propagation;
- reader synchronization and image retention across roots;
- failure-atomic manager and unboxing publication.

## Recommended R32 objective

Close the managed-payload provenance and real runtime-link prerequisites without a placeholder provider. Produce and hash a source-matched NativeAOT PE only after the real registration dependencies are independently qualified. Use that PE to establish its actual fixed-base or relocation policy, imports, TLS, exception and metadata ranges; then design the loader-owned handoff and alias permissions against those facts. Keep image retention across scheduler roots as a required gate.
