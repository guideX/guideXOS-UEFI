# RECOVERY4R5R3 target-runtime test readiness

## Baseline and dependency boundary

The checkout is `D:\dev\guideXOSUEFI_APP_MODEL`, branch `APP_MODEL`, starting at `e4ce044945cee5635a22e3603a5688d203a1682b`. Pre-existing Python bytecode changes are preserved.

The existing GUIDEXOS NativeAOT loader can map a Phase 26 image and enter its generated `wmain` through the bootstrap. The retained V2 proof returns 42 without a P/Invoke. A new workload needs a new managed proof image and GXMI descriptor, with the same V2 CoreLib and private runtime pack. Its image hash is not admitted by the current kernel. Executing it would require a separately authorized test identity and corresponding kernel allowlist change and rebuild, or an independently approved admission mechanism. The loader and PAL need no changes for an existing supported symbol. Any changed runtime would require rebuilding CoreLib, runtime pack, native inputs and the proof, then measuring the new identities. A changed kernel requires the .NET 7 build and ELF conversion. A bootable test package would require a separate RDSK/ESP assembly and exact package admission. Production advancement would additionally require all 41 proofs, descriptors, allowlist, kernel, both RDSKs and ESPs to be rebuilt and requalified. No production identities or trust policy are to change here.

No test image may be launched under the current admission policy. This phase excludes QEMU, QAC and hardware execution.

## Architecture and target contract

`Kernel/Misc/ManagedImage.cs` validates the GXMI descriptor against the PE and its SHA-256 against the compiled identity policy before mapping it. The loader maps the fixed-base image, startup, runtime state, GS, TLS and FLS pages and writes the TLS index and runtime state. The Phase 26 bootstrap in `Tools/Phase26/bootstrap.asm` validates the startup block, checks GS:0x58 and the TLS block, then calls the descriptor-derived NativeAOT `wmain`. NativeAOT initializes its own runtime before calling managed Main. The bootstrap publishes the return result and exits via Ring 3 operation 2. The .NET 7 kernel's own CoreLib is separate from the .NET 9 user image.

The generated lazy P/Invoke path is `ResolvePInvoke` → `ResolvePInvokeSlow` → module-cell fixup → `FixupMethodCell` → `PalGetProcAddress`. The V2 CoreLib import is an in-image runtime import with pointer-sized module and result and a byte-name argument. A zero module cell becomes sentinel 1. Other module handles are rejected by CoreLib with `InvalidOperationException`. A readable, nonempty NUL-terminated name of at most 255 bytes is required. The PAL ignores its opaque handle and searches its static, case-sensitive name table. It returns an in-image address or null. A null result becomes `EntryPointNotFoundException` in CoreLib. The target branch has no Windows fallback. Successful resolution stores the address in the method cell; subsequent calls can use it directly. The slow path restores the saved thread-local P/Invoke error in a finally block.

The lookup itself makes no syscall. The returned function or runtime startup may use the PAL syscall veneer. `guidexos_phase26_syscall.asm` translates Microsoft x64 arguments to RAX=operation, RDI/RSI/RDX/R8/R9=arguments 1–5, executes `int 0x80`, and returns RAX. It preserves RDI and RSI. The kernel dispatcher in `Ring3Abi.Dispatch` implements VM 0x20–0x24, TLS/FLS 0x30–0x35, thread 0x40–0x42, time 0x50–0x52, random 0x60 and exit/fail-fast 0x70–0x71. These are operations, not symbol IDs. Individual return conventions differ. For example, frequency returns 1,000,000,000 in RAX, VM reserve returns an address or zero, and invalid operations return -38. The kernel returns the process-private runtime-state address for 0x42. `QueryPerformanceFrequency` returns 1 and writes that frequency to the supplied output pointer.

## Selected path and workload

Path B uses the existing loader and runtime with an isolated new proof. Path A's retained minimal proof returns 42 without a P/Invoke. Existing application proofs require their own admission and do not contain this V2 test. The new project is `Tests/Phase26/TargetRuntimeResolver`. It imports the known `QueryPerformanceFrequency` and an absent `GuideXosResolverTestMissing` through a named module. In this build, `DllImport("*")` generated a direct external reference and the absent symbol failed at link time. The named module produces lazy cells; GUIDEXOS resolves by name.

Main sets the P/Invoke error to 1234, checks the returned success and frequency, repeats the call, and catches the missing-symbol exception. Exit 0 means all checks passed. Codes 1–6 identify the failed checks or unexpected successful missing lookup. The expected frequency comes independently from the kernel dispatcher. The workload checks error preservation on both paths. An invalid module handle and malformed metadata cannot be supplied through ordinary generated imports. They remain uncovered dynamically. No arbitrary pointer probing or resolver modification was introduced.

The Phase 26 post-link adjustments are applied to a private copy using `Tools/Phase26/complete_phase26_test_image.ps1`. The resulting GXMI was produced by the existing Phase 26 descriptor builder. Neither file was staged into a production package.

## Measured evidence

All hashes below are SHA-256 of the measured file bytes. Source hashes reflect the working-tree representation and can vary with checkout line endings. Final outputs are retained locally under the ignored `out/recovery4r5r3/managed-proof-final`, `test-image-final` and `compiled-path-final` directories.

| Input or output | Identity |
|---|---|
| V2 transform | `2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304` |
| Replayed CoreLib source | `C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D` |
| CoreLib DLL | `31965F9CB55B396B37DF5F7799DD9F059A6298006D7181292E0C91E75EEC7941` |
| Target runtime NuGet package | `968D58C03FA43AA63D230777F9DDD682D9C4D07F596A0D654D50F47FD4FB3897` |
| Runtime pack manifest | `248DA2F4C8CCAE817BD19F81CF4411F6D5E6C75C3AC582D2938636DB6414CE9B` |
| Workload source | `80AD6D4E5FED5691273C0F4795DA7C2C3FCB9AA7131DB4DA6584BA3970F3C51E` |
| Workload project | `1FE29134DB90431CD0452A8C71E4E6BED5EEF465FAB4E4E091A71897E6E0803B` |
| Post-link helper | `50844F11619FDC25479351848285291E436B03EFDC32E68CB9DCCAD38F84BC12` |
| Linked map | `F7522D9822EDEFA9E5029568FE0BF39897C481966DCFF899F43E59C62F36CAE6` |
| Test EXE | `1D18C6D33D64F9358D69AC0DD4269BC5A3FDA219D5A7FCEEC781F57D9D32E819` |
| Test GXMI | `CC8AC394CA4403C4AE6B86CC5C852D648757AA454798042EBC511C76FC5384CD` |

The actual ILC response file selects the cached target CoreLib. The DLL and PAL, shim and syscall objects in the target package match the extracted cache bytes. Their hashes are respectively the CoreLib hash above and `8FE44BBD4B41CB27B1817FA6E72AF36F9E4247A105500A4A394F2BBB4DE5841E`, `2CE9E7FF209841F1ACBA72BCE380761F02E5783EA6158CD40BA28AA7FB7BB871`, and `67BC040CC6CFFEAA628132D2E9657639A49BB05189C127C7F9BABB7ADEA7820E`. This checks byte agreement with the retained package. Full independent source-to-package authentication remains open.

## Offline verification and reachability

* V2 replay from the pinned runtime revision passed with the recorded source and patch identities. The isolated named-import publish, post-link adaptation and descriptor generation succeeded. The first wildcard-import link failed as described above.
* The compiled-path verifier passed with direct PAL dispatch, two error-restore stores, no reachable Windows fallback in the checked fixup and no native DLL imports.
* The map and disassembly show Main at `0x0000401000065A50` calling the workload stub at `0x0000401000065990`. That stub calls `ResolvePInvoke` at `0x0000401000060D80` using its own cell, then calls the returned address. The missing-symbol cold path also calls `ResolvePInvoke` with its separate cell. The slow path is at `0x0000401000060D90` and `PalGetProcAddress` at `0x0000401000001AF8`. These are static reachability observations. No target instructions ran.
* The build retained the known ILCompiler NU1903 warning. No broad hosted tests were repeated. The output build record, response files, map and compiled-path report are under `out/recovery4r5r3`.

To reproduce, use a fresh output directory under `out/recovery4r5r3` and the retained Phase 26 pack. The publish command is `Tools/Phase23/build_user_managed_proof.ps1` with `-PackRoot out/recovery4r5/qualification-build3/phase26-runtime-pack`, `-OutputRoot <fresh directory>` and `-ProjectPath Tests/Phase26/TargetRuntimeResolver/guideXOS.TargetRuntimeResolver.csproj`. The script removes its output directory if present, so the directory must be new. Copy its published EXE to a fresh test-image directory, run the post-link helper on that copy, then run `Tools/Phase26/build_phase26_descriptor.py` with the EXE, generated map and new GXMI path. Run `Tools/Phase26/verify_phase26_resolver_v2_binary.py` with the same image and map and a fresh output directory. Recompute all identities before requesting authorization.

## Bounded observation plan

Existing kernel serial markers cover mapping, Ring 3 operations, results and exit. The bootstrap result block distinguishes entry called and returned. These markers alone cannot prove resolver entry. For an authorized future run, use an independently available debugger to observe the fixed-base resolver entry, fixup, PAL entry and return, and the workload's indirect call and exception path. Record only event classifications and return status, never raw pointers. Observe the frequency operation 0x51 and its result, the repeated cell cache hit, the missing lookup returning null, error restoration and the final exit code. Stop on an unexpected exception or fault and preserve the fault record. Debugger availability and guest behavior remain unverified. No new kernel instrumentation was installed.

## Proposed source-evidence contract

`APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1` remains a proposal in R4R5R2. The historical lock remains unchanged, including its 14 hash discrepancies, 53/54 inventory issue and six absent generated entries without hashes. The replay and package comparisons above provide partial evidence only.

| Required independent verification | Current status |
|---|---|
| Pinned upstream identity | Replay checks the pinned commit and relevant source blob. Complete clean-tree authentication remains open. |
| Phase 21–23 patches | Prior reconciliation supports ordered patch identities. A complete independent clean replay of all stages is still required. |
| V2 transform | Pinned instruction, source and output hashes replay successfully. |
| Complete inventory | Prior reconciliation identifies 53 modified files and five templates. Full build-input inventory remains unverified. |
| Generated provenance | Each consumed generated file needs generator and input hashes. The six legacy paths have no authenticated content. |
| Private build inputs | Package members and extracted cache match for the checked files. Complete toolchain, environment and input closure remain unverified. |
| Source-to-proof | Retained CoreLib build records, selected DLL, link response and emitted proof support the relationship. Independent reproducible source-to-binary attestation remains incomplete. |
| Managed allowlist | The new test identity is absent from the compiled admission policy. The 41 production identities were not rebuilt or reconciled to V2. |

No v1 verifier or production gate was installed. A future independent verifier must reject missing, extra and substituted inputs and prove each dependency edge from externally approved source identities. Output hashes alone cannot authorize the source. The old acceptance gate remains in force.

## Proposed authorization request

Request experimental source qualification for the V2 source and the single EXE/GXMI pair identified above, using the retained GUIDEXOS x64 runtime pack. This request grants no permission. Before any execution, the owner must separately authorize admission of that exact test image under an applicable policy. The current kernel rejects the new hash. An explicitly reviewed test-only kernel allowlist and rebuild, or another independently approved admission mechanism, is the smallest missing prerequisite. Its exact kernel, loader, RDSK and ESP identities must be measured and separately admitted before launch. No such package was generated.

After admission, a separate QAC authorization would reserve one exclusive guest-testing lane for one launch, with a bounded observation window and the checks above. Stop on timeout or fault and retain diagnostics. Production source authorization for V2 and production candidate approval for exact loader, kernel, RDSK and ESP identities are separate decisions. None is requested or granted here.

## Disposition

**`RECOVERY4R5R3_TARGET_TEST_PARTIAL`**. An authentic target workload is compiled and statically reachable. Current admission policy excludes its identity, complete independent provenance is outstanding, and invalid-handle and malformed-name dynamic coverage remains open. The smallest execution prerequisite is approved test-image admission with a measured boot package. No QEMU, QAC, hardware, signing or production approval occurred.

Starting HEAD was `e4ce044945cee5635a22e3603a5688d203a1682b`. The qualification ending HEAD before the local deliverable commit is the same. The subsequent local commit contains this report and the test sources.
