# BUILD_INFRA-R19 — NativeAOT module registration contract

**Outcome: `R19_REGISTRATION_CONTRACT_BLOCKED` (C).** R19 reproduced the ordinary link failure, verified the pinned caller ABI, and exercised the existing COFF manager against genuine NativeAOT code and GC metadata in a hosted Windows fixture. The GUIDEXOS runtime does not yet have a safe manager publication and unwind/GC/EH path. No `RhRegisterOSModule` provider or target runtime pack update was made.

## 1. Starting repositories and preserved inputs

R19 is isolated at `D:\dev\guideXOSUEFI_BUILD_INFRA_R19`, branch `codex/build-infra-r19`, created from R18 HEAD `465005c69665bc2599c2a3ac9e740029a77895d0`. The current mainline checkout `D:\dev\guideXOSUEFI_MODERN_INPUT` was observed at `f41a59f3ee3f84d361cd25910398579ab91463d7`, clean. The original R18 checkout remains at `D:\dev\guideXOSUEFI_BUILD_INFRA_R18`, branch `codex/build-infra-r18`, HEAD `465005c69665bc2599c2a3ac9e740029a77895d0`.

R18 still has its three pre-existing untracked cache paths: `Microsoft/`, `Tests/Phase19BuildPrerequisites/__pycache__/`, and `Tests/Phase22BuildPrerequisites/__pycache__/`. They remained present and untouched. R19 wrote its generated evidence under its own ignored `out/` tree.

The R18 runtime source checkout used for read-only contract inspection and fixture provenance is `D:\dev\guideXOSUEFI_BUILD_INFRA_R18\out\rt`. It remains at pinned `dotnet/runtime` commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, tree `8efc9f610d91a6015e4773a51aaa85df8ceeca02`, remote `https://github.com/dotnet/runtime.git`. It has 53 pre-existing Phase 21–23 overlay status entries. R19's fixture producer captured and rechecked that full status; it did not modify the R18 runtime checkout.

The R18 accepted Phase 23 inputs were reverified before the R19 baseline link. The manifest SHA-256 is `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`; the private ILC SHA-256 is `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`; and the prior target COFF object SHA-256 is `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E`. All seven manifest assets matched both their recorded source bytes and their bytes in the runtime package:

| Target asset under R18 `out/` | SHA-256 |
|---|---|
| `out/rt/artifacts/obj/coreclr/guidexos.x64.Release/nativeaot/Runtime/Full/Runtime.WorkstationGC.lib` | `F20B0BC30FF91A23C1C17E2D0F6D14AE09E99F8093AAADD52F2CA7B87146F0F1` |
| `out/rt/artifacts/obj/coreclr/guidexos.x64.Release/nativeaot/Runtime/Full/Runtime.VxsortDisabled.lib` | `F84781916436AAFF4525566F79EC325674E0EA57F4DA7CDA498F23C0CA8F27E9` |
| `out/rt/artifacts/obj/coreclr/guidexos.x64.Release/nativeaot/Runtime/Full/standalonegc-disabled.lib` | `CB253807BE84D387939CCEB3695A372875A7863246067C7992250455B539BC9F` |
| `out/rt/artifacts/obj/coreclr/guidexos.x64.Release/_deps/fetchzlibng-build/zlibstatic.lib` | `7C66F065ED43B59129CA050BA76B9BB2507A57AC7FDDF23CF30489D06A1FE0FC` |
| `out/dotnet/phase19-runtime-pack/guidexos_nativeaot_pal_contract.obj` | `05B359F7108D7C90B8259B524F4838639CFC09CFB2D449E064B3D1626CBA9B15` |
| `out/dotnet/phase23-runtime-pack/guidexos_link_shim.obj` | `9008CB3B77068FDF5577EDA870FA657AEDEA77EA05EEF6EC108280DA8E055545` |
| `out/rt/artifacts/obj/coreclr/guidexos.x64.Release/nativeaot/Bootstrap/base/CMakeFiles/bootstrapper.dir/__/main.cpp.obj` | `85D00FB9D0C08A1AF63335BDEBF48E820E2486EDCEE162B4FCF8776100AC9EEB` |

R19 used this exact R18 pack only for the baseline reproduction and the explicitly hosted fixture. It did not select a mismatched historical target pack. R19 did not produce a new GUIDEXOS runtime library, NuGet pack, or manifest because the target provider could not be safely enabled.

## 2. Exact caller contract

The caller is in pinned `src/coreclr/nativeaot/Bootstrap/main.cpp` at `extern "C" bool RhRegisterOSModule(...)`; its source SHA-256 is `0148E453929A19B85AB2B5777F1A3B452DEAF8E0251C5455AFCF85765A53F21B`. The generated R18 bootstrapper object has one undefined symbol named exactly `RhRegisterOSModule`.

```cpp
extern "C" bool RhRegisterOSModule(
    void* pModule,
    void* pvManagedCodeStartRange, uint32_t cbManagedCodeRange,
    void* pvUnboxingStubsStartRange, uint32_t cbUnboxingStubsRange,
    void** pClasslibFunctions, uint32_t nClasslibFunctions);
```

The caller is C-linked, returns C++ `bool`, and has no `__stdcall`, `__cdecl`, or other explicit calling-convention modifier. The R18 manifest selects the Microsoft x64 ABI, so the target contract is the undecorated `RhRegisterOSModule` symbol using the Microsoft AMD64 ABI. The parameter widths are four 64-bit pointers, two 32-bit range sizes, and a 32-bit table count.

`pModule` is the loaded image base returned by `PalGetModuleHandleFromPointer(&NATIVEAOT_ENTRYPOINT)`. The managed range is the half-open linker-symbol range `[__managedcode_a, __managedcode_z)`; unboxing stubs use `[__unbox_a, __unbox_z)`. The caller forms the byte counts by subtracting the linker symbols and narrows each result to `uint32_t`.

The table has 14 slots, in `ClasslibFunctionId` order: `GetRuntimeException`, `RuntimeFailFast`, `nullptr`, `AppendExceptionStackFrame`, `nullptr`, `GetSystemArrayEEType`, `OnFirstChanceException`, `OnUnhandledException`, `IDynamicCastableIsInterfaceImplemented`, `IDynamicCastableGetInterfaceImplementation`, then four Objective-C marshal callbacks when that feature is built or four nulls otherwise. This GUIDEXOS target uses the null tail. The runtime code manager indexes this table by `ClasslibFunctionId`.

The pinned bootstrap order is `RhInitialize(false)` → derive `osModule` → `RhRegisterOSModule(...)` → `InitializeModules(...)` → managed entry point. A false registration result returns `-1` before `InitializeModules` runs. A successful return therefore has to mean that all manager, range, metadata, callback-table, and unboxing-stub relationships are valid and retained.

These similarly named operations have separate contracts:

| Operation | Pinned behavior |
|---|---|
| `RhRegisterOSModule` | Seven-argument bootstrap ABI above; expected to prepare and register the image's COFF code manager, managed-code range, classlib table, and unboxing-stub range. |
| `RegisterCodeManager` | Internal `RuntimeInstance` wrapper; takes a manager and a range, returns `void`, and only assigns the manager/range fields. |
| `RegisterUnboxingStubs` | Internal `RuntimeInstance` wrapper; takes a range and returns `bool`; allocates and publishes a separate region record. |
| `RhpRegisterOsModule` | One-argument runtime import; allocates an OS-module-list node and returns the supplied handle or null. It does not register code ranges, a code manager, unwind/GC metadata, callbacks, or unboxing stubs. |

The source audit is implemented in [audit_module_registration_contract.py](../Tests/Phase23/audit_module_registration_contract.py). It parses the pinned caller, table variants, startup order, runtime import distinction, and target CMake selection. Its JSON explicitly labels itself a source audit; it does not claim provider behavior.

## 3. Why a safe provider is still blocked

The GUIDEXOS branch in the pinned runtime `Runtime/CMakeLists.txt` selects the GUIDEXOS GC environment but does not append `windows/CoffNativeCodeManager.cpp` to `FULL_RUNTIME_SOURCES`. The Windows branch appends it; the GUIDEXOS target archive does not. `Runtime.WorkstationGC.lib` SHA-256 `F20B0BC30FF91A23C1C17E2D0F6D14AE09E99F8093AAADD52F2CA7B87146F0F1` contains `RuntimeInstance.cpp`, `StackFrameIterator.cpp`, and `GcEnum.cpp`, and defines `RhpRegisterOsModule`; it has no `CoffNativeCodeManager.cpp.obj` or `RhRegisterOSModule` definition. The R18 source CMake file hash is `37A9C70CC54EB3B1056CB649E7DDE08EB84D203AB58E97BBC0E428CB0C2C810E`.

The upstream COFF manager source is not safe to add by itself:

| Gap | Pinned source evidence and consequence |
|---|---|
| Loaded-image extent | The registration ABI supplies only `pModule`, with no loader-verified mapped byte extent or image descriptor. The upstream helper dereferences DOS/NT headers and the exception directory directly. A null check cannot establish that a non-null module base is readable or that its declared image extent is valid. The provider needs a trusted loader extent or a changed caller contract before it can validate PE metadata without guessing bounds. |
| Metadata bounds | The manager's `GetUnwindDataBlob`, function-table lookup, GC-info decoder, and EH varint reader consume pointers inside the loaded image without a bounded-reader interface. The upstream registration helper does not validate PE identity, exception-directory alignment, sorted/nonoverlapping runtime-function records, unwind-info extents, GC/EH payload extents, or unboxing ranges before publishing the manager. |
| Unwind behavior | AMD64 `CoffNativeCodeManager` calls `RtlVirtualUnwind` from stack-frame unwinding and conservative outgoing-argument bounds. That API has no explicit stack/image views and no validation-failure result. The GUIDEXOS shim intentionally provides no `RtlVirtualUnwind` veneer. `x64_unwind_bounded.h` has hosted qualification, but is not wired into the production manager or a target thread's accessible stack bounds. |
| GC failure propagation | Pinned `ICodeManager::EnumGcRefs` returns `void`; the COFF implementation asserts on decoder failure. The target production path has no status-bearing failure route that prevents collection from continuing after malformed metadata or rejected root locations. The hosted `gc_enum_status_adapter.h` is not compiled into target `GcEnum.cpp` or the target COFF manager. |
| EH failure propagation | `EHEnumInit` and `EHEnumNext` return `bool`, which represents both ordinary exhaustion and failure. The target has no bounded EH reader or error/exhaustion distinction. The hosted fixture does not execute exception propagation. |
| Publication and rollback | `RuntimeInstance` explicitly documents one code manager per runtime instance. Its `RegisterCodeManager` method is `void`; it asserts `m_CodeManager == NULL` in debug and then writes ordinary manager/range fields. The upstream helper publishes that manager before calling fallible `RegisterUnboxingStubs`, which allocates. If the second operation fails, the helper returns false after the manager pointer is visible, and its `NewHolder` can release the manager while `RuntimeInstance` retains the pointer. There is no rollback or reader-safe joint publication. |
| Lifetime and initialization | The manager retains raw pointers into the loaded image and callback table. This runtime has no matching code-manager unload path, so the image and callback owner must remain alive for the runtime lifetime. `RhInitialize` creates the `RuntimeInstance`/ThreadStore and initializes GC before the registration call. The standard startup also needs the pinned finalizer-thread path; no hosted test executed `RhInitialize` with a genuine GUIDEXOS PAL and worker. The checked-in production kernel path still bypasses the standard `RhInitialize`/`RhRegisterOSModule` bootstrap sequence. |

The one-manager bound is in the pinned runtime contract, not an R19 invention. Duplicate registration must fail closed under that contract. Multi-image registration would require a separate runtime architecture change. Range overlap, arithmetic overflow, duplicate identity, and ownership checks are not currently part of the registration path.

The raw upstream Windows implementation in `CoffNativeCodeManager.cpp` has SHA-256 `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5`; `RuntimeInstance.h/.cpp` are `508592AE383F9DD32A332B480E21ED0C30ED840C69536EBA35FA6F3E2304B883` and `E65306D911B9BFA4C89AB007581EC26D5E30B08D31536D69ABBD84A6AB6E769A`; `ICodeManager.h` is `4FC342C6A25BF41E35AB91E70152BE331AA7C6BFE1B8EF9369D79BECD43FAC5F`.

## 4. R19 changes and provider integration

R19 deliberately added no target provider, no CMake inclusion of the upstream Windows manager, and no success-returning adapter. The target runtime has no safe failure-atomic registration implementation to wire into `Runtime.WorkstationGC.lib`.

The committed R19 changes are limited to:

- a source-level ABI and blocker audit in `Tests/Phase23/audit_module_registration_contract.py`;
- a runtime-source path parameter and pinned-commit/status-snapshot check in `Tools/Phase23/build_nativeaot_gc_eh_fixture.ps1`, replacing its stale fixed expectation of 58 dirty paths;
- a separately labeled hosted Windows NativeAOT GC/EH fixture producer, `Tools/Phase23/build_hosted_gc_eh_fixture.ps1`;
- a conditional Windows linker-map argument in the GC/EH fixture project so the hosted consumer can identify real generated methods.
- a hosted consumer assertion that the Windows manager rejects control PCs before the managed range and at its exclusive end.

The hosted helper targets `win-x64` and uses the R18 private ILC package plus its matching `runtime.win-x64` host support package. It is a Windows code-manager fixture, not a GUIDEXOS runtime or kernel build. Package restore retained the `NU1903` warning. R19 did not alter the pinned runtime source, the ILC version, linker policy, or `/NODEFAULTLIB` target contract.

## 5. Functional code-manager, unwind, and GC-root evidence

The source-level ABI audit passed against the pinned runtime checkout. Its generated result is `out/dotnet/r19-baseline-link/registration-contract-audit.json`, SHA-256 `45BC1D19E6A252F0DE7CE3673EC0D7E305EBCCA6A9942D46A6DA580AEE11356B`. This establishes the caller contract and blocking source facts only.

The hosted Windows fixture was generated with the private ILC package, pinned SDK 10.0.401, runtime/compiler package version 9.0.0, and the R18 host `Runtime.WorkstationGC.lib`. It is `PE32+ AMD64`, 887,296 bytes, SHA-256 `D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C`. The generated NativeAOT object is 915,632 bytes, SHA-256 `2021CB8920F75C3F3D21C0DE55B6B3889ED5E397ECD1CE9831AFA424CE1A7FE4`; the final linker map SHA-256 is `E899932A23FDB250B767F8EFB4FEC485934E0F0B0B45E2F528A553AE1F38C7D2`. Its build record is `out/dotnet/r19-gc-eh-hosted-withvcvars-retry2/gc-eh-fixture-build.json`, SHA-256 `22C30C4AAB021623FE0079F129C6DE707481A37A10D9A4A737C62F158E05E685`.

The hosted consumer passed against the authentic Windows `CoffNativeCodeManager` archive (archive SHA-256 `0E6A134AD4150CD604317A47860DAE82EB30AAE4D9CDB14144E06454E7BB1948`). It constructs that manager directly from the mapped fixture; it does not publish through `RuntimeInstance`. It rejected control PCs immediately before and at the exclusive end of its managed-code range; located generated `Main`, `Outer`, `Inner`, `CatchFixture`, and `ThrowingCall` methods; read compiler-emitted GC info; enumerated register and stack roots at safepoints; verified six root-location updates; walked nested frames; and found a typed catch clause and associated funclet. The result is `out/dotnet/r19-gc-eh-hosted-withvcvars-retry2/hosted-consumer-test-r2/code-manager-consumer-result.json`, SHA-256 `84B11EA8B876496BBF36AD7460E3F54E0C0241698EED99CF058373B4DE8903A5`. The final consumer source SHA-256 is `E02DFA978CE3882115F4FF792B079958A3CC783BE7CA608673DED5E417A4DABE`; its executable SHA-256 is `315225455D1A6C9CA9031735678E8737AABEFEE316ECE0354C103CC95A815DA6`.

That result explicitly records `targetRuntimeIntegration=false`, `managedExecution=false`, `realCompactingGc=false`, and `fullExceptionPropagation=false`. Its R13 saved-register probe overlays test-only unwind data while retaining compiler-generated GC info; it remains diagnostic synthetic unwind evidence. The hosted root-slot callbacks are meaningful manager-consumer evidence. They do not prove target root relocation, a target collection, or exception propagation.

The separate bounded AMD64 evaluator passed 69/69 cases in bounded-only mode and 69/69 in Windows-reference mode, including 20 comparisons to `RtlVirtualUnwind`. Both builds are hosted. The target runtime does not invoke this evaluator. The hosted finalizer-context suite passed 20/20 OS worker/fiber ownership checks; it did not initialize the NativeAOT ThreadStore or execute the UEFI PAL.

## 6. Reproduced target link and runtime-pack result

R19 reran the ordinary MSVC link using the verified R18 `guidexos-x64` input set and target object, with only `/OUT` and `/MAP` redirected into the R19 output tree. It failed with exactly:

```text
bootstrapper.obj : error LNK2019: unresolved external symbol RhRegisterOSModule referenced in function wmain
fatal error LNK1120: 1 unresolved externals
```

The R19 response file is `out/dotnet/r19-baseline-link/link.rsp`, SHA-256 `DE198E522837959E949BA6E658472CDB414DFF3226C89A76DB1F7B4DECE4BBCF`; its log is `out/dotnet/r19-baseline-link/link.log`, SHA-256 `63FDD4511F39C58CEFEEB5A5FEBCCD1DC6670B2DF702D0AF11013F186988CFC2`. `/FORCE:UNRESOLVED` is absent. No target executable was produced; the map is zero bytes.

A second target-specific NativeAOT GC/EH fixture build generated an AMD64 GUIDEXOS COFF object (981,192 bytes, SHA-256 `1C5D85F7D45978836E5DEB38F78600F32559F618CA7ADACCA48EEE0DEFE67B0A`) and ILC map XML (700,334 bytes, SHA-256 `2DFF0AE8633AA75AC63EB5B615C71671FFB1243857F534F6A078AAD61D81129E`). Its ordinary link reached the same single `RhRegisterOSModule` error. It produced no target PE. The target link response is `out/dotnet/r19-gc-eh-fixture/obj/Release/net9.0/guidexos-x64/native/link.rsp`, SHA-256 `51F4ED5CABA690933B7FFA4726864C80D20CD1C33FFF40E7D4D4D5A9B0C8ABC7`.

The existing R18 manifest and runtime pack were not rewritten. Their manifest identity remains `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`; no R19 pack or manifest hash exists. No target PE structural audit or target startup reachability audit could be completed without a linked image. The bootstrap object shows the registration call is referenced from `wmain`; no execution was performed. The production `guideXOS` project remains a separate `net7.0`/`win-x64`/ILCompiler 7 integration task and does not run the standard pinned `RhInitialize` → `RhRegisterOSModule` bootstrap path.

## 7. Regression and structural checks

| Check | Result | Scope |
|---|---:|---|
| Phase 19 prerequisite suite | 7 passed | Existing source/toolchain checks |
| Phase 22 prerequisite suite | 2 passed | Existing target-input/build-record checks |
| Managed-artifact suite | 45 passed | Existing audit/generator baseline |
| Bounded x64 unwind, bounded-only | 69 passed, 0 failed | Hosted evaluator and PE preflight |
| Bounded x64 unwind, Windows reference | 69 passed, 0 failed; 20 references | Hosted `RtlVirtualUnwind` comparisons |
| Hosted finalizer-context suite | 20 passed, 0 failed | Windows worker/fiber ownership only |
| Hosted NativeAOT code-manager consumer | Passed | Genuine Windows NativeAOT code/GC/EH metadata and Windows manager; outside-range lookup rejected; target integration false |
| R19 ABI/blocker source audit | Passed | Pinned source contract only; provider runtime behavior not tested |
| Runtime-pack source/package bytes | 7/7 passed | Existing R18 accepted target pack |
| PowerShell syntax parse | 60 scripts passed | Full `Tools/` tree; includes build, fixture, and pack scripts |
| PE/COFF structure | Passed for hosted PE and target COFF objects | Hosted PE is Windows; target output is object-only |
| Ordinary GUIDEXOS target link | Failed | `LNK2019 RhRegisterOSModule`, then `LNK1120: 1 unresolved externals` |
| `git diff --check` | Passed | R19 tracked changes |

Provider ABI behavior, target registration lookup, target invalid-metadata response, target root-location updates, target runtime GC, and target EH propagation were not run because the safe target provider and target PE do not exist. The hosted manager/GC result does not fill those gates.

## 8. Dependency security record

The restore warning is `NU1903` for `Microsoft.DotNet.ILCompiler` version `9.0.0`, advisory `GHSA-p3jp-9v83-76w9` / `CVE-2026-111497`, a high-severity .NET Brotli decoder out-of-bounds write issue. The current advisory marks `Microsoft.DotNet.ILCompiler` versions `>=9.0.0, <9.0.22` as affected and `9.0.22` as patched. R19 retained the pinned version, retained the warning in restore logs, and made no dependency upgrade. A future approved toolchain upgrade is separate from the registration provider work. See the [GitHub Security Advisory](https://github.com/advisories/GHSA-p3jp-9v83-76w9).

## 9. Exact next dependency and recommended R20 scope

The next dependency is a target-integrated safety contract spanning a trusted loaded-image extent, bounded metadata readers, bounded AMD64 unwind, status-bearing GC/EH failure handling, and failure-atomic manager/unboxing publication. R20 should implement and test that layer against the pinned runtime before selecting `CoffNativeCodeManager.cpp` for GUIDEXOS:

1. Supply a loader-attested image base and mapped extent to registration, and define the required permanent module/callback lifetime.
2. Validate PE identity, image arithmetic, managed/unboxing ranges, exception-directory alignment, sorted function records, unwind data, and GC/EH payload bounds before constructing a manager.
3. Route the target COFF manager through the bounded x64 evaluator using the actual walked NativeAOT thread's owned and accessible stack bounds. Preserve transactional register/context updates and return failure for unsupported metadata.
4. Add production GC fail-stop/error propagation and distinguish EH enumeration end from malformed metadata.
5. Preallocate manager ownership and unboxing records, reject the pinned single-manager duplicate case, and publish the complete registration atomically under a documented reader/startup synchronization rule.
6. Use the genuine NativeAOT GC/EH fixture to exercise target manager lookup, root callbacks/updates, unwind failure, invalid ranges/metadata, duplicate registration, and allocation failure. Run the ordinary link only after those tests pass.

The standard `RhInitialize` path's finalizer worker and the production UEFI kernel's separate startup integration remain distinct gates. R20 should record those as runtime-startup dependencies and keep production-kernel/boot claims out of this target-link proof.

## Git and artifact status

R19 changes are committed locally on `codex/build-infra-r19`; no push or merge occurred. The R18 worktree, its three untracked cache paths, the pinned R18 runtime clone, and its generated pack/build outputs remain preserved.
