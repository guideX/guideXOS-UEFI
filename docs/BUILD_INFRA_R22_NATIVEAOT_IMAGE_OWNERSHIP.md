# BUILD_INFRA-R22 — NativeAOT image ownership

**Outcome: `R22_OWNERSHIP_FOUNDATION_ADVANCED` (B).** The selected forward
architecture is a separately loaded NativeAOT PE (option B), while retaining
the existing ELF kernel boot path. This is an architectural direction, not a
claim that a separable production module or its loader has been built. The
implemented increment captures the **existing ELF kernel backing allocation**
at the real UEFI allocation site. It is diagnostic, loader-local, and is not
an authoritative NativeAOT image record. There is no versioned NativeAOT
handoff, final-map qualification, code-manager registration, or guest proof.
The ELF record must never be relabeled as the separate PE allocation.

## Repository and input identities

R22 branch `codex/build-infra-r22` starts at R21 commit
`b9ddb6800cdfa18b1f0f1516a25d39837dde0128` in the shared BUILD_INFRA Git
repository. Its attached worktree is
`C:/Users/guideX/.codex/worktrees/build-infra-r22/guideXOSUEFI_BUILD_INFRA_R22`.
The R21 worktree and `MODERN_INPUT` remained clean; the latter is the separate
repository at `f41a59f3ee3f84d361cd25910398579ab91463d7`. R18–R21 worktrees
were not cleaned, reset, merged or rebased. The read-only R18 runtime source is
commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, tree
`8efc9f610d91a6015e4773a51aaa85df8ceeca02`, with 53 pre-existing overlay
entries. The COFF manager hash is
`867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`.
Python, MinGW, dotnet, Visual Studio/MSBuild, EDK2 headers and NASM were
available. The R18 compiler/pack and R19 hosted fixture were read in place.
The local commit containing this document is the ending R22 source commit.

## Actual pipeline and its limits

1. `build.ps1` publishes `guideXOS/guideXOS.csproj` with NativeAOT; the existing
   kernel project identifies `win-x64`. ILC produces COFF and the host linker
   produces a PE. The separate Phase 23 `guidexos-x64` targets also use COFF
   objects and PE linking but a GUIDEXOS runtime and different bootstrap.
   These two build targets must not be conflated.
2. The normal build invokes `Tools/pe_to_elf_v2.py`, with `Kernel.map`/`KMain`
   when available, otherwise the PE entry. Its prologue search is a heuristic,
   not a validated entry-point contract. It copies raw-backed PE sections into
   ELF `PT_LOAD`s at `PE image base + section RVA`, sets `p_memsz` to the
   larger of raw and virtual sizes, emits no ELF section table, and omits
   zero-raw sections. It emits no ELF relocation processing or PE headers and
   does not transform PE runtime metadata to ELF runtime metadata. The normal
   script copies `kernel.elf` to the ESP. No source-matched R22 kernel PE or
   packaged boot candidate was produced here.
3. `efi_main` opens `kernel.elf` and `LoadElf` allocates one contiguous
   `EfiLoaderData` span, zeros it, copies `PT_LOAD` file data into relative
   virtual offsets and computes the entry. It does not apply ELF or PE
   relocations. The loader maps the physical backing and requested ELF virtual
   addresses, creates its trampoline, stack and BootInfo v1, obtains a map/key
   and calls `ExitBootServices`, then transfers control via the trampoline.
   The EFI loaded-image protocol describes the bootloader, not the kernel.
4. The kernel entry checks the bootstrap descriptor and initializes/reserves
   its allocator, then calls `StartupCodeHelpers.InitializeModules` on its
   module table. That source path is not proof of the separate Phase 23
   runtime's initialization. The latter's bootstrap expects `RhInitialize`,
   `RhRegisterOSModule`, and `InitializeModules` in that order. The target
   manager/provider remains absent and is not implemented here.

The tracked historical `kernel_test.elf` (SHA-256
`FDD13FC9D53252B514D3CEFAA8F4F0142DE9EB97AD15BAE72F8B608B00666E12`)
has eight `PT_LOAD` segments and entry `0x10020918`; its exact producer and
corresponding PE have not been established for R22. It is not an R22 boot
candidate.

## Conversion and runtime metadata evidence

The reproducible `Tests/Phase23/inspect_pe_to_elf_conversion.py` experiment
uses the authentic **Windows hosted** NativeAOT GC/EH fixture from R19 (PE
hash `D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C`).
It is not a GUIDEXOS production image. All five raw sections `.text`,
`.rdata`, `.data`, `.pdata`, and `.rsrc` compare byte-for-byte to their
corresponding ELF segments at base-plus-RVA addresses. The fixture's PE
exception directory is RVA `0xeb000`, size `0x76c8`, inside its copied
`.pdata`; `.data` has a larger virtual than raw size. This fixture had no
zero-raw sections and no base-relocation directory. The converted ELF has no
section header table. The PE header and its exception-directory locator are not
copied as headers. Byte equality is not semantic qualification: ELF file
layout, section identification, mapped image base, and directory discovery
are different. Merely loading a `.reloc` blob, when one exists, would not apply
its fixups. The converted fixture is not registered or executed here.

Managed code and `.pdata` bytes in the tested fixture survive in raw segments;
NativeAOT `.xdata`/unwind, GC, EH and method-associated payloads may be in
copied sections, but their complete reachability and bounds are **not** proven
in the ELF. Method ownership relies on correct runtime-function lookup, not
just copied code. Managed and unboxing boundary symbols, classlib callback
table and count are linker/bootstrap contracts, not emitted as a validated ELF
registration descriptor. No production evidence establishes their preserved
ranges or callback lifetime. The hosted Windows consumer separately uses the
original PE and genuine manager to find methods, compiler GC info and an EH
clause; it cannot establish converted ELF or target semantics.

Pinned `windows/CoffNativeCodeManager.cpp` registration reads DOS and NT
headers at its module base and uses the PE exception data directory. The code
manager uses `moduleBase + RVA` for runtime functions, unwind and EH data;
it invokes Windows unwind facilities and contains unbounded reads. The
converter omits the mapped PE header and `LoadElf` starts at the lowest
segment, so feeding that allocation base as a PE module base is incorrect.
Retaining equal section bytes and preferred virtual addresses does not repair
that contract. A correct ELF-native approach would require an explicitly
specified metadata adapter/format, valid virtual image-base semantics, and a
bounded code-manager adaptation with GC/EH failure handling; none is proven.
The existing code manager cannot directly consume this ELF.

## Architecture decision

| Consideration | A: ELF-native module | B: separately loaded PE, selected direction |
| --- | --- | --- |
| Format and metadata | Existing kernel path; converter discards PE discovery headers. A new bounded representation and manager adaptation are necessary. | Keeps the pinned manager's expected PE headers, directories and RVAs, subject to validated mapping and eventual bounded manager work. |
| Loader and compatibility | Fewer new loading components, but existing ELF loading has no relocations and RWX mappings; semantic conversion work is substantial. | Requires genuine PE allocation/loading, sections, relocations/import policy, lifetime and a protected handoff. Existing ELF boot remains unchanged. |
| Toolchain and reproducibility | Existing converter can reproduce raw-byte copying, not runtime interpretation. | Must prove a GUIDEXOS module can be produced and linked separately with supported startup and callbacks. Existing target link response uses `/fixed`; the hosted fixture also has no relocation directory. Relocatability must not be assumed. |
| Ownership and testing | Current kernel backing is observable, but not an authenticated PE image or complete runtime metadata contract. | A PE allocation can have its own event-derived identity and explicit ranges; no PE loader or such ownership proof exists yet. |

B is chosen because the unadapted pinned manager requires a PE image and the
current ELF cannot safely satisfy that contract. This does **not** prove that a
separate NativeAOT module can be built or integrated safely: fixed versus
relocatable output, preferred virtual-address conflicts, linking/startup,
imports, ABI, metadata and lifetime are gates. Reconsider the decision if
those gates cannot be met or a bounded ELF adapter is actually qualified.
Do not add an arbitrary PE loader or run a second copy of kernel code to
paper over those gates. Option B currently has no implementation beyond the
shared prerequisite of observing a real loader allocation.

## Production increment and provenance

`guideXOSBootLoader/elf_allocation_capture.h` defines a **loader-local**
allocation observation: returned physical base, requested page count,
`EfiLoaderData` type, `KernelElfBacking` purpose, lowest ELF virtual address,
and byte span. `LoadElf` creates it immediately following its successful
firmware `AllocatePages`, using exactly that call's arguments and result;
only a completed load returns it to `efi_main` for diagnostics. Checked
half-open arithmetic rejects zero/misaligned/overflowing ranges, wrong memory
type and inconsistent page rounding. Header stride smaller than the program
header, file size larger than memory size, and overflowing segment addresses
or file extents fail before image allocation. A failed segment read/seek or
out-of-range entry releases the image pages. These checks are partial ELF
hardening, not a full hostile-ELF parser, relocation validator, or allocation
ledger. The record contains neither per-segment file-backed/zero-fill ranges
nor metadata ownership; the loader still zeros its span then copies the file
bytes. The CPU and platform can still have incompatible mapping assumptions.

The production site is the provenance of this particular observation; a
caller-created identical struct is forgeable and `RecordKernelElfAllocation`
alone proves nothing. The hosted firmware callbacks simulate the firmware call;
they do not authenticate actual firmware. The output record is cleared on entry and no record is returned on failure.
This captures neither a PE nor a runtime registration credential.

## Handoff, memory map, permissions and stack

BootInfo v1 and the existing `BootMemoryHandoff` layouts are unchanged. No
versioned sidecar, pointer discovery, integrity mechanism, descriptor mutation
check, or absent-PE negotiation was implemented. The diagnostic record is
not passed across the trampoline. Absence of a separate PE is the normal
current state, and no code attempts NativeAOT image registration from it.
R21's staged descriptor remains a hosted consistency model only.

The existing `ExitBootServicesWithMemoryMapInBuffer` captures a fresh map,
copies it and retries a stale key. The accepted map is handed to the kernel;
no R22 code cross-checks this new observation against the final accepted map,
checks overlap or proves retention after exit. Existing source reserves the
kernel physical/virtual spans, stack, BootInfo, map and page-table pages in
its UEFI allocator before ordinary allocation. This is source-level evidence,
not verification of the final runtime map or every reclamation path. The
loader's mapping builder explicitly maps ranges writable and executable;
segment-specific RX/RO/NX, writable-data separation and invalid mapping
transitions are not qualified. No cryptographic attestation is claimed.

The existing bootstrap stack comes from a separate 128-page `EfiLoaderData`
allocation with fallback, and its identity writable page mapping is walked
before making the descriptor. The trampoline selects its top; kernel checks
owner, generation, CR3 and current RSP and reserves the range. The C# check
itself does not corroborate EFI-map coverage, no guard pages are established,
and later mapping/retention remains unqualified. General runtime worker and
managed-thread stacks need independent per-thread allocations, owner and
generation matching, accessible and guard boundaries, transition tracking,
final-map retention and later mapping validation. Bootstrap evidence does not
extend to them.

## Qualification and negative coverage

| Evidence | Result and scope |
| --- | --- |
| Real `LoadElf` compiled with simulated UEFI services | 15/15 Debug and 15/15 Release, including successful allocation/capture, loaded and zero-filled bytes, bad magic, truncated headers/segment, allocation failure, malformed header stride, file/memory mismatch, arithmetic overflow and failed-read release. No actual firmware. |
| Allocation capture helper | 20/20 Debug and 20/20 Release; checked arithmetic and contradictions using hosted inputs. Forged mutually consistent inputs remain indistinguishable. |
| R21 image / stack hosted contracts | 97/97 and 13/13 respectively in each Debug and Release; simulated ledger/map, no PAL integration. |
| Phase 19 / Phase 22 / managed artifacts | 7/7, 2/2, 45/45. |
| Bounded unwind | 69/69 each Debug and Release, bounded and Windows-reference builds; reference compares 20 cases. Hosted only. |
| Finalizer/context | 20/20, Windows worker/fiber fixture only. |
| Authentic hosted GC/EH consumer | Passed against the pinned Windows manager and compiler-produced fixture; synthetic unwind overlay, no target integration, compacting GC or full EH propagation. |
| UEFI build | Release source loader built successfully with warnings. Debug link failed on `__chkstk`; unchanged R21 source reproduced the same failure using isolated outputs. |
| GUIDEXOS target proof link | Reproduced R21 Phase 23 UserManagedProof link with separate output: expected `LNK2019 RhRegisterOSModule`, `LNK1120`; no `/FORCE`, no provider, no target executable. This is not a new kernel build. |

Absent/unsupported PE, full ELF identity and truncation, relocation targets,
forged ownership, overlaps, inconsistent map entries, permission changes,
stale/mutated handoff, metadata containment, missing retained pages and
owner-mismatched runtime stack cases are **not** qualified on an R22
production NativeAOT image/handoff path: that path does not exist. R21 hosted
negative tests cover some analogous inputs but do not stand in for it. The
actual-loader tests are restricted to their listed checks. No QAC admission,
QEMU/OVMF or physical test was attempted: there is no independently qualified
source-matched loader/kernel candidate. No boot or post-exit diagnostics were
captured. The release loader binary alone is not a boot qualification.

## Evidence hashes and next milestone

Ignored R22 evidence is under `out/r22` and is not a release package.

| Artifact | SHA-256 |
| --- | --- |
| Release EFI loader | `44648751E2146C0D11463FEA3F47A15A35B0A19819B953BBD5DF5EF326AC73D9` |
| Production loader harness Debug / Release | `4074B1E02D5536FF76D46BABE1366E38BBCD23C4FA54C75216C530970455CA65` / `B189FE949D9A40143B2D772DEE9546A71E4802AF2D2470DB8C8366E7D96E2D71` |
| Capture helper header | `CA3D0675D93233913A32BDDBBCBA2B62B669C817C6E578166D4A85367598D4A2` |
| Converted hosted ELF | `FBCF9EE3A13419328814D5705F0BFEEB2B5B4BFAD11287C57D17B6431FF33705` |
| Target link response / log | `932D19A7ADC18455C9D167A0E8FF5BB07E6DF90D6BE17E98CBC144A02EEBFFA8` / `DF19344C4241B60F907528D307F95CE0B8ED384C3F4B554FA96792694E90D8A8` |

R23 should first demonstrate, without bypassing unresolved symbols, a
reproducible *separately loadable* GUIDEXOS PE module design and its actual
preferred-address/relocation and import policy. Define how its managed and
unboxing ranges and 14-entry classlib table are located and retained. Then
implement a bounded PE allocation/load path and an explicitly negotiated,
versioned sidecar backed by real allocation events, followed by map/permission
and kernel reservation checks and source-matched guest qualification. Only
after that can bounded COFF metadata consumption, unwind, GC/EH failure
propagation and failure-atomic manager publication be addressed.
`RhRegisterOSModule` remains unresolved throughout this milestone.
