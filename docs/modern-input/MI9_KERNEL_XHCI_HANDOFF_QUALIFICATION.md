# MI9-R1 — Kernel xHCI Handoff Qualification

**Date:** 2026-12-12 · **Outcome: C — `MI9_NATIVEAOT_BLOCKED`**

The MI8 physical EFI diagnostic remains accepted. MI9 adds hosted qualification for the copied firmware-to-kernel resource contract, memory-map coverage, and the opt-in kernel capability-read path. The production NativeAOT kernel cannot currently be built from this checkout, so no kernel-side or guest acceptance is claimed.

This work does not initialize xHCI, use DMA, create rings, manipulate ports, enumerate HID devices, or access UEFI Boot Services after `ExitBootServices`. No physical test was run by the coding agent.

## Repository identity and preservation

MI9 was created as an independent worktree at `D:\dev\guideXOSUEFI_MI9_KERNEL_HANDOFF`, branch `MI9_KERNEL_HANDOFF`, from the clean ISO1 packaging checkout at `cbfc390af69d6a170685230b040e2f7500d0b146`. The MI8 line is `f41a59f3ee3f84d361cd25910398579ab91463d7` → `97fa0f1be330d8d24c83f19be6884b8e28ca710c` → `2aa868e8b99e6d042c1081460775e30b65b4bd1d` → `ff9b29bd42f50221c80157e914236e1dd22f4004` → `cbfc390af69d6a170685230b040e2f7500d0b146`. These identify the recorded MODERN_INPUT, diagnostic, MI8 source-correction, and MI8 packaging revisions.

| Checkout | Branch / HEAD at inspection | Worktree |
| --- | --- | --- |
| `D:\dev\guideXOSUEFI_MODERN_INPUT` | `MODERN_INPUT` / `f41a59f3ee3f84d361cd25910398579ab91463d7` | clean |
| `D:\dev\guideXOSUEFI_OPUS_XHCI_DIAGNOSTIC` | `OPUS_XHCI_DIAGNOSTIC` / `97fa0f1be330d8d24c83f19be6884b8e28ca710c` | clean |
| `D:\dev\guideXOSUEFI_OPUS_XHCI_ISO1` | `codex/mi8-capability-validation` / `cbfc390af69d6a170685230b040e2f7500d0b146` | clean |
| `D:\dev\guideXOSUEFI_OPUS_XHCI_ISO1_MI8_SOURCE` | `codex/mi8-xhci-source` / `ff9b29bd42f50221c80157e914236e1dd22f4004` | clean |
| `D:\dev\guideXOSUEFI_BUILD_INFRA` | `BUILD_INFRA` / `6c3e8e5645787f30f015dbbc111289d41f067147` | clean |

The BUILD_INFRA checkout is divergent from the MI9 source line; their merge base is `829f8d565c10ad4d4aacfa96f8d49140dc768ba3`. Its files were inspected read-only. A live `git ls-remote` could not authenticate (`Permission denied (publickey)`); no push was attempted. Cached tracking refs observed during reconnaissance are not a live remote-state check, and no conclusion is made about whether the owner synchronized separately.

ISO1 v1.1, v1.2, their manifests, README files, and USB preparation directories remain in the original ISO1 checkout. MI9 did not rebuild or overwrite them.

## MI8 physical acceptance record

Record: **`MI8_PHYSICAL_ACCEPTED_SPARE_CAR_PC`**, based on the owner's supplied v1.2 physical evidence. [MI8_PHYSICAL_CAPABILITY_DECODER_VALIDATION.md](MI8_PHYSICAL_CAPABILITY_DECODER_VALIDATION.md) contains the decoder history and artifact provenance; its earlier v1.1 observation of 512 scratchpads is superseded by the accepted v1.2 result below.

The owner physically tested ISO1 v1.2 on SPARE_CAR_PC. PCI BAR agreement, firmware resource validation, and capability reads passed. The v1.2 launcher retained the diagnostic output.

| Register or property | Accepted value |
| --- | ---: |
| BAR0 base / width / aperture | `0xF7C20000` / 64-bit / `0x10000` bytes |
| xHCI version / CAPLENGTH | `0x0100` / `0x80` |
| Slots / root ports / interrupters | 32 / 21 / 8 |
| HCSPARAMS2 | `0x84000054` |
| Scratchpad Hi / Lo / count | 0 / 16 / 16 |
| Addressing / context size | 64-bit supported / 32 bytes |
| DBOFF / RTSOFF | `0x3000` / `0x2000` |

This accepts firmware-stage PCI/resource validation and read-only capability discovery only. It does not demonstrate kernel access after `ExitBootServices` or keyboard/mouse operation.

## MI8 correction carried into MI9

The MI8 scratchpad correction is already part of the starting packaging commit through source commit `ff9b29b`. Both C++ and C# interpret HCSPARAMS2 bits 25:21 as Scratchpad Buffers Hi and bits 31:27 as Scratchpad Buffers Lo, then compute `(Hi << 5) | Lo`. The SPARE_CAR_PC vector now has an explicit regression that checks the raw word and every reported value, including 16 scratchpads, 32-byte contexts, 64-bit addressing, DBOFF, and RTSOFF.

The existing resource parser accepts the firmware descriptor maximum only when it has one unambiguous interpretation: inclusive range end or EDK II low-bit alignment mask. For the mask form it checks power-of-two length and aperture-aligned base. Existing tests retain SARAH_DT's alignment-mask fixture and reject ambiguous, overflowing, or mismatched BAR resources.

## Loader/kernel handoff findings

- The loader queries `EFI_PCI_IO_PROTOCOL` before exit, reads PCI identity and BAR0, obtains the BAR resource descriptor, and copies values into loader-owned storage. The discovery path contains reads and protocol queries, not PCI configuration writes.
- The copied resource entry carries segment/BDF, vendor/device IDs, BAR index, address width, resource type and attributes, BAR configuration base, firmware base, aperture length, raw maximum, translation, and supported attributes. The C++ entry is 64 bytes; C# uses a sequential packed 64-byte entry with the same field offsets. The 528-byte extension contains a fixed header and eight entries. C++ static assertions and the hosted shared-fixture comparison enforce this layout.
- The version-1 `BootInfo` layout is retained. Its reserved extension pointer names the legacy boot-memory handoff; the PCI resource extension is adjacent loader-owned storage. The kernel checks the extension size and arithmetic bounds, requires its range to be covered by loader code/data descriptors, and reserves the handoff ranges from allocator reuse. No temporary EFI pool or protocol pointer is retained.
- Before `ExitBootServices`, the loader allocates an `EfiLoaderData` memory-map buffer, includes it in the identity mappings, obtains the final map, and copies the descriptors there. After successful exit it fills `BootInfo`; the kernel reads that copied map and makes no UEFI Boot Services or `EFI_PCI_IO_PROTOCOL` calls.
- Kernel validation matches the copied controller identity one-to-one against the kernel PCI scan, validates class/BDF/vendor/device identity, compares BAR0 base and width, and checks resource type, attributes, translation, aperture, arithmetic, and addressability. Invalid, incomplete, truncated, duplicate, mismatched, or overflowing resources stop before MMIO access.
- The MI9 kernel path adds bounded memory-map validation. It caps entries at 65,536, descriptor sizes at 40–4096 bytes, validates multiplication and address bounds, and requires every page touched by the requested access to be covered by EFI type 11 (`EfiMemoryMappedIO`). Any overlap with another memory type, malformed/unreadable descriptor, or missing page coverage blocks the read. The map never supplies or enlarges the BAR aperture.
- The current diagnostic requests only offsets `0x00` through `0x18` (seven capability dwords, total `0x20` bytes). `PageTable.TryMapMmioAccess` checks the trusted resource range, canonical/page bounds, PAT UC encoding, existing page-table conflicts, and empty target leaves before installing identity mappings. The PTEs are supervisor, read-only, NX, and UC; installation occurs only after all target pages pass preflight. Operational registers are not mapped for this diagnostic.
- The path is disabled unless the loader received the exact `--xhci-capability-probe` option. In the kernel it runs only for UEFI boot after `ThreadPool.Initialize` has enabled NXE. The log identifies `post-exit-boot-services`, mapping result and attributes, controller, validated BAR, decoded capabilities, final outcome, and first failure stage.

These are source and hosted-fixture findings. A running kernel has not yet demonstrated that the map pointer, page-table allocator, PAT state, or physical mapping works on a guest or physical machine. The memory-map adapter bounds-checks metadata and pointer arithmetic, then dereferences the loader-supplied map; it does not guard against an invalid mapped pointer. The production MMIO reader bounds-checks each read and then performs a direct `Native.ReadMmio32`; it does not convert a CPU page fault or a nonresponsive-bus condition into a recoverable read error. Hosted unreadable-map and `ReadFailed` cases exercise the reader interfaces only, not physical fault recovery.

## NativeAOT build readiness

**Production build and launch: blocked.** The SDK pin is 10.0.401 (`rollForward=disable`) and that SDK is installed per-user. The machine-wide default SDK is 11.0.101. The kernel project targets `net7.0`, `win-x64`, and references `Microsoft.DotNet.ILCompiler` `7.0.0-alpha.1.22074.1`; SDK identity alone does not supply the generated runtime and managed artifact inputs.

The supported read-only managed-artifact audit, `python Tools\ManagedArtifacts\managed_artifacts.py --stage before --audit-only`, failed closed at the missing record `out\dotnet\phase29-managed-notification\phase29-managed-notification-build.json`. `guideXOS\obj\ManagedArtifactIdentities.g.cs`, the Phase 23 runtime manifest and private `ilc.exe`, the Phase 29 build record, the final NativeAOT PE, and `kernel.elf` are absent from this checkout. The normal project includes the generated identity source and cannot produce a qualified kernel without the missing inputs. No identity source or fake record was generated.

The inspected BUILD_INFRA P23R15 report (`UEFI_P23R15_EXECUTION_CONTEXT_PAL.md`) records a 44-unresolved-external standard pinned-runtime link, no proof executable, and incomplete NativeAOT ThreadStore, execution-context, stack-provenance, and suspension support. Its P23R15 work uses a separate runtime source/overlay and is not integrated into the MI9 ancestor. In particular, the MI9 Phase 23 proof shim still contains permissive callback/target stubs; they are not proof of a functioning or safe production runtime. No Phase 23 runtime repair was attempted in this milestone.

A compile-only C# source pass succeeded with SDK 10.0.401 using a temporary `ManagedArtifactIdentities.Matches` implementation that always returned false: **142 warnings, 0 errors**. The temporary stub was removed. This pass checks managed-source integration only; it is not an identity audit, NativeAOT publish, linked kernel, or execution result.

Existing guest evidence consists of standalone EFI diagnostic/OVMF evidence only. There is no source-matched production kernel image, kernel hash, post-EBS kernel log, or QAC/QEMU qualification in MI9. No guest was launched because no genuine kernel executable was available.

## MI9 hosted regression results

| Hosted suite | Result |
| --- | ---: |
| C# xHCI discovery and memory-map validation | PASS, 185 assertions |
| Standalone UEFI probe | PASS, 26 cases / 160 assertions |
| C++ resource descriptor parser | PASS, 39 assertions |
| C++ firmware/kernel ABI | PASS, 149 assertions |
| **Total** | **PASS, 533 assertions** |

The MI8 baseline was 514 assertions; MI9 adds 19 C# assertions. Added cases cover the exact SPARE_CAR_PC register vector, scratchpad decoding, page-crossing MMIO coverage across adjacent descriptors, missing page coverage, non-MMIO overlap, zero-page and truncated descriptors, unreadable/missing map access, and first-failure reporting. Existing tests continue to cover malformed/truncated handoff contracts, invalid BAR resources, controller-identity mismatch, page-boundary plans, read-only access, and missing/inaccessible capability registers.

All hosted inputs are synthetic. The C# and C++ results do not prove hardware MMIO behavior or post-`ExitBootServices` execution.
The C# hosted harness targets `net8.0` and ran with the machine-wide SDK 11.0.101. The separate managed-source compile-only pass used the pinned per-user SDK 10.0.401.

## Preserved artifacts and hashes

SHA-256 values were rechecked in `D:\dev\guideXOSUEFI_OPUS_XHCI_ISO1`:

| Artifact | SHA-256 |
| --- | --- |
| ISO1 v1.1 ISO | `3496AEEAAA85F84A7A8CB507EDCE09E0D7766EAA4B6751D699CD7B83A718B5D4` |
| ISO1 v1.1 manifest | `5DD19E6357BD1430E39EF1C7FC7BA4FBE7F248EC797E904A268A04136E4F48C7` |
| ISO1 v1.1 README | `54E4F645FF3DCCF30B8EC5820BE47857874DFB8473CB63C573B7EF086602FF9A` |
| ISO1 v1.2 ISO | `24DCC93A345B42D94D857EBD252A6DBF38386F1F452BA21AE67032593F208AE7` |
| ISO1 v1.2 manifest | `308967B3E2E5743433EA173191FFF6A22968DF8B999E67F915EE2EF8890024EB` |
| ISO1 v1.2 README | `EE211D9FA3474977BE1029C5E0678EF4FCB796BD0B954821C2FD6E21AB7A8182` |
| MI8 xHCI probe EFI | `D5A3CA47FB250F4839B80CC01A559E7B29378082A3F058BC270C3863600D92E0` |

The v1.1 and v1.2 USB preparation directories are present. No MI9 kernel or bootable MI9 image exists to hash.

## Remaining work and next qualification

The exact next physical test is a source-matched, hash-verified NativeAOT kernel build packaged with the qualified loader in an isolated diagnostic image. Boot that image on SPARE_CAR_PC using a one-time UEFI entry with the exact `--xhci-capability-probe` option. Capture serial and retained console output and require a post-EBS diagnostic result, identity/resource validation, `mmio-map=success attributes=uc,read-only,nx`, and decoded values matching this acceptance record. Also verify an ordinary entry without the option does not run the diagnostic. Preserve the existing ISO1 v1.1/v1.2 packages and normal recovery entry. This physical test is for the owner; it was not performed in MI9-R1.

Recommended MI9-R2 scope:

1. Resolve the managed identity cohort and Phase 23 NativeAOT link/runtime blockers in their owning, isolated build workstream; capture source, toolchain, generated artifacts, and hashes.
2. Integrate only verified, source-matched build inputs, then produce and hash the real kernel, loader, and diagnostic image.
3. Obtain exclusive QAC admission before any guest launch; retain kernel-side logs that prove post-EBS reads. Proceed to the SPARE_CAR_PC test only after guest evidence and physical package review.
4. Keep xHCI initialization, DMA, rings, ports, and HID enumeration out of scope until a later explicitly qualified milestone.

No work was merged to mainline or pushed. The MI8 ISO checkout and BUILD_INFRA checkout were left unchanged.
