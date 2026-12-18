# UEFI_INSTALLER1R3 — MSVC 37032 requalification

## Status

**B — MSVC_37032_PARTIAL**. The compiler gate and Phase 20/22 native builds passed. Full production and managed cohort qualification remains open while the build is running. The new compiler is provisional.

## Source and preservation

- Starting revision `834ccac261b83cf369f018dacf3666b0fe024343` on `UEFI_INSTALLER`. The checkout was clean.
- Live `main` and local `main` were `0126ecd315cc78e1b7f4678850e7bbae51dec8ff`.
- Existing R1 and R2 reports and artifacts were inspected. The original ignored runtime cache and outputs were preserved.
- Build work runs in `D:\dev\GX37032R3`. Evidence is under `D:\dev\UEFI_INSTALLER1_ARTIFACTS\R3-20261217`.

## Toolchain contract

The original Phase 20 lock required MSVC 19.52.37029. It was used by Phase 20 and Phase 22 exact-version gates and by the build's source-record checks. The original pin was established for reproducible source builds. The retained compatibility patch addresses two pointer-to-bool warnings under /W4 /WX. No evidence establishes that 37032 is incompatible with that patch.

The provisional lock changes only the exact compiler version and its description to 19.52.37032. The Phase 20 README follows the lock. The EFI project selects v145 and prefers x64 host tools because v143 selected 14.44.35207 during the first build. The final EFI rebuild used HostX64/x64. The linker and SDK checks remain unchanged. Phase 19's historical reference metadata remains historical.

Visual Studio 2026 Community 18.13.1 selects `VC\Tools\MSVC\14.52.37025`. The actual compiler reports 19.52.37032 for x64 and the linker reports 14.52.37032.0. The Windows SDK is 10.0.26100.0 and the product .NET SDK is 10.0.401. The pinned runtime SDK is 9.0.100-rc.2.24474.11. The directory suffix is not the executable version.

- `cl.exe` SHA-256 `D8C46A127D398EBA987CAECDA686EC54F8563774535D364A784AAFFAC7DAADEE`
- `link.exe` SHA-256 `5AAF9365FABD86EB2A7F3FCCD85C835E1453C462A93D44270058BA583414C276`
- Probe logs record x64 and x86 selection. The live gate accepts 37032 and rejects both 37029 and 19.51.36263.

## Qualification evidence

Phase 20 built the pinned Windows NativeAOT source and Phase 22 built the GUIDEXOS native libraries with 19.52.37032. A fresh stock comparison linked with 14.52.37032.0 matched the unchanged 132-import, 11-DLL contract, including the CRT `InitializeSListHead` dependency. The PAL contract remains unchanged.

The hosted suites passed 12 candidate-image checks, 5 SystemMode checks, Phase 19 positive and negative import checks, TrueType and settings checks, 42 desktop assertions, and notification boot-reset checks. Pixel hashes matched the retained reference values. Bitmap remains the default and unknown boot provenance remains LiveMode.

The original copied runtime cache failed its recovery-profile check. A clean pinned runtime checkout was used for the successful source stages. The first cohort run later selected the stock Windows host compiler for one variant and failed closed. The isolated retry routes the three private compiler packages to the private feed and other packages to the existing local cache, while retaining the public NuGet audit source. This temporary build-environment configuration is recorded in the evidence directory and is not committed to the branch. No compiler or validation checks were disabled.

## Installation and persistence

Candidate image, guest boot, installed-root verification and Font persistence Gate P remain open pending the full production and managed-artifact gates. The existing candidate generator leaves the root unformatted. Installed Mode requires verified boot-device identity and a writable mounted root.

## Next milestone

Complete the production cohort and audit, then stage and independently inspect a fresh disposable GPT/ESP image. Reserve QAC only after structural verification. Keep installed-root and persistence qualification separate.