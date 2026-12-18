# BUILD_INFRA R25 — NativeAOT runtime provider implementation and target link closure

## Outcome

**B — `R25_RUNTIME_PROVIDER_IMPLEMENTATION_ADVANCED`.** A staged GUIDEXOS NativeAOT runtime integration now provides bounded runtime-function lookup, managed and unboxing range publication, and bounded COFF EH enumeration and root resolution. The target-compiled integration and hosted contract tests passed. Both genuine target links still fail on `RhRegisterOSModule`. No GUIDEXOS PE was produced.

The new publication path accepts a prepared manager and an owned, immutable record. No caller constructs or registers a genuine target COFF manager yet. The staged runtime source is compiled into a replacement object for link experiments. The retained runtime tree and production boot paths remain unchanged. This work does not establish managed execution or hardware readiness.

## Checkout and preservation

- Branch `codex/build-infra-r25` starts at `e3e9280d845ca8ea280e067725d4c077eb0848e0`.
- Checkout `C:/Users/guideX/.codex/worktrees/build-infra-r25/guideXOSUEFI_BUILD_INFRA_R25` was attached to the chat. The ending commit is the local commit containing this report. Its SHA is reported in the completion summary.
- R24 remained clean at `e3e9280d845ca8ea280e067725d4c077eb0848e0`. The separate MODERN_INPUT checkout remained clean at `f41a59f3ee3f84d361cd25910398579ab91463d7`.
- `origin/main` remains `4b899bf080ac64e8698459524c79aef53e5a293c`. This repository has no local `main` ref. BUILD_INFRA remains `6c3e8e5645787f30f015dbbc111289d41f067147`.
- The retained R18 runtime remains at `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. The baseline trace compared its status before and after and found 53 unchanged entries. No edits were made to the retained overlay.
- No merge, push, QEMU, QAC or hardware execution occurred. Modern Input markers and production EFI and kernel source were unchanged.

## Reproduction and link frontier

The private ILC identity is `guidexos-ilc-target-v1`, SHA-256 `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`. The target pack manifest is `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`. The trace checks both identities and the manifest assets. MSVC uses toolset 14.52.37025 and Windows SDK 10.0.26100.0.

The baseline recompiled the authenticated `guidexos-x64` object using `--targetos:guidexos --targetarch:x64 --dehydrate`. The object and map match R24. Both baseline links exited 1120 with one unresolved symbol. After adding the compiled runtime integration, both links again exited 1120 with the same single unresolved symbol. No forced link, alternate-name substitution or Windows import library was used.

| Dependency | Before | After |
| --- | --- | --- |
| `RhRegisterOSModule` from `bootstrapper.obj` | LNK2019 | LNK2019 |
| Code range and unboxing publication | Separate fallible upstream operations | One validated immutable record, release publication and acquire reads in staged GUIDEXOS RuntimeInstance |
| COFF runtime-function and funclet lookup | Upstream unchecked backward search | Bounded search and root resolution qualified against the host manager |
| COFF EH metadata | Legacy boolean conflates completion and failure | Bounded reader with distinct absent, clause, end and invalid results |
| GC metadata and unwind consumers | Unbounded target integration unavailable | Still unavailable |
| Lazy P/Invoke and TLS | Unqualified | Still unqualified |

No linker symbol was eliminated. The implemented contracts eliminate partial publication and unbounded EH/root searches within the staged preparation path. The link experiment does not establish that the new path executes.

Full source and input identities and link responses are in [R25 evidence](evidence/R25/). The genuine object, map, compiled runtime object and independent fixture hashes are in [artifacts.json](evidence/R25/artifacts.json). The target PE fields and multi-base results are unavailable because no target PE exists.

## Provider dependency graph

~~~text
RhInitialize
  -> RuntimeInstance::Initialize -> ThreadStore and PAL initialization
RhRegisterOSModule
  -> authenticated, owned mapped image and callback table
  -> R24 PE/range preflight and relocated pointer checks
  -> bounded runtime-function and EH validation
  -> genuine COFF code manager construction
       -> bounded GC/EH consumers and target unwind
       -> authoritative thread stack bounds and accessible mappings
  -> prepare immutable record and publish once
InitializeModules
  -> RhpRegisterOsModule and RhpCreateTypeManager
  -> type manager registration
~~~

Bootstrap calls registration after `RhInitialize` and before `InitializeModules`. Registration failure returns startup failure. Type-manager and OS-module-list registration are separate operations. The graph shows prerequisites for safe registration, including the still missing construction and execution path.

## Source-backed dependency inventory

Paths below are relative to the pinned runtime `src/coreclr/nativeaot` tree. Source identity and line numbers follow the retained R18 source. The R24 source audit and [lazy provider inventory](evidence/R25/lazy-provider-inventory.json) supply the exact compiler names and managed declaration candidates.

| Facility and reference | Provider, ABI and prerequisites | GUIDEXOS state and integration |
| --- | --- | --- |
| `RhRegisterOSModule`, `Bootstrap/main.cpp:99,191–203`, `bootstrapper.obj` | `Runtime/windows/CoffNativeCodeManager.cpp:1179`. C linkage, Microsoft x64, bool result, module pointer, managed start/uint32 size, unboxing start/uint32 size, callback table/uint32 count. Requires initialized runtime, live image, manager and callbacks. | Still unresolved. Construct the genuine adapted manager only after image provenance and bounded consumers are available. Propagate all failures. |
| Runtime instance and code ownership, `Runtime/RuntimeInstance.cpp:96,101,209,224,305` | Single runtime and code manager in upstream. C++ methods and C `RegisterCodeManager` / `RegisterUnboxingStubs` exports. Upstream allocates unboxing storage after manager publication. Readers may run during suspension. | Staged GUIDEXOS path validates first and atomically publishes one record. Separate legacy publication fails closed. Manager, image and callback lifetime remain caller obligations. |
| Code range and funclets, `Runtime/windows/CoffNativeCodeManager.cpp:201,254` | C++ manager search over sorted 12-byte AMD64 runtime-function entries, followed by backward search for the root. Requires readable unwind blocks and managed range ownership. | Bounded binary search and bounded root resolution implemented. 1,284 authentic hosted root comparisons per configuration passed. |
| Unwind metadata, same source at `117,585,617,778,811,914,952` | PE exception directory and AMD64 UNWIND_INFO. Windows implementation calls `RtlVirtualUnwind` for frame, outgoing-argument and hijack operations. Requires readable image and the walked thread's accessible stack. | R23 structural validation and P23 bounded evaluator exist. The genuine target manager does not call the evaluator yet. Adapt context and saved-register locations with explicit failure propagation. No Windows unwind shim was linked. |
| GC info, same source at `375,434` | GC payload follows the unwind block flags and optional associated/EH references. `EnumGcRefs` uses the pinned GC decoder and a void callback ABI. | Hosted authentic GC consumer and bounded callback guard pass. Target bounded metadata decoding and fail-stop on incomplete enumeration remain missing. A callback guard alone cannot bound the decoder. |
| EH info, same source at `1038,1073`, `Runtime/inc/varint.h:6` | C++ enum methods, low-bit length-prefixed integers, typed RVA or filter offset. The upstream bool return conflates invalid data and exhaustion. | Bounded EH envelope and clause reader implemented and used by staged preparation. Validated typed, fault and filter synthetic cases and an authentic typed clause. Full target exception dispatch remains unqualified. |
| Callback table and associated data, `Bootstrap/main.cpp:106–164`, `Runtime/windows/CoffNativeCodeManager.cpp:1136,1146` | 14 callback slots with Objective-C marshalling disabled, eight required. Absolute pointers require relocation and read-only lifetime. Associated data is image-relative. | R24 preflight retained. New EH reader bounds the associated RVA. Actual target callback authentication, ownership and invocation remain blocked. |
| Type manager, `Runtime/RuntimeInstance.cpp:276,285`, `Runtime/TypeManager.cpp:23` | `RhpCreateTypeManager` and `RhpRegisterOsModule` use the runtime's separate type and OS-module lists. Allocation and module lifetime are required. | Existing code retained. Type-manager construction is not code-manager registration. Failure handling needs qualification with real initialization. |
| Stack and thread ownership, `Runtime/thread.cpp:287` | `bool __stdcall PalGetMaximumStackBounds(void**, void**)` on x64. Thread construction needs authoritative bounds for the calling thread. Foreign walks need that thread's accessible mappings and lifetime. | R18 lacks the P23R7 target object. The P23R7 fail-closed source was rebuilt with GUIDEXOS compile flags and its four hosted tests passed. No authoritative target stack provider exists. |
| Module identity and TLS, `Bootstrap/main.cpp:104,191` | `PalGetModuleHandleFromPointer` must identify the containing image. NativeAOT uses TLS and `_tls_index`. Requires real image ownership and initialized thread storage. | The existing shim returns `__ImageBase` and supplies a TLS anchor. It does not prove ownership or target TLS initialization. Establish an authenticated mapped-image handoff and TLS contract. |
| Synchronization and OS services, `Tools/Phase23/guidexos_link_shim.cpp:208–251,275–410` | Microsoft x64 Windows API contracts for module resolution, events, timing, handles and thread services. Runtime startup, GC suspension and lifetime depend on them. | Existing mappings include unsupported or placeholder behavior. The inventory lists all 39 ILC lazy method fixups and four module fixups. Qualify reachable services individually. No general Windows compatibility claim is made. |

The last row describes lazy runtime dependencies, which do not appear as unresolved linker symbols. The [R24 audit](evidence/R24/nativeaot-audit.json) records their exact node names. The R25 inventory records declaration candidates and shim mapping lines. A name match alone supplies no service semantics.

## Implemented contracts

`Tools/Phase23/code_registration_r25.h` validates the mapped image extent, disjoint code ranges, sorted nonoverlapping runtime functions and bounded unwind envelopes. It publishes one immutable record with release/acquire synchronization. It rejects duplicates and leaves the registry unchanged on failure. Lookup is allocation-free. Detachment requires quiescent readers. The runtime owns the published record, while the manager, image and callbacks must outlive all readers.

`Tools/Phase23/bounded_eh_r25.h` implements the pinned COFF root search and EH integer encoding. It distinguishes absent metadata, a decoded clause, end of enumeration and malformed input. Failed reads leave cursor and output unchanged. It validates managed address arithmetic and type and associated-data RVAs. It requires a readable, stable mapped image and an already validated function table. It does not establish image identity, section permissions, complete GC payload validity or target unwind behavior.

`stage_registration_r25.py` checks the exact source hashes and stages only the modified RuntimeInstance files and two headers. The GUIDEXOS registry is appended to the class to preserve existing field offsets. The staged constructor remains the only observed allocation site. The old independent GUIDEXOS publication methods fail closed. Other targets retain their existing behavior. The staged object compiles with the original target flags and is included explicitly in both link attempts. A full rebuilt runtime archive and target execution remain unqualified.

## Qualification results

| Suite | Passed | Failed | Skipped | Not run |
| --- | ---: | ---: | ---: | --- |
| R23 PE Debug / Release | 58 / 58 | 0 | 0 | 0 |
| R24 preflight Debug / Release | 13 / 13 | 0 | 0 | 0 |
| R25 publication Debug / Release | 56 / 56 | 0 | 0 | 0 |
| R25 EH Debug / Release | 1 suite / 1 suite | 0 | 0 | 0 |
| R25 EH authentic root comparisons | 1,284 / 1,284 | 0 | 0 | 0 |
| R25 EH authentic typed clause and truncation | 1 / 1 each | 0 | 0 | 0 |
| Bounded / Windows-reference unwind | 69 / 69 | 0 | 0 | 0 |
| R21 image / stack, each configuration | 97 / 13 | 0 | 0 | 0 |
| ELF allocation / LoadElf integration, each configuration | 20 / 15 | 0 | 0 | 0 |
| Hosted authentic GC/EH consumer | 1 suite | 0 | 0 | 0 |
| Hosted finalizer context | 20 | 0 | 0 | 0 |
| Windows host hijack assertions | 15 | 0 | 0 | 0 |
| Target-built P23R7 fail-closed stack PAL | 4 | 0 | 0 | 0 |
| Hosted execution context C++ / C# | 29 / 14 | 0 | 0 | 0 |
| PowerShell parsing | 87 files | 0 | 0 | 0 |
| NativeAOT compiler / fixed link / relocatable link | 1 compile / 0 links | 2 links | 0 | 0 |
| Release EFI loader build | 1 build | 0 | 0 | 0 |
| Bootstrap target contract | 0 | 0 | 0 | 1 suite |

The two unwind runs include 20 Windows reference comparisons. The GC/EH consumer uses the Windows archive and a hosted fixture. It exercises authentic roots, a typed clause and a synthetic R13 unwind probe. Compacting GC and full exception propagation remain untested. The new EH suite also tests all three clause kinds, five integer widths, invalid input and unchanged state after rejection. Its Debug and Release harnesses both use the release static CRT and iterator ABI required by the pinned Windows archive. Debug uses unoptimized code and debug information.

The standard bootstrap target runner was attempted and blocked by the absent P23R8 staging checkout. The standard stack PAL runner initially lacked its target-built object. Rebuilding the pinned P23R7 source from the retained patch allowed its four hosted checks to pass. The execution-context runner initially mixed MSVC 14.51 with 14.52 STL headers. A temporary runner using the installed matching 14.52 compiler passed both suites. These recoveries do not establish target stack ownership or suspension.

The EFI build succeeded with eight warnings and zero errors. Its 52,224-byte artifact has SHA-256 `57000787806D6CBA804DCFFCA89F9F344035288F418C9082FA259560A135457B`. It is a separate regression build. The native PE fixture has SHA-256 `055AD3A88B3A3E756FB0B1E87820B772EAEF57B1E0D7A338D919F4DE42AD1BCA`. Neither is a GUIDEXOS NativeAOT target PE.

## Acceptance gates

| Gate | Status | Evidence |
| --- | --- | --- |
| A | PASS | [Baseline probe](evidence/R25/baseline-probe.json) matches R24 hashes and failures |
| B | PASS | Source inventory above and 39-method [lazy inventory](evidence/R25/lazy-provider-inventory.json) |
| C | PASS | Genuine bounded publication and EH contracts staged and target-compiled |
| D | PASS | Hosted Debug and Release provider and EH tests, including genuine manager comparisons |
| E | PASS | R24 13/13 in Debug and Release |
| F | BLOCKED | Fixed link LNK2019 and LNK1120 |
| G | BLOCKED | Relocatable link LNK2019 and LNK1120 |
| H | BLOCKED | No target import directory to inspect |
| I | BLOCKED | No linked target metadata to qualify |
| J | BLOCKED | No relocatable target image to load at multiple bases |
| K | BLOCKED | Available regressions pass, bootstrap target suite lacks its source checkout |
| L | PASS | R24 and MODERN_INPUT clean, retained runtime status unchanged, production paths untouched |

## Reproduction

Run from the R25 checkout with the retained R18 and R19 inputs. Use fresh absolute output directories. The following commands reproduce the target trace and provider qualification.

~~~powershell
$root = (Get-Location).Path
$r18 = 'D:/dev/guideXOSUEFI_BUILD_INFRA_R18'
$r19 = 'D:/dev/guideXOSUEFI_BUILD_INFRA_R19/out/dotnet/r19-gc-eh-hosted-withvcvars-retry2'
$out = Join-Path $root 'out/r25-repro'
New-Item -ItemType Directory $out
./Tools/PeContract/trace_target_link.ps1 -R18Root $r18 -OutputRoot "$out/baseline"
python Tools/Phase23/stage_registration_r25.py --runtime "$r18/out/rt/src/coreclr/nativeaot/Runtime" --output "$out/overlay"
./Tools/Phase23/build_registration_r25.ps1 -R18Root $r18 -Overlay "$out/overlay" -OutputRoot "$out/runtime"
./Tools/Phase23/trace_registration_r25.ps1 -Baseline "$out/baseline" -RuntimeObject "$out/runtime/RuntimeInstance.cpp.obj" -OutputRoot "$out/links"
./Tools/Phase23/run_registration_r25_tests.ps1 -OutputRoot "$out/provider"
./Tools/Phase23/run_bounded_eh_r25_tests.ps1 -FixtureRoot $r19 -OutputRoot "$out/eh"
./Tools/Phase23/build_stack_pal_r25_test.ps1 -RuntimeCompileCommand "$out/runtime/compile.cmd" -Overlay "$out/overlay" -OutputRoot "$out/stack"
python Tools/Phase23/inventory_providers_r25.py --runtime "$r18/out/rt" --output "$out/lazy-inventory.json"
~~~

The regression runs used the following commands with separate fresh output directories.

~~~powershell
./Tools/PeContract/run_pe_contract_tests.ps1 -OutputRoot "$out/pe" -HostedImage "$r19/publish/guideXOS.NativeAotGcEhFixture.exe"
./Tools/Phase23/run_registration_r24_tests.ps1 -OutputRoot "$out/r24" -Fixture "$out/pe/native-relocation-fixture.exe"
./Tests/NativeAotUnwind/run_x64_unwind_tests.ps1
./Tests/NativeAotUnwind/run_r21_contract_tests.ps1 -OutputRoot "$out/r21"
./Tests/NativeAotUnwind/run_elf_allocation_capture_tests.ps1 -OutputRoot "$out/elf-capture"
./Tests/NativeAotUnwind/run_elf_loader_capture_integration_tests.ps1 -OutputRoot "$out/elf-integration"
./Tools/Phase23/run_gc_eh_consumer_tests.ps1 -FixtureRoot $r19 -OutputRoot "$out/gc-eh"
./Tools/Phase23/run_hosted_finalizer_context_tests.ps1 -OutputRoot "$out/finalizer"
git diff --check
~~~

For execution context, copy the existing runner to the output directory, replace its repository-root assignment with the absolute checkout path and its `14.51.36231` compiler directory with `14.52.37025`, then invoke the copy with `-OutputRoot`. This uses the installed matching compiler and headers. The host hijack source is `Tests/NativeAotUnwind/bootstrap_hijack_windows_host_tests.cpp`, compiled with `cl /std:c++17 /EHsc /W4 /WX /MT` and linked with `kernel32.lib` in the x64 developer environment. The EFI build uses MSBuild on `guideXOSBootLoader/guideXOSBootLoader.vcxproj` with `/t:Build /p:Configuration=Release /p:Platform=x64` and isolated absolute `OutDir` and `IntDir` values. PowerShell parsing used `System.Management.Automation.Language.Parser.ParseFile` on tracked scripts and the new Phase23 scripts.

## R26 scope and Modern Input

Integrate the pinned genuine COFF manager with bounded unwind, GC and EH failure propagation. Establish authenticated image ownership and callback provenance before constructing the manager and calling the prepared registration path. Qualify thread stack mappings, TLS and reachable PAL services. Repeat fixed and relocatable links, then inspect actual PE imports, metadata and relocation at multiple bases.

Modern Input MI5 remains at its existing marker. A qualified target PE would enable future loader work. Native USB keyboard and mouse support still requires independent target and physical hardware qualification.
