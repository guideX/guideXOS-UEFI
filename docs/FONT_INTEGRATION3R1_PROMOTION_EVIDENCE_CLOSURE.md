# FONT_INTEGRATION3R1 Promotion Evidence Closure

**Outcome: PROMOTION_EVIDENCE_READY**

The original accepted FONT_INTEGRATION2R1 build and guest evidence were recovered from a preserved detached worktree and independently rehashed. The verified binaries match the acceptance manifest, so no rebuild or repeat guest run was needed. The candidate is ready for a separately authorized protected-mainline promotion.

The self-contained archive is at D:\dev\guideXOSUEFI_FONT_INTEGRATION\out\promotion-evidence\FONT_INTEGRATION3R1. It is ignored by Git, so binaries and screenshots remain out of the repository history. Its qualification manifest, recovery verification, QAC inspection, and file integrity inventory are:

- qualification-manifest.json
- recovery-verification.json
- qac-inspection.json
- archived-file-integrity-manifest.json

The inventory covers 742 archived files and has file-set SHA-256 788A37E09FFAA83563D83158EE4C2783329461AAA95A0E94D9B556EE77200AE1. The original reports are also copied under historical-docs.

## 1. Repository and lineage

- Independent candidate checkout: D:\dev\guideXOSUEFI_FONT_INTEGRATION
- Branch and reviewed HEAD: FONT_INTEGRATION at 29a5f30fb004c6c1a7533f3651a2efd2ecbe57ab
- Accepted build and guest-test source: 28b3f7da215e38c7bf13319684d4ddb863b0c310
- Accepted integration merge: c990f34b98ddc74c5f21e2154b840788b262d787, with parents 4b899bf080ac64e8698459524c79aef53e5a293c and 451740b729a9a97398a34e482e260699680b1e37
- The candidate HEAD is a descendant of the accepted source. Its only changes after that source are the two historical review reports; no production source or build input changed.
- The tracked candidate worktree was clean at preflight. git fsck --full --no-reflogs --connectivity-only exited 0. It reported dangling objects but no connectivity or object errors; they were left untouched.

The candidate checkout’s origin points to the separate local FONT_SUPPORT checkout and does not provide origin/main. I checked the protected checkout’s local origin/main and the live GitHub main branch. Both remain at 4b899bf080ac64e8698459524c79aef53e5a293c, so mainline has no delta from the candidate’s recorded baseline.

## 2. Recovered artifact identity

The complete accepted set was found at C:\Users\guideX\.codex\worktrees\q1\gx. The archive preserves the original acceptance outputs and also copies the build outputs and production ESP into a stable project path.

All ten immutable build and staging entries in the original candidate manifest match their recorded byte counts and SHA-256 values. The unique production artifacts are:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Bootloader / BOOTX64.EFI | 50,688 | 6A74AFFB69FA0EC332362B2F63A834D40736755485398781AB8BE1E5B8D30895 |
| NativeAOT kernel PE | 4,763,136 | BB4822104B6B94EF477B392142E1B3635694B0DD71EE07BD52914CC1CC740FF8 |
| kernel.elf | 4,780,032 | 46E1B7FE1C84FA38ED5E89712214A4378179D34FD2D68FBE2847D6FF518728B5 |
| ramdisk.img | 56,293,606 | 9E36DAFF9A0934E8FB4C01D437AAA515C8E1AEA1891B676C5F63C9B5439CC049 |

The root ESP copies and the QAC candidate ESP copies match those same hashes. The archived recovery verification lists each of the ten manifest entries and its original path, archived path, recorded hash, observed hash, and size.

The candidate manifest’s eleventh entry is the OVMF variable store, which QEMU legitimately modifies. Its recorded pre-run hash is 5D2AC383371B408398ACCEE7EC27C8C09EA5B74A0DE0CEEA6513388B15BE5D1E; the retained post-run file hashes to 71D934C7D1E33C4F55317FA398DCF16F9963466F53C0E061114793711F7E6CB8. This mutable runtime state is kept separate from the immutable production identity.

## 3. Build provenance and audits

The production build log is archived at recovered-FONT_INTEGRATION2R1/logs/production-build-candidate-28b3f7d.log with SHA-256 82D257E4A94F2132D87C923F5AEF64CDFB1A16C21AD4BA588CFA6865FBDB50E6. It records the default full .\build.ps1 production flow, including bootloader, managed proofs, NativeAOT kernel, ELF conversion, ramdisk, and ESP construction.

Recorded toolchain identity:

- .NET SDK 10.0.401
- Visual Studio MSVC compiler and linker 14.52.37025
- Windows SDK and UCRT 10.0.26100.0
- Python 3.12.14
- LLVM llvm-objcopy
- NativeAOT package Microsoft.DotNet.ILCompiler 9.0.0
- Private runtime source commit 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3, target guidexos-x64

The private runtime-pack manifest and package archives are included. The manifest records default libraries disabled, zero SDK native libraries, zero direct P/Invokes, and the separate 20-symbol guideXOS PAL contract. The surviving edk2-master source directory used by the logged build is also archived and included in the file inventory. The original acceptance record did not capture an upstream EDK II Git SHA; the archived snapshot has its own deterministic tree hash in the qualification manifest.

Phase19’s exact stock comparison contract passed at 132 imports across 11 DLLs. KERNEL32.dll!InitializeSListHead remains explained as a host comparison executable dependency and outside the 20-symbol guideXOS PAL contract. I reran python Tests/Phase19/test_phase19_stock_import_contract.py; all five inventory and rejection checks passed.

The managed-artifact audit has 41 rows. All 41 passed each of the four checks: build-to-staging, descriptor-to-executable, allowlist-to-executable, and ramdisk-to-source agreement.

## 4. Regression and guest qualification

The previously accepted hosted evidence is reused for these unchanged, hash-verified artifacts:

- Normal TrueType/runtime checks: 659 passed, 0 failures
- Diagnostic TrueType/runtime checks: 667 passed, 0 failures
- TrueType pixel hash: 0xEC1A69C86C9C5CC6 in both runs
- UEFI desktop interaction suite: 42 assertions passed
- Framebuffer contract: 872 assertions passed
- PCI MMIO regression: 29 checks passed
- Notification boot reset, Task Manager/focus, Save As ownership/lifetime, and IRQ0/timer regressions: passed

The desktop interaction project targets .NET 8 and its accepted run used DOTNET_ROLL_FORWARD=Major onto .NET 10 because the .NET 8 runtime was unavailable. The .NET 10-targeted suites ran on .NET 10. This preserves the recorded runtime distinction.

The recovered QAC evidence identifies source 28b3f7da215e38c7bf13319684d4ddb863b0c310 and the exact candidate ESP manifest. The retained image set verifies 41 screenshot hashes across the full guest and notification-animation manifests. It records UEFI boot, Bitmap startup, TrueType activation at 20 px and 24 px, return to Bitmap, Calculator notification display and expiration, Save As path handling, and timer/frame progress through 9,000 frames and 399,723 ticks.

The original guest manifest had a provisional MessageBox modality note. Its retained screenshot reconciliation supersedes that note: screenshots 29–32 show the Save As MessageBox remained visible after background, minimize, and close clicks; screenshot 33 shows dismissal after OK. I rechecked those five screenshots directly.

Read-only QAC inspection confirms both historical acceptance reservations are Released, each QEMU child exited with code 0, and the final QAC census has zero QEMU processes, reservations, sessions, queued requests, or blocked requests. No new QEMU session was launched for this closure.

## 5. Remaining qualification exception

Installed-system font preference persistence remains unverified. The recovered guest ran in LiveMode, so its session-only behavior is not reported as a persistence failure. The existing Save Settings implementation still needs a separate installed-system qualification if release policy requires it.

## 6. Final decision

**PROMOTION_EVIDENCE_READY.** The original accepted binaries, staging copies, managed-artifact audit, Phase19 evidence, and source-matched QAC guest evidence are recovered and verified. No unresolved combined-candidate defect remains, and current mainline still matches the recorded integration baseline.

The candidate is ready for a separately authorized protected-mainline promotion. This closure does not perform that merge, push, publication, tag, or release.
