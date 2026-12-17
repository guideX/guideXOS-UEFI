# BUILD_INFRA-R21 — loader image attestation

**Outcome: `R21_HANDOFF_FOUNDATION_ADVANCED` (B), limited to a hosted,
staging-only contract.** There is no genuine NativeAOT PE image loader or image
handoff in this source. Neither the descriptor nor the simulated ledger can
authorize a memory read, executable mapping, runtime registration, or code
manager publication. The requested production-path security tests cannot be
performed until that path exists. This is not outcome A.

## Source identity and inputs

R21 starts at R20 `b19cf48d340a2203e8731834b3c2fc4ff2db8a59` in the
`D:/dev/guideXOSUEFI_BUILD_INFRA/.git` repository, not the separate
`MODERN_INPUT` repository (`f41a59f3ee3f84d361cd25910398579ab91463d7`).
R20 is clean and remains checked out separately. R21 uses branch
`codex/build-infra-r21` in the attached Codex worktree. The runtime checkout
`D:/dev/guideXOSUEFI_BUILD_INFRA_R18/out/rt` is still at
`9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, tree
`8efc9f610d91a6015e4773a51aaa85df8ceeca02`, with 53 pre-existing overlay
status entries. No overlay was edited. The pinned COFF manager SHA-256 is
`867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`;
private ILC is `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`;
the Phase 23 pack manifest is `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`.
Those inputs were read in place, not repinned or rebuilt.

## Actual boot and image ownership

1. `guideXOSBootLoader/main.cpp:545` is `efi_main`. `LoadFile` at `:61`
   obtains the current EFI executable's loaded-image protocol and its device's
   filesystem, opens its root volume and `kernel.elf` (`:671`). The protocol
   describes the **bootloader**, including its mapping at `:1026–1036`.
2. `LoadElf` (`elf.cpp:6`) reads the ELF64 header and program headers, finds
   the `PT_LOAD` virtual span, and calls UEFI `AllocatePages(AllocateAnyPages,
   EfiLoaderData, ...)` at `:111`. Firmware allocates pages on the loader's
   request; the loader holds the resulting physical allocation. It zeros the
   span and reads each file segment at `p_offset` into the allocation at the
   relative `p_vaddr` offset. It computes the ELF entry offset. `LoadElf`
   contains no ELF or PE relocation processing; it warns if the entry is not
   in a load segment and rejects an offset outside the span. This audit does
   not certify the ELF parser's general robustness.
3. The build script (`build.ps1:775–915`) intends to compile a NativeAOT PE
   on the build host and convert its sections to ELF using
   `Tools/pe_to_elf_v2.py:155–210`. That converter selects section bytes and
   creates ELF load segments at PE image-base-plus-RVA virtual addresses. A
   build-time PE or PE-derived code in ELF segments is not an independently
   loaded PE image. `LoadElf` does not establish PE header or PE image bounds.
4. The loader allocates BootInfo, the existing memory handoff, stack, page
   tables, map buffer and trampoline (`main.cpp:551–580`, `:798–927`). It maps
   physical kernel backing and the ELF virtual span (`:940–1140`); page-table
   code describes its initial mappings as writable and executable
   (`paging.h`). It builds the stack descriptor only after walking the actual
   selected page tables (`main.cpp:1216–1230`). It captures the final map and
   retries `ExitBootServices` with the current map key (`:208–282`, `:1263`).
   After success it publishes map fields and the v1 checksum (`:1290–1324`).
5. `handoff_trampoline.asm:52–85` installs CR3, selects the allocated stack,
   places BootInfo in the x64 ABI argument register, and jumps to the ELF entry.
   `Kernel/Misc/EntryPoint.cs:56–177` validates the bootstrap stack, reserves
   the backing ranges and calls `StartupCodeHelpers.InitializeModules` for
   the kernel's module table. The separate Phase 23 NativeAOT bootstrap uses
   a module base and linker ranges for `RhRegisterOSModule`; there is no
   authenticated PE allocation at that boundary. The ordinary target link
   remains blocked before a final target PE can be produced.

The EFI image is firmware loaded; ELF backing, bootstrap stack and handoff
storage are loader-requested `EfiLoaderData` allocations. The kernel allocator
reserves the recorded kernel, stack, handoff, map and page-table spans
(`Kernel/Misc/Allocator.cs:292–329`). The map alone does not prove which
allocation a loader made, and neither this reservation nor the ELF span proves
that a separately mapped PE exists. A future image needs its own allocator
identity and retention, not an alias to the ELF allocation.

## R21 draft and trust boundary

`Tools/Phase23/loader_image_contract.h` defines a 72-byte, fixed-offset,
little-endian AMD64 staging descriptor, with exact version and size, image
format, allocation ID and generation, identity-mapped physical base and byte
length, and image-relative code, optional unboxing, and exception-directory
RVA/length pairs. All spans are half-open and checked for overflow. These RVAs
are **not file offsets**; virtual and physical bases coincide only in this
deliberately restricted draft. Layout assertions and both hosted compiler
configurations exercise the same implementation. The draft deliberately omits
GC/EH and xdata spans: their real source and lifetime have not been established.

The paired allocation ledger is an independent input to the consistency
checker, not serialized credentials. A genuine loader would have to create it
at the allocation event and protect the handoff; allocation base, size, ID,
generation and mapping/lifetime are loader observations. Code, unboxing and
directory ranges must instead be derived and cross-checked from the actual PE
and compiler/runtime contract. The checker rejects malformed descriptor sizes,
versions and ranges, identity/generation mismatches, wrong allocation kind,
duplicate IDs, overlapping ledger ranges and unsupported claimed attributes.
It accepts only `ConsistentForStaging`, returns no pointers, and has no caller
in production. An attacker who can forge both inputs can make them consistent.
In particular the attribute field is only a claim: it does not check page
tables, the EFI memory map, actual PE magic, permissions, reservation, or
lifetime. It does not read the image. The separate existing
`target_pe_preflight.h` checks PE structure but also does not authenticate it.
Neither validator is a production registration path.

BootInfo v1 and the existing `BootMemoryHandoff` were left byte-for-byte
unchanged. The kernel has exact size assumptions (`EntryPoint.cs:711–725`),
so silently enlarging either is unsafe. A future opt-in, separately bounded
versioned envelope requires an explicitly negotiated discovery mechanism,
mapped buffer bounds, independent authority, and old/new kernel compatibility
tests; R21 does not allocate a pointer slot or claim to have negotiated one.
Absent images are rejected by the staging validator and are normal for the
unchanged ELF boot path. Checksums do not confer authority.

## Stack provenance

The loader requests 128 `EfiLoaderData` pages, initially at fixed addresses with
fallback (`main.cpp:803–884`), checks a writable supervisor identity mapping,
and records the exact allocation in the existing 88-byte bootstrap descriptor
(`stack_bounds_contract.h`). There are no implemented guard pages in this
allocation. The trampoline selects its top. Kernel `UefiBootInfo.cs:150–187`
checks magic, version, bounds, owner, generation, flags, CR3 and current RSP;
`EntryPoint.cs:92–133` reserves it. The C++ stack validator additionally
corroborates loader-data memory-map coverage; the C# `IsValid` check itself
does not do that. Neither a fixed owner ID nor map coverage independently
authenticates a forged handoff. Subsequent mappings must preserve the stack.

`Kernel/Misc/Threading.cs:27–50` allocates separate kernel thread stacks, but
does not establish this bootstrap owner/generation/mapping contract for every
runtime thread or transition. An image allocation must never stand in for a
stack allocation. The hosted stack tests use simulated descriptors/maps; the
existing PAL object required by `run_stack_bounds_descriptor_tests.ps1` was
not present at the R18 runtime path, so that integrated test was not rerun.

## Qualification and security coverage

| Check | Result and limit |
| --- | --- |
| R21 image draft | 97 checks each, GCC Debug and Release and MSVC Debug; simulated ledger |
| Existing stack contract | 13 checks each, Debug and Release; simulated map, no PAL integration |
| Phase 19 / Phase 22 / managed artifacts | 7 / 2 / 45 passed |
| Bounded unwind | 69 passed in each Debug and Release; separate reference builds each passed 69 and 20 Windows comparisons |
| Hosted finalizer/context | 20 passed; Windows worker/fiber only |
| Authentic hosted metadata consumer | Passed using genuine Windows manager and compiler-produced GC/EH; R13 unwind overlay is synthetic; no target integration, real compacting GC or full exception propagation |
| R20 source audit | Passed; source evidence only |
| Ordinary target link | Expected LNK2019 `RhRegisterOSModule`, LNK1120; no `/FORCE`, no executable |

Image tests cover null/absence, every truncation length, unknown version, format
tag, arithmetic overflow, invalid RVA/metadata extents, out-of-allocation
image, wrong kind, duplicate/overlapping records, stale generation, and
contradictory attributes. Existing hosted PE preflight tests reject invalid
magic, architecture, non-executable declared sections and malformed exception
data. Stack tests reject wrong owner, generation, root, RSP, memory-map type or
coverage and missing flags. These are **separate** validators with simulated
inputs, not the same production PE/image validator. No R21 test proves a real
PE mapping, checks PE magic through the new checker, verifies image memory-map
disagreement or page permissions, detects a consistently forged ledger, or
demonstrates lifetime after a mapping change. Those remain explicit missing
production-path tests, not passing negative tests.

R21 changes no production source or v1 ABI. The draft layout was compiled from
source in isolated outputs, but no full EFI/kernel source build or independent
boot candidate was produced. No guest, QAC, QEMU or physical hardware test was
run. R20's guest and build evidence is historical, not R21 guest evidence.

## Artifacts and next work

Ignored local evidence is under `out/r21`. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Draft header | `12690F7439C4CE2498DDD409B035D8450003F29C391D9412B2B0403BE304AFBD` |
| Image test source | `F1A917A0AC68F579D8F5015FA5922B92D16F7C70F72A690816F44DA60533ECD3` |
| Stack test source | `62175E9F5DEB08B9943DD6D906170B8C68FFB28C2EC2859C301C52EC7CD41396` |
| Debug / Release image test executables | `08066628257A5A3959BA31148781F3631CC5290834E40FF06F8BE477AF0A20E9` / `4241B8C4243588CAB8D68ADEB4E1D811FDEB909AA7FB89CF826F4848AF1EC9DD` |
| Source audit JSON | `F3D0DD66B84F3923CEC2BA450E44EE8E6D5A09249425D4B411B7713AE053DB20` |
| Target link response / log | `731D2AB52F8496F00B899BA2CE3640FF3FE99C754B1591421FBB0D51376AB337` / `53BFAAF66E898FDCA69980019C13FF91B6842528B98E4F53C516AB4A0C3E3686` |
| Hosted fixture / Windows archive | `D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C` / `0E6A134AD4150CD604317A47860DAE82EB30AAE4D9CDB14144E06454E7BB1948` |

R22 should first choose and implement a legitimate PE loading route: either a
UEFI image-loading protocol specifically for the NativeAOT module or a bounded
PE loader with explicit allocations, relocations, import policy and ownership.
Prove which bytes are mapped, record distinct image/stack allocations at their
actual allocation events, establish protected versioned handoff and lifetime,
reserve pages in the kernel, and verify final memory map and real page-table
attributes before exposing an image view. Add owner-matched bootstrap and
thread-stack transitions. Test forged and contradictory records, map
disagreement, stale generation, mapping changes and reclamation on the real
path. Only then can bounded COFF processing derive and validate PE headers,
sections, exception/unwind chains, managed/unboxing ranges and all reachable
GC/EH and associated metadata. The real manager needs bounded status-bearing
readers and unwind, GC/EH failure propagation, and failure-atomic publication.
Until those are qualified, leave `RhRegisterOSModule` unresolved.
