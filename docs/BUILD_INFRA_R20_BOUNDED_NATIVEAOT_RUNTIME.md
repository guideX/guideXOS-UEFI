# BUILD_INFRA-R20 — Bounded NativeAOT Runtime Foundation

**Outcome: `R20_RUNTIME_CONTRACT_BLOCKED` (C).** R20 reproduced useful hosted
NativeAOT GC/EH and bounded-unwind evidence, and verified the loader/runtime
boundary against the actual source. It did not find a loader-attested PE image
extent for the NativeAOT module. The production UEFI path loads `kernel.elf`,
while the Phase 23 NativeAOT bootstrap expects a PE/COFF module and receives
only its base pointer and linker ranges. The existing COFF manager still has
unbounded metadata reads and Windows unwinding calls, and its GC/EH APIs cannot
carry the required failure status. No target manager or `RhRegisterOSModule`
provider was added.

## 1. Repository and source identities

- R20 branch: `codex/build-infra-r20`.
- Starting commit: `227f9bffa97d7f523a0c8847ccf6154b8da157e7`, the accepted R19
  commit. Its parent is R18 commit
  `465005c69665bc2599c2a3ac9e740029a77895d0`.
- R20 worktree: `C:\Users\guideX\.codex\worktrees\build-infra-r20\guideXOSUEFI_BUILD_INFRA_R20`.
- The previous R19 checkout remains at
  `D:\dev\guideXOSUEFI_BUILD_INFRA_R19`, branch `codex/build-infra-r19`,
  commit `227f9bffa97d7f523a0c8847ccf6154b8da157e7`.
- The active `MODERN_INPUT` checkout was observed at
  `f41a59f3ee3f84d361cd25910398579ab91463d7` and was not used for R20 edits.
- Pinned `dotnet/runtime` source: commit
  `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, tree
  `8efc9f610d91a6015e4773a51aaa85df8ceeca02`. The preserved source checkout is
  `D:\dev\guideXOSUEFI_BUILD_INFRA_R18\out\rt`; it had 53 pre-existing
  Phase 21–23 overlay status entries. R20 did not modify that checkout or add
  a runtime patch.
- The pinned COFF manager source hash is
  `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`.
- Private ILC SHA-256 remains
  `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`.
- Existing Phase 23 runtime-pack manifest SHA-256 remains
  `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`.
- The existing `NU1903` advisory for ILCompiler 9.0.0 remains recorded in the
  prior restore evidence. R20 neither suppressed it nor changed the pinned
  toolchain.

`Tests/Phase23/audit_r20_loader_attestation_boundary.py` records these source
facts. Its result is a source audit and is explicitly not loader, runtime, or
memory-safety qualification.

## 2. Loader-attested image boundary

The checked-in UEFI loader does not currently load a NativeAOT PE image:

- `guideXOSBootLoader/main.cpp:671` opens `kernel.elf` with `LoadFile`, then
  `main.cpp:681` calls `LoadElf`. `guideXOSBootLoader/elf.cpp` parses and maps
  ELF `PT_LOAD` segments and returns the kernel allocation base and span.
- `main.cpp:1026–1036` obtains `EFI_LOADED_IMAGE_PROTOCOL` for the current
  `ImageHandle` to map the bootloader's own EFI image. Those `ImageBase` and
  `ImageSize` values do not describe `kernel.elf` or a NativeAOT PE module.
- `guidexOSBootInfo.h:91–94` defines BootInfo v1's `Reserved[3]` as kernel
  physical backing, kernel virtual base, and a `BootMemoryHandoff` pointer. It
  has no NativeAOT image descriptor, managed-code range, unboxing range, or
  PE metadata extents.
- The pinned NativeAOT bootstrap derives `osModule` from
  `PalGetModuleHandleFromPointer((void*)&NATIVEAOT_ENTRYPOINT)` and passes that
  base plus linker-defined ranges to `RhRegisterOSModule`. It does not pass an
  independently verified image size or an owner/lifetime descriptor.

The Phase 23 `target_pe_preflight.h` checks the structure of a caller-supplied
`ImageView`. It validates PE32+ AMD64 headers, section/table extents, executable
ranges, the exception directory and selected unwind-record shapes. Its result
is `ValidatedForStaging`, and it explicitly leaves
`GcEhMetadataValidated`, `ManagerConstructionAllowed`, and
`PublicationAllowed` false. A syntactically valid PE header and a caller-chosen
`AccessibleSize` do not authenticate the backing allocation, its loader, or its
lifetime.

### Minimum R21 loader contract

Before a target manager can read the image, R21 must provide an immutable,
versioned descriptor from a trusted loader/bootstrap path. Managed code must
not be able to establish the descriptor merely by supplying a pointer. The
descriptor needs, at minimum:

1. `Version`, `Size`, architecture, image format, a loader-owned image identity,
   the actual mapped base, and the actual mapped size. These extent values must
   come from the UEFI loaded-image protocol when it loaded the target PE, or
   from an explicit PE loader that owns and verifies the allocation. The
   current ELF path cannot attest a PE image by reinterpreting its ELF span.
2. Half-open ranges for PE headers and section table; managed executable code;
   unboxing stubs; exception directory and `.pdata`; all reachable unwind data
   in `.xdata`; and NativeAOT GC/EH payloads. The ranges must be derived by
   parsing this particular mapped image, with each subordinate range checked
   against the authenticated allocation or an explicitly enumerated,
   runtime-owned metadata span.
3. An owner and lifetime record that prevents image/unboxing metadata from
   being freed or reused while the code manager, GC, stack walker, or exception
   runtime can hold references. The current runtime has no verified manager
   unload path, so the initial contract must retain these pages for the runtime
   lifetime.

The descriptor version and a checksum/magic are format checks, not provenance.
The loader must create it from the actual allocation and validated loader
structures. The runtime must obtain it through trusted bootstrap state and
compare its image identity/base to the module being registered. No fixed image
address, section order, section name, or one test binary may be assumed.

Every range uses checked arithmetic and `[begin, end)` semantics. Reject empty
required spans, wraparound, out-of-image pointers, truncated headers/tables,
malformed virtual/raw section layouts, duplicate or overlapping records where
the format forbids them, and sections whose declared extents are inconsistent
with the loader mapping. Parse the exception directory and validate the full
runtime-function table before using any entry. Validate chained unwind records
recursively with cycle/depth limits. A bounded metadata reader must return
distinct statuses for valid data, truncation, invalid offset, overflow,
unsupported encoding, and inconsistent table/section boundaries.

## 3. COFF metadata reads

The pinned `CoffNativeCodeManager.cpp` is authoritative for the existing
implementation. `GetUnwindDataBlob` at line 117 derives a pointer from the
module base and a `RUNTIME_FUNCTION`; the method-table lookup, unwind paths,
GC-info decoder, and EH parser continue from raw pointers. The manager reads
the PE exception directory at registration (`:1179–1200`) and relies on
`RUNTIME_FUNCTION` entries, unwind data, GC-info pointers, associated-data
offsets, and encoded EH clauses without an image-view/status parameter.

Existing staging preflight is useful but incomplete for production:

- it does not authenticate the image allocation or owner;
- it does not turn `GcInfoDecoder` and EH variable-length parsing into bounded
  reads with a status result;
- it does not validate every chained record, handler payload, funclet-to-parent
  relation, or associated-data target before any consumer can dereference it;
- it does not replace the direct reads in the genuine manager.

R21 should pass one validated image view to all table, unwind, GC, and EH
readers. A malformed record must stop the operation with a specific error; it
must never be interpreted as an empty root set or a normal end of EH clauses.

## 4. x64 unwind implementation and support

The existing hosted evaluator is in
`Tools/Phase23/x64_unwind_bounded.h`; its status-bearing stack adapter is
`Tools/Phase23/bounded_runtime_walk.h`. The adapter requires bounds belonging
to the walked thread, an accessible stack mapping, and commits the caller
context/register locations only after a successful unwind. Tests cover stack
allocation, frame-pointer setup, saved integer and XMM nonvolatile registers,
nested frames, prologue boundaries, common epilogue forms, image bounds,
arithmetic overflow, invalid stack bounds, and atomic failure.

This evaluator is not called by the pinned target COFF manager. The manager's
AMD64 outgoing-argument and frame-unwind paths call `RtlVirtualUnwind`
(`CoffNativeCodeManager.cpp:585`, `:617`, `:778`, `:811`, `:914`, and `:952`).
The GUIDEXOS shim does not supply a `RtlVirtualUnwind` veneer, and Windows
kernel32/ntdll unwinding must not be used after the UEFI transition.

The standalone evaluator passed its 69 cases in both Debug (`-O0 -g`) and
Release (`-O2 -DNDEBUG`) builds; the Windows-reference mode compared 20 cases
to `RtlVirtualUnwind` in each build. This is strong evaluator evidence, but its
synthetic image/stack fixtures do not establish authentic NativeAOT target
stack walking. Handler flags, chained unwind records, and machine-frame forms
are rejected as unsupported by the existing preflight/evaluator tests; this is
not sufficient evidence that all genuine NativeAOT unwind encodings are
supported.

Stack provenance is also absent. The prior P23R7 source overlay deliberately
returns failure from `PalGetMaximumStackBounds` because the loader/kernel does
not provide authoritative per-thread stack descriptors. The hosted stack
adapter checks accessible bounds but cannot prove committed pages in the target
address space. No frame read may be enabled in the target until the walked
thread has an owner-matched low/high allocation and an accessible-page range.

## 5. GC/EH failure propagation

`ICodeManager::EnumGcRefs` returns `void` (`ICodeManager.h:258`), so the
collector cannot distinguish a complete scan from a decoder failure through
that interface. The hosted `gc_enum_status_adapter.h` tracks invalid metadata,
stack bounds, roots, and callback failures, but the pinned `GcEnum.cpp` and
COFF manager do not use it. A target collection is not safe if any frame's
roots could not be read; the collector must stop before relocating or resuming
the mutator.

`EHEnumInit` and `EHEnumNext` return `bool` (`ICodeManager.h:281–283`). `false`
cannot distinguish normal enumeration exhaustion from malformed handler data
or a failed metadata read. EH lookup and exception propagation need an
internal tri-state/status channel, and must fail closed on malformed clauses
or funclet associations.

R20 makes no API change because the target manager is not safely constructible
without the loader/image and stack contracts. If R21 cannot complete a broad
public ABI change, it should add the smallest internal status-bearing path and
make every caller stop before unsafe GC/EH work continues. A debug assertion
alone is not an acceptable Release-build failure policy.

## 6. Authentic NativeAOT qualification evidence

R20 reran the R19 hosted fixture consumer against the genuine Windows
`CoffNativeCodeManager` archive and compiler-emitted NativeAOT code/GC/EH data.
It found `Main`, `Outer`, `Inner`, `CatchFixture`, and `ThrowingCall`; enumerated
register and stack roots at safepoints; traversed nested frames; and verified
six writable root-location updates. It rejected control PCs outside the
managed range, injected callback/root/unwind failures, found one typed catch
clause, and associated its catch funclet.

This is hosted Windows-manager evidence. It does not execute the GUIDEXOS
manager, a real compacting collection, target root relocation, or full
exception propagation. The nonvolatile R13 probe overlays test-only unwind
records while retaining authentic GC-info bytes; it is explicitly diagnostic
synthetic unwind evidence and is not counted as authentic NativeAOT unwind
qualification. Thus R20 has not established authentic bounded unwind,
authentic target saved-register restoration, or safe target GC/EH failure
propagation.

## 7. Build and regression results

| Check | Result | Scope |
|---|---:|---|
| Phase 19 prerequisite suite | 7 passed | Existing toolchain/source gates |
| Phase 22 prerequisite suite | 2 passed | Existing pack-input/build-record gates |
| Managed-artifact suite | 45 passed | Existing managed build/staging audits |
| Bounded x64 unwind, Debug | 69 passed | Bounded-only hosted evaluator |
| Bounded x64 unwind, Debug reference | 69 passed; 20 comparisons | Hosted `RtlVirtualUnwind` reference |
| Bounded x64 unwind, Release | 69 passed | Bounded-only hosted evaluator |
| Bounded x64 unwind, Release reference | 69 passed; 20 comparisons | Hosted `RtlVirtualUnwind` reference |
| Hosted NativeAOT COFF consumer | Passed | Authentic Windows manager, code, GC roots, and EH clause; target integration false |
| Hosted finalizer/stack-context suite | 20 passed | Windows workers/fibers only; no NativeAOT ThreadStore attachment |
| R20 loader-attestation source audit | Passed as a blocker audit | Confirms missing descriptor; not runtime qualification |

The existing target-specific NativeAOT GC/EH object from R19 is AMD64 COFF,
981,192 bytes, SHA-256
`1C5D85F7D45978836E5DEB38F78600F32559F618CA7ADACCA48EEE0DEFE67B0A`. It is
not a final PE image. R20 reran the ordinary link using the accepted R18
Phase 23 target package inputs, changing only `/OUT` and `/MAP` to the R20
evidence directory. The result is the expected:

```text
bootstrapper.obj : error LNK2019: unresolved external symbol RhRegisterOSModule referenced in function wmain
fatal error LNK1120: 1 unresolved externals
```

No executable was produced. `/FORCE:UNRESOLVED` was absent. No new target
runtime object or pack was produced because the prerequisites above remain
unverified. No QEMU or QAC was run.

R20 also ran PowerShell parser checks over the repository scripts and
`git diff --check`; all 76 PowerShell scripts parsed without errors. No fixture
package restore or toolchain update was performed.

## 8. Evidence artifacts and hashes

| Artifact | SHA-256 | Meaning |
|---|---|---|
| Existing Phase 23 manifest | `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D` | Accepted R18 target pack manifest |
| Private ILC | `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D` | Pinned private compiler |
| Hosted NativeAOT PE fixture | `D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C` | Authentic hosted PE/GC/EH fixture |
| Hosted Windows `Runtime.WorkstationGC.lib` | `0E6A134AD4150CD604317A47860DAE82EB30AAE4D9CDB14144E06454E7BB1948` | Genuine Windows COFF manager used by consumer |
| R19 GUIDEXOS NativeAOT COFF object | `1C5D85F7D45978836E5DEB38F78600F32559F618CA7ADACCA48EEE0DEFE67B0A` | Object-only target fixture, not a PE |
| R20 loader-boundary audit JSON | `F3D0DD66B84F3923CEC2BA450E44EE8E6D5A09249425D4B411B7713AE053DB20` | Pinned source evidence; explicitly reports the blocker |
| R20 hosted consumer result JSON | `E6914C5E42915AE809F7F8464D007BC4947FF4ECB682276F3FFE42D75357206C` | Authentic Windows-manager consumer result; target integration false |
| R20 hosted consumer executable | `2E05B999168B8721799F71ED996B97FCC02AD4A14D8E91873870BCC340626D73` | Rerun of authentic hosted manager consumer |
| R20 hosted finalizer result JSON | `5302EB50C485950193C453284ECC786804361582B9BCE1310458BFAB3961E65A` | 20 hosted stack/fiber ownership checks |
| R20 hosted finalizer executable | `4E66D16143E5F48C521E05C57908E5EC01D0008556FA42D4BB71C2C535104F26` | Hosted Windows only; no target ThreadStore |
| R20 ordinary link response | `BE47FE202E94C69513B47FCA479B4BA47C0099D415A13BDE9AD8313AC8C83ED2` | R18 input set, output/map redirected to R20; no `/FORCE` |
| R20 ordinary link log | `B58C344C6A7C9F1C53ADD51BC174F702E5319AEC3E34E357526ADF20E9F65B0D` | Expected unresolved `RhRegisterOSModule` |

R20 generated logs and JSON remain under its ignored `out\dotnet` directory.
The source audit result records hashes for the loader, ELF parser, BootInfo,
NativeAOT bootstrap, and PE preflight source files.

## 9. R21 registration and publication prerequisites

R21 must keep registration disabled until the following are complete:

1. Select and implement the real PE load path for the NativeAOT module; pass a
   versioned loader-owned image descriptor that covers allocation, section,
   code, unboxing, `.pdata`, `.xdata`, GC/EH ranges, identity, and lifetime.
2. Provide exact per-thread stack owner, allocation bounds, and accessible-page
   bounds to the NativeAOT runtime for bootstrap, worker, and suspended-thread
   walks. Reject unsupported transitions until they have their own descriptor.
3. Adapt the genuine COFF manager so every PE/COFF, unwind, GC, EH, associated
   data, and funclet read uses the bounded image/stack views. Wire the bounded
   x64 evaluator into the actual manager and qualify its supported operations
   against compiler-produced NativeAOT functions.
4. Add status-bearing GC and EH internal paths. A GC metadata/root/unwind error
   must stop collection before it can omit roots; EH must distinguish end of
   clauses from malformed data and propagate failure to the exception boundary.
5. Prepare the manager, copied/validated range tables, unboxing registration,
   callback table, and all allocations before publishing any pointer. Validate
   duplicates and overlaps and unwind every preparation failure without
   externally visible state.
6. Audit all code-manager and unboxing readers. Publish one immutable
   registration state under a runtime lock or an atomic release/acquire
   protocol, with stop-the-world/quiescence or reference pinning that prevents
   readers from seeing partial state or freed image pages. Define the one-image
   rule, no-unload lifetime, and duplicate behavior explicitly.
7. Run authentic target-compatible positive and malformed-input tests for
   method lookup, unwind, nested managed frames, register restoration, roots
   and root updates, typed EH clauses, invalid control PCs, truncation,
   corrupt unwind records, invalid stack bounds, and status propagation.
   Hosted Windows-manager fixtures remain comparative evidence only.

Reversing the existing `RegisterCodeManager` and
`RegisterUnboxingStubs` calls is insufficient: the first publishes ordinary
runtime fields, the second can fail while allocating, readers have no joint
transaction, and the manager retains raw pointers into image/code metadata.

## 10. Exact remaining blockers

- The loader currently supplies ELF kernel bounds, not a loader-attested
  NativeAOT PE/COFF image descriptor.
- The target COFF manager is absent from the GUIDEXOS runtime archive; the
  upstream implementation still depends on `RtlVirtualUnwind` and unbounded
  PE/GC/EH pointer reads.
- Target stack bounds and accessible pages are not available from the PAL; the
  fail-closed P23R7 implementation returns failure.
- The bounded evaluator is hosted/staging code and has not unwound authentic
  NativeAOT frames in the target manager. Chained/handler/machine-frame forms
  remain unsupported by its current validation path.
- GC enumeration has no production error return, EH cannot distinguish error
  from exhaustion, and the hosted status adapter is not integrated into the
  target collector or manager.
- There is no failure-atomic, reader-safe manager/unboxing publication path.
- The ordinary target link must continue to fail on unresolved
  `RhRegisterOSModule` until these prerequisites are implemented and qualified.

No fuzz/property-based run was added in R20: it introduced no production
metadata reader to fuzz. The existing bounded evaluator and PE preflight
negative cases cover truncation, invalid offsets, overflow, unsupported unwind
forms, and inconsistent table/range layouts; fuzzing those staging-only
readers would not close the missing loader-provenance or target-integration
gaps.

No `RhRegisterOSModule` symbol was added or exported, no `/FORCE:UNRESOLVED`
option was used, no production-kernel target configuration was changed, and
nothing was pushed.
