# BUILD_INFRA R24 — NativeAOT runtime registration and target PE qualification

## Outcome

**B — `R24_RUNTIME_PROVIDER_FOUNDATION_ADVANCED`.** The R23 compilation and both link failures were independently reproduced. A source-matched static registration preflight now validates code ranges, runtime-function associations, callback slots and their relocation coverage. It passes hosted tests in Debug and Release and compiles with MSVC x64.

No GUIDEXOS PE was linked. No runtime manager was constructed, published or executed. The preflight is a bounded foundation for the genuine provider. The missing runtime architecture prevents safe integration of the upstream Windows provider.

## Checkout and preservation

- Start `f8e61e5ef065864b6d9ff0f1896843f4283a068e` on `codex/build-infra-r24`.
- End is the local commit containing this report. Its SHA is reported in the execution summary.
- Checkout `C:/Users/guideX/.codex/worktrees/build-infra-r24/guideXOSUEFI_BUILD_INFRA_R24`, attached to the chat.
- R23 remained clean at the starting commit. BUILD_INFRA and MODERN_INPUT were not modified. MODERN_INPUT remained at `f41a59f3ee3f84d361cd25910398579ab91463d7`.
- The read-only R18 runtime remained at `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, tree `8efc9f610d91a6015e4773a51aaa85df8ceeca02`. The link trace compared status before and after and found 53 entries unchanged. Expanded untracked status has 55 entries.
- Existing production boot paths and Modern Input markers were left unchanged. No merge, push, QEMU, QAC or hardware execution occurred.

## Reproduced frontier

The private `ilc.exe` is `guidexos-ilc-target-v1`, SHA-256 `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`. It uses the source-matched 9.0.0 GUIDEXOS pack, manifest SHA-256 `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`. The R18 private build record and patch provenance remain in `out/dotnet/phase23-private-ilc` and `phase23-source-patch` under the R18 checkout.

The ILC response selects `--targetos:guidexos --targetarch:x64 --dehydrate --runtimeknob:RUNTIME_IDENTIFIER=guidexos-x64`. Newly compiled AMD64 COFF `out/r24/baseline/target-proof.obj` matches R23 SHA-256 `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E`. The ILC map matches `E23C3999FF1AB89815A7B3E5BCA3A65401BAADFED3FBF67A68B6879CBE7F1C66`.

The installed MSVC tool directory is `14.52.37025`, with file versions `cl.exe 19.52.37032.0` and `link.exe 14.52.37032.0`. Windows SDK headers installed are `10.0.26100.0`. The link uses `/NODEFAULTLIB` and no Windows SDK import libraries. Host `dotnet --version` is `11.0.101`; the runtime checkout requests SDK `9.0.100-rc.2.24474.11` with major roll-forward. The private compiler is a retained source build, not rebuilt in R24.

Both new link attempts exited 1120 with `LNK2019 RhRegisterOSModule referenced in function wmain` and `LNK1120`. Symbol inspection confirms the reference is in `bootstrapper.obj`; the generated target object has no reference to that symbol. The fixed and relocatable response files and diagnostics are in [R24 evidence](evidence/R24/). The responses use the generated object, bootstrapper, workstation GC, Vxsort-disabled, standalone-GC-disabled, PAL contract, link shim and zlib archive. The fixed response uses `/fixed`; the other uses `/fixed:no /dynamicbase`. Both retain `/base:0x0000401000000000 /ENTRY:wmain /SUBSYSTEM:CONSOLE`. The trace script verifies input hashes and rejects forced linking.

There is no target PE hash, section layout, import directory, entry RVA, exception directory or relocation result to report. The independent native PE fixture and Windows-hosted NativeAOT image are separate artifacts.

## Registration contract

Read the exact R18 runtime source at `D:/dev/guideXOSUEFI_BUILD_INFRA_R18/out/rt`. The relevant files and SHA-256 hashes follow.

| Source under `src/coreclr/nativeaot` | SHA-256 |
| --- | --- |
| `Bootstrap/main.cpp` | `0148E453929A19B85AB2B5777F1A3B452DEAF8E0251C5455AFCF85765A53F21B` |
| `Runtime/windows/CoffNativeCodeManager.cpp` | `867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5` |
| `Runtime/RuntimeInstance.cpp` | `E65306D911B9BFA4C89AB007581EC26D5E30B08D31536D69ABBD84A6AB6E769A` |
| `Runtime/CMakeLists.txt` | `37A9C70CC54EB3B1056CB649E7DDE08EB84D203AB58E97BBC0E428CB0C2C810E` |
| `Runtime/RuntimeInstance.h` | `508592AE383F9DD32A332B480E21ED0C30ED840C69536EBA35FA6F3E2304B883` |

Bootstrap lines 99–104 declare C linkage returning `bool` with arguments `void* moduleBase, void* managedStart, uint32_t managedSize, void* unboxingStart, uint32_t unboxingSize, void** classlibFunctions, uint32_t count`. The declaration has no explicit calling-convention modifier. On AMD64 the target uses Microsoft x64 ABI, with the first four arguments in RCX, RDX, R8 and R9, remaining arguments on the stack, and the boolean result in AL.

At lines 182–203, `RhInitialize` precedes registration, and `InitializeModules` runs only on success. False causes startup to return -1. The module base is requested through `PalGetModuleHandleFromPointer` using the native entry point. Linker bookends define the half-open managed and unboxing ranges. The bootstrap owns a static callback table. With Objective-C marshalling disabled, it has 14 slots, eight populated and six null. Module/type initialization uses the separate module table and `RhpRegisterOsModule`. That helper inserts an OS-module-list entry and does not register a code manager.

The Windows implementation at `CoffNativeCodeManager.cpp:1179–1208` reads the PE exception directory, constructs a manager using the base, code range, runtime-function table and callback table, and publishes it before allocating/registering the unboxing region. It returns false on allocation failure. The manager retains raw pointers, so image metadata and callback storage must remain live for the runtime lifetime. The current order can leave the published manager dangling if unboxing allocation fails. `RuntimeInstance.cpp:209–257` stores a single manager and uses an interlocked list insertion for unboxing. Its manager publication lacks a corresponding synchronized reader contract or rollback.

The manager uses module-relative runtime-function RVAs, unwind records and adjacent NativeAOT flags to find GC, EH and associated data. It decodes GC info and resolves typed EH targets relative to the module. Its class-library accessor checks the index against the count. The AMD64 unwind, outgoing-argument and hijack paths call Windows `RtlVirtualUnwind`. GC enumeration returns void, and EH boolean results do not distinguish malformed data from exhaustion. The existing GUIDEXOS CMake branch excludes the COFF manager. Its `__ImageBase` shim supplies the module base but does not implement registration.

## Provider dependency inventory

- Genuine COFF manager integration requires a bounded image and GC/EH decoder contract, a target unwind implementation, and failure propagation through GC/EH consumers. P23R5–R7 document the existing bounded walkers and their integration limits.
- Prepare manager and unboxing storage before publication, reject duplicate registration, and establish reader-safe publication and lifetime. The upstream order cannot be used unchanged.
- Thread attachment needs authoritative stack bounds and accessible mappings for the walked thread. Existing target fail-closed PAL behavior and scheduler ownership gaps remain relevant.
- The target object has 16,668 bytes of `.pdata`, 1,389 `.xdata` sections totaling 43,377 bytes, and managed, unboxing and module sections. The ILC map has 1,304 GCInfo, 58 MethodExceptionHandlingInfo and 41 UnboxingStub nodes. These are object observations.
- The map also contains four PInvokeModuleFixup and 39 PInvokeMethodFixup nodes. The [audit](evidence/R24/nativeaot-audit.json) lists names. Windows module resolution, synchronization, time, TLS and exception services need explicit target semantics. The existing shim includes name mappings and a placeholder module handle. It supplies no `RtlVirtualUnwind` veneer. A zero PE import directory would not prove lazy P/Invoke closure.
- The TLS anchor and `_tls_index` require target TLS initialization and lifetime qualification. The Windows-hosted fixture has imports and TLS/load configuration and is rejected by the strict policy.

## Bounded foundation

`Tools/Phase23/registration_preflight_r24.h` reuses the strict PE inspector. It accepts file bytes and a versioned descriptor of linker RVAs. It checks executable, nonwritable code ranges, disjointness, complete runtime-function containment and at least one managed runtime-function entry. Leaf unboxing stubs may lack entries. It checks the 14-slot callback table in read-only data, required and reserved slots, executable targets, and exact DIR64 coverage for relocatable callbacks. It rejects overlapping or reserved-slot fixups. It returns a plan of RVAs only after success and preserves the output on failure.

The descriptor and image identity require independent authentication. This helper does not validate every GC/EH payload, establish mapped-memory ownership, allocate a manager or publish state. It does not export `RhRegisterOSModule`. The tests use a mutated native format fixture, including deliberately constructed callback data for negative and positive cases. Those data are test inputs only.

## Qualification and gates

| Gate | Status | Evidence |
| --- | --- | --- |
| A | PASS | Recompiled COFF, both links fail as expected, R23 PE tests pass |
| B | PASS | Pinned source audit and bootstrap symbol inspection |
| C | BLOCKED | Static preparation implemented, genuine runtime integration requires bounded consumers and safe publication |
| D | BLOCKED | 13/13 static preflight tests per configuration, runtime registration behavior remains untested |
| E | BLOCKED | No authentic target PE linked |
| F | BLOCKED | Relocatable link fails at registration |
| G | BLOCKED | Strict policy tested on fixtures, no target imports to inspect |
| H | BLOCKED | Object metadata audited, linked target GC/EH reachability unverified |
| I | BLOCKED | Native fixture staged at two bases, no target relocation to simulate |
| J | BLOCKED | Hosted regressions pass, target bootstrap and stack provider regressions lack retained build inputs |
| K | PASS | R23 and runtime status preserved, production paths unchanged |

| Newly run suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| R23 PE Debug / Release | 58 / 58 | 0 | 0 |
| R24 preflight Debug / Release | 13 / 13 | 0 | 0 |
| R21 image / stack, each configuration | 97 / 13 | 0 | 0 |
| ELF capture / simulated LoadElf, each configuration | 20 / 15 | 0 | 0 |
| Bounded / Windows-reference unwind | 69 / 69 | 0 | 0 |
| Hosted finalizer context | 20 | 0 | 0 |
| Windows host hijack assertions | 15 | 0 | 0 |
| Hosted authentic GC/EH consumer | 1 suite | 0 | 0 |
| Source contract audit / target metadata audit | 2 runs | 0 | 0 |

The Windows-reference unwind run includes 20 reference comparisons. The GC/EH consumer uses the Windows archive, and the R13 probe uses a synthetic unwind overlay. It does not execute target registration, compacting GC or full exception propagation. The source audit retains its historical R19 outcome label. The target bootstrap contract script and target-built stack-bounds tests could not run because the referenced staging source/object paths are absent. These were attempted once and are recorded as blocked suites, with no case counts available. The host hijack test ran independently. No target runtime execution was performed.

Release EFI loader build succeeded with eight warnings and zero errors. `out/r24/efi/bin/guideXOSBootLoader.exe` is 52,224 bytes, SHA-256 `8C4E78A56C9FDCF84FC130A388DAD1B911BCE7EF59096060460DD06B1FC1C70F`. This build does not create a new boot candidate. PowerShell parsing reported zero errors. `git diff --check` passed.

## Reproduction

Run from the R24 checkout. Use fresh output directories because the scripts preserve existing evidence.

~~~powershell
$r18 = 'D:/dev/guideXOSUEFI_BUILD_INFRA_R18'
$r19 = 'D:/dev/guideXOSUEFI_BUILD_INFRA_R19/out/dotnet/r19-gc-eh-hosted-withvcvars-retry2'
$out = Join-Path (Get-Location) 'out/r24-repro'
New-Item -ItemType Directory $out
./Tools/PeContract/trace_target_link.ps1 -R18Root $r18 -OutputRoot "$out/baseline"
./Tools/PeContract/run_pe_contract_tests.ps1 -OutputRoot "$out/pe" -HostedImage "$r19/publish/guideXOS.NativeAotGcEhFixture.exe"
./Tools/Phase23/run_registration_r24_tests.ps1 -OutputRoot "$out/registration" -Fixture "$out/pe/native-relocation-fixture.exe"
python Tests/Phase23/audit_module_registration_contract.py --runtime-root "$r18/out/rt" --output "$out/registration-audit.json"
python Tools/PeContract/audit_nativeaot.py --object "$out/baseline/target-proof.obj" --ilc-map "$out/baseline/target-proof.map.xml" --hosted "$r19/publish/guideXOS.NativeAotGcEhFixture.exe" --map "$r19/gc-eh-fixture.map" --output "$out/nativeaot-audit.json"
./Tests/NativeAotUnwind/run_x64_unwind_tests.ps1
./Tools/Phase23/run_gc_eh_consumer_tests.ps1 -FixtureRoot $r19 -OutputRoot "$out/gc-eh"
./Tools/Phase23/run_hosted_finalizer_context_tests.ps1 -OutputRoot "$out/finalizer"
./Tests/NativeAotUnwind/run_r21_contract_tests.ps1 -OutputRoot "$out/r21"
./Tests/NativeAotUnwind/run_elf_allocation_capture_tests.ps1 -OutputRoot "$out/elf-capture"
./Tests/NativeAotUnwind/run_elf_loader_capture_integration_tests.ps1 -OutputRoot "$out/elf-integration"
git diff --check
~~~

The trace writes exact ILC and linker responses and logs under the selected output directory. The EFI build used MSBuild on `guideXOSBootLoader/guideXOSBootLoader.vcxproj` with `/t:Build /p:Configuration=Release /p:Platform=x64` and separate absolute `OutDir` and `IntDir` under `out/r24/efi`. The MSVC preflight compile used `/std:c++17 /W4 /WX /O2 /GS- /Zl /c`. The Windows host hijack source was compiled with `/std:c++17 /EHsc /W4 /WX` and linked with kernel32.

## Recommended R25

Adapt the genuine COFF manager in an isolated runtime source overlay. Provide bounded GC/EH and unwind status paths, authenticated image/range provenance, and failure-atomic publication before exporting the registration ABI. Qualify TLS and all reachable PAL/lazy imports. Repeat both links and inspect the actual target PE at multiple bases before production loader work.

Modern Input MI5 remains at its existing marker. PE qualification would establish a loader prerequisite. Functional xHCI keyboard and mouse input still requires independently demonstrated hardware execution.
