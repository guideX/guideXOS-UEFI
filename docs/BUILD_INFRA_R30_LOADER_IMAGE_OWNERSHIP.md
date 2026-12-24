# BUILD_INFRA R30 loader image ownership

**Outcome B — R30_LOADER_OWNERSHIP_ADVANCED.** The EFI loader hands off a versioned staging record for the ELF kernel it actually loaded. The kernel checks the final EFI map and walks both known aliases through the installed CR3 before reserving them. Production paging installs supervisor RWX entries at both aliases. PE metadata discovery is lost during ELF conversion, and the separate NativeAOT target still stops at ordinary link. Runtime registration remains disabled.

## Starting point and preservation

The supplied checkout was the separate MODERN_INPUT repository on `MODERN_INPUT` at `f41a59f3ee3f84d361cd25910398579ab91463d7`. Its Git object store did not contain the requested commit. The BUILD_INFRA worktree on `codex/build-infra-r29` was clean at `e00a5ce42511148fc1da8908af29e1baa9143857`. R30 uses `D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER` on `codex/build-infra-r30-loader-ownership`, created from that commit after reading the full R29 report. The alternate name preserves the existing `codex/build-infra-r30` checkout and its local changes. [R29 report](BUILD_INFRA_R29_RUNTIME_CONTRACT_QUALIFICATION.md)

Before and after snapshots agree on branch, HEAD, Git status and modified and untracked file hashes across **29 retained checkouts**. They include BUILD_INFRA, MODERN_INPUT and APP_MODEL worktrees, mainline, and five retained runtime checkouts. The existing R30 worktree keeps all 16 porcelain entries. Its runtime keeps 63, the R27–R29 runtime checkouts keep 55 each, and the original R18 runtime keeps 53. Rehashing verified **159 R29 evidence copies and 449 original R29 artifact entries**. R30 builds used a new runtime clone and new outputs. All Git changes are local. [Preservation](evidence/R30/preservation-comparison.json), [runtime status](evidence/R30/retained-runtime-status.json), [provenance checks](evidence/R30/provenance-check.json)

## Production allocation and lifetime

1. **Allocation.** EFI's loaded-image protocol identifies the bootloader and its volume. The loader opens `kernel.elf` and `LoadElf` derives the `PT_LOAD` virtual span. It requests one contiguous allocation from `AllocatePages(AllocateAnyPages, EfiLoaderData, pages, ...)`, zeros the page-rounded backing and copies each segment at its relative offset. The actual returned base and page count are the provenance for the R30 record. Failed segment reads or seeks free the backing and leave the record clear. [EFI entry](../guideXOSBootLoader/main.cpp), [ELF loader](../guideXOSBootLoader/elf.cpp)
2. **Mappings and transfer.** `BuildIdentityPageTables` maps the physical backing and boot ranges. `MapRange` installs the linked alias. Later MMIO and table identity mappings can overwrite entries. The map-key retry supplies the map accepted by `ExitBootServices`. After success the loader sets the root and retained lifetime, then advertises the appendix before computing the BootInfo checksum. The trampoline loads CR3, switches stacks and jumps to the ELF entry. [Paging](../guideXOSBootLoader/paging.cpp), [trampoline](../guideXOSBootLoader/handoff_trampoline.asm)
3. **Reservation.** Kernel entry verifies the map and active mappings before `InitializeForUefi` and `InitializeModules`. R29 reserved the linked alias after creating allocator owner arrays. When an alias intersects the identity arena, early allocation through that address could reach the image. R30 reserves both ranges before those first allocations. Arena pages receive `PageSignature`, which `Free` excludes. The loader has no image-release path after the transfer. [Kernel entry](../Kernel/Misc/EntryPoint.cs), [allocator](../Kernel/Misc/Allocator.cs)
4. **Later roots.** `AddressSpace` copies the current PML4 and the scheduler switches CR3. User mappings can create or change descendant tables. `PageTable.Initialize` can also replace the root in non-UEFI initialization. The early walk covers one root and two known aliases. Future registration needs protection across mapping operations and root transitions, followed by reader quiescence before any retirement. R30 supplies no registration reader handle. [Process roots](../Kernel/Misc/Process.cs), [page tables](../Kernel/Misc/PageTable.cs), [scheduler](../Kernel/Misc/Threading.cs)

## PE conversion and separate module feasibility

The `win-x64` kernel build publishes a PE and converts it with `pe_to_elf_v2.py`, using the `KMain` map lookup when available. The Phase 23 proof uses the separate `guidexos-x64` runtime and bootstrap. The converter emits ET_EXEC with raw-backed sections as `PT_LOAD`s at `ImageBase + RVA`. It omits zero-raw sections and the ELF section table. DOS/NT headers, `SizeOfImage`, section names and data-directory locators are absent from the loaded ELF. Its allocation starts at the first mapped segment, above the former PE header base. [Kernel build](../build.ps1), [converter](../Tools/pe_to_elf_v2.py)

| PE content | Evidence after conversion |
| --- | --- |
| Exception, unwind and GC/EH | Hosted `.pdata` at RVA `0xEB000`, size `0x76C8`, survives byte-for-byte. The exception directory locator is lost. Unwind, GC and EH bytes can survive in raw-backed sections, with no validated bounds for their reachable data. |
| Imports and IAT | The hosted fixture's 240-byte import directory and 1,144-byte IAT survive in `.rdata`. Their PE locators are lost and the loader applies no import fixups. |
| TLS | The hosted fixture's 40-byte TLS directory survives in `.rdata`. Its locator is lost. The loader supplies no TLS template initialization, index assignment or callback invocation for the image. The separate target retains the `_tls_index` prerequisite. |
| Base relocations | The NativeAOT fixture has none. A relocatable native fixture preserves its 12-byte `.reloc` block at RVA `0x5000`. The production ELF loader neither discovers nor applies it. |
| Registration locators | Managed and unboxing limits and the 14-slot callback table are linker/bootstrap inputs. The converter emits no bounded locator for them, `.pdata`, xdata, GC or EH data. |

Both hosted conversions preserved all five raw-backed sections at the expected addresses. Their runtime semantics were outside the conversion test. [NativeAOT conversion](evidence/R30/converted-hosted-audited.json), [relocation fixture](evidence/R30/converted-reloc-audited.json)

A separate PE preserves the pinned COFF manager's header/RVA model, but availability remains unproven. The `/fixed` response would require a collision-free reservation at VA `0x0000401000000000`. The `/fixed:no /dynamicbase` response has the same preferred base and would require a bounded relocation policy for the resulting image. Both ordinary links stop on `RhRegisterOSModule`. There is no production PE loader, supported PE module entry, import/TLS policy or PE-specific ownership transfer. The pinned manager requires a bounded PE view for its exception directory. R29's lazy fixups and TLS prerequisites remain open. [Pack link evidence](evidence/R30/pack-link/), [R29 runtime findings](BUILD_INFRA_R29_RUNTIME_CONTRACT_QUALIFICATION.md#separate-symbol-findings)

## Staging ABI and checks

BootInfo v1 stays 168 bytes. Its bit 6 advertises the `GXIM` appendix at offset `0x4200` of the existing five-page handoff allocation. Ordinary and BM1 `BootMemoryHandoff` sizes remain 16,488 and 16,688 bytes. Older loaders leave the flag clear. The v1 descriptor identifies ELF64 and records retention for the boot session. [C++ ABI](../guideXOSBootLoader/boot_image_staging.h), [C# ABI](../Kernel/Misc/BootImageStaging.cs)

| Offset | Width | Fields |
| --- | ---: | --- |
| `0x00` | 24 | Magic, version `1`, size `848`, ELF64 format, boot-session retention state, EFI memory type, segment and metadata counts |
| `0x18` | 56 | Physical base, exact allocation pages, first mapped VA, image bytes, mapped bytes, ELF entry and page-table root |
| `0x50` | 768 | Up to 24 segment records with VA, memory bytes, file bytes, permissions and a reserved field |

The loader records only ordered, page-aligned, disjoint `PT_LOAD`s with R, RX or RW intent and an entry in copied executable bytes. Unsupported legacy shapes leave the appendix absent. For ELF v1 the metadata count is zero. A future PE format needs an actual header base and owned header, section and metadata ranges, each checked against the permissions required by its readers.

Kernel entry checks the ABI, extents, arithmetic, legacy handoff, root and entry point. It requires unique `EfiLoaderData` coverage for the handoff, backing and tracked table pages. It rejects backing overlap with other recorded boot allocations. Every page across both spans is checked for its expected physical target and effective supervisor access. The permission comparison checks RX text, R/NX read-only pages, RW/NX writable pages, RO/NX gaps and a fully NX separate physical alias. It also requires CR0.WP and EFER.NXE. Invalid descriptors, ownership disagreement and missing, wrong or user-accessible translations stop entry on the advertised path. Permission disagreement logs the failed gate and retains the image for legacy kernel use. Even a matching walk is staging evidence only. [Kernel verifier](../Kernel/Misc/BootImageStaging.cs), [kernel entry](../Kernel/Misc/EntryPoint.cs)

The EFI map corroborates the trusted loader's allocation and cannot authenticate an independently forged record. The handoff checksum detects inconsistency. This single boot-session record has no generation or reissue protocol. The tests detect an untransferred lifetime, another root, reclaimed memory type and changed mappings. Reuse preserving every recorded value, additional aliases and runtime root transitions remain outside this early check.

## Qualification results

| Evidence class | Result |
| --- | --- |
| Production code with simulated EFI services | **25 checks** per configuration against `LoadElf` and `paging.cpp`. Both known aliases map code and data as physical address OR `0x3`, supervisor RWX. Allocation capture, padding, overlap and WX exclusion, and failed-load release pass. |
| Hosted kernel verifier | **38 checks** each in ordinary Debug and BM1 Release. The production C# verifier rejects bad shapes, overflows, overlaps, reclaimed memory/table ownership, missing aliases, wrong backing and user mappings. It detects W/NX, inherited NX, CR0.WP and EFER.NXE disagreement. |
| R21–R28 regression | R21 image and stack **97/13** checks and R22 allocation **20** per configuration. R23–R27, managed artifacts, Phase 19 and Phase 22 all returned 0. R28 ownership and quiescence pass. Authentic unwind reported **5,255 comparisons and zero failures** per run. Bounded and Windows-reference runs passed **69** checks each. |
| R29 source consumers | Rebuilt target-macro hosted manager tests pass both configurations, with **24 failed preparations** and **14 manager constructions and destructions** each. |
| Source-matched EFI builds | Ordinary and BM1 Release builds succeeded with v143 MSVC `14.44.35207`, Windows SDK `10.0.26100.0` and NASM. The first ordinary link hit `__chkstk` in `efi_main`. Capturing directly into the handoff pages resolved it. PE headers identify AMD64 EFI applications. |
| Runtime rebuild and link | Broad NativeAOT build exited **2** on Vxsort `DetermineSupportedISA` and watchdog `sys/wait.h`. Focused pack targets and private ILC exited **0**. Ordinary source and packaged links exit **1120** on `RhRegisterOSModule`. Diagnostic links also report `__imp_RtlVirtualUnwind`. All ILC invocations exit 0. |
| Full kernel artifact | Identity generation exited **1** on the missing Phase 29 build record. A read-only retry with the retained APP_MODEL record exited **1** on a byte mismatch with the R30 staged Phase 29 executable. The kernel publish was gated before invocation. The verifier compiled in the hosted project and the kernel's native object containing `ReadCR0` assembled separately. |
| Live pages and boot | No qualified, authorized EFI/kernel pair was available. No QEMU, QAC, physical or production boot was run. Live enforcement and later root retention remain unqualified. |

[Commands and blockers](evidence/R30/qualification-commands.txt), [EFI simulation](evidence/R30/efi-simulation.log), [hosted kernel checks](evidence/R30/kernel-hosted-bm1-final.log), [regressions](evidence/R30/regression-results.json), [source consumers](evidence/R30/source-consumers-rebuilt/results.json), [runtime rebuild](evidence/R30/runtime-build/build-results.json)

## ABI and candidate SHA-256

| Item | SHA-256 |
| --- | --- |
| C++ appendix ABI | `F6C6B60DE622D76C3D91B961BB407E6B72F325078D9300AD04BF653D1C5E54E7` |
| C# verifier and ABI | `7F870F88ABEE5248B69AD93616C4E88CDF9726713373055556FD9265D5E24066` |
| Ordinary Release EFI executable | `91562E2C11A821DBD4926045CD979626EBF3656785966190329CBFF1BDE724E7` |
| BM1 Release EFI executable | `C0133FC93467255760800F21FD4DDB2C6614F2CA6C7A0191CFA85E96B88B8E14` |
| Kernel native stubs object | `344DB8B7DC1866E9DFCECEC5C9BAF7E377A02FDA11AF590F0207AE9863D45E86` |
| Rebuilt workstation GC library | `30E13C383088F517D70AD9A1F2A9DE18E0C974FF5E9BEC6C52C468ACFE2EA84F` |
| Private ILC executable | `6440FFC241AD0ABFBB5855616F779DBB081911D3F44CB59FBA972A96978BB740` |
| Rebuilt runtime package | `C2D80D8221341651B5AB35851E476C313B3202A79161AEADBFEDFB5257BAD83D` |
| Runtime package manifest | `04A01B756D58A7E9B518DBD4BEE0619C6AC012821ED18263DFA0AD64E19BFB13` |
| R30 artifact manifest | `D2089E01521D2D12B74A708BFBA49A5CE7C0E8C1380E3708490ED17DDCBCCC0C` |

The runtime build used commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, MSVC `14.52.37025` and .NET SDK `11.0.101` for ILC. All 62 runtime overlay inputs rehashed after build. The package audit verified 27 archive entries and seven extracted native assets. Retained managed framework and host-tool inputs are recorded by hash. The artifact manifest covers outputs under `D:\dev\BUILD_INFRA_R30_LOADER_evidence` and source inputs. A separate checksum list covers the committed evidence copies. [Artifact manifest](evidence/R30/artifact-manifest.json), [evidence checksums](evidence/R30/SHA256SUMS), [toolchain hashes](evidence/R30/toolchain-hashes.json), [pack manifest](evidence/R30/runtime-pack/pack-r30.json)

## Recommended R31 objective

Establish a separately loaded PE contract before export integration. Qualify a collision-free fixed base or a bounded AMD64 relocation model along with target entry, import and TLS semantics. Tie bounded PE metadata locators to real allocation, RX/R/RW+NX mappings and retention across known aliases and scheduler roots. Verify the installed CR3 and EFI map with a source-matched, admitted pair and resource authorization.

Keep four runtime prerequisites independently gated.

- Carry the walked thread's retained stack bounds and writable saved-register locations through the real unwind consumers.
- Propagate failures for outgoing argument bounds, complete GC live-map decoding and EH decoding. Preserve failure atomicity and distinguish malformed EH data from end of enumeration.
- Establish target reader synchronization and scheduler quiescence before manager or image teardown.
- Validate and own the callbacks, managed/unboxing ranges and manager before one publication step. Qualify failure injection and rollback before exposing `RhRegisterOSModule`.
