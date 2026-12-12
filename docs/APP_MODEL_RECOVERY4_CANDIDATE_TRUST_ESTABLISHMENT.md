# guideXOS UEFI APP_MODEL — RECOVERY4 Candidate Trust Establishment

**Outcome C — `PROVENANCE_BLOCKED`**
**Guest status: `QAC_GUEST_PENDING`**
**Date: 2026-12-11**

No authentic historical AMCONV3B candidate set was recovered. The rebuilt
loader, kernel, and RDSK images have exact identities and pass the available
structural and managed-artifact checks. A signed, versioned approval path is
implemented and tested. The candidate set is **not approval-ready** because
the private runtime source audit for its 41 managed artifacts still has a
53/54 source-lock mismatch. The proposed record remains unsigned, and the
production approval keyring remains empty.

No QAC status/list inspection, reservation, QEMU launch, or guest execution was
performed.

## 1. Baseline and prior evidence

| Item | Result |
| --- | --- |
| Checkout | `D:\dev\guideXOSUEFI_APP_MODEL` |
| Branch | `APP_MODEL`, tracking `origin/APP_MODEL` |
| Starting HEAD | `f98162b4f43a6268b5c9bccf1747225ed83e93a0` |
| Starting Git status | Clean; one existing local commit ahead of `origin/APP_MODEL` |
| Starting source baseline | `f98162b4` is the reported package-gate blocker commit |
| RECOVERY4 report/implementation at start | None found |

Read the latest [AMCONV3B guest acceptance report](AMCONV3B_SERVER_ROOT_ALIAS_GUEST_ACCEPTANCE.md),
[RECOVERY2 reconstruction report](APP_MODEL_RECOVERY2_BUILD_AND_ARTIFACT_RECONSTRUCTION.md),
and [RECOVERY3 provenance report](APP_MODEL_RECOVERY3_BUILD_IDENTITY_AND_PACKAGE_PROVENANCE.md).
Their completed build and regression investigations were reused. The relevant
history includes `1939b316` (AMCONV3B pending report), `b76604f` (RECOVERY3
implementation baseline), `6a5106f` (Phase 35 verifier correction), `c0e4b4f`
(RECOVERY3 report), `4827973` (native PDB identity comparison), and `f98162b`
(package gate blocker).

## 2. Targeted historical artifact search

Searched the current recovery outputs, the expected AMCONV3B output location,
the independent UEFI checkouts' package/ESP/build-output directories, and the
preserved RECOVERY2R1 and BUILD1E locations. Candidate files were hashed from
their bytes. Archive entries with the expected loader, kernel, RDSK, or
manifest basenames were checked without extracting or changing archives.

| Search location | Result |
| --- | --- |
| `out/recovery2`, `out/recovery3`, and expected `out/amconv3b-20261114` | No historical accepted loader, kernel, RDSK pair, or original candidate manifests. The expected AMCONV3B directory is absent. |
| `D:\dev\guideXOSUEFI`, `D:\dev\guideXOSUEFI_RUNTIME_RECOVERY`, `D:\dev\guideXOSUEFI_BUILD_INFRA` package/ESP/output trees | No matching historical candidate files or manifests. |
| `E:\CodexArtifacts\guideXOSUEFI_RECOVERY2R1_20261129` and `E:\guideXOSUEFI_APP_MODEL_BUILD1E` | No matching historical loader, kernel, or candidate manifests. The archive contains one RDSK v1 file, 57,132,084 bytes, SHA-256 `F7EFBFF3BC4B845303419DDF523EBC27DBFD01D9174EBEEF5F8A7009E8D780A8`; it does not match the accepted RDSK v1 identity. No matching target members were found in the contained archives. |

The historical identities remain unchanged:

| Artifact | Historical accepted SHA-256 | Recovered? |
| --- | --- | --- |
| EFI loader | `C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9` | No |
| AMCONV3B kernel | `F0DB1AE06F85AA271C5575E3CF9C9CA76E22840EAA4D17B7C8AB408A4A3BC9CD` | No |
| RDSK v1 | `B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E` | No |
| RDSK v2 | `18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4` | No |

There is no complete authentic set to submit to the unchanged historical
validator, so Outcome A does not apply.

## 3. Rebuilt candidate identities and historical validator result

The retained RECOVERY2 package trees contain these exact files:

| Component | Candidate A — RDSK v1 | Candidate B — RDSK v2 |
| --- | --- | --- |
| EFI loader SHA-256 (49,664 bytes) | `61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628` | Same |
| Kernel ELF SHA-256 (4,911,104 bytes) | `E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84` | Same |
| RDSK SHA-256 | `52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A` (56,318,182 bytes) | `0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714` (56,321,406 bytes) |
| ESP tree SHA-256 | `A0CA5D6FC12682217238F15E4961F1265CFD8CFAADA5AFCFC3E22F7EC2A101E3` | `E51DD82D8094BE4CD17E8C123F6134ECB71A4770941616AE2264CC9496F57CDC` |
| Managed audit CSV SHA-256 | `1D89ADEF29DF64340510F6C6D1A9607600D2FAE3FA392B2EB47815FED725969A` | `6A514516B48B9CDCF5423D68CEBEC81A5ACB661A385B1CF504241C202A86E735` |

The legacy validator still pins the historical loader and RDSK identities.
The actual CLI `--check-only` invocation fails Candidate A with
`EFI loader differs from accepted loader`; the per-candidate check also
rejects Candidate B at the same loader gate. Both RDSK hashes independently
differ from their historical pins. No candidate manifest was generated, and
no historical pin was changed.

## 4. Loader, kernel, and handoff assessment

The package binaries were built from APP_MODEL source HEAD
`1939b316f54b2e9a2d038ad50b82444e6d5b9cce`. The relevant tracked loader,
kernel, build, and PE-to-ELF source paths have no source diff from that build
baseline to the starting HEAD. Preserved build logs identify the actual
toolchain:

| Build input | Recorded identity |
| --- | --- |
| Kernel NativeAOT packages | `Microsoft.DotNet.ILCompiler` and `runtime.win-x64.Microsoft.DotNet.ILCompiler`, version `7.0.0-alpha.1.22074.1`; SHA-256 values `D143C68E1600A53B4F4823A1BEBCA4A63859E6412CBCF8368C324B1610D10B54` and `D6EC10854A9D8507B872F4A90EF0DC32CFE9507AA7E651BF453AF432B657AFB8` |
| Kernel build | .NET SDK `10.0.401`; `Release/AppRuntime`; `UefiDiagnosticMode=AppRuntime`; `SkipISO=true`; fixed link base `0x10000000`; conversion selects `KMain` |
| EFI loader build | VS `18.11.1`; MSVC toolset `14.51.36231`; compiler `19.51.36263.0`; linker `14.51.36263.0`; Windows SDK `10.0.26100`; `Release|x64`; EFI Application subsystem; `efi_main` entry |
| Other build tools | NASM `2.15.05`; Python `3.12.14`; CMake `4.3.1`; Ninja `1.13.2` |

The rebuilt loader is an AMD64 PE32+ EFI Application with entry RVA `0x54E0`,
five sections, and no imports. Its image base is `0x180000000`; it has no PE
base-relocation directory. The project requests `RandomizedBaseAddress=false`.
This is a fixed-base image: firmware must load it at its preferred image base.
The image structure and build configuration agree; actual firmware placement
was not exercised here.

The AppRuntime kernel PE SHA-256 is
`98731AB23C94E012E0BF21A7AB5B003C7E0CF01F94369C991AB5486D4377B8FB`; it is
converted to the exact package ELF above. The ELF is ELF64 little-endian
`ET_EXEC`/`EM_X86_64`, entry `0x100510E8`, with eight load segments and no
dynamic or interpreter segment. The PE has no base-relocation directory and
the ELF has no relocation table. Static source inspection confirms the
loader maps `kernelMinVaddr` to the allocated physical backing with
`MapRange`, then jumps to `entryVirt` at the fixed link-time address. The
kernel entry is `EntryPoint.KMain(UefiBootInfo* bootInfo)`; the trampoline
passes the pointer in RCX with Microsoft x64 stack alignment. This mapping
preserves fixed-address code/data references and the address ranges used by
NativeAOT unwind metadata. It is structural/source evidence, not a successful
boot claim.

The NativeAOT exception directory has 2,742 runtime-function entries at RVA
`0x4A6000`, size `0x8088`. A read-only parser found 2,742 version-1 unwind
records in `.rdata`; all function ranges are inside executable sections, all
unwind-code slots and bounds are structurally valid, and no entries use
handler/chained flags. The converter copies the `.rdata` and `.pdata` bytes
into the ELF load segments byte-for-byte at the same linked virtual addresses.
This closes the static metadata/layout concern. No exception was raised or
unwound in a guest, and no guest runtime behavior is claimed.

RECOVERY3 showed that two AppRuntime outputs from the same tracked source have
identical executable `.text` but differ in CodeView/debug and unwind-layout
metadata; no historical kernel bytes were available for equivalence testing.
The proposed record binds the exact `E929...` ELF and the exact runtime
package identities. Rebuild repeatability or historical binary equivalence is
not inferred from the structural checks.

## 5. Material runtime provenance blocker

The 41 managed executables and descriptors embedded in the two RDSK images
were built using the separate reconstructed private Phase 23 9.0.0 pack, not
the kernel's pinned 7.0.0-alpha NativeAOT packages. The reconstructed pack
hashes are recorded in the proposed record, but its source-lock audit is not
complete:

| Phase 23 source audit | Recorded value |
| --- | --- |
| Locked runtime source commit | `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3` |
| Expected modified tracked files | 54 |
| Matched modified tracked files | 53 |
| Unmatched file | `src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs` |
| Expected SHA-256 | `2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F` |
| Recovered file SHA-256 | `FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3` |

The rebuilt private 9.0.0 package hashes also differ from both the retained E:
packages and the shared NuGet cache. RECOVERY2 additionally records that the
Phase 26 CoreLib adaptation output (`36C86F...`) differs from the BUILD1E
recorded output (`373893...`). These are already-investigated provenance
gaps; this recovery did not reconstruct or normalize those historical inputs.

The 41-row audits still show 41/41 descriptor/executable, build/staging,
ramdisk/staging, and compiled-allowlist agreement for each candidate. Those
checks establish byte consistency among the produced artifacts, not the
missing runtime source identity. Because the private runtime supplied the
managed code placed in the RDSKs, the 53/54 mismatch is a material provenance
blocker. The current candidates must not receive a new approval record.

## 6. Versioned approval workflow

`Tools/AMCONV2G/validate_candidate_packages.py` now has an additive
`--approval-file` mode. The historical constants and default validation path
are unchanged. The new path:

- requires a detached Ed25519 signature over a strict version-1 approval
  record;
- reads trusted public keys only from the source-controlled
  `candidate_approval_keys.json`, which currently has an empty key list;
- refuses approvals stored inside the candidate package root and does not
  consult a package manifest as an authority;
- binds loader, kernel, RDSK, ESP tree, audit CSV, APP_MODEL source commit,
  both runtime package sets, build toolchain, and build-evidence hashes;
- requires managed-artifact source provenance to be marked `verified`, with
  all expected source-lock files matched and no unresolved mismatch;
- retains the legacy EFI/ELF/RDSK, fresh-kernel equality, stale-kernel,
  exact-file-set, and audit checks, and rejects ESP symlinks, reparse points,
  and hard-linked files; and
- creates manifests only after both candidates validate; `--check-only`
  recomputes all identities from the signed approval and package files.

The proposal's current `status: proposed` and `managed_artifact_source.status:
blocked` are intentionally rejected. `sign_candidate_approval.py` signs only
an `approved` record whose runtime source status passes validation and whose
key is already enrolled. No owner key was available or added. The signing
dependency is pinned in
`Tools/AMCONV2G/requirements-candidate-approval.txt`.

The proposed record in
[`APP_MODEL_RECOVERY4_PROPOSED_APPROVAL_RECORD.json`](APP_MODEL_RECOVERY4_PROPOSED_APPROVAL_RECORD.json)
is an exact identity dossier, **not an approval**. Its `approved_at_utc` and
`approver_key_id` are null. The production keyring is empty, and the record's
53/54 source audit status prevents it from being signed or admitted even if a
key were enrolled.

## 7. Validator tests

Ran `python -B Tools/AMCONV2G/test_candidate_approval.py`: **8 tests passed**.
The positive case copies the exact candidate ESPs to a temporary directory,
uses an ephemeral test-only signing key/keyring, generates both manifests,
and rechecks them with `--check-only`. The test key is not in the production
keyring and did not approve the real candidate set.

Negative cases reject an empty owner keyring, invalid signature, a proposed
record, the recorded 53/54 runtime source gap, a byte-corrupted RDSK, a
byte-changed loader rebuild, and an approval file placed inside the package
root. Existing package outputs were not modified by these tests. The unchanged
historical CLI was also run against `out/recovery2/packages` and failed as
expected at Candidate A's historical loader pin. `git diff --check` passed.

## 8. Proposed identity summary and remaining action

The candidate hashes above and in the proposed JSON are **proposed
identities**, not accepted identities. The historical accepted hashes remain
the only approved identities in the legacy validator. No offline package
manifest was produced for either rebuilt candidate.

To clear the blocker, reconcile the Phase 23 managed-runtime source-lock
mismatch and the recorded CoreLib adaptation provenance, then rerun the
source/runtime audit. A project owner must separately enroll an Ed25519
approval public key and sign the exact record after that audit is complete.
Only then may the versioned validator generate and recheck offline manifests.
Guest testing remains a separate later phase under the applicable QAC
authorization and coordination rules.

**RECOVERY4 decision: `PROVENANCE_BLOCKED`.** The secure approval mechanism is
implemented, but the candidate runtime provenance requirement remains
unresolved. Historical identities were not changed, no approval was granted,
and no guest execution occurred.
