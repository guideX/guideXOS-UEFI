# FONT_INTEGRATION1 Readiness Review

- **Review date:** 2026-12-11 Pacific
- **Repository:** `D:\dev\guideXOSUEFI_FONT_SUPPORT`
- **Reviewed branch:** `FONT_SUPPORT`
- **Outcome:** `INTEGRATION_PLAN_READY`
**Recommendation:** **Ready with conditions** to construct a separate, isolated integration candidate. This review did not integrate or publish anything.

## 1. Repository and Git revision inventory

| Ref | Revision | Finding |
| --- | --- | --- |
| Local `FONT_SUPPORT` | `451740b729a9a97398a34e482e260699680b1e37` | Current checkout and `HEAD` |
| `origin/FONT_SUPPORT` | `451740b729a9a97398a34e482e260699680b1e37` | Same as local branch |
| GitHub `refs/heads/FONT_SUPPORT` | `451740b729a9a97398a34e482e260699680b1e37` | Confirmed with HTTPS `git ls-remote` |
| Local `origin/main` | `4b899bf080ac64e8698459524c79aef53e5a293c` | Previously recorded mainline tip |
| GitHub `refs/heads/main` | `4b899bf080ac64e8698459524c79aef53e5a293c` | HTTPS refresh matches local ref and prior tip |
| Merge base | `a239589403d277adf8d089d714dbfc4e450e0c76` | Shared branch point |

The comparison is 31 commits unique to `FONT_SUPPORT` and 4 commits unique to current `main`. `FONT_SUPPORT` is 0 ahead and 0 behind its remote tracking ref. The previously reported local-only font commits are now reachable from GitHub's exact matching `FONT_SUPPORT` tip; there are no current local-only branch commits. No fetch, branch update, tracking change, merge, rebase, cherry-pick, or push was performed.

The repository is not shallow. `git fsck --full --no-reflogs --unreachable` exited successfully and reported three unreachable blobs, with no missing or corrupt objects reported. They were left untouched; no pruning or cleanup was run.

The active checkout has no tracked modifications. The following pre-existing outputs remain in place:

- Untracked: `Tests/UefiDesktopInteractionTests/bin/` and `Tests/UefiDesktopInteractionTests/obj/`.
- Ignored: `Tests/TrueTypeRuntimeFoundation/bin/` and `Tests/TrueTypeRuntimeFoundation/obj/`.
- The detached worktrees `C:\Users\guideX\.codex\worktrees\fonts9r3\guideXOS-UEFI`, `C:\Users\guideX\.codex\worktrees\fonts9r3-final\guideXOS-UEFI`, `D:\dev\FONTS9R1_BUILD`, and `D:\dev\FONTS9R2_BUILD` share this repository's Git common directory. Their `HEAD`s are respectively `6b24e297`, `90492f1`, `ec364c0`, and `9673628`; their worktrees report 97, 97, 99, and 99 modified paths, including generated ramdisk and managed proof artifacts. They were preserved.
- The independent `D:\dev\guideXOSUEFI` mainline checkout is a separate Git repository at `4b899bf` on `main`; it has two pre-existing untracked recovery documents under `docs/`. The sibling `D:\dev\guideXOSUEFI_FONT_SUPPORT_` is not a Git checkout. Neither was modified.
- The current `APP_MODEL`, `MODERN_INPUT`, and `BUILD_INFRA` checkouts were on their named branches at the GitHub-reported tips and had no reported worktree changes.
- Accepted FONTS9R3 build, test, and guest artifacts remain under `D:\dev\FONTS9R3_ARTIFACTS`, outside the repository.

## 2. FONTS9R3 acceptance evidence

The acceptance source is [`FONTS9R3_PRODUCTION_NOTIFICATION_AND_MESSAGEBOX_ACCEPTANCE.md`](FONTS9R3_PRODUCTION_NOTIFICATION_AND_MESSAGEBOX_ACCEPTANCE.md). It records `FONTS9R3_ACCEPTED` for notification, glyph, MessageBox, and bounded IRQ0 gates; installed-system persistence remains unverified.

| Area | Accepted evidence and scope |
| --- | --- |
| Production Bitmap notifications | The ordinary production candidate generated a readable Calculator notification, animated it onscreen, and expired it. |
| Production TrueType notifications | The same production guest selected TrueType 24 px and exercised the normal Calculator flow. The full text appeared, progressed, and expired. |
| Trailing glyph | The diagnostic draw and scanout values identify the final character as UTF-16 `0x0033` (`3`). The apparent artifact was a slide-in capture at the screen edge, not a bad glyph or rasterizer result. |
| MessageBox | Hosted layout, wrapping, overflow, keyboard paging, and acknowledgement checks passed. Bitmap and TrueType guest dialogs showed the complete message and OK button; background/taskbar activation did not dismiss the modal, and acknowledgement restored the prior window. |
| Save As path lifetime | The callback had retained borrowed path storage that was disposed before Notepad polled it. `ApplicationFileDialogServices.cs` now validates and copies the bounded path into owned storage. Hosted ownership checks and Bitmap/TrueType guest Save confirmations passed. |
| IRQ0 | The dedicated IRQ0 path dispatches the timer and registered vector `0x20` callbacks once, sends one EOI through the existing APIC/PIC abstraction, then schedules and returns. QAC exercised the APIC configuration; PIC behavior was reviewed statically, not runtime-tested. NIC/audio hardware behavior was not qualified. |
| QAC release | The accepted TrueType/notification reservation and Bitmap MessageBox reservation exited successfully and were released. The final census recorded zero QEMU processes and zero active, queued, or blocked reservations/sessions. |
| Managed artifact identity | The report records 41/41 agreement across managed artifact descriptors, staging, ramdisk staging, and compiled allowlist; packaged ESP kernel and ramdisk copies match their archived artifacts. |

The production candidate manifest at `D:\dev\FONTS9R3_ARTIFACTS\build\production-final\candidate\manifest.json` names source `90492f1084b7cc923a14281d685785150e83b80c`, records `fontGuestQualification: false`, and gives the kernel SHA-256 as `A4CE5772BF87E06766F940381F8FD7132C32C2283084458A01FAB5FD37A5520B`. I independently hashed `candidate\kernel.elf`; it matches. The report's source identity is therefore verified for that accepted candidate. This does not establish that a binary rebuilt from the later documentation commits is identical.

The three hosted/desktop results remain distinct:

- 659 checks in the post-path-fix hosted run, including 2 path ownership checks.
- 665 checks in the separate diagnostic notification run; its notification subset is 21 checks and 0 failures.
- 42 desktop interaction assertions, run before the final path-only fix. These target .NET 8 but used .NET 10 runtime roll-forward because .NET 8 was unavailable. The separate post-change hosted path checks do not remove that caveat.

No guest test was repeated for this assessment.

## 3. Current mainline divergence

The read-only HTTPS check confirms current GitHub `main` is still `4b899bf080ac64e8698459524c79aef53e5a293c`, the previously recorded tip. It is current as of this review; a future candidate must pin and recheck its own base.

Since merge base `a239589`, mainline's four commits introduce the RC3 framebuffer, boot, build, and qualification changes. The important source changes are:

- `Kernel/Drivers/Framebuffer.cs`, new `Kernel/Graph/FramebufferSurface.cs`, and `Kernel/Graph/Graphics.cs`: validated GOP surface layout, pitch/capacity and pixel-format handling, and bounds-aware pixel/rectangle operations.
- `Kernel/Misc/EntryPoint.cs`, `guideXOS/Kernel/Misc/UefiBootInfo.cs`, and `guideXOSBootLoader/*`: UEFI framebuffer and GOP handoff initialization, metadata and mapping validation, boot splash/console and bootloader updates.
- `Tests/FramebufferContractRegression/*`: new framebuffer contract regression project.
- Build/package work in `build.ps1`, `Tools/Phase22/build_guidexos_native_runtime.ps1`, `Tools/build_phase19_runtime_pack.ps1`, `Tools/Phase26/*`, and `Tools/Phase31` through `Phase35`.

The direct changed-path comparison is 72 paths on `FONT_SUPPORT`, 33 on mainline, and 12 common paths. No same-path C#, C++, or assembly implementation file is changed by both branches. Their shared paths are project/build manifests and managed proof build/staging scripts; the framebuffer changes still interact with font drawing through the graphics surface contract.

## 4. File-level conflict matrix

Classification uses the requested categories: **2** means mechanically mergeable with regression testing; **3** means an engineering choice is required before producing a valid merged file. No row is being treated as proven safe solely from history; no candidate merge was constructed.

| Common path | Class | Review finding |
| --- | --- | --- |
| `Kernel/Kernel.projitems` | 2 | Mainline adds `Graph/FramebufferSurface.cs`; font adds `SharedTextFont.cs`, `SharedFontPreferenceConfig.cs`, and `SharedTextLayout.cs`. Preserve all entries once and confirm the shared project compiles them once. |
| `Tools/Phase26/build_phase26_managed_proof.ps1` | 2 | Both change pinned runtime/CoreLib preparation, native shim handling, and artifact provenance/hash paths. Combine the required transformations and helper calls; run the Phase26 managed-proof pipeline and artifact checks on the candidate. |
| `Tools/Phase31/stage_phase31_image.ps1` | 2 | Both adjust phase image staging and artifact identity plumbing. Retain mainline staging behavior and the font branch's identity checks, then verify the staged descriptor and bytes agree. |
| `Tools/Phase32/stage_phase32_image.ps1` | 2 | Same staging/identity dependency as Phase31; verify the produced image and recorded artifact identity. |
| `Tools/Phase33/stage_phase33_image.ps1` | 2 | Same staging/identity dependency as Phase31; verify the produced image and recorded artifact identity. |
| `Tools/Phase34/build_phase34_managed_resource_read.ps1` | 2 | Both change the managed build inputs/provenance. Preserve current mainline proof build behavior and font branch identity/hash handling; rebuild and validate the resource-read proof. |
| `Tools/Phase34/stage_phase34_image.ps1` | 2 | Shared image staging edit. Retain both branches' staging contract and check produced package identities. |
| `Tools/Phase35/build_phase35_managed_persistent_read.ps1` | 2 | Both change persistent-read proof construction/provenance. Preserve mainline proof inputs and combine font-side identity tracking; verify the resulting managed artifact set. |
| `Tools/Phase35/stage_phase35_image.ps1` | 2 | Shared image staging edit; validate exact artifact identity after staging. |
| `Tools/Phase35/verify_phase35.py` | 2 | Both extend verification and evidence checks. Review the combined verifier's expected inputs and run its hosted verifier tests before relying on its output. |
| `build.ps1` | 3 | Both changed substantial portions of the production path. Mainline adds Phase22 native-runtime readiness/build checks and `SkipISO` publish behavior; font adds a pinned runtime-source check, managed-proof skip option, and opt-in `FontGuestQualification`. Reconcile target/source-lock and evidence validation deliberately, keep mainline's RC3 packaging behavior, and produce through a full authentic build. Do not run production with the qualification switch. |
| `guideXOS/guideXOS.csproj` | 3 | Mainline changes the generated native stub inclusion condition; font adds the conditional `FONT_GUEST_QUALIFICATION` define and changes the `NativeLibrary` item. Keep mainline's clean-build intent while retaining the opt-in diagnostic define only if needed for nonproduction diagnostics; verify a clean production compile with the define absent. |

The direct path overlaps are build mechanics rather than font API source edits. They still need manual integration because source provenance, generated native inputs, staged artifact identities, and qualification-only options affect the binary.

## 5. Semantic integration risks

1. **Framebuffer/GOP contract:** accepted font guests predate mainline's RC3 `FramebufferSurface` and `InitializeUefi` path. The font renderer uses the shared `Framebuffer.Graphics` drawing surface; mainline now validates GOP layout, pitch, mapping capacity, and pixel formats. API consumers are present in both histories, but the combined binary has not been compiled or rendered. Verify font glyphs, alpha/compositing, clipping, and notification placement on the combined framebuffer implementation.
2. **Boot and packaging:** mainline changed `UefiBootMemoryHandoff`, bootloader GOP data, and boot initialization. Keep these newer contracts intact when the font UI is added. Verify EFI, kernel, and ramdisk inputs originate from the same candidate and the bootloader initializes the surface expected by the renderer.
3. **Build inputs and runtime pack:** both branches changed build/proof preparation. The candidate must use a pinned runtime source and the current production pack logic, generate managed proofs through the authentic pipeline, and compare the final staged/allowlist/ramdisk identities. Do not treat the accepted prebuilt QAC bootloader as an integration-candidate build result.
4. **Font assets:** `Roboto-Regular.ttf`, bitmap Roboto resources, and the default bitmap font files exist in the tracked `Ramdisk/Fonts` and `ramdisk_src/Fonts` trees at the branch point; they are not new font-branch-only binary additions. Preserve their expected paths and verify they are present in the candidate ramdisk. The branch uses `Fonts/roboto/Roboto-Regular.ttf` for the TrueType provider and a bitmap resource for fallback.
5. **Qualification-only trigger:** the accepted production manifest disables `fontGuestQualification`; diagnostic trace/trigger code was used only by a separate diagnostic candidate. Production build arguments must omit `FontGuestQualification`, and the final candidate must have no qualification trigger enabled.
6. **Settings persistence:** font choice and size are configurable at runtime, but durable preference persistence in an installed system has not been exercised. This remains an open gate, not a failure.

## 6. IRQ0 and Save As compatibility review

### IRQ0

Current mainline has no changes to `Kernel/Misc/IDT.cs`, `Kernel/Misc/Interrupts.cs`, or interrupt-controller EOI ownership since the merge base. The accepted font branch adds the dedicated `0x20` timer callback dispatch in `Interrupts.HandleTimerInterrupt()` and calls it from the IRQ0 path. The accepted review records one timer advance, one matching registered-handler dispatch, and one EOI before scheduling; generic non-timer vectors retain their existing one-dispatch/one-EOI flow. APIC/PIC selection remains inside the existing EOI abstraction.

Runtime evidence covers APIC-mode QAC only. PIC mode and physical NIC/audio callbacks are not runtime-qualified. Separately, current `BUILD_INFRA` changes the IRQ handler's `ThreadPool.Schedule` call contract at those IDT call sites. If that workstream is ever selected for a future combined branch, keep timer callbacks, the new scheduler context arguments, and EOI-before-schedule ordering together in a deliberate IDT resolution; do not take either entire `IDT.cs` file.

### Save As

Current mainline does not modify `ApplicationFileDialogServices.cs`, the file-dialog result/registry contract, or Notepad's consumer. The accepted font fix copies a validated selected path into owned storage before the dialog completion callback's temporary path is released. Hosted ownership checks and both production guest font modes verified the selected path and `Saved: notes.txt` confirmation. This is directly compatible with the current mainline file set. If `APP_MODEL` is later combined, retest its changed Notepad and mount-lease path with the owned-result lifetime, open/save/cancel outcomes, and modal confirmation.

## 7. Build and packaging dependencies

- Merge the font compile includes with mainline's `FramebufferSurface` include in `Kernel/Kernel.projitems`.
- Reconcile `build.ps1` with current mainline runtime-source, native Phase22, runtime-pack, `SkipISO`, and Phase26+ proof behavior. Keep the managed artifact identity audit and font assets in the same production input set.
- Resolve the `NativeLibrary` generated-stub item once in `guideXOS.csproj`; preserve the mainline clean-build rationale and keep any `FONT_GUEST_QUALIFICATION` define opt-in and absent in production.
- Build the full candidate from its pinned source tree through the repository's authentic production pipeline. Generate/rebuild required managed proofs rather than silently relying on artifacts from a different tree. Record source SHA, SDK/runtime source, exact arguments, and every final kernel/ramdisk/EFI hash in a candidate manifest.
- Verify managed artifact identity agreement across descriptors, staging, compiled allowlist, and final ramdisk. The accepted baseline is 41/41; recalculate the candidate's actual set rather than assuming that count cannot change.
- Preserve all tracked font assets under both font trees and assert that the final ramdisk contains the expected paths and bytes.
- Check kernel and ramdisk copies inside the ESP against the archived candidate artifacts. The accepted production report's hash proves only its own source `90492f1` binary.

## 8. Cross-branch compatibility findings

Other checkouts were inspected as read-only references; no branch was synchronized or modified. Their current remote tips were confirmed by HTTPS `git ls-remote`.

| Workstream | Current tip | Divergence from `origin/main` in its checkout | Shared contracts to coordinate |
| --- | --- | --- | --- |
| `APP_MODEL` | `4827973661fa39b249fe858cb9599eb15ded2c60` | 43 workstream-only / 10 mainline-only commits from base `829f8d565c10ad4d4aacfa96f8d49140dc768ba3` | Direct common paths include `Desktop.cs`, `MessageBox.cs`, `ApplicationServices.cs`, `Program.cs`, `guideXOS.csproj`, `Kernel.projitems`, `build.ps1`, and Phase35 verification. It changes Notepad's filesystem/mount lifetime handling, so recheck Save As owned paths and modal behavior if combined. |
| `MODERN_INPUT` | `f41a59f3ee3f84d361cd25910398579ab91463d7` | 12 workstream-only / 10 mainline-only commits from the same base | Direct font overlap is `Kernel/Kernel.projitems`. It also extends `EntryPoint`, `UefiBootInfo`, and bootloader handoff with PCI/xHCI resource data. Coordinate that handoff with the current mainline GOP/boot changes; it is not part of this candidate. |
| `BUILD_INFRA` | `6c3e8e5645787f30f015dbbc111289d41f067147` | 22 workstream-only / 10 mainline-only commits from the same base | It changes `IDT.cs` scheduling call signatures/context and also overlaps shared kernel/build proof paths. Coordinate IRQ0 callback and EOI ordering with the new scheduling contract. Do not combine this branch into the FONT_SUPPORT candidate. |

These workstreams have not been integrated together. They identify future coordination points only; this plan is for one FONT_SUPPORT branch against one pinned mainline revision.

## 9. Installed-system preference persistence exception

Runtime TrueType rendering, configurable font sizes, and Bitmap fallback are accepted. Installed-system persistence of the selected font provider/size has not been verified because the accepted QAC sessions did not have a suitable writable installed-system settings store. Record this as **open/unverified**, not failed. It remains a separate qualification gate.

## 10. Proposed isolated integration procedure

1. After separate authorization, create a new independent clone of `https://github.com/guideX/guideXOS-UEFI.git` in a dedicated integration location. Do not reuse the active FONT_SUPPORT checkout or the current mainline development checkout.
2. Query GitHub `main` again and pin its full SHA before creating a dedicated `codex/` integration branch. Record the base SHA, `FONT_SUPPORT` SHA `451740b729a9a97398a34e482e260699680b1e37`, and merge base. Stop and refresh this review if either tip or the merge base changed materially.
3. Incorporate FONT_SUPPORT into that isolated branch, preserving the newer mainline GOP, bootloader, framebuffer, runtime-pack, and unrelated fixes. Resolve each common path by function and contract; do not select an entire file from one side. Resolve the Phase22/Phase26 production pipeline and native stub inclusion explicitly.
4. Exclude the opt-in `FONT_GUEST_QUALIFICATION` trigger from the production configuration. Preserve required font assets and paths, and verify the final ramdisk actually contains them.
5. Build from a clean, pinned candidate through the authentic production pipeline. Record source identity, SDK/runtime inputs, build arguments, managed artifact agreement, and hashes for kernel, ramdisk, and EFI output. Do not infer binary identity from the documentation commit or reuse historical FONTS9R3 hashes as candidate hashes.
6. Run hosted font, desktop, framebuffer, managed artifact, and mainline regression suites on the exact candidate tree. Retain distinct result totals and document runtime roll-forward where applicable.
7. Reserve a fresh QAC acceptance session for the exact candidate. Boot it and requalify Bitmap and TrueType notifications, glyph output, MessageBox wrap/button/modal focus and restoration, Save As path lifetime, IRQ0 timer cadence, boot stability, and artifact identity. Capture and release the reservation, then verify the process/session census.
8. Run physical hardware qualification if required by release policy. Separately qualify PIC mode or device callbacks if those configurations are part of the target release.
9. Keep installed-system font preference persistence open until tested with a writable installed-system settings store. Present the isolated candidate for a separate review before any protected mainline integration authorization.

## 11. Required post-integration regression and guest tests

For a new combined binary, the minimum evidence set is:

- Full production build from the pinned candidate source with no font qualification trigger enabled; verify EFI boot packaging and all candidate hashes.
- Hosted runtime foundation, font provider/layout, notification, MessageBox, Save As ownership, timer dispatch, framebuffer contract, managed artifact, and current mainline regressions.
- Managed artifact identity equality across build descriptors, staging directories, allowlist, and final ramdisk; compare ESP copies byte-for-byte with the archived artifacts.
- QAC guest boot of that exact package, with Bitmap and TrueType production notifications; full glyph visibility and expiration; MessageBox wrapping, button acknowledgement, modality and foreground restoration; Save As correct filename/path; and steady IRQ0/UI animation.
- APIC guest IRQ0 is required for continuity with accepted coverage. Add PIC and physical device coverage when those are release targets; the historical APIC result does not cover them.
- QAC reservation release and final process/session census.
- Installed-system persistence qualification remains separately required before claiming that gate accepted.

The accepted historical totals must not be combined or relabeled: 659 post-fix hosted checks, 665 checks in the separate diagnostic run, and 42 desktop assertions under .NET 10 roll-forward for .NET 8-targeted tests. The 42 assertions preceded the final path-only fix; its separate hosted checks were run after that fix. These are baseline evidence, not results for an integrated candidate.

## 12. Recommendation

**Ready with conditions.** The current `FONT_SUPPORT` and mainline tips are known, remote-confirmed, and their direct overlaps are enumerated. The FONTS9R3 production candidate's source revision and kernel hash were independently verified. Mainline's remaining differences are understood well enough to prepare one isolated candidate, with explicit manual reconciliation of `build.ps1` and `guideXOS.csproj`, then full regression and QAC guest acceptance.

This is **not** a claim that FONT_SUPPORT has already been validated on current mainline or that a new integrated binary is release-qualified. Installed-system font preference persistence, combined-mainline regression, the candidate build, the candidate guest boot, and any required physical qualification remain open. No integration or publication was performed or authorized by this review.
