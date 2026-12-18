# BUILD_INFRA-R23 — NativeAOT PE artifact qualification

**Outcome B — `R23_PE_FORMAT_FOUNDATION_ADVANCED`.** The private compiler reproduces an AMD64 COFF object. The baseline and relocatable target links stop at `RhRegisterOSModule`. No GUIDEXOS PE was produced. The native fixture qualifies bounded format operations only. No image was executed or registered.

## Baseline and preservation

- R23 starts at `464a012e47306a2d23be90807d89ff00154fca35` on `codex/build-infra-r23`. The R22 checkout was clean at that commit, with parent `b9ddb6800cdfa18b1f0f1516a25d39837dde0128`.
- BUILD_INFRA is separate from MODERN_INPUT, which was clean at `f41a59f3ee3f84d361cd25910398579ab91463d7`.
- The R23 checkout is `C:/Users/guideX/.codex/worktrees/build-infra-r23/guideXOSUEFI_BUILD_INFRA_R23`. Desktop attachment rejected it as unregistered. Git created the linked worktree.
- The read-only runtime is `D:/dev/guideXOSUEFI_BUILD_INFRA_R18/out/rt`, commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, tree `8efc9f610d91a6015e4773a51aaa85df8ceeca02`. Its 53 porcelain entries, or 55 with individual untracked files expanded, were unchanged. The COFF manager SHA-256 is `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`.
- Existing worktrees and outputs were preserved. R23 outputs are under its ignored `out/r23`. Test-created Python caches were retained under `out/r23/generated-cache` and tracked caches restored to the new checkout's starting bytes.

## Compiler and link trace

`Tools/PeContract/trace_target_link.ps1` reuses the source-matched R18 pack and the original proof's managed input. It verifies pinned input and manifest asset hashes, checks runtime status, recompiles with the private ILC, and attempts an ordinary isolated link. It requires the expected unresolved-symbol failure and absence of an executable. The `UserManagedProof` source project is unchanged from R18.

| Input | SHA-256 |
| --- | --- |
| Private `ilc.exe` | `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D` |
| Private ILC build record | `E2262011E2C12A4CE37964DACB9B7922E7BB5684A8EBA1C3162B55A92B6F14AA` |
| Target pack manifest | `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D` |
| Original ILC response | `B95D0D317D94A1812A362907C43C9B581C69C814F4834DD72C3ABCF88CC9257E` |
| Original link response | `4A4081A097542A7B0745A367CD9D79F59D87C8C809BACDA8775D5F9AE303A490` |
| Recompiled target COFF | `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E` |
| Target ILC map XML | `E23C3999FF1AB89815A7B3E5BCA3A65401BAADFED3FBF67A68B6879CBE7F1C66` |

The ILC response selects `--targetos:guidexos`, `--targetarch:x64`, `--runtimeknob:RUNTIME_IDENTIFIER=guidexos-x64` and `--dehydrate`. The private patch identity is `guidexos-ilc-target-v1`. The object is AMD64 COFF using the Microsoft x64 ABI.

MSVC 14.52.37025 links the generated object, `bootstrapper.obj`, `Runtime.WorkstationGC.lib`, `Runtime.VxsortDisabled.lib`, `standalonegc-disabled.lib`, `guidexos_nativeaot_pal_contract.obj`, `guidexos_link_shim.obj` and `zlibstatic.lib`. The original response specifies:

~~~text
/base:0x0000401000000000 /fixed
/NOLOGO /MANIFEST:NO /NODEFAULTLIB
/MERGE:.managedcode=.text /MERGE:hydrated=.bss
/INCREMENTAL:NO /SUBSYSTEM:CONSOLE /ENTRY:wmain /NOEXP /NOIMPLIB
/STACK:1572864 /include:g_guidexos_tls_anchor /IGNORE:4104 /OPT:REF /OPT:ICF
~~~

It also supplies `/OUT`, `/DEF` and `/MAP` paths. The isolated variant changes output paths, the regenerated object and `/fixed` to `/fixed:no /dynamicbase`. Both ordinary links fail with `LNK2019 RhRegisterOSModule` and `LNK1120`. The isolated link exits 1120 and produces no PE. Its response and log hashes are `ED70030688D6A01F0E7CDFC9C47F461E3AC679FBC01D860F3F9C5DB1DD0991FE` and `F242F93F1BEF13F0EA74FDDB76D12D03E18561C5B8D8D8D61ACF4FFB6423C072`.

The intended output is a console PE executable at the stated preferred base with a linker-selected `wmain` entry RVA. Actual PE32+ headers, image size, section RVAs, directory contents, relocation flags and entry RVA remain unknown for GUIDEXOS until a link succeeds. The production kernel still uses its separate Windows NativeAOT-to-ELF path.

## Independent native fixture

The MSVC C fixture `Tests/PeContract/native_relocation_fixture.c` contains a real absolute pointer and a non-leaf function. It is native-only, has no runtime imports, and is never executed. It was compiled with `/c /Od /GS- /Zl` and linked with `/nodefaultlib /entry:FixtureEntry /subsystem:native /machine:x64 /fixed:no /dynamicbase /nxcompat /base:0x0000000180000000 /incremental:no /Brepro`.

The PE32+ AMD64 image has subsystem 1, preferred base `0x180000000`, entry RVA `0x1030`, image size 24,576 bytes, 1,024 header bytes, section alignment 4,096 and file alignment 512. COFF characteristics are `0x22` and DLL characteristics `0x160`. It needs six 4 KiB pages before additional loader bookkeeping.

| Section | RVA | Virtual bytes | Raw offset | Raw bytes | Permissions |
| --- | ---: | ---: | ---: | ---: | --- |
| .text | 0x1000 | 0x64 | 0x400 | 0x200 | RX |
| .rdata | 0x2000 | 0x104 | 0x600 | 0x200 | R |
| .data | 0x3000 | 0x10 | 0x800 | 0x200 | RW |
| .pdata | 0x4000 | 0x0c | 0xa00 | 0x200 | R |
| .reloc | 0x5000 | 0x0c | 0xc00 | 0x200 | R |

The exception directory holds one 12-byte runtime-function entry. The relocation directory holds one 12-byte block with one AMD64 `DIR64` fixup and one `ABSOLUTE` padding entry. No import, delay-import, TLS or load-config directory is present. The debug directory is bounded and carries linker information.

The test stages the image at simulated bases `0x180100000` and `0x17fe00000`, independently constructs the expected image, and compares every byte. The pointer changes from `0x180003000` to `0x180103000` and `0x17fe03000` respectively. Negative tests cover overflow, underflow, unsupported types, malformed blocks and targets, fixed-base conflicts, aliasing and unchanged destination on failure. Fixed-base success uses a synthetic mutation of the native fixture. It supplies no evidence of a linked fixed-base GUIDEXOS image.

The `/Brepro` native image SHA-256 is `055AD3A88B3A3E756FB0B1E87820B772EAEF57B1E0D7A338D919F4DE42AD1BCA`. Its complete inspection is in [the native inspection](evidence/R23_NATIVE_PE_INSPECTION.json). The inspection file SHA-256 is `35BA9CD99C254FCCE297E02E045C0DBBF7A092CFC32CF0B1BD33DA37A5CA1198`.

## Imports and runtime dependencies

The proposed acceptance policy permits no PE imports, delay imports, bound imports or IAT. A nonzero directory blocks acceptance even if its contents appear empty. TLS and load configuration also block acceptance until a separate target contract is qualified. No firmware DLL resolver is assumed. EFI boot services are available only before successful `ExitBootServices`. Post-exit allocation, timing, threading, exception and OS services require independently verified target providers.

The target link uses static archives and `/NODEFAULTLIB` without Windows SDK libraries. The manifest lists no direct P/Invokes. The compiler map nevertheless contains 4 `PInvokeModuleFixup` and 39 `PInvokeMethodFixup` nodes naming Windows modules and methods. Their exact compiler names are recorded in the metadata audit. These are potential runtime resolution dependencies, separate from a PE import directory. The existing link shim includes name-based mappings and a placeholder module handle. It provides no general proof of Windows API semantics or post-exit support. The unresolved target link prevents inspection of final import or delay-import directories.

The Windows-hosted NativeAOT fixture has 11 import descriptors with 132 named imports across ADVAPI32, bcrypt, KERNEL32, ole32 and seven CRT API-set DLLs. The audit records every DLL and symbol. It also has TLS and load-configuration directories, no base relocations and a console subsystem. The same strict verifier rejects it with `Imports` under either policy. Its Windows API dependencies and host TLS are unqualified for guideXOS.

## NativeAOT metadata

The [metadata audit](evidence/R23_NATIVEAOT_METADATA_AUDIT.json) records source hashes, COFF section inventory, compiler map counts, hosted imports, linker symbols and the 14 callback slots. Its SHA-256 is `30491019591504D9409133038E4C9BB79AA5A02FD376F950C6B271FA13824065`. Generate it with `Tools/PeContract/audit_nativeaot.py` from the target object and ILC map plus the R19 hosted image and linker map.

The genuine target object contains 16,668 bytes of `.pdata`, 1,389 `.xdata` sections totaling 43,377 bytes, `.__managedcode`, `.managedcode$I`, `.unbox$M`, `.modules$I` and `.tls$`. The ILC map reports 1,304 `GCInfo` nodes, 58 `MethodExceptionHandlingInfo` nodes and 41 `UnboxingStub` nodes. GC metadata is associated with unwind data. The absence of a separately named `.gcinfo` section does not imply absence of GC metadata. These are object and compiler-map observations. COFF relocations and linker merging remain pending for the target.

The independent Windows-hosted NativeAOT PE has SHA-256 `D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C`. Its preferred base is `0x401000000000`, image size 999,424 bytes, entry RVA `0x987f0`, section alignment 4,096 and file alignment 512. The exception directory at RVA `0xeb000` is 30,408 bytes, or 2,534 runtime-function entries. Its `.text`, `.rdata`, `.data`, `.pdata` and `.rsrc` sections have RX, R, RW, R and R permissions respectively. The image has no relocation directory. The hosted linker map locates:

| Symbol | RVA |
| --- | ---: |
| managed code start / end bookends | 0x1000 / 0x38770 |
| unboxing start / end bookends | 0x9db90 / 0x9dd90 |
| classlib callback table | 0xbcba0 |
| module table start / end | 0x9e550 / 0x9e560 |

The table contains eight non-null callbacks and six null slots. The pinned bootstrap defines their order and supplies the half-open bookend ranges. The hosted consumer used the genuine Windows COFF manager to identify methods, decode GC roots and a typed EH clause. It used synthetic unwind overlays for specific tests. Full exception propagation, compacting GC, target registration and target execution remain unqualified.

The pinned manager locates the exception directory from DOS and NT headers and uses module-base-plus-RVA for runtime functions and associated metadata. Relocation of a PE preserves RVAs while absolute pointers need fixups. The native fixture tests this arithmetic, and the hosted fixed image cannot establish relocated NativeAOT behavior. The target object alone cannot prove linked GC/EH reachability, callback address validity or a usable target manager.

For future registration, derive ranges from linker-generated bookends and the callback table in a trusted build step. Bind their RVAs, sizes, count and ABI identity to the exact image digest in an authenticated manifest or an equivalent authenticated, bounded in-image descriptor. Validate containment, section permissions, disjoint code ranges, callback slots and executable targets against the owned image before deriving pointers. Validate all referenced GC/EH data with bounded consumers. A bare pointer supplied by the bootstrap is insufficient. The R23 verifier does not authenticate this descriptor or implement registration.

## Verifier and policy

`Tools/PeContract/pe_contract.h` provides allocation-free inspection of bounded file bytes and an isolated staging operation over caller-owned disjoint buffers. The hosted bridge and tests call these same routines. The report includes the first error, section layout, directories, preferred base, entry RVA, image size, runtime-function and relocation counts. `inspect_pe.py` adds SHA-256 and required page count. Source identity must be established separately.

The strict candidate accepts AMD64 PE32+ executable images with standard aligned headers and nonoverlapping readable sections, W^X, a file-backed executable entry and a bounded exception directory. It validates sorted runtime-function ranges and the supported AMD64 unwind opcode envelope. Chained unwind records are rejected. It bounds directories to file-backed section bytes and permits only exception, base relocation and debug directories. This is structural validation. It does not validate every GC/EH payload, unwind semantic, debug payload or registration range.

The candidate relocatable policy requires a non-stripped relocation directory with at least one `DIR64`. Blocks must be aligned, bounded and ordered. `ABSOLUTE` entries are padding. Targets must be file-backed, inside sections, nonoverlapping and outside the relocation directory. Delta addition and subtraction are checked before any destination write. Unsupported types fail closed. The fixed policy requires stripped relocations, no relocation directory and no dynamic-base flag. A chosen base different from the preferred base fails. The staging API receives a simulated address in hosted tests. It does not allocate or attest physical pages.

**Decision** — Prefer a relocatable target if a real source-matched link proves it and runtime semantics survive. The independent native fixture proves the linker and verifier can handle the supported fixups. The GUIDEXOS link failure prevents qualification of either target policy. A fixed-base fallback would require an actual reservation of the preferred virtual range and owned physical pages, with allocation or mapping failure on conflict. No guessed address is accepted.

## Qualification and builds

| Suite | Result |
| --- | --- |
| PE verifier | 58/58 Debug and 58/58 Release |
| Production LoadElf with simulated firmware | 15/15 each configuration |
| ELF allocation capture | 20/20 each configuration |
| R21 image / stack contracts | 97/97 and 13/13 each configuration |
| Phase 19 / Phase 22 / managed artifacts | 7/7, 2/2, 45/45 |
| Bounded unwind | 69/69 in bounded and Windows-reference builds, including 20 reference cases |
| Hosted finalizer context | 20/20 |
| Hosted authentic GC/EH consumer | Passed, with the limitations above |
| Release EFI loader | Built successfully, AMD64 EFI application, 52,224 bytes |

The rebuilt EFI loader SHA-256 is `7F5DE2E13BBBC78F767C44658FEEEF479450BC8CF0089003A12F1E8FBEA01B05`. It is a separate build artifact, with no new kernel or boot candidate. Existing warnings include EDK2 `_ReturnAddress` and compiler option overrides. The prior Debug `__chkstk` link issue remains outside this Release build. No QEMU, QAC or physical test was run.

Run `Tools/PeContract/run_pe_contract_tests.ps1` with a fresh `-OutputRoot` and the R19 `-HostedImage`. It builds the native fixture and both hosted bridges, runs the tests, and records hashes. Run `trace_target_link.ps1` with `-R18Root` and a fresh `-OutputRoot` for the target trace. Both scripts refuse to overwrite existing output directories. Hosted inspection can be run with `python Tools/PeContract/inspect_pe.py IMAGE --bridge DLL --base ADDRESS`. A failing policy returns a nonzero exit code.

## Future loader contract and R24

1. Read bounded source bytes and validate the PE policy, including all directory and section bounds.
2. Establish genuine source identity and authenticate the metadata manifest against the exact image.
3. Allocate owned physical pages and reserve the required virtual range, checking all conflicts.
4. Copy headers and file-backed sections, then zero-fill the remaining image memory.
5. Apply only validated relocations, or require the exact preferred base for a fixed image.
6. Reject unsupported imports, TLS, load configuration and other unqualified features.
7. Record the real allocation result, page count, purpose and virtual mapping in a loader-owned record.
8. Retain the image across the final memory map and `ExitBootServices`.
9. Establish section-specific RX, R and RW/NX permissions, including protected headers and metadata.
10. Deliver a versioned handoff descriptor bound to the owned allocation and image identity.
11. Have the kernel verify map coverage, bounds, permissions and ownership, and reserve the pages.
12. Derive authenticated metadata ranges and connect them to a future bounded, failure-atomic runtime registration path.

Firmware `LoadImage` is not assumed to load or manage an arbitrary NativeAOT executable. BootInfo v1 and the current ELF path remain unchanged.

**Recommended R24** — Resolve the target link and metadata prerequisites without a registration stub. Establish source-built GUIDEXOS code-manager requirements, eliminate or qualify the 39 lazy P/Invoke fixups, and prove the TLS model and real provider closure. Then produce and inspect an actual target PE under both candidate link policies, including its authentic linker ranges and callback table. Qualify a loader-owned allocation and versioned handoff only after these gates pass. `RhRegisterOSModule` remains unresolved in R23.
