# FONTS9 Notification and Integration Investigation

**Outcome B — FONTS9_PARTIAL**
**Date:** 2026-12-05
**Branch:** FONT_SUPPORT

The production notification path is traceable through request validation, queue insertion, desktop update, drawing, and framebuffer presentation. The retained guest evidence does not expose enough state to identify which boundary caused the absent toast. No isolated font defect was found, so no production source change was made. The cached mainline comparison is detailed below, but a live refresh could not authenticate.

## 1. Repository baseline and recovery checkpoint

| Item | Finding |
|---|---|
| Repository | D:\dev\guideXOSUEFI_FONT_SUPPORT |
| Branch | FONT_SUPPORT |
| Requested starting HEAD | 127d53987372594bb1fdc87191be9ece91bf9b7c |
| Origin | git@github.com:guideX/guideXOS-UEFI.git |
| Cached origin/main | 4b899bf080ac64e8698459524c79aef53e5a293c, “Update RC3Q guest qualification results” |
| Current relation to cached origin/main | 20 commits ahead, 4 behind |
| Recovery report | docs/FONT_SUPPORT_ORGANIZATION1_RECOVERY_STATUS.md |

The recovery report was preserved and committed locally before this investigation as 45a335c (docs: checkpoint organization recovery status). The checkout integrity check completed without errors. The only pre-existing local file was the recovery report; no ignored or untracked historical outputs were present in this checkout. Archived FONTS8 evidence under E:\CodexArtifacts was read but not overwritten.

A non-destructive ls-remote/fetch refresh was attempted. GitHub rejected SSH authentication with “Permission denied (publickey)”; the cached origin/main ref stayed at 4b899bf. Therefore the compatibility findings below describe that cached tip, not a verified current remote tip. No merge, rebase, cherry-pick, reset, clean, or push was performed.

## 2. Notification pipeline trace

1. **Production request creation:** Calculator arithmetic reaches NotifyApplication in guideXOS/DefaultApps/Calculator.cs. It creates a bounded ApplicationNotificationRequest with application display name, message, and severity, then calls the notification service on the app’s service bundle.
2. **Application context:** ApplicationFactories.cs registers the built-in Calculator factory. Factory construction obtains a valid application service context and the Notifications service before passing both into Calculator. This is the normal authenticated application path.
3. **Request acceptance:** CSharpApplicationNotificationService.Publish in guideXOS/OS/ApplicationServiceBackends.cs validates the context and request, maps severity, then calls NotificationManager.AddForApplication with the application ID and rendered message. It returns a result after the manager call.
4. **Queue ownership:** NotificationManager owns the static notification list. AddForApplication rejects an empty application ID, creates the list if needed, and appends a Notify with the application ID. KMain initializes Animator and resets notification state during boot.
5. **Animation and timing:** Notify.Initialize establishes an initial text-width animation range and registers the animation. The active Update path recomputes provider-aware available width, wraps the message, adjusts the animation range while preserving progress, starts the animation, and advances it using the timer/Animator tick path. Once the toast reaches its endpoint, a one-second expiration is scheduled and the item is removed after expiration.
6. **Geometry and clipping:** NotificationManager.Update measures wrapped text against the framebuffer-dependent width, calculates the notification rectangle, draws its background, border, severity stripe, and text, and clips the text to the notification’s content bounds.
7. **Provider selection:** The text path uses the active SharedTextFont and its provider-aware layout. Existing tests exercise Bitmap and TrueType notification drawing and layout, but they add notifications directly to NotificationManager rather than submitting through ApplicationNotificationService.
8. **Desktop redraw and presentation:** The retained FONTS8R2 serial log identifies UEFI_CONTINUOUS_DESKTOP and RenderUefiDesktopFrame. In that loop Program.cs updates windows/taskbar, calls NotificationManager.Update, draws the cursor, then calls Framebuffer.Update. The notification is therefore part of the ordinary continuously presented desktop frame; no separate window redraw request is required.

### Root-cause result

The earliest unresolved boundary is after the Calculator action and before a visible notification is confirmed. The production caller ignores the ApplicationServiceResult. The guest log has no publish result, queue count, notification geometry, animation position, drawn-pixel observation, or after-presentation sample. The action and Calculator result are visible, but the toast is absent from the captures. Consequently the current evidence cannot distinguish a rejected/failed publish, a queue/lifetime issue, a manager update/layout issue, an incorrect draw, or a final presentation/compositing issue.

No timing or redraw defect is confirmed: the guest reached the continuous frame path, and that path updates notifications before framebuffer presentation. No provider-specific font defect is confirmed either.

### Bitmap versus TrueType

The missing guest toast is not yet shown to fail in Bitmap mode. FONTS8R2 captured the initial Bitmap desktop, then switched to TrueType 24 px before capturing both Calculator notification actions. FONTS8R1 confirmed that real Calculator and Visual Effects actions produced no visible toast, but its report does not record the active font provider at the time of those actions. Hosted tests cover direct manager rendering under Bitmap and TrueType, not the complete application-service-to-screen pipeline. Thus a Bitmap guest failure remains plausible but unverified.

## 3. Minimal useful diagnostic and repair disposition

The smallest diagnostic is a one-run, qualification-only trace at these boundaries:

1. Record the request validity and Publish result at the Calculator caller.
2. Record queue acceptance and queue count in the notification backend.
3. On the first manager update, record provider/generation, queue count, calculated rectangle, wrapped dimensions, animation position, and expiry state.
4. After drawing, record a bounded pixel sample or rectangle checksum; after Framebuffer.Update, record the same sample.
5. Repeat one short request and the long qualification request with Bitmap selected, then repeat at TrueType 24 px.

Keep these markers behind FONT_GUEST_QUALIFICATION and avoid adding production telemetry before evidence points to a production defect. If the queue accepts but no draw occurs, focus the next investigation on manager update/lifetime and layout. If draw pixels exist but the post-presentation sample does not, investigate compositing/presentation. If publish fails, fix the identified service boundary and add a focused hosted regression before another guest run.

No repair was made: there is no isolated, reproducible font-related defect and no demonstrated safe general desktop correction.

## 4. Qualification-only trigger audit

Commit d71f004 changes build.ps1, guideXOS/guideXOS.csproj, and Calculator.cs:

- The FontGuestQualification switch defaults to false.
- build.ps1 adds the FontGuestQualification MSBuild property only when that switch is supplied.
- The project defines FONT_GUEST_QUALIFICATION only when the property is true.
- Calculator’s qualification button and request method are enclosed in that compile-time symbol. The ordinary production build has no button.
- The trigger validates its bounded request and calls the same notification service Publish method used by normal app notifications. It does not bypass factory initialization, context validation, notification manager ownership, or the frame loop.

The caller does not inspect or log the returned publish result, so the trigger is useful for reproducing the visual symptom but does not localize the failure. It can safely remain as an explicitly opt-in diagnostic. No production behavior was isolated or removed.

## 5. MessageBox coverage assessment

FONTS8R2 reached the production MessageBox through Notepad Save As → Notepad.SaveTo → ShowInformation → ApplicationDialogService → CSharpApplicationDialogService.CreateWindow → guideXOS.GUI.MessageBox.OnDraw. Under TrueType 24 px, the guest showed the “Saved” title and “Saved:” body prefix, and the titlebar close control dismissed it. The full text, wrapping, and clipping were not guest-verified.

The production MessageBox implementation measures and wraps body text with the selected SharedTextFont, clips it to its content area, and falls back to Bitmap when needed. The deterministic hosted suite exercises the real MessageBox draw path with Bitmap and TrueType at 12, 14, 16, 18, 20, and 24 px, including 24 px in a 240×200 window. It checks topmost/visible behavior, work-area fit, content clipping, drawing validity, and dismissal.

| Behavior | Hosted evidence | Guest evidence / limitation |
|---|---|---|
| Text measurement, wrapping, clipping | Deterministic production-renderer checks pass across Bitmap and the listed TrueType sizes | Full body not captured; no long-text guest result |
| Larger TrueType size | Hosted checks include TrueType 24 px | Guest showed only title and body prefix at 24 px |
| Dismissal | Hosted dismissal checks pass | Titlebar close dismissed the guest dialog |
| Content buttons and actions | MessageBox has no content button row/action API to qualify | No MessageBox buttons were shown; this is an implementation scope gap, not a failed button test |
| Modal focus/input blocking | Topmost and dismissal are covered; WindowManager does not enforce strict modal routing | Guest evidence does not establish modal focus behavior |

Hosted results establish deterministic layout and clipping behavior; they do not substitute for complete guest qualification. No dialog framework or MessageBox source changes were warranted in this investigation.

## 6. Mainline compatibility assessment

The comparison uses cached origin/main at 4b899bf because live refresh failed. Against the merge base a239589403d277adf8d089d714dbfc4e450e0c76, cached mainline has four commits and the post-checkpoint FONT_SUPPORT branch has twenty commits not on the other side. Twelve paths changed on both sides.

| Overlapping path | Classification | Integration finding |
|---|---|---|
| Kernel/Kernel.projitems | Compatible changes requiring straightforward integration | Keep FONT_SUPPORT IFont/shared-font sources and mainline FramebufferSurface inclusion together. Compile the union and retain the mainline framebuffer contract. |
| build.ps1 | Potential semantic conflict | Mainline adds a Phase22 native-runtime build/readiness flow and ISO-skip behavior. FONT_SUPPORT pins runtime source/patches, tracks Phase22 rebuilds to invalidate/restage the Phase23 runtime pack, and appends the FontGuestQualification property. Consolidate into one builder/readiness path, propagate the rebuilt flag so Phase23 cannot reuse stale output, retain mainline target/runtime setup, preserve -p:SkipISO=true and the opt-in font property, and retain managed identity, ramdisk, and copy audits. |
| guideXOS/guideXOS.csproj | Compatible changes requiring straightforward integration | Preserve mainline’s native-library source check and FONT_SUPPORT’s conditional qualification define and font compile entries. |
| Tools/Phase26/build_phase26_managed_proof.ps1 | Potential semantic conflict | FONT_SUPPORT has robust map-based marker patching and a CRLF-aware last-system-error transform. Mainline adds ResolveGuidexosProcAddress, module-cell/target resolver transforms, and configure-only compile recovery. Retain both sets; validate transform order and idempotence against clean pinned runtime source. |
| Tools/Phase31/stage_phase31_image.ps1 | Compatible changes requiring straightforward integration | Preserve both the mainline obj\Release response layout and the branch’s earlier obj\x64\Release layout. |
| Tools/Phase32/stage_phase32_image.ps1 | Compatible changes requiring straightforward integration | Preserve both response-file layouts as in Phase31. |
| Tools/Phase33/stage_phase33_image.ps1 | Compatible changes requiring straightforward integration | Preserve both response-file layouts as in Phase31. |
| Tools/Phase34/build_phase34_managed_resource_read.ps1 | Compatible changes requiring straightforward integration | Preserve both response-file layouts; keep canonical archive handling for the new layout. |
| Tools/Phase34/stage_phase34_image.ps1 | No meaningful conflict | The one-line obj\Release path adjustment is the same on both sides. |
| Tools/Phase35/build_phase35_managed_persistent_read.ps1 | Compatible changes requiring straightforward integration | Preserve the new obj\Release layout and the branch’s alternate response layout. |
| Tools/Phase35/stage_phase35_image.ps1 | No meaningful conflict | The one-line obj\Release path adjustment is the same on both sides. |
| Tools/Phase35/verify_phase35.py | Potential semantic conflict | Mainline supports no-read mode without the persistent-read helper but requires guidexos_pal_syscall5 and host-link checks. FONT_SUPPORT permits absent persistent-read support and adds foreign-link/range checks. Combine these rules: require syscall5 in all modes, require the read helper only when read mode uses it, and retain the branch’s link and address-range checks. |

### Mainline-only changes to preserve

- The framebuffer presentation contract: stride-aware byte pitch, GOP pixel format/color masks, capacity and bounds handling, and PresentChanged behavior across Kernel/Drivers/Framebuffer.cs, Kernel/Graph/FramebufferSurface.cs, Kernel/Graph/Graphics.cs, and the bootloader.
- The UefiBootInfo handoff contract and its bootloader producers/consumers. Treat the struct layout, pitch, and GOP masks as one contract; do not integrate only one side.
- The Phase22 native-runtime builder’s complete target set and pinned runtime dotnet setup, plus Phase19’s native-tool environment setup.
- Mainline’s framebuffer contract regression coverage and its RC3 guest/security qualification evidence.
- FONT_SUPPORT’s four Roboto TTF assets in both ramdisk source trees, Bitmap production default, shared-font settings, and asset/managed-identity audits.

The framebuffer and UEFI handoff union requires hosted contract tests and authentic guest qualification after reconciliation. The cached APP_MODEL and MODERN_INPUT tips are separate compatibility inputs, not safe integration targets: they also change kernel/project and desktop integration areas, and their trees remove FONT_SUPPORT files. Cached refs are origin/APP_MODEL 1939b316f54b2e9a2d038ad50b82444e6d5b9cce and origin/MODERN_INPUT f41a59f3ee3f84d361cd25910398579ab91463d7; live tips were not refreshed. APP_MODEL additionally changes build.ps1, Desktop.cs, MessageBox.cs, Program.cs, and the project file for filesystem/application-model, RAM-disk identity, and diagnostics work. MODERN_INPUT changes EntryPoint.cs, PageTable.cs, UefiBootInfo.cs, and bootloader paging handoff for input/firmware work. Reconcile those against refreshed branch tips independently.

**Recommended integration:** after SSH access is restored, fetch refs without changing FONT_SUPPORT, compare current main and both compatibility branches, then create an isolated integration worktree from the refreshed target. Reconcile the listed semantic conflicts in that worktree, preserving all font and framebuffer contracts. Run hosted font, desktop, managed-artifact, and framebuffer contract checks, then build and qualify one authentic UEFI image. Do not use the stale cached mainline as the release integration base.

## 7. Build prerequisite recovery plan

The current checkout lacks out/rt, guideXOS/obj/ManagedArtifactIdentities.g.cs, kernel.elf, and ESP/EFI/BOOT/BOOTX64.EFI. The existing scripts define these as generated outputs; there is no need to recover arbitrary binaries or reuse a historical image.

| Prerequisite | Authentic generation path | Validation |
|---|---|---|
| out/rt pinned dotnet/runtime source | The canonical build.ps1 pipeline verifies Tools/Phase20/runtime-source.lock.json and obtains the exact locked commit 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3 when the ignored source tree is absent; Phase21–23 scripts apply recorded patches to that checkout. | Confirm repository URL, exact detached commit, no unrecorded source changes, and Phase21/22/23 patch records. |
| Managed artifact identity source | build.ps1 runs Tools/ManagedArtifacts/managed_artifacts.py in generated mode with ramdisk_src/Native and guideXOS/obj/ManagedArtifactIdentities.g.cs. | Run the after-build --audit-only pass with the staged ramdisk image and --kernel-built; require identity agreement and copied-file hashes. |
| kernel.elf | build.ps1 publishes guideXOS with the pinned NativeAOT pack, then runs tools/pe_to_elf_v2.py using the produced Kernel.map. | Verify the converted ELF against the expected map and kernel artifact identity audit. |
| EFI bootloader package | build.ps1 builds guideXOSBootLoader/guideXOSBootLoader.vcxproj for x64 Release, then copies the produced EFI image to ESP/EFI/BOOT/BOOTX64.EFI. | Verify the output and copied BOOTX64.EFI hashes; validate the full ESP/kernel/ramdisk package. |

### Exact recovery/build procedure

Do this in a fresh, isolated integration worktree, not in this evidence checkout, because build.ps1 writes the ramdisk image and ESP/kernel outputs. First provision the exact locked .NET SDK 10.0.401 using the approved SDK source; the current machine exposes only 10.0.404, while Tools/Phase19/runtime-pack.lock.json disables roll-forward and requires 10.0.401. The locked ILC NuGet package files are present, but that does not satisfy the SDK version lock.

From the isolated worktree, run the repository’s canonical end-to-end orchestrator:

~~~powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
~~~

This is the established path that verifies/builds Phase19, obtains the pinned runtime source, applies the Phase21/22/23 patches, builds the native runtime and private ILC pack, builds managed proofs, generates identities, publishes the kernel, builds the ramdisk and bootloader, converts the kernel PE to ELF, and audits/copies the package. Do not skip managed proofs, ramdisk generation, or identity audits for an authentic qualification image. For the isolated notification diagnostic only, add -FontGuestQualification; without it the trigger is compiled out.

When running the phases manually for investigation, use the repository scripts and their README validation steps in order: Tools/Phase19/build_phase19_runtime_pack.ps1; Tools/Phase20/build_pinned_runtime_source.ps1; Tools/Phase21/apply_phase21_patch.ps1; Tools/Phase22/apply_phase22_patch.ps1 and build_guidexos_native_runtime.ps1; Tools/Phase23/apply_phase23_ilc_patch.ps1, build_private_ilcompiler.ps1, and stage_guidexos_private_pack.ps1. Phase20 source build requires the pinned source already present. Keep all generated output under the ignored out/ tree and preserve the lock/record files with the resulting isolated run.

Recovery was not attempted here: the exact SDK is unavailable, and running the full build in this checkout would write over shared root output paths. No arbitrary SDK, binary, or generated artifact was substituted.

## 8. Verification: current results and historical evidence

### Current hosted checks run for this investigation

- TrueTypeRuntimeFoundation: 634 checks passed (308 FONTS1, 89 FONTS2, 113 FONTS3, 98 FONTS4, 9 preference, and 17 production provider checks; zero failures).
- UefiDesktopInteractionTests: 42 assertions passed.
- NotificationBootResetRegression.ps1: passed.
- The established warm-draw pixel hash remains 0xEC1A69C86C9C5CC6.
- Production provider checks cover Bitmap/TrueType notification text drawing, geometry, clipping, and lifecycle through direct manager insertion. They do not cover ApplicationNotificationService.Publish end-to-end.

The hosted suites were run with build artifacts isolated under a temporary artifacts directory. These are current results, distinct from the archived FONTS8 runs.

### Historical evidence retained

- FONTS8R1: authentic UEFI guest, real Bitmap default and TrueType drawing at 20/24 px, 42 desktop assertions, managed artifact agreement 41/41, and successful image build. The report left MessageBox and notification rendering unverified.
- FONTS8R2: authentic UEFI continuous desktop and actual TrueType 24 px drawing, Calculator arithmetic action, long qualification request, and MessageBox title/body-prefix/dismissal. No toast was visible. These are archived observations, not a build or guest run repeated for FONTS9.
- Pixel hash 0xEC1A69C86C9C5CC6 is preserved as historical/current hosted evidence.

The production default remains Bitmap, covered by hosted preference/provider checks and the FONTS8 guest captures.

No authentic production build or guest run was performed for FONTS9. The required pinned SDK is not available and the user requested no guest run in this source-investigation phase.

## 9. QAC boundary and remaining guest qualification

QAC is at D:\dev\QAC. Its README documents the CLI project at src/GuideXOS.QAC.Cli/GuideXOS.QAC.Cli.csproj and the invocation form:

~~~powershell
dotnet run --project .\src\GuideXOS.QAC.Cli\GuideXOS.QAC.Cli.csproj -- status
dotnet run --project .\src\GuideXOS.QAC.Cli\GuideXOS.QAC.Cli.csproj -- list
dotnet run --project .\src\GuideXOS.QAC.Cli\GuideXOS.QAC.Cli.csproj -- queue
~~~

The executable is not on PATH and no built CLI apphost was found. QAC’s .vs cache was not changed; QAC status/reservation and QEMU were not invoked. After producing the isolated image, inspect status/list/queue, then use the documented acceptance mode with QEMU as a direct child. The bounded guest should capture the provider and notification telemetry described in section 3, show toast appearance/wrapping and timed dismissal under Bitmap and TrueType 24 px, and verify the full MessageBox body at TrueType 24 px. MessageBox button actions and strict modal focus cannot be qualified until the implementation provides those behaviors.

## 10. Exact next development frontier

1. Restore authenticated access to GitHub and refresh main, APP_MODEL, and MODERN_INPUT refs without altering this branch.
2. In an isolated integration worktree, reconcile the framebuffer/UefiBootInfo contract and the three semantic conflict areas: build orchestration, Phase26 runtime transforms, and Phase35 verification semantics. Preserve all shared-font and packaging changes.
3. With SDK 10.0.401 available, build through build.ps1 and pass hosted font, desktop, managed artifact, and framebuffer contract checks.
4. Make one bounded qualification build with FONT_GUEST_QUALIFICATION and add only the diagnostic markers needed to locate the missing notification stage.
5. Fix a production issue only after that run identifies a reproducible failing boundary; add a regression for that boundary, then verify both Bitmap and TrueType 24 px in one guest session.
6. Close the MessageBox guest text/layout gate. Track button-row and strict modal-routing behavior separately as product implementation decisions, not as passed tests.

The next frontier is notification observability and safe mainline reconciliation. Do not restart broad TrueType feature development.

## 11. Changes and final repository state

No production source files changed. The two local documentation commits are the recovery checkpoint 45a335c and this FONTS9 investigation report. No mainline integration was performed. The live remote comparison and authentic build remain open for the reasons above.
