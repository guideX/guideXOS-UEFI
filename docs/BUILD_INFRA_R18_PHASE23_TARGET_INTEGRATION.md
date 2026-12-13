# BUILD_INFRA-R18 — Phase 23 Inputs and Target Integration

**Outcome: `R18_TARGET_DEPENDENCY_ADVANCED` (B).** R18 rebuilt and verified a source-matched GUIDEXOS NativeAOT input set, staged it from the existing producer, and ran the existing `guidexos-x64` proof through target-specific native code generation. The ordinary link stopped at one unresolved runtime code-manager registration symbol. No target executable was produced, and this does not qualify a production kernel or boot.

## 1. Starting source and Git identities

R18 was created as an independent worktree at `D:\dev\guideXOSUEFI_BUILD_INFRA_R18`, branch `codex/build-infra-r18`, from accepted R17 commit `29d5721c6ebc1b4bd2faab0013391dfc7dd423a2`.

Before R18 changes, the related checkouts were verified as follows:

| Checkout | Branch | HEAD | State |
|---|---|---|---|
| `D:\dev\guideXOSUEFI_MODERN_INPUT` | `MODERN_INPUT` | `f41a59f3ee3f84d361cd25910398579ab91463d7` | Clean |
| `D:\dev\guideXOSUEFI_BUILD_INFRA` | `BUILD_INFRA` | `6c3e8e5645787f30f015dbbc111289d41f067147` | Clean |
| `D:\dev\guideXOSUEFI_MI9_KERNEL_HANDOFF` | `MI9_KERNEL_HANDOFF` | `5adefe5d6b01e13f9461fc8841e0d24d7f931c0c` | Clean tracked state; ignored `out` preserved |
| R17 worktree | `codex/build-infra-r17` | `29d5721c6ebc1b4bd2faab0013391dfc7dd423a2` | Clean tracked state; ignored build outputs preserved |

The original dirty runtime recovery checkout at `D:\dev\guideXOSUEFI_RUNTIME_RECOVERY2R5\out\rt` remained untouched; it still points at `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3` and has its pre-existing dirty source state. R18 used a separate clone with canonical remote `https://github.com/dotnet/runtime.git`. That clone was clean before patches, at runtime source commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, source tree `8efc9f610d91a6015e4773a51aaa85df8ceeca02`.

## 2. Runtime pack provenance

The R17-reported private ILC binary hash was present in earlier output archives, but their ILC build records and Phase 23 manifests did not match the R17 provenance inventory. In particular, the expected R17 manifest hash `7431AAF0CF31D289C18344585E6577054EAD95DB58BCD50894222DCDFDBA9A42` was not found. The available sibling manifests had different hashes, so none was copied or accepted as an R18 input.

R18 applied the checked-in Phase 21, 22, and 23 source patch producers to its clean runtime clone. Their generated records bind each phase to the pinned runtime commit and have these SHA-256 values:

| Record | SHA-256 |
|---|---|
| `out\dotnet\phase21-source-patch\phase21-source-patch-record.json` | `0D26C8E68A746F40247B4AE0FC29E670B45318DD37148806CC7D19181FC91290` |
| `out\dotnet\phase22-source-patch\phase22-source-patch-record.json` | `9814C1667423F89F34307F05931E93FBBF37409E01CB458D5469F10AA239EF86` |
| `out\dotnet\phase23-source-patch\phase23-ilc-source-patch-record.json` | `AD09DD454617BB1A66CA04CCBC1FAE720A0569D6109E70602829A9E62793B2A9` |

The Phase 22 target build used MSVC x64 `14.52.37025`, Windows SDK `10.0.26100.0`, and CMake `4.3.1` (`cmake.exe` SHA-256 `5BCEFFE9F0ED0F3E6B4C4372EE04CE0121978BC2D82EFC7711B5AA0B721ACE69`). The Phase 19 tool lock now contains the actual 64-character SHA-256 for `lib.exe`; the previous lock entry was malformed at 63 hex characters.

The required `zlibstatic.lib` came from the zlib-ng source vendored in the pinned runtime tree: `v2.2.1`, upstream revision `d54e3769be0c522015b784eca2af258b1c026107`, Git tree `7a7120bc9c82443b79406643143da1facc059c27`. The produced library hash is recorded below and in the pack manifest.

## 3. Private ILC provenance

R18 rebuilt the private compiler from `src\coreclr\tools\aot\ILCompiler\ILCompiler.csproj` in the clean, patched runtime clone. The build record is `out\dotnet\phase23-private-ilc\private-ilc-build.json`, SHA-256 `E2262011E2C12A4CE37964DACB9B7922E7BB5684A8EBA1C3162B55A92B6F14AA`. It identifies runtime commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, target `guidexos-x64`, target OS `guidexos`, patch identity `guidexos-ilc-target-v1`, and the Phase 23 source-patch record hash above.

The rebuilt `ilc.exe` is 156,160 bytes and SHA-256 `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D`, matching the R17-reported ILC binary hash. R18 verified the ILC hash against its build record, then verified the same hash in the generated compiler package and restored package cache. The host JIT interface is separately identified as `jitinterface_x64.dll`, SHA-256 `439A6189D1A20E6834319683ABD5442280F6A64BABFC3DD7A6B1CCFBDB904387`.

## 4. Manifest identity and content verification

R18 ran `Tools\Phase23\stage_guidexos_private_pack.ps1` only after the Phase 19 PAL contract, Phase 22 target libraries, bootstrapper object, private ILC, and signed host package inputs were present. The generated `out\dotnet\phase23-runtime-pack\guidexos-runtime-pack.manifest.json` has SHA-256 `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D`.

The manifest records target `guidexos-x64`, OS `guidexos`, x64, source commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`, COFF objects, Microsoft x64 ABI, MSVC final linker, `/NODEFAULTLIB`, no Windows SDK native libraries, no direct P/Invokes, `wmain`, and `stockWinX64Fallback=false`. It records 20 Phase 19 external contract symbols plus five local helper names. It also explicitly leaves `managedCoreLibAdaptationComplete=false` and states that the pack is not execution authorization.

R18 recomputed every source asset hash and checked that the matching bytes were present inside a generated package archive. All seven entries matched. Package nuspec identities and versions matched the manifest. The original upstream Microsoft packages were copied independently into the R18 profile and verified with `dotnet nuget verify --all` before use; those signed inputs are distinct from the locally repacked output packages.

## 5. Restored and staged build inputs

The pinned .NET SDK archive was copied into R18 and checked against the R17 lock before and after staging: 300,608,304 bytes, SHA-512 `24B670AD3D923BFCF47DF6C3B034152398B42F6DBC388E10D783AEE1CFB5E5817D399FC0AE2A12CFA822A55E61D34830CCB15C50EF6EFEE437AB874BB7C79430`. The extracted `dotnet.exe` reports `10.0.401`, SHA-256 `21A46F1E5235CF4E844B9DE5429F0E198B9C97A41F0503A66442F1D639CA3EE6`.

The signed upstream package inputs and managed reference dependencies were checked separately:

| Input | Bytes | SHA-256 | Verification |
|---|---:|---|---|
| `Microsoft.DotNet.ILCompiler` 9.0.0 source package | 94,981 | `D434CE07E184783A1E87D1F5434F4E4777D71509F49678814D1C83B1537E8146` | Microsoft author and NuGet repository signatures verified |
| `runtime.win-x64.Microsoft.DotNet.ILCompiler` 9.0.0 source package | 50,803,315 | `4167135D3550705F51C214FC4BA061356CDBCDF59EDDD4BB3935554FC497DF4E` | Microsoft author and NuGet repository signatures verified |
| `Microsoft.NETCore.App.Ref` 9.0.20 | 6,966,839 | `E8543ABBB80271FD0869B9A7659DA3514D93A583501F370FB6A4F505AA1A3242` | Microsoft author and NuGet repository signatures verified |
| `Microsoft.NET.ILLink.Tasks` 9.0.0 | 1,498,854 | `DB7FA5C47A71561ECC7BDE369928C7C5021D47A6A45F4E99280529DE8CE227EC` | Microsoft author and NuGet repository signatures verified |

The 9.0.20 reference pack is the SDK-selected managed reference package; it is not a target runtime pack. The proof's `project.assets.json` contains target `net9.0/guidexos-x64`, with the custom `runtime.guidexos-x64.Microsoft.DotNet.ILCompiler` package. It does not contain a `win-x64` target. All restored packages and build tools were placed under R18 output/profile directories.

The generated Phase 23 package archives are local build outputs, not Microsoft-signed upstream packages:

| Generated archive | Bytes | SHA-256 |
|---|---:|---|
| `microsoft.dotnet.ilcompiler.9.0.0.nupkg` | 42,562,620 | `82D28193D69E48587A24A472E64688D982ED4FEB0C485563D2984548D9685F03` |
| `runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg` | 5,967,101 | `08AB1FFC429158A8022E38A39B2ED79E90B4CC85DE58D215374F7E754B39EC6D` |
| `runtime.win-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg` (host-only support) | 81,802,189 | `ACDFF8035D569B8BE1A413D639B7AE489D65712B1FA5D25982C8F357A17500EB` |

Restore emitted `NU1903` for the pinned `Microsoft.DotNet.ILCompiler` 9.0.0 package, citing a high-severity advisory. R18 kept the accepted package version and recorded the warning; it did not change or suppress the dependency.

The large generated runtime source tree, SDK, runtime libraries, and packages remain in ignored R18 `out` paths; they are not committed.

## 6. Target compiler readiness

`Tools\Phase22\runtime-identifier.graph.json` registers only `guidexos-x64` and gives it an empty import list. The Phase 23 proof project targets `net9.0`; its GUIDEXOS configuration adds `guidexos-x64` to the SDK's known ILC/runtime pack lists without adding a `win-x64` RID import. The private ILC target patch keeps `TargetOS.Guidexos` distinct from Windows, selects the Microsoft x64 ABI and COFF writer, and rejects non-x64 GUIDEXOS targets.

The successful NativeAOT response file contains `--targetos:guidexos`, `--targetarch:x64`, and `RUNTIME_IDENTIFIER=guidexos-x64`. The link response uses only `runtime.guidexos-x64` native assets, `/NODEFAULTLIB`, fixed-base PE/COFF settings, and `/ENTRY:wmain`; it has no `/FORCE:UNRESOLVED` and no Windows SDK default libraries.

The production project is still `guideXOS\guideXOS.csproj` on `net7.0`, `win-x64`, and ILCompiler 7, with `KMainWrapper` and a NATIVE subsystem. `build.ps1` still publishes the Windows RID path and converts the PE output to ELF. The Phase 23 proof is `net9.0`, has a `wmain` entry, and emits target COFF inputs. R18 did not retarget the production project because those project/output contracts are not interchangeable and the target runtime still lacks a real code-manager registration provider.

## 7. Build-script changes

R18 made these bounded tracked changes:

- Corrected the malformed 63-character `lib.exe` SHA-256 in `Tools\Phase19\runtime-pack.lock.json`; a focused test now validates hash width and the exact installed binary hash.
- Expanded the Phase 22 builder's default targets to include `Runtime.WorkstationGC`, `bootstrapper`, `Runtime.VxsortDisabled`, `standalonegc-disabled`, and `zlibstatic.lib`, the inputs consumed by Phase 23 staging.
- Fixed Phase 22 build-record parsing for Windows PowerShell 5.1. It now assigns the JSON array directly instead of wrapping a pipeline result that Windows PowerShell reports as one array object. The regenerated record correctly reports 2,056 compile database entries.
- Added focused Phase 22 source checks for the complete target set and the compile-database array handling.

The Phase 22 archive record reports 61 members, one GUIDEXOS GC environment member, zero Windows GC members, and zero Windows PAL members. The compile database includes one Windows GC row for a configured `gc_pal` target, but that object is not a member of `Runtime.WorkstationGC.lib`; its archive member inventory is the linked runtime evidence. It also contains two GUIDEXOS GC compile rows for workstation and server configurations.

## 8. Actual Phase 23 proof result

The proof reached these stages in order:

| Stage | Result |
|---|---|
| Manifest verification | Passed target, source, and runtime-pack checks; all seven declared asset hashes matched. |
| Runtime pack verification | Passed package identity/version checks and verified packaged asset bytes. |
| Private ILC verification | Passed build-record, source-patch-record, compiler binary, generated compiler package, and restored package-cache SHA-256 checks. |
| Target-specific compilation | Passed: the compiler generated a 977,725-byte AMD64 COFF object, SHA-256 `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E`. |
| Linking | Failed at the ordinary MSVC link, with no forced unresolved mode. |
| Runtime symbol resolution | One unresolved external was reported: `RhRegisterOSModule`, referenced by `bootstrapper.obj` from `wmain`; linker reported `LNK2019` and `LNK1120: 1 unresolved externals`. |
| Artifact structural validation | Not reached. No target `.exe` was produced; the attempted map file is zero bytes. |

The generated link response file is `out\dotnet\phase23-user-managed-proof\obj\Release\net9.0\guidexos-x64\native\link.rsp`, SHA-256 `4A4081A097542A7B0745A367CD9D79F59D87C8C809BACDA8775D5F9AE303A490`. The managed intermediate `guideXOS.UserManagedProof.dll` (3,072 bytes, SHA-256 `F7EFA3E68F0D6430317D58679BD7A78D8D2EC97AAD41B096554188AA45E1928E`) is not the target executable. A separate Phase 19 Windows proof executable was produced (886,272 bytes, SHA-256 `3F0C5D1787389D6E039A53E2F0B37CD18DD890A33810577722E2687FE9956C8D`); it is not a UEFI kernel or a substitute for this proof.

The same restore, target-code-generation, and link frontier was reproduced under Windows PowerShell 5.1 as well as the PowerShell 7.7 host. Both runs stopped at the same single unresolved symbol.

## 9. Production target result

No authentic production kernel publish or link was attempted through the legacy `net7.0`/`win-x64` project path. The Phase 23 user proof demonstrates that the custom RID, private compiler, and target pack reach NativeAOT target code generation; it does not establish that `guideXOS.csproj` can be migrated safely or that a complete production kernel links. No boot artifact was accepted.

## 10. Remaining unresolved symbols and provider classification

The current one-symbol list is from the R18 bounded Phase 23 user proof. It is not a new full-kernel symbol inventory and does not mean the historical R17 44-symbol list transfers unchanged.

| Provider area | R18 proof evidence |
|---|---|
| Code-manager registration | **Blocking:** `RhRegisterOSModule`. Bootstrap `main.cpp` calls it to register the managed code range and unboxing stubs. The Windows implementation in `CoffNativeCodeManager.cpp` parses the PE exception directory and registers a `CoffNativeCodeManager`; the Unix implementation is in `UnixNativeCodeManager.cpp`. The GUIDEXOS CMake branch selects `gcenv.guidexos.cpp` and does not include either code-manager source. No target pack library defines the symbol. It needs a real GUIDEXOS module/code-manager provider; no placeholder was added. |
| ThreadStore and runtime startup | No additional linker error surfaced for this small proof. Runtime initialization, ThreadStore, scheduler, and thread services were not executed or qualified. |
| Garbage collection | The target WorkstationGC, Vxsort-disabled, standalone-GC-disabled, and zlib libraries were present and hash-checked. No GC was executed; no broader kernel closure is claimed. |
| Stack unwinding and exception handling | No additional linker error surfaced in this proof. No final target image existed for `.pdata`/unwind validation, and no target EH execution occurred. |
| Runtime imports | No final image existed for import auditing. The response file uses `/NODEFAULTLIB` and contains no Windows SDK libraries. |
| Target-specific platform abstractions | The Phase 19 contract object was included. The only reported linker error was `RhRegisterOSModule`; this does not establish complete PAL, VM, time, CPU, or import-provider closure. |

The blocker is consistent with the missing `RhRegisterOSModule` implementation in the GUIDEXOS runtime source selection. R18 did not add a success-returning registration stub or change linker policy.

## 11. Regression counts

| Suite | R18 result | Scope |
|---|---:|---|
| Phase 19 focused checks | 7 passed | Import audit and locked native toolchain behavior |
| Phase 22 target-input/build-record checks | 2 passed | Phase 23 target assets and Windows PowerShell JSON-array handling |
| Managed-artifact tests | 45 passed | Existing audit/generator baseline |
| Hosted finalizer context | 20 passed, 0 failed | Windows worker/fiber ownership only; executable SHA-256 `A82CBA27BA838749D670A84DC9486C6B75D45A896DFABDDE215DE07F06742AF3` |
| x64 unwind, bounded-only | 69 passed, 0 failed | Hosted bounded evaluator |
| x64 unwind, Windows reference | 69 passed, 0 failed; 20 reference comparisons | Hosted `RtlVirtualUnwind` comparison only |
| PowerShell parser | 6 scripts passed | `build.ps1`, Phase 19/22/23 producers and proof scripts |
| `git diff --check` | Passed | Tracked patch hygiene |

The 45/20/69 suites remain hosted regression evidence and are not NativeAOT kernel runtime qualification.

## 12. Newly produced artifacts and hashes

| Artifact path (relative to R18 root) | Bytes | SHA-256 |
|---|---:|---|
| `out\rt\artifacts\obj\coreclr\guidexos.x64.Release\nativeaot\Runtime\Full\Runtime.WorkstationGC.lib` | 5,562,622 | `F20B0BC30FF91A23C1C17E2D0F6D14AE09E99F8093AAADD52F2CA7B87146F0F1` |
| `out\rt\artifacts\obj\coreclr\guidexos.x64.Release\nativeaot\Runtime\Full\Runtime.VxsortDisabled.lib` | — | `F84781916436AAFF4525566F79EC325674E0EA57F4DA7CDA498F23C0CA8F27E9` |
| `out\rt\artifacts\obj\coreclr\guidexos.x64.Release\nativeaot\Runtime\Full\standalonegc-disabled.lib` | — | `CB253807BE84D387939CCEB3695A372875A7863246067C7992250455B539BC9F` |
| `out\rt\artifacts\obj\coreclr\guidexos.x64.Release\_deps\fetchzlibng-build\zlibstatic.lib` | — | `7C66F065ED43B59129CA050BA76B9BB2507A57AC7FDDF23CF30489D06A1FE0FC` |
| `out\rt\artifacts\obj\coreclr\guidexos.x64.Release\nativeaot\Bootstrap\base\CMakeFiles\bootstrapper.dir\__\main.cpp.obj` | — | `85D00FB9D0C08A1AF63335BDEBF48E820E2486EDCEE162B4FCF8776100AC9EEB` |
| `out\dotnet\phase19-runtime-pack\guidexos_nativeaot_pal_contract.obj` | 3,957 | `05B359F7108D7C90B8259B524F4838639CFC09CFB2D449E064B3D1626CBA9B15` |
| `out\dotnet\phase23-runtime-pack\guidexos_link_shim.obj` | — | `9008CB3B77068FDF5577EDA870FA657AEDEA77EA05EEF6EC108280DA8E055545` |
| `out\dotnet\phase23-runtime-pack\guidexos-runtime-pack.manifest.json` | 6,133 | `13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D` |
| `out\dotnet\phase23-private-ilc\ilc-published\ilc.exe` | 156,160 | `268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D` |
| `out\dotnet\phase23-user-managed-proof\obj\Release\net9.0\guidexos-x64\native\guideXOS.UserManagedProof.obj` | 977,725 | `E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E` |

The Phase 22 native build record is `out\dotnet\phase22-native-runtime\native-build-record.json`, SHA-256 `EDCF9625367221D698FD0042E4174BD6B21B21547E9169C05D6A03514D734277`. The final pack manifest, local packages, private ILC record, target compile object, and link response are preserved under ignored R18 `out\dotnet` paths.

## 13. Remaining dependency ordering

1. Implement and test the real GUIDEXOS `RhRegisterOSModule`/code-manager registration contract, including module bounds, PE exception metadata, and unboxing-stub registration, against the actual kernel loader model.
2. Re-run the ordinary link and record the new exact unresolved list. Attribute each remaining symbol to a real runtime/PAL provider across startup, ThreadStore, GC, unwind, EH, imports, and target platform services.
3. Align the production kernel's target framework, private ILC, target pack, entry contract, linker properties, and UEFI output format in an explicit opt-in path. Preserve the existing validated development workflow until the replacement is source-matched and qualified.
4. Only after a complete production link and independent provenance/structural audit should a candidate be considered for guest testing. MI9 remains blocked; no QEMU or QAC was run in R18.

## 14. Recommended R19 scope

Keep R19 bounded to a genuine GUIDEXOS code-manager registration provider and the next ordinary link frontier. Add no fake runtime registration, success-returning placeholders, forced unresolved link, or broad runtime rewrite. After that dependency is implemented and tested, wire the production kernel project behind explicit source-matched target properties and qualify its output separately from the Windows proof.
