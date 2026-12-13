# guideXOS UEFI APP_MODEL — RECOVERY4R4 Boot Dependency and Trust Boundary

**Outcome: `RECOVERY4R4_PHASE26_DEPENDENCY_CONFIRMED`**

**Decision:** The proposed AMCONV3B candidates are not qualified. Their 41 packaged managed proof executables are produced through the Phase 26 .NET 9 runtime-pack path. The current Phase 26 resolver transformation remains rejected, and the complete source-to-binary provenance is not authenticated. Corrected resolver work and candidate requalification are required before any approval.
**Date:** 2026-12-13

## 1. Baseline and preservation

| Item | Result |
|---|---|
| Checkout / branch | `D:\dev\guideXOSUEFI_APP_MODEL` / `APP_MODEL` |
| Starting HEAD | `f8a30efc10e5186e3f98e8c198a4dfab2868875f` |
| Evidence-capture ending HEAD, before this report commit | `f8a30efc10e5186e3f98e8c198a4dfab2868875f` |
| Starting tracked worktree | Clean |
| Pre-existing untracked item | `Tools/AMCONV2G/__pycache__/`; preserved |
| Source, package, keyring, and historical lock edits | None |
| Push, QAC, QEMU, QAC reservation, production manifest | None |

The recovery reports required by the brief were read. R4R2/R4R3 source reconstruction was not repeated except where the current candidate build records directly consume that runtime path. The evidence and limitations recorded in [RECOVERY4R2](APP_MODEL_RECOVERY4R2_CACHE_LOCK_RECONCILIATION.md), [RECOVERY4R3](APP_MODEL_RECOVERY4R3_PHASE26_RESOLVER_PROVENANCE.md), [RECOVERY4 trust establishment](APP_MODEL_RECOVERY4_CANDIDATE_TRUST_ESTABLISHMENT.md), and the [AMCONV3B guest acceptance report](AMCONV3B_SERVER_ROOT_ALIAS_GUEST_ACCEPTANCE.md) remain in force.

## 2. Reconstructed boot dependency graph

The candidate is not one runtime lineage. It combines a .NET 7 NativeAOT kernel with .NET 9 NativeAOT managed proof images. The .NET 9 outputs are placed in each RDSK and their hashes are compiled into the kernel allowlist.

```mermaid
flowchart TD
  LS[Loader C++ sources, vcxproj, EDK2 headers] --> LB[VS/MSVC EFI build]
  LB --> L[BOOTX64.EFI<br/>61109AEE…]

  KS[guideXOS sources, AppRuntime configuration] --> KB[.NET 7 NativeAOT build\nILCompiler 7.0.0-alpha.1.22074.1]
  K7[.NET 7 compiler/runtime package inputs] --> KB
  MS[41 managed proof executable hashes] --> AL[ManagedArtifactIdentities.g.cs]
  AL --> KB
  KB --> KP[Kernel PE and Kernel.map]
  KP --> ELF[pe_to_elf_v2.py, KMain entry] --> K[kernel.elf<br/>E929BBCD…]

  AS[Phase 29–35 proof projects and PAL sources] --> AB[Phase 29–35 builders]
  R9[.NET 9 runtime source 9d5a6a9…\nPhase 21–23 patches and packs] --> P26[Phase 26 pack builder]
  X26[Phase 26 CoreLib and native overlays\nincluding rejected resolver transform] --> P26
  P26 --> AB
  AB --> PE[41 NativeAOT proof EXEs]
  PE --> GX[41 GXMI descriptors]
  PE --> MS
  PE --> ST[Native staging tree]
  GX --> ST
  RS[Other RDSK content and assets] --> ST
  ST --> R1[ramdisk_builder.py v1] --> A[Candidate A RDSK<br/>52B504E5…]
  ST --> R2[ramdisk_builder.py v2] --> B[Candidate B RDSK<br/>0064D2B4…]

  L --> ESPA[Candidate A ESP]
  K --> ESPA
  A --> ESPA
  L --> ESPB[Candidate B ESP]
  K --> ESPB
  B --> ESPB
```

| Input → output | Responsible producer / consumer | Required stage | Evidence and current provenance |
|---|---|---|---|
| `guideXOSBootLoader/` sources, project settings, UEFI headers → `BOOTX64.EFI` | `guideXOSBootLoader.vcxproj`, VS/MSVC and Windows SDK; consumed by firmware | Build, packaging, boot | `out/recovery2/bootloader/build.log` records VS 18.11.1, MSVC 14.51.36231 / compiler and linker 19.51.36263.0, SDK 10.0.26100, EFI Application subsystem and `efi_main`. The exact output hash is established, but no signed source-to-binary attestation or enrolled production approval authenticates this relationship. |
| `guideXOS/` sources, `UefiDiagnosticMode=AppRuntime`, `.NET 7` NativeAOT packages → kernel PE and map | `build.ps1`, `guideXOS/guideXOS.csproj`; NativeAOT link | Build, boot, runtime | The project pins `Microsoft.DotNet.ILCompiler` and `runtime.win-x64.Microsoft.DotNet.ILCompiler` to `7.0.0-alpha.1.22074.1`; the proposal records package SHA-256 `D143C68E…10B54` and `D6EC1085…57AFB8`. The retained log, map, PDB and PE-to-ELF record bind the observed kernel build. Package files and an authenticated build attestation are not retained as a verifiable trust chain. |
| 41 managed proof hashes → generated `ManagedArtifactIdentities.g.cs` → kernel PE | `Tools/ManagedArtifacts/managed_artifacts.py`; included before kernel compile by the managed-proof build sequence | Build, boot, runtime admission | `build.ps1` explicitly requires final managed proof identities before kernel compile. The generated identity source agrees with all 41 payloads. Therefore the managed payload pipeline is also an indirect kernel input through compiled digest constants. |
| Phase 29–35 C# proof sources, Phase 23 private .NET 9 pack, Phase 26 pack/source adaptations and native PAL inputs → 41 AOT EXEs | Each `Tools/Phase29`–`Tools/Phase35/build_*.ps1` invokes `Tools/Phase26/build_phase26_managed_proof.ps1`, which builds CoreLib and calls `Tools/Phase23/build_user_managed_proof.ps1` | Build, packaging, runtime | 41 retained Phase 26 build records identify the same adapted `System.Private.CoreLib.dll` hash `36C86F29…525345` and Phase 23 artifact identity `C8D60ABE…195A`. The corresponding final build records give all 41 EXE hashes and package-feed paths. Build outputs and records are retained; the referenced Phase 23/26 runtime-pack folders and CoreLib DLL/PDB are absent at those paths now. |
| 41 EXEs → 41 GXMI descriptors and compiled identities | Phase 29–35 descriptor builders and `managed_artifacts.py` | Build, packaging, runtime admission | Each descriptor carries the exact executable digest and flags; the audit checks descriptor, final build, staging, RDSK, and compiled allowlist agreement. This proves internal byte consistency, not source authenticity. |
| Candidate staged tree and other RDSK files → RDSK v1 / v2 | `Tools/ramdisk_builder.py`, called by `build.ps1` for selected version | Packaging, boot, runtime | `out/recovery2/ramdisk-rebuild-evidence.json` records repeat-build equality for both exact image hashes. The preservation record reports 595 candidate files, 82 staged overlay paths (41 EXE/GXMI pairs), and 513 paths preserved from the prior tree. A per-file authenticated source manifest for the other RDSK contents is not present. |
| Loader, kernel ELF, selected RDSK → ESP tree | `build.ps1` staging/copy and versioned package validator | Packaging, boot | The package validator requires exactly the loader, `kernel.elf`, and `ramdisk.img`; current hashes were recomputed from the candidate files and match the proposed dossier. Candidate A/B manifests are absent and no authoritative package admission was issued. |

The loader reads `kernel.elf` and `ramdisk.img` from the ESP, loads the ELF, maps its linked virtual ranges, and calls `BootHandoffTrampoline` with the entry and boot-info pointer. The retained `pe_to_elf` log and map resolve the kernel entry to `KMain` at `0x100510E8`. The handoff and ELF structure are source/build evidence, not a guest boot result. Relevant implementation is in `guideXOSBootLoader/main.cpp`, `guideXOSBootLoader/trampoline_msvc.cpp`, `guideXOS/guideXOS.csproj`, and `Tools/pe_to_elf_v2.py`.

## 3. .NET 7 kernel versus .NET 9 managed-proof pipelines

### Pipeline A — kernel

The current kernel ELF `E929BBCD…C1F02D84` was built as `Release/AppRuntime` from `guideXOS/guideXOS.csproj`, whose target is `net7.0` and whose NativeAOT packages are pinned to `7.0.0-alpha.1.22074.1`. The SDK used by the retained build is .NET SDK 10.0.401. `Tools/pe_to_elf_v2.py --symbol KMain` converts the built PE to the retained ELF. The Phase 26 CoreLib source transform is not an input to the kernel's NativeAOT compiler/runtime package.

The kernel is not wholly independent of .NET 9: `ManagedArtifactIdentities.g.cs` contains the exact hashes of the 41 proof images and is compiled into the .NET 7 kernel. Thus Phase 26 does not enter the kernel runtime lineage, but it reaches the kernel binary indirectly through the managed artifact hashes.

### Pipeline B — the 41 packaged proof images

The 41 rows span Phases 29–35. Each phase builder creates a Phase 26 runtime pack from the Phase 23 private pack, builds one or more user-managed proof projects against it, and records final output identities. They are NativeAOT PE proof images, with no CoreCLR host process. The records show `managedExecution: false`; these are build/inspection records and do not claim guest execution.

| Phase | Artifacts | Phase | Artifacts |
|---|---:|---|---:|
| 29 | 5 | 33 | 5 |
| 30 | 9 | 34 | 5 |
| 31 | 5 | 35 | 9 |
| 32 | 3 | **Total** | **41** |

For each candidate the fresh audit reported:

| Check | Candidate A, RDSK v1 | Candidate B, RDSK v2 |
|---|---:|---:|
| Managed artifacts | 41 | 41 |
| Descriptor equals executable | 41/41 | 41/41 |
| Build output equals staged executable | 41/41 | 41/41 |
| RDSK payload equals staged file | 41/41 | 41/41 |
| Compiled allowlist equals executable | 41/41 | 41/41 |

The RDSKs contain those EXE/GXMI pairs. They are therefore direct inputs to package/runtime behavior and to the kernel allowlist. Under the current versioned approval validator, the 41-row audit and all four 41/41 comparisons are mandatory.

## 4. Phase 26 resolver dependency and rejected patch

The resolver source transform is in the Phase 26 builder change at unsigned commit `5de2723caa96c9de444f94343b1de99d36215f99`, outside `APP_MODEL` ancestry. R4R3's replay/PDB evidence binds the transformed CoreLib source to `80FCE44…BD519F1` and its output assembly to `36C86F29…525345`. The 41 per-payload Phase 26 records all repeat that CoreLib output hash. The transform is therefore a real build input to every packaged .NET 9 proof executable; it is not only a source-evidence annotation.

The accepted build configuration sets `TargetsWindows=true` and `TargetsGuidexos=true`. It does not set `FEATURE_OBJCMARSHAL` for this Windows target. The transformed `ResolveGuidexosProcAddress` call was inserted under `#if FEATURE_OBJCMARSHAL`, so that direct PAL dispatch is compiled out. The retained map instead shows the Windows `Interop.Kernel32.GetProcAddress` route and its fixup cell. The transformed source also changes `ResolvePInvokeSlow` error preservation to `Marshal.GetLastPInvokeError` / `SetLastPInvokeError` and changes GUIDEXOS `FixupModuleCell` to a sentinel handle; those `TARGET_GUIDEXOS` branches are outside the Objective-C guard. This is an active source input even though the intended resolver dispatch is not active.

The current tracked Phase 26 builder does not apply the resolver source hunk. It checks for the transformed source markers in ignored `out/rt` at lines 238–241. The retained effective-builder record only allows a CRLF-tolerant edit to a separate startup-source match. A clean rebuild from the pinned runtime source therefore cannot reproduce the retained CoreLib source by invoking the current builder alone. R4R2 separately records the 53/54 cache-source discrepancy and notes that the historical cache lock does not authenticate generated package contents or the complete toolchain.

| Question | Finding |
|---|---|
| Is the rejected resolver transformation a transitive input to the kernel? | Not to the kernel's .NET 7 NativeAOT runtime/compiler build. Yes indirectly to the final kernel binary through the 41 hashes compiled into its allowlist. |
| Is it a transitive input to packaged managed artifacts? | Yes. All 41 app builds call the Phase 26 builder and record its adapted CoreLib output hash. |
| Does the accepted configuration compile the new PAL resolver dispatch? | No. The call is nested under disabled `FEATURE_OBJCMARSHAL`; the retained map shows the Windows resolver route. |
| Does the transformation affect compiled inputs or only evidence records? | It affects the CoreLib source build input. The PDB source checksum and CoreLib hash are retained; active target-specific edits are present, while the intended dispatch is not. A controlled same-input build with and without the transform was not available to measure the exact binary delta. |
| Would excluding/replacing it require rebuilding? | Yes for qualification: rebuild the CoreLib/runtime pack and all 41 proof EXEs from the authorized source, regenerate descriptors and hashes, rebuild the kernel allowlist/kernel, regenerate both RDSKs, and repackage both ESPs. Until a reproducible comparison proves a binary unchanged, current identities cannot be reused. The loader is not downstream of this runtime change. |
| Is the 41-artifact proof required for admission? | Yes. It is physically packaged in both RDSKs, feeds the compiled kernel allowlist, and is mandatory under the versioned validator. |

Preserve R4R3's rejection of `5de2723` as implemented. The minimum corrected resolver review must (1) put GUIDEXOS dispatch outside unrelated Objective-C guards, (2) fail closed on a missing PAL symbol without falling through to Windows resolution, (3) bound or explicitly validate generated symbol names, and (4) define error-state restoration on failure paths. Its build proof must show the active call in the map and cover successful and missing-symbol resolution for the Windows+GUIDEXOS target configuration. No resolver code or feature flags were changed in R4R4.

## 5. Provenance gate-to-artifact matrix

| Gate | Classification | Artifacts protected / present status |
|---|---|---|
| Exact ESP file set, loader/kernel/RDSK hashes, ELF/RDSK structure, no substitutions | **Required** | Directly protects the three boot files and package tree. Current structure and hashes are measurable; both candidate package sets remain blocked by legacy pins and lack of signed new-generation approval. |
| Kernel .NET 7 compiler/runtime packages, source revision, build log/map, PE-to-ELF conversion | **Required** | Direct runtime dependency of `kernel.elf`. Exact package hashes and build records are recorded, but no authenticated source-to-binary attestation or owner signature exists. |
| 41 proof image descriptors/build/stage/RDSK/allowlist audit | **Required** | Protects payloads physically in both RDSKs and their kernel digest table. Both fresh audits pass 41/41. This is byte agreement, not source authentication. |
| .NET 9 Phase 23 source/runtime pack and Phase 26 CoreLib/native transforms | **Required** | Direct build lineage of all 41 proof EXEs. Phase 23 source status is blocked at 53/54; Phase 26 transform is unsigned/rejected and current builder is not self-contained. |
| Versioned source-evidence status (`managed_artifact_source.status=verified`, complete file match) | **Independent policy requirement and required source check** | The additive approval validator explicitly rejects blocked or incomplete source status. It cannot be waived from this recovery. The existing recovery cache lock is not a valid production contract and its recorded set is inaccurate as described in R4R2. |
| Ed25519 trust-root enrollment and detached signature over exact candidate record | **Independent policy requirement** | Required by `--approval-file` workflow even after every artifact source is verified. The source-controlled keyring is empty; the current record is proposed and unsigned. |
| Historical loader and versioned RDSK pins in the default validator | **Independent policy requirement for the legacy generation** | The exact proposed loader/RDSKs do not match historical accepted identities. Do not update those pins. Any new identities must use an authorized versioned approval record. |
| Historical cache-recovery lock and R4R1/R4R2/R4R3 records | **Historical-evidence requirement** | Useful to understand prior source recovery and the rejected transform; they do not independently authenticate the present runtime packages or qualify the candidates. |
| `Tools/Phase23/verify_guidexos_artifact.py` as a separate candidate admission gate | **Unresolved** | It checks Phase 23 artifact/manifest properties, but the current AMCONV3B package validator does not invoke it. Its authority as an additional production candidate gate is not established here; it does not close the 53/54 or Phase 26 transform gaps. Do not drop any separately approved Phase 23 requirement based on this observation. |
| QAC reservation and guest acceptance | **Independent qualification requirement** | No guest execution was performed. This is downstream of package provenance/admission and does not authenticate source inputs. |

The default production validator still checks the historical generation and rejects Candidate A at `EFI loader differs from accepted loader`. Its pinned RDSK identities also differ from both proposed RDSKs. The additive `--approval-file` path preserves strict package, audit, and signature checks, but the real proposal is `status: proposed`, managed-source status `blocked`, and no owner key is enrolled. The successful Ed25519 tests used a temporary test-only key and copied candidate files; they did not approve these packages.

## 6. Current candidate identity and provenance status

The four identities below are proposed recovery outputs, not accepted or production-approved identities. Current hashes were recomputed from `out/recovery2/packages` in this phase.

| Artifact | Candidate A | Candidate B | Status |
|---|---|---|---|
| EFI loader | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` | Same | PE structure is valid. Default validator rejects it against historical `C185B725…DE78C9`. VS/MSVC build evidence exists, but its source/build relation is unsigned. |
| Kernel ELF | `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` | Same | Hash agrees with staged copies and proposed record. ELF is structurally valid with `KMain` entry. .NET 7 package hashes are recorded; managed allowlist creates an indirect .NET 9 dependency. No candidate signature/source attestation exists. |
| RDSK | v1 `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` | v2 `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` | Both images have the expected RDSK version; repeated builds match these hashes and both managed audits pass. Both differ from historical accepted pins `B11822A0…0785E` and `18AC75AB…15BD4`. Complete source hashes for the non-overlay RDSK inputs are missing. |

The current candidate ESP tree identities recorded in the proposal are Candidate A `A0CA5D6F…A101E3` and Candidate B `E51DD82D…F57CDC`. The audit CSV identities are `1D89ADEF…596A` and `6A514516…E735`. These bind the staged package/audit byte sets but do not turn the unsigned dossier into an approval.

### Authentication decision

1. **Source-to-binary provenance complete?** No. Loader and kernel logs/maps and the 41 payload records support the build relationships, but they are not authenticated attestations. Runtime pack contents are absent at recorded paths. The runtime source inventory is unresolved, Phase 26 is not self-contained, and non-overlay RDSK content lacks a per-file source manifest.
2. **Actual kernel/runtime inputs authenticated?** No. .NET 7 package hashes and build evidence are recorded; source commit and exact candidate output are bound only in the unsigned proposal. The kernel does not use Phase 26 CoreLib as its NativeAOT runtime.
3. **Packaged managed artifacts authenticated?** No. Both 41-row audits pass, but exact binary consistency does not resolve .NET 9 source/package provenance or Phase 26 authorization.
4. **Loader source/build relationship authenticated?** No. Toolchain and build log are recorded, but no signed source-to-binary attestation or approved new-generation record is present.
5. **Either candidate depends on Phase 26?** Yes. Both RDSKs carry the 41 Phase 29–35 proof images built through Phase 26; both kernels carry their generated hashes.
6. **Mandatory checks already satisfied?** File identities and structural checks; both managed audits (41/41); ELF/RDSK format checks; and Candidate A/B kernel hash agreement. These do not satisfy source authentication or production approval.
7. **Checks blocked?** Phase 23 source closure, corrected/authorized Phase 26 transformation, complete RDSK input inventory, legacy historical pins, enrolled Ed25519 trust root, and signed versioned candidate approval.
8. **Must existing candidates be rebuilt?** Yes after the corrected managed runtime source/contract is approved. Rebuild all 41 proofs and descriptors, regenerate allowlist and kernel, both RDSKs, then package and re-hash. Do not reuse present kernel/RDSK/ESP identities unless a controlled, independently verified build proves byte identity. No resolver-only reason requires rebuilding the loader.

## 7. Missing provenance evidence

- `out/dotnet/phase35-managed-persistent-read/success-runtime-pack` is absent, as are the recorded CoreLib `System.Private.CoreLib.dll` and `.pdb` beneath it. The build records and final EXEs remain, but the runtime-pack inputs cannot now be rehashed at the recorded locations.
- The Phase 23 recovery lock is not a production trust contract. R4R2 records 14 cache hash discrepancies, counts an unchanged upstream file among its 54 entries, and lists six generated paths without locked content hashes. The current approval record consequently remains at 53/54 and `blocked`.
- The tracked Phase 26 builder checks for resolver-transform markers in `out/rt` but does not apply the rejected resolver transform from clean pinned inputs. Its effective-build record only records a line-ending tolerance change. The transform's source was supplied by an unsigned commit outside `APP_MODEL` ancestry.
- Retained Phase 26 per-payload records bind CoreLib and executable hashes, but do not constitute a signed attestation over every source file, compiler package, native object, link script, post-link binary edit, and build environment.
- Candidate source preservation records file counts and overlay paths. They do not provide hashes/authenticated origins for all 595 RDSK source files, including the 513 paths reported as preserved.
- The proposed approval dossier binds hashes and toolchain labels but is unsigned; the production Ed25519 keyring is empty. No authoritative manifests exist for the current identities.

## 8. Proposed trust-boundary correction

The candidate's runtime lineages should be represented separately without removing either one from this package's trust contract:

1. **`kernel_nativeaot_lineage`** — `guideXOS` source commit and build configuration; .NET SDK and exact .NET 7 NativeAOT compiler/runtime package hashes; AppRuntime diagnostic mode; NASM/linker inputs; exact generated allowlist source hash and its 41 input identities; kernel PE/map/build log; and PE-to-ELF tool/hash/map/output.
2. **`managed_artifact_lineage`** — .NET runtime commit; ordered Phase 21/22/23 source changes and generated outputs; a corrected Phase 26 CoreLib, thread, PAL and post-link transform source contract; exact build scripts and project source revisions for each of the 41 outputs; compiler and runtime package hashes; generated native objects; all 41 PE/GXMI hashes; and proof that those exact bytes enter both RDSKs and the kernel allowlist. Missing or substituted inputs must fail closed. The current resolver transform must remain rejected until a corrected version is reviewed and authorized.
3. **`loader_lineage`** — loader sources/project, EDK2 headers/libraries and their exact identities, toolchain, build log, PE identity, and independent source/build attestation.
4. **`rdsk_lineage`** — a content manifest for every file in the source tree, generator identity/configuration, RDSK version, output hash, and the exact mapping of the 41 managed proof inputs. No candidate resource may be accepted from an untracked, unhashed source tree.
5. **`candidate_approval`** — exact loader, kernel, RDSK, ESP, audit and build-evidence identities signed by an independently enrolled Ed25519 authority. Keep legacy accepted hashes immutable and clearly distinguish historical accepted binaries from current proposed candidates.

This is a proposal for a future versioned contract. It does not loosen the current package validator, change the Phase 23 lock, approve the resolver patch, enroll a key, or authorize either candidate.

## 9. Verification performed

| Command / inspection | Exact result |
|---|---|
| `python -B Tools/ManagedArtifacts/managed_artifacts.py --root . --ramdisk-source out/recovery2/package-work/candidate-a-r2/ramdisk_src/Native --identity-source guideXOS/obj/ManagedArtifactIdentities.g.cs --ramdisk-image out/recovery2/packages/candidate-a/ESP/ramdisk.img --expected-version 1 --stage after --kernel-built --audit-only` | Exit 0: 41 artifacts; descriptor 41/41; build/staging 41/41; RDSK/staging 41/41; compiled allowlist 41/41. |
| `python -B Tools/ManagedArtifacts/managed_artifacts.py --root . --ramdisk-source out/recovery2/package-work/candidate-b-r2/ramdisk_src/Native --identity-source guideXOS/obj/ManagedArtifactIdentities.g.cs --ramdisk-image out/recovery2/packages/candidate-b/ESP/ramdisk.img --expected-version 2 --stage after --kernel-built --audit-only` | Exit 0 with the same four 41/41 results. |
| `python -B Tools/AMCONV2G/validate_candidate_packages.py --output-root out/recovery2/packages --audit-a out/recovery2/packages/candidate-a-managed-artifacts.csv --audit-b out/recovery2/packages/candidate-b-managed-artifacts.csv --check-only` | Exit 1 as expected: Candidate A fails at `EFI loader differs from accepted loader`. No manifest was written. The recorded historical RDSK pins also differ. |
| `python -B Tools/AMCONV2G/test_candidate_approval.py` | Exit 0: 8 tests passed, including temporary signed positive case and negative signature, source-provenance, corruption, and loader-substitution cases. Test key was ephemeral and not enrolled. |
| Recomputed SHA-256 for loader, kernel and both RDSKs | Matches all four proposed identities above. |
| Retained build-record census | 42 Phase 26 records: one standalone proof plus 41 payload builds; one CoreLib hash across all records; every record says `managedExecution: false`. |
| Candidate source/staged-tree byte comparison | 595 files compared, 595 identical. This checks staging consistency only; it does not authenticate the original source of those files. |
| Focused review of Phase 23/26 source/build records, kernel map, loader build log and package validator | Confirms the dependency edges and gate findings above. No full build or guest execution was run. |

`git diff --check` passed for the report. No new tests or tooling were added.

## 10. Owner decisions still required

1. Review and separately authorize a corrected Phase 26 resolver transformation before production-source qualification. The current `5de2723` implementation remains rejected.
2. Approve a versioned source-evidence contract that captures both runtime lineages, Phase 26 transformation identity, exact build inputs, and complete RDSK content provenance. The old recovery lock stays unchanged.
3. After a reproducible rebuild and all source gates pass, decide whether to enroll an Ed25519 approval public key and sign the exact new candidate identities. No current identity is approved by this report.
4. Consider guest/QAC acceptance only after package admission. This phase did not launch QEMU or claim guest execution.

## 11. Recommended next bounded phase

`RECOVERY4R5_PHASE26_MANAGED_LINEAGE_REPAIR`: prepare a reviewable corrected resolver change and a clean-input, versioned .NET 9 managed-lineage contract; add negative checks for missing/substituted source, toolchain, transform and generated inputs; independently verify the 41-artifact source/build/RDSK closure; then rebuild the 41 artifacts, descriptors, kernel allowlist/kernel, both RDSKs and ESP trees. Keep the current identities and historical pins unchanged until the owner separately authorizes the source correction and, after requalification, the Ed25519 approval.

## 12. Final decision

**`RECOVERY4R4_PHASE26_DEPENDENCY_CONFIRMED`** — Candidate A and Candidate B genuinely depend on the Phase 26 .NET 9 managed-artifact path. The .NET 7 kernel runtime remains a distinct lineage, with an indirect digest-allowlist dependency on the .NET 9 outputs. The current resolver dispatch is inactive under the accepted build flags, while other transformed CoreLib code is an actual build input. The full candidate provenance is still blocked; no artifact or signing gate has been waived, and no candidate has been approved.
