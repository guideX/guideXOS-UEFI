# RECOVERY4R5R6 experimental kernel build and package

**Outcome B — `RECOVERY4R5R6_EXPERIMENTAL_BUILD_PARTIAL`**

The isolated NativeAOT kernel and RDSK v1 package exist. The compiled identity predicates and package closure checks passed. Authentic resolver/PAL observation and independent source provenance remain incomplete. The package is unapproved and has not been guest tested.

## Baseline and commits

Checkout `D:\dev\guideXOSUEFI_APP_MODEL`, branch `APP_MODEL`. Starting HEAD was `1eae355894f7049d0d80d371ae64e90b70e1ca09`. The implementation and evidence commit was `16daf665e10d240041eadfad1a694dfc1e50f266`. The report is committed separately so it can name that ending implementation HEAD. The report commit is the final checkout HEAD.

The tracked Phase 35 bytecode modification and untracked bytecode directories present at entry were preserved. Historical packages, locks and production pins were retained. No branch switch, reset, cleanup, push, signing or approval occurred.

## Admission and diagnostic

`ExperimentalResolverAdmission` explicitly selects the experimental predicate and diagnostic. The Phase 26 branch accepts only the finalized test digest with flags `0x1F` in that configuration. The full GXMI digest is checked before mapping, followed by the existing image hash and PE validation. The normal configuration retains the historical Phase 26 digest and the other existing identity checks. The original Phase 26 diagnostic retains four lifetimes and return code 42.

The experimental diagnostic schedules one lifetime and checks the intended identity, bootstrap return and exit code 0, dispatch and cleanup. It emits lifecycle markers based on kernel observations. It deliberately reports `EXPERIMENTAL_RESOLVER_EVIDENCE_AVAILABLE=0` and `EXPERIMENTAL_RESOLVER_QUALIFIED=0`. The retained V2 executable has no authenticated resolver-entry or PAL-return instrumentation. A successful exit alone cannot qualify it. The runtime and workload were retained unchanged in this generation. The ESP JSON describes the compiled selection and is not a runtime control file.

The workload calls `QueryPerformanceFrequency`, repeats it, checks the returned frequency and preserved P/Invoke error, and catches the missing-symbol exception. The compiled V2 path has no Windows fallback in the previously inspected resolver. A zero module cell becomes sentinel 1. Other nonzero handles are rejected before PAL lookup. Ordinary generated imports cannot supply a controlled invalid cell, and the PAL ignores its opaque module argument. Arbitrary pointers are unsafe. A reviewed target-only cell harness would require a new executable identity.

## Build and package

The .NET 7 kernel used ILCompiler `7.0.0-alpha.1.22074.1` with the existing NativeAOT runtime and native inputs. The .NET SDK driver was 11.0.101 and the MSVC toolset was 14.52.37025. Both experimental and `Ring3Phase26` production-policy publishes completed with normal linker resolution. The build reported .NET 7 end-of-support and LNK4281 base-address warnings. The native PE output was converted using `pe_to_elf_v2.py` and the `KMain` map symbol. The managed apphost is unsuitable for conversion.

| Artifact | SHA-256 |
|---|---|
| Experimental native PE | `CF0861BE3467D2C9704C59A1A4A34B849137C0D1E32453E2C38042B2BF9A1372` |
| Experimental kernel ELF | `27A37DDF00F4BC173BCD301F0DBC793925838CD463AB2EB2AEBCC1B83D9A6117` |
| Production-policy Phase 26 native PE | `AF2C3B5EA6394E8DACA3CD0D71DFFDE96FF6B2887650B78FDEC6B75C9182A4FB` |
| Final test EXE | `1D18C6D33D64F9358D69AC0DD4269BC5A3FDA219D5A7FCEEC781F57D9D32E819` |
| Test GXMI | `CC8AC394CA4403C4AE6B86CC5C852D648757AA454798042EBC511C76FC5384CD` |
| EFI loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` |
| RDSK v1 | `90662192560E28B24A7475ED34FFB75332C01F5A91FCDA45C89231DD0031E42B` |
| ESP tree | `4CE78B86336D3D08B5C2B4DE353462482291E10B5C5CF59E6C80C29AC6CEA65C` |
| RDSK file tree | `A8C92C47E5E01B4B35A4A1E9E346DA2539B7D70B193FE50DCD81A6EFAD88588E` |

The ELF is x86-64 ELF64 with eight load segments and entry `0x10045C4C` inside an executable segment. The loader is an x64 EFI application retained from the compatible recovery package. Handoff compatibility has structural support only. The ESP contains the loader, kernel, RDSK and experimental configuration. The tree hash uses sorted UTF-8 paths followed by NUL and each raw SHA-256 digest. All 595 RDSK entries matched the staged source. The 41 managed proof identities, descriptors and staged/RDSK bytes matched the retained compiled-input identity source. An initial stage used older proofs and failed audit. The successful stage used the retained matching source tree without rebuilding the proofs.

Artifacts and full build logs reside under `out/recovery4r5r6/`. The [package evidence](evidence/recovery4r5r6/package-evidence.json), [RDSK inventory](evidence/recovery4r5r6/rdsk-inventory.json) and [managed audit](evidence/recovery4r5r6/managed-audit.csv) retain the measured closure. Evidence records are provisional and grant no approval.

## Compiled and offline checks

The experimental linker map and [disassembly](evidence/recovery4r5r6/identity-disassembly.txt) show the eight digest-word comparisons and exact flags check. The [admission disassembly](evidence/recovery4r5r6/admission-disassembly.txt) shows the compiled reader calling the experimental predicate. The [production disassembly](evidence/recovery4r5r6/production-admission-disassembly.txt) retains the historical comparison.

`test_compiled_identity.py` copied the locally compiled pure predicate and its relative helper into a private executable allocation and called them with a synthetic NativeAOT byte-array layout. The experimental and production predicates each passed 36 controlled cases. The production predicate accepted the historical digest and rejected the experimental digest. These calls do not execute the full kernel, descriptor reader, mapping or runtime.

| Requested case | Result and scope |
|---|---|
| 1. Experimental identity | Compiled predicate passed. |
| 2. Production rejects experimental identity | Compiled Phase 26 predicate passed. |
| 3. Modified executable | Digest mutation rejected by compiled predicate and offline payload validation. |
| 4. Unknown identity | Each single-byte digest mutation rejected by compiled predicate. |
| 5. Incorrect descriptor | Offline payload validation rejected changed GXMI. Compiled descriptor reader execution remains unverified. |
| 6. Mismatched admission hash | Compiled predicate rejected changed digest and flags. Full kernel mapping path unverified. |
| 7. Incorrect diagnostic configuration | Package inventory rejected changed configuration. Runtime diagnostic selection unverified. |
| 8–9. Missing evidence or unexpected exit | Existing offline trace contract rejected synthetic missing evidence, nonzero exit and faults. No guest trace was supplied. |
| 10–12. Corrupted RDSK, substituted kernel or loader | Offline package identity checks rejected changed bytes for each actual file. Boot-time rejection unverified. |
| 13. Runtime or managed identity substitution | Managed artifact digest mutation rejected and all 41 staged identities audited. Independent runtime substitution execution remains unverified. |
| 14. Historical diagnostic | Production-policy predicate and historical contract retained. No four-lifetime guest execution occurred. |

The focused Phase 26 suite passed 15 tests. Package validation and the full RDSK inventory comparison passed. Reproduce the compiled checks with `python -B Tools/Recovery4R5R6/test_compiled_identity.py` and append `--production` for the Phase 26 policy. Run `qualify_package.py` with the ESP directory, `admission.json` and the saved package evidence path. The evidence comparison detects changes against its supplied record and provides no independent authority.

## Provenance and remaining gates

The [build evidence](evidence/recovery4r5r6/build-evidence.json) binds the source HEAD and modified source hashes, compiler and runtime archives, linker, build logs, response files, test EXE/GXMI, and the retained .NET 9 runtime pack. The [kernel reference inventory](evidence/recovery4r5r6/kernel-reference-inventory.json) records the actual `-r` inputs. The V2 CoreLib DLL measured `31965F9CB55B396B37DF5F7799DD9F059A6298006D7181292E0C91E75EEC7941` and the GUIDEXOS package measured `968D58C03FA43AA63D230777F9DDD682D9C4D07F596A0D654D50F47FD4FB3897`.

The runtime checkout is pinned to `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`. Ordered Phase 21, 22 and 23 patch hashes and the Phase 26 V2 transformation hash are recorded in the build evidence. The source lock remains unchanged at SHA-256 `2B9C3ADE7DEF3FB11CEB7D8627859E622F83ECFD81BF90475D279257B211A659`. Its historical 14 mismatches, 54 listed versus 53 modified paths, and six missing generated paths remain unresolved. The [R4R5R2 decision](APP_MODEL_RECOVERY4R5R2_RESOLVER_QUALIFICATION_DECISION.md) identifies those paths and the required source inventory. The clean independent replay, complete source/template and generated-input inventory, source-to-CoreLib and native pack verification, and owner-approved trust contract remain missing. Hash agreement with retained outputs does not establish production provenance.

The six legacy generated entries are the `.dll` and `.xml` pairs named `System.Private.CoreLib` under each of these paths, relative to `src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/`.

- `phase27-managed-service-proof/success-runtime-pack/_phase26-build/corelib-output/aotsdk/`
- `phase28-managed-sdk/success-runtime-pack/_phase26-build/corelib-output/aotsdk/`
- `phase30-managed-clipboard/oversize-runtime-pack/_phase26-build/corelib-output/aotsdk/`

Their missing content hashes remain unresolved in the historical lock.

The next technical step is to instrument the actual V2 CoreLib resolver and PAL boundaries with bounded observations, rebuild the affected runtime and test executable, regenerate the admission identity before rebuilding the kernel, and repeat package qualification. The test must distinguish resolver entry, PAL call and return, positive result, cached lookup, missing-symbol exception and error restoration. Observe process creation, runtime initialization, termination and resource release separately. A controlled invalid-handle cell test needs its own reviewed ABI setup. Keep the existing production pins and historical diagnostic unchanged.

## Guest execution scope

Build complete and structural checks complete for the staged candidate. Offline identity qualification is partial because full kernel rejection and runtime instrumentation remain unverified. Provenance is incomplete, experimental admission is unauthorized, and guest testing has not occurred.

After the missing offline gates pass, the proposed scope is one managed child lifetime of the newly identified package. Require exact inventory verification, real resolver/PAL observations, the known frequency result, missing-symbol failure, restored error state, exit 0 and balanced cleanup. The proposed wall-clock cap is 120 seconds. The kernel diagnostic also has a 4,000,000-iteration halt bound. Stop on timeout, unexpected termination, runtime fault, missing evidence or fallback. Reserve one exclusive single-child QAC slot only after separate owner authorization for that run. Use QMP shutdown and verify child and reservation cleanup. The owner must separately authorize the exact experimental admission policy and generation. Neither authorization was requested here. No QAC, QEMU or physical hardware execution occurred.

The existing offline contract requires these ordered observations from authenticated instrumentation: `image_admitted`, `process_started`, `runtime_initialized`, `resolver_entered`, `pal_lookup_attempted`, `pal_result_returned`, `resolver_returned`, `positive_lookup`, `cached_lookup`, `missing_symbol_returned_null`, `missing_symbol_exception`, `error_state_restored`, `process_terminated`, `resources_released`. These are proposed observation names. The current kernel cannot produce the complete sequence.
