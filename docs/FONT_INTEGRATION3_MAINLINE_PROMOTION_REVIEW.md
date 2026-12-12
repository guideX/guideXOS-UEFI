# FONT_INTEGRATION3 Mainline Promotion Review

**Review date:** 2026-12-11 (Pacific)

**Outcome: PROMOTION_CONDITIONAL**

## Decision

The accepted FONT_INTEGRATION2R1 source and its qualification record are traceable to source commit `28b3f7da215e38c7bf13319684d4ddb863b0c310`. At review start, the evaluated candidate branch `FONT_INTEGRATION` was at `ccf050253cc0fde55e867984f18c6b785663ced7`, with four report-only commits after the accepted source. This review adds documentation-only commits above that evaluated HEAD; the candidate source remains unchanged. The candidate includes the accepted FONTS9R3 changes and the full mainline baseline.

The live `main` branch was checked on 2026-12-11 through the GitHub branch endpoint and remains at `4b899bf080ac64e8698459524c79aef53e5a293c`, the previously accepted integration baseline. No newer mainline changes require integration or new qualification.

Promotion is conditional because the archived FONT_INTEGRATION2R1 build manifest, staged binaries, and managed artifact audit are no longer available in the current workspace to rehash. The qualification report records that they matched at acceptance, but this review cannot independently confirm that the recorded boot and staging hashes still match present files. Recover the evidence set or reproduce and qualify a fresh build from the accepted source before promoting. Installed-system font preference persistence also remains an open qualification gate; it is not represented as passed here.

This is a review and handoff only. No mainline branch, remote, tag, or publication was changed.

## 1. Candidate identity and provenance

| Item | Verified value |
|---|---|
| Candidate branch | `FONT_INTEGRATION` |
| Candidate HEAD at review | `ccf050253cc0fde55e867984f18c6b785663ced7` |
| Accepted build and guest-test source | `28b3f7da215e38c7bf13319684d4ddb863b0c310` |
| Accepted mainline baseline | `4b899bf080ac64e8698459524c79aef53e5a293c` |
| Candidate worktree at review start | Clean; no tracked or untracked changes reported |

The authentic build, hosted checks, and QAC guest qualification were performed on `28b3f7d`, not on the later report HEAD. As of the reviewed HEAD `ccf0502`, the four report-only commits after it were:

| Commit | Subject | Scope |
|---|---|---|
| `bf0029bf23a5d121b2fcb975546d2175cf3e8fe0` | docs: qualify FONT_INTEGRATION2R1 candidate | Qualification report |
| `1d51637d089733fa5041c6417abcc50221b79109` | docs: record Phase19 preflight state | Qualification report |
| `2846a89bf96af79ff4d8b19d71e448d1309b3f23` | docs: reconcile candidate variable store hash | Qualification report |
| `ccf050253cc0fde55e867984f18c6b785663ced7` | docs: clarify Phase19 proof artifact hashes | Qualification report |

The Git diff from the accepted build source to current HEAD changes only `docs/FONT_INTEGRATION2R1_PHASE19_RECOVERY_AND_GUEST_QUALIFICATION.md`; a source/build-file diff is empty. Thus those later commits do not invalidate the accepted source evidence. The exact reviewed source and test results are recorded in [FONT_INTEGRATION2R1_PHASE19_RECOVERY_AND_GUEST_QUALIFICATION.md](FONT_INTEGRATION2R1_PHASE19_RECOVERY_AND_GUEST_QUALIFICATION.md).

The integration commit `c990f34b98ddc74c5f21e2154b840788b262d787` has two parents: mainline baseline `4b899bf080ac64e8698459524c79aef53e5a293c` and FONT_SUPPORT head `451740b729a9a97398a34e482e260699680b1e37). The accepted FONTS9R3 source commit `90492f1084b7cc923a14281d685785150e83b80c` is an ancestor of the candidate. The baseline, FONTS9R3 source, IRQ0 dispatch fix `9673628`, and accepted build source `28b3f7d` all pass Git ancestry checks against current HEAD.

## 2. Acceptance evidence reviewed

The accepted FONT_INTEGRATION2R1 report records these passing results:

| Evidence | Recorded result |
|---|---:|
| Normal TrueType/runtime hosted checks | 659 checks, 0 failures |
| Diagnostic hosted checks | 667 checks, 0 failures |
| Desktop interaction suite | 42 assertions passed |
| Framebuffer contract | 872 assertions passed |
| PCI MMIO resource regression | 29 checks passed |
| Phase19 stock comparison PE | Exact 132 imports across 11 DLLs |
| Managed artifact audit | 41 artifacts; descriptor, build staging, ramdisk staging, and compiled allowlist each 41/41 |
| QAC release | Both successful reservations exited 0 and released; final census reported zero QEMU processes and zero reservations |

The accepted report also records Bitmap and TrueType guest rendering, settings switching at 20 px and 24 px, Calculator notifications in both providers, MessageBox and Save As behavior, and continuous guest timer/frame progress. Hosted checks covered IRQ0 dispatch and the notification/timer pipeline. QAC evidence shows the accepted guest sequence completed and released cleanly.

Phase19 remains strict: the 132-import inventory is an exact per-DLL/per-symbol contract for the stock host comparison PE, including the explained `KERNEL32.dll!InitializeSListHead` import. It is not a guideXOS PAL allowance. The report says the audit was not weakened to count-only comparison, and no stub or synchronized-operation replacement was introduced.

These are reviewed acceptance records, not reruns in this promotion review.

## 3. Artifact hash status

FONT_INTEGRATION2R1 records these candidate binary and mutable-state hashes:

| Artifact | Recorded size | Recorded SHA-256 |
|---|---:|---|
| `BOOTX64.EFI` | 50,688 bytes | `6A74AFFB69FA0EC332362B2F63A834D40736755485398781AB8BE1E5B8D30895` |
| NativeAOT kernel PE | 4,763,136 bytes | `BB4822104B6B94EF477B392142E1B3635694B0DD71EE07BD52914CC1CC740FF8` |
| `kernel.elf` and ESP copy | 4,780,032 bytes | `46E1B7FE1C84FA38ED5E89712214A4378179D34FD2D68FBE2847D6FF518728B5` |
| `ramdisk.img` and ESP copy | 56,293,606 bytes | `9E36DAFF9A0934E8FB4C01D437AAA515C8E1AEA1891B676C5F63C9B5439CC049` |
| OVMF variable store before guest run | 540,672 bytes | `5D2AC383371B408398ACCEE7EC27C8C09EA5B74A0DE0CEEA6513388B15BE5D1E` |
| OVMF variable store after guest run | Mutable guest state | `71D934C7D1E33C4F55317FA398DCF16F9963466F53C0E061114793711F7E6CB8` |

The accepted report identifies the candidate manifest as `out/integration2r1/candidate/candidate-artifact-manifest.json` and the managed audit as `out/integration2r1/managed-artifact-audit-after.csv`. Those files and the candidate binaries were not present in the current candidate checkout. The registered short-path worktree `C:\Users\guideX\.codex\worktrees\font-integration2r1\guideXOS` is absent on disk. The candidate checkout's `out/integration2r1` contains only Phase19 analysis/recovery directories. Consequently, this review can report the recorded hashes and the report's acceptance-time 41/41 result, but cannot verify the binary bytes or staging CSV against them now.

Before promotion, restore the original manifest, staged files, and audit outputs and recompute every recorded hash; if they cannot be recovered, make a fresh authentic build from `28b3f7d`, record a new manifest, verify all staging copies, and run the required guest qualification against that build. Do not treat a newly built artifact as the old hash-matched artifact unless the hashes actually match.

## 4. Current mainline compatibility

The current GitHub `main` branch endpoint reported `4b899bf080ac64e8698459524c79aef53e5a293c`. The local protected checkout's `main` and `origin/main` also point to that revision. It exactly matches the previous accepted integration baseline. Therefore, the mainline delta since the accepted baseline is empty, and no newer mainline source needs to be merged or qualified at this review point.

The candidate preserves the integration merge's mainline and FONT_SUPPORT ancestry. The accepted report records the 872 framebuffer assertions and guest triple-buffer/framebuffer initialization. No mainline advance is present that could have removed or conflicted with that functionality.

The candidate repository's configured `origin` points to the local FONT_SUPPORT repository, not GitHub main. In the promotion procedure, refresh main through the protected repository checkout's GitHub `origin`; do not use the candidate checkout's `origin` as the mainline remote.

## 5. Release policy review

- **Bitmap default:** Preserved. `SharedFontPreferenceConfig` initializes the provider to `BitmapAtlas`, and the accepted guest boot reports Bitmap active.
- **Six TrueType size choices:** Preserved in Display Options: 12, 14, 16, 18, 20, and 24 px. The shared renderer also accepts 32 px for non-menu/test use; that does not replace any of the six visible choices.
- **Qualification-only behavior:** `FontGuestQualification` is an opt-in build switch. The `FONT_GUEST_QUALIFICATION` compile symbol and Calculator QA trigger are guarded by that property; ordinary builds omit the QA trigger. The accepted production report records the qualification property disabled.
- **Temporary production stubs:** No unintended temporary font or Phase19 production stub was found in the integration changes. The Phase19 report explicitly records that no import stub was added and no synchronized operation was replaced.
- **Framebuffer behavior:** The candidate descends from the current mainline baseline and the accepted framebuffer suite passed. Preserve that functionality through any conflict resolution.
- **Strict audits:** The 132-import contract compares the exact inventory; the managed artifact audit recorded 41/41 agreement in all four categories. Re-run these against the final promotion build.
- **Historical build output:** The acceptance report says the authentic candidate freshly built its bootloader, managed proofs, kernel, ELF, ramdisk, and ESP, with no historical FONT_SUPPORT kernel or ESP substituted. The build outputs are evidence, not a required source dependency. Reproduce from the accepted source and pinned toolchain/runtime inputs; do not copy binaries from historical build directories.
- **Installed-system preference persistence:** **OPEN / UNVERIFIED.** Qualification used LiveMode and no suitable writable installed-system guest. Do not report persistent preference storage as passed. Keep this gate visible in release tracking and decide separately whether release policy requires it before production shipment.

## 6. Safe promotion procedure after separate authorization

No merge or publication is authorized by this review. The proposed history-preserving procedure is:

1. Refresh the protected checkout and establish the target:
   ```powershell
   git -C D:\dev\guideXOSUEFI fetch --no-tags origin main
   git -C D:\dev\guideXOSUEFI rev-parse origin/main
   ```
   Expected target for this review: `4b899bf080ac64e8698459524c79aef53e5a293c`. If it differs, stop and inspect `git log --oneline 4b899bf..origin/main` and `git diff --stat 4b899bf..origin/main`. Do not merge the newer mainline into the accepted candidate automatically. Review every changed path against the candidate; any overlapping source or build change requires a new integration result and qualification.

2. Before the merge, restore and rehash the accepted artifact set, or produce a fresh authentic build from source `28b3f7d` with a new manifest. Confirm the Phase19 exact inventory and 41/41 managed-artifact agreement. If the new output differs from the recorded build, run guest qualification on the new output.

3. Fetch the candidate into the protected checkout as a local candidate ref and create an isolated promotion branch from the refreshed main:
   ```powershell
   git -C D:\dev\guideXOSUEFI fetch --no-tags D:\dev\guideXOSUEFI_FONT_INTEGRATION refs/heads/FONT_INTEGRATION:refs/remotes/candidate/FONT_INTEGRATION
   git -C D:\dev\guideXOSUEFI worktree add -b codex/font-integration3-promotion D:\dev\guideXOSUEFI_FONT_PROMOTION origin/main
   git -C D:\dev\guideXOSUEFI_FONT_PROMOTION merge --no-ff --no-commit candidate/FONT_INTEGRATION
   ```
   Inspect the staged merge result, record the tree and parent SHAs, and commit the merge on the isolated branch. This creates a reviewable merge commit while preserving both histories; do not squash, rebase, reset, or force-push.

4. If conflicts occur, resolve them only on the isolated promotion branch. Review font provider/settings changes and all mainline framebuffer, desktop, and build changes together. Do not carry conflict edits back into the accepted candidate branch. If a source, asset, build, or integration file changes during resolution, the result is a new source tree: repeat all post-merge hosted checks and build/artifact audits, then perform QAC qualification on that exact merge commit.

5. Required hosted checks on the final merge tree: 659 normal font checks; 667 diagnostic checks; 42 desktop assertions; 872 framebuffer assertions; 29 PCI checks; exact Phase19 132-import comparison; managed artifact audit 41/41 in all four categories; and the notification boot-reset, task-manager/focus, TrueType pixel-hash, and IRQ0/timer regressions recorded in the accepted evidence.

6. Required authentic build and artifact checks: use the pinned SDK/runtime inputs; build the bootloader, managed proofs, kernel, ELF, ramdisk, and ESP from the final merge tree; archive a manifest; recompute all artifact hashes; confirm ESP copies match their source artifacts; verify Bitmap default and the qualification trigger is absent from ordinary production; and retain the strict Phase19 and managed-artifact audit outputs.

7. Required QAC checks: boot the exact final ESP through QAC; verify Bitmap startup, TrueType selection/rendering at the supported sizes, Calculator notifications, MessageBox and Save As flows, and IRQ0/frame timer progress; capture logs/screenshots; then release reservations and confirm the final zero-process/zero-reservation census. Any guest-visible source/build difference from the accepted tree, conflict resolution affecting graphics, input, fonts, notifications, dialogs, timers, or asset staging requires this QAC pass. Persistence still needs a separate installed-system qualification if release policy requires it.

8. After every check passes, verify protected `origin/main` still equals the target parent. With separate authorization to modify mainline, advance it to the tested promotion merge commit using a fast-forward-only update. If main moved, stop and repeat compatibility review and qualification on a new integration branch; do not rewrite either branch.

9. If qualification fails before mainline is advanced, leave mainline untouched and retain the failed promotion branch, logs, and artifacts for diagnosis. If a later authorized mainline update has already occurred, roll back with a reviewed revert commit of the promotion merge (`git revert -m 1 <promotion-merge-sha>`); do not reset or force-push. Rebuild and qualify any rollback artifact before release.

## Recommendation

**PROMOTION_CONDITIONAL.** Keep the accepted source candidate intact. First recover and reverify its recorded build/staging artifact set, or reproduce a fully auditable authentic build from source `28b3f7d`; preserve installed-system preference persistence as an open gate. Then, under separate authorization, create and qualify the history-preserving promotion merge based on current main.

**Exact candidate HEAD:** `ccf050253cc0fde55e867984f18c6b785663ced7`

**Accepted build source:** `28b3f7da215e38c7bf13319684d4ddb863b0c310`

**Proposed next authorized operation:** Recover and rehash the accepted FONT_INTEGRATION2R1 artifacts, or reproduce and qualify a fresh build from the accepted source. After that review passes, separately authorize the isolated `--no-ff` promotion merge procedure above.