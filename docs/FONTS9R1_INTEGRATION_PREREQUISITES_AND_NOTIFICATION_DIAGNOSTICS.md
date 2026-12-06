# FONTS9R1 Integration Prerequisites and Notification Diagnostics

**Outcome B — FONTS9R1_PARTIAL** | **Date:** 2026-12-05 (Pacific) | **Repository:** `D:\dev\guideXOSUEFI_FONT_SUPPORT` | **Branch:** `FONT_SUPPORT` | **Starting HEAD:** `ac7da8fc3698eca76b7de60ee7572b187030392a`

The current public `main` and `FONT_SUPPORT` tips are available, the locked build prerequisites were recovered in an isolated worktree, and bounded notification diagnostics now cover the hosted publication-to-framebuffer path. The authentic build and hosted regressions pass. The QAC guest booted to the Bitmap desktop, but QEMU mouse capture prevented reaching Calculator, the qualification trigger, or Display Options. No guest notification trace was produced, so the original invisible-toast stage remains unlocalized in the guest. No mainline integration was performed.

## 1. Repository preflight and Git state

At the start of FONTS9R1, the checkout was on `FONT_SUPPORT` at the requested full HEAD `ac7da8fc3698eca76b7de60ee7572b187030392a`. The existing FONTS9 report, `docs/FONTS9_NOTIFICATION_AND_INTEGRATION_INVESTIGATION.md`, was read and preserved. The repository origin remains `git@github.com:guideX/guideXOS-UEFI.git`; no credentials were requested, printed, or stored.

The preflight tracked worktree had no modifications. The test-output `bin/` and `obj/` directories listed below were created during this milestone; the earlier FONTS9 report recorded no untracked or ignored output trees before this work.

The prior SSH authentication failure was bypassed using a read-only public HTTPS fetch from `https://github.com/guideX/guideXOS-UEFI.git`. The live revisions were stored in temporary refs rather than changing origin or branch tracking:

| Ref | Revision |
|---|---|
| Live `main` (`refs/codex/fons9r1/main`) | `4b899bf080ac64e8698459524c79aef53e5a293c` |
| Live `FONT_SUPPORT` (`refs/codex/fons9r1/font_support`) | `ac7da8fc3698eca76b7de60ee7572b187030392a` |
| Merge base | `a239589403d277adf8d089d714dbfc4e450e0c76` |

At the requested starting point, the local branch matched live `FONT_SUPPORT`. The two commits called out as previously local-only, `45a335ce2e76a3e1180f371dfc790230f6075d0a` and `ac7da8fc3698eca76b7de60ee7572b187030392a`, are both now contained in live `FONT_SUPPORT`; they are not unpushed relative to that remote branch. FONTS9R1 adds two local diagnostic commits and this report commit; they remain unpushed.

`git fsck --full` reported no integrity errors. It reported one dangling blob, `79496d9b4998d8dfdfd257329eb651d6193792ed`; it was left untouched. No reset, clean, rebase, merge, cherry-pick, branch switch, or push was performed.

The primary checkout has no tracked modifications after the report commit. Test-generated `Tests/UefiDesktopInteractionTests/bin/` and `obj/` remain untracked; `Tests/TrueTypeRuntimeFoundation/bin/` and `obj/` remain ignored. They were not removed. The QAC checkout at `D:\dev\QAC` retained its pre-existing untracked `.vs/` cache; it was not modified.

## 2. Current mainline divergence and integration matrix

At the end of FONTS9R1, `FONT_SUPPORT` is **24 commits ahead and 4 behind** live `main`, from the merge base above. Before the report-only commit it was 23 ahead and 4 behind. No files were reconciled across that divergence.

The four live `main` commits since the merge base are:

| Revision | Subject |
|---|---|
| `5de2723caa96c9de444f94343b1de99d36215f99` | Integrate RC3 production framebuffer and build fixes |
| `652ad93932528a02861686d444257499bcd95a3d` | Document RC3 release qualification |
| `e700f89b5996d9d5109312162564b3268d862320` | Document RC3Q guest and security closeout |
| `4b899bf080ac64e8698459524c79aef53e5a293c` | Update RC3Q guest qualification results |

The same 12 paths still differ on both sides:

| Path | Classification | Current review finding |
|---|---|---|
| `Kernel/Kernel.projitems` | Compatible changes; integrate as a union | Retain FONT_SUPPORT shared-font sources and mainline `FramebufferSurface` inclusion together. |
| `build.ps1` | Potential semantic conflict | Mainline adds Phase22 native-runtime readiness and ISO-skip flow. FONT_SUPPORT rebuilds the locked runtime and private Phase23 pack when needed and adds the opt-in font qualification property. Consolidate one readiness path; preserve stale-pack invalidation, `-SkipISO`, managed identity and staging audits, and the opt-in property. |
| `guideXOS/guideXOS.csproj` | Compatible changes; integrate carefully | Keep mainline’s native-library source check and FONT_SUPPORT’s font compile entries and conditional `FONT_GUEST_QUALIFICATION` define. |
| `Tools/Phase26/build_phase26_managed_proof.ps1` | Potential semantic conflict | Retain the branch’s map-marker and CRLF-aware transforms and mainline’s resolver/module-cell transforms and configure-only compile recovery. Validate the combined ordering and idempotence against the pinned runtime source. |
| `Tools/Phase31/stage_phase31_image.ps1` | Compatible changes | Preserve both the newer `obj\Release` response-file layout and the branch’s earlier `obj\x64\Release` layout. |
| `Tools/Phase32/stage_phase32_image.ps1` | Compatible changes | Same dual response-file layout requirement as Phase31. |
| `Tools/Phase33/stage_phase33_image.ps1` | Compatible changes | Same dual response-file layout requirement as Phase31. |
| `Tools/Phase34/build_phase34_managed_resource_read.ps1` | Compatible changes | Preserve both response-file layouts and mainline canonical archive handling. |
| `Tools/Phase34/stage_phase34_image.ps1` | No meaningful conflict identified | Both sides contain the same `obj\Release` path adjustment. |
| `Tools/Phase35/build_phase35_managed_persistent_read.ps1` | Compatible changes | Preserve the newer `obj\Release` layout and branch alternate response layout. |
| `Tools/Phase35/stage_phase35_image.ps1` | No meaningful conflict identified | Both sides contain the same `obj\Release` path adjustment. |
| `Tools/Phase35/verify_phase35.py` | Potential semantic conflict | Mainline requires `guidexos_pal_syscall5` and host-link checks while supporting no-read mode without the persistent-read helper. FONT_SUPPORT adds foreign-link and address-range checks and permits an absent helper. Combine the rules: require syscall5 in all modes, require the helper only when read mode uses it, and retain both link/range checks. |

Newer mainline changes that need to be treated as one contract include the stride-aware framebuffer pitch, GOP pixel format and color masks, capacity/bounds checks, and `PresentChanged` behavior across `Kernel/Drivers/Framebuffer.cs`, `Kernel/Graph/FramebufferSurface.cs`, `Kernel/Graph/Graphics.cs`, `guideXOS/Kernel/Misc/UefiBootInfo.cs`, and the bootloader. The bootloader handoff layout and its kernel consumer must move together. Mainline also changes the Phase19/22 native-runtime build setup and adds framebuffer contract coverage. Preserve the branch’s Bitmap default, shared-font selection, four Roboto assets in both ramdisk source trees, and managed-artifact identity/audit behavior.

The overlap matrix is based on the refreshed live tips, not the stale pre-FONTS9 authentication failure. It is an assessment only; integration remains out of scope for this milestone.

## 3. .NET SDK compatibility

There is no root `global.json`. `UserManagedProof/global.json` pins SDK `10.0.401` with `rollForward: disable` and `allowPrerelease: false`. `Tools/Phase19/runtime-pack.lock.json` repeats the exact SDK and disabled roll-forward policy. The Phase19 build script also enforces the locked version. The managed proof project pins `Microsoft.DotNet.ILCompiler` and its Windows runtime package at `9.0.0`; those pins were not changed. The initial `UserManagedProof/obj/project.assets.json` was absent and was restored through the project’s normal NuGet workflow.

Installed SDK `10.0.404` is in the same .NET 10.0.4xx feature band. A temporary `latestPatch` SDK-resolution check selected 10.0.404 for a 10.0.401 request, confirming feature-band compatibility. The repository’s actual policy is `disable`, however, and the runtime-pack lock/build assertion is exact, so 10.0.404 is not accepted by this build as configured. Hosted tests run under 10.0.404 are compatibility checks, not a fully qualified toolchain build.

The locked SDK `10.0.401` was installed per-user under `C:\Users\guideX\AppData\Local\Temp\FONTS9R1-SDK-10.0.401` using Microsoft’s supported `dotnet-install.ps1` with a private install directory and `-NoPath`. No machine-wide SDK or global configuration was changed. The authentic build used that exact SDK. Phase23 also provisioned its locked .NET 9 RC2 SDK privately under `out/rt/.dotnet`. NativeAOT required the Visual Studio 2026 developer environment: a first invocation resolved Git for Windows’ GNU `link.exe` and failed; running under `VsDevCmd` selected the MSVC linker and passed. Neither SDK pin was relaxed.

## 4. Authentic build prerequisite recovery

Build work was performed in the isolated detached worktree `D:\dev\FONTS9R1_BUILD`, based on the FONTS9R1 diagnostic source, leaving the primary checkout’s shared build outputs untouched. Recovery used repository scripts, source-controlled lock/patch inputs, and the pinned upstream runtime source. The full canonical `build.ps1` run generated the locked runtime and managed proof inputs; it was not replaced with production stubs or fabricated artifact identities.

| Prerequisite | Recovery and result |
|---|---|
| `out/rt` runtime source and pack | Cloned `https://github.com/dotnet/runtime.git` at locked commit `9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3`; Phase21–23 transformations, native runtime, private ILC, and private runtime pack completed. No stock target fallback was used for the custom `guidexos` target. The Phase23 pack manifest/build contract completed, while CoreLib adaptation remained incomplete and is still a private-runtime qualification risk. Phase20’s stock Windows baseline is only a baseline, not the custom runtime result. |
| Managed identities and proof artifacts | Canonical build produced 41 managed artifacts. Descriptor, build/staging, ramdisk staging, and compiled allowlist audits each agreed **41/41**. Audit: `D:\dev\FONTS9R1_BUILD\out\h2c-managed-artifact-audit.csv`. |
| Kernel ELF | NativeAOT kernel publish and PE-to-ELF conversion completed. The built kernel is approximately 4.54 MB; ESP `kernel.elf` is 4,767,744 bytes. |
| UEFI bootloader | Release x64 bootloader package built successfully; ESP `EFI\BOOT\BOOTX64.EFI` is 48,512 bytes. |
| Ramdisk and ESP | Ramdisk contains 595 files and is 57,053,414 bytes staged. The ESP copy audit matched the built loader, ELF, and ramdisk. |

The default authentic build completed before the opt-in diagnostic rebuild. The diagnostic image was then rebuilt from the same proven managed artifacts with `-SkipBootloader -SkipManagedProofs -FontGuestQualification`; its managed identity/staging audits still reported 41/41, and it rebuilt the kernel and ESP. The skipped work was a repeat of unchanged proof and bootloader generation, not a substitution for the preceding full build. The opt-in corelib helper initially failed because this freestanding corelib lacks `UInt32.MaxValue`; that diagnostic-only compile issue was changed to `0xFFFFFFFFU` and documented in the code. No notification behavior changed.

The diagnostic image’s ESP hashes are:

| Artifact | SHA-256 |
|---|---|
| `kernel.elf` | `3F38B265DEB6E6730A4CE0BBEFAC34648F8DAD2BA6847D3D382E4821AB9EE59C` |
| `ramdisk.img` | `ACF1F608DDF9BBED3C8522B2C9B13C8E62194330549868DB8E1A0646D7001231` |
| `EFI/BOOT/BOOTX64.EFI` | `AF3324D1DBD28F03BA672EE13076D6396C59A9CDD59E760EE7F08E554F7B568E` |

The locked ILCompiler 9.0.0 restore emitted NU1903 for the pinned package (GHSA-p3jp-9v83-76w9). The package pin was preserved. The build also emitted existing compiler/bootloader warnings, but completed successfully. Generated and modified build-worktree outputs were retained as evidence; no cleanup or reset was run.

## 5. Notification diagnostic design

`guideXOS/OS/ApplicationNotificationDiagnostics.cs` provides a bounded, correlation-ID-based event ring capped at 256 records, with details capped at 180 characters. Serial diagnostics are compiled only when `FONT_GUEST_QUALIFICATION` is defined. Normal production builds remain quiet and do not include the qualification-only Calculator trigger.

The trace follows one notification through these stages:

1. **Request generation:** assigns a deterministic diagnostic ID and records the caller/request boundary.
2. **Service invocation and publication:** records the real production notification service call, validation result, accepted publication, or rejection reason.
3. **Queue insertion:** records rejection/acceptance, queue count, and application identity.
4. **Activation:** records when the queued item becomes active for update/draw.
5. **Lifetime:** records the visible interval, expiration scheduling, and removal/expired tick.
6. **Layout and clipping:** records unavailable/failed layout, selected maximum width, calculated geometry, wrapping/truncation, and content clip.
7. **Font provider:** records Bitmap/TrueType provider, generation, and size used by the active layout/draw.
8. **Draw invocation:** records skipped/offscreen cases and draw result/clip. A draw invocation is explicitly not treated as proof of visible output.
9. **Framebuffer/compositor submission:** after `Framebuffer.Update`, compares a bounded sample from the notification’s draw area with actual framebuffer video memory for up to four frames and records whether submitted memory matches/changed.
10. **Observable output:** the sample is evidence about memory submission only. It does not establish physical monitor visibility or replace a guest screenshot.

The diagnostic serial output distinguishes meaningful rejection, no-graphics, unavailable font/layout, clipping, offscreen, expiration, and scanout-sample states. The caller records the service result. The test-only test doubles are limited to kernel application context/registry/request plumbing; the hosted pipeline invokes the production notification service and production `NotificationManager`.

The `CSharpApplicationNotificationService` implementation was moved from `ApplicationServiceBackends.cs` into its own file without changing its behavior so the hosted harness can exercise that production implementation directly. The Calculator diagnostic button/request remain behind the qualification define and route through the same application service as normal actions.

## 6. Bitmap versus TrueType and observed pipeline results

Hosted tests exercise the production service and notification manager with Bitmap and TrueType providers. The ordinary build added 11 notification pipeline checks; the diagnostic build added 19 checks including ordered correlation-stage records and framebuffer sample behavior. Both suites passed. These tests show that, in the hosted environment, service publication, queue state, layout, provider selection, draw, expiration, and sampled framebuffer submission work for both providers. They do not prove UEFI runtime visibility.

The QAC guest booted from the diagnostic image into `UEFI_CONTINUOUS_DESKTOP`. Serial reported `requested=Bitmap initialized=Bitmap active=Bitmap`, `used=Bitmap drawCalls=6` for desktop text, a valid framebuffer, and continuing heartbeat frames. This confirms the Bitmap default and continuous render loop, but those draw calls were desktop text, not a notification.

No production Calculator action, qualification trigger, notification appearance/expiration, TrueType provider switch, or TrueType 24 px guest draw was reached. Therefore the guest log has no notification correlation ID and no publication, queue, layout, draw, or notification scanout record. The guest evidence does **not** identify the original invisible-toast failure stage and does not classify it as provider-specific or provider-independent in UEFI. The current conclusion is: hosted behavior is provider-independent and passes; the runtime symptom remains unlocalized.

No isolated notification defect was proven and no functional repair was made. The only source correction is the diagnostic helper’s freestanding-corelib-compatible unsigned maximum constant. Bitmap remains the production default, and established TrueType switching/size behavior was not altered.

## 7. Hosted and build results

Hosted tests were run with installed SDK 10.0.404 as compatibility checks, after the final diagnostic-helper fix:

| Check | Result |
|---|---|
| `TrueTypeRuntimeFoundation` normal | 634 historical font checks passed; 11 notification pipeline checks passed; zero failures. Historical check breakdown: 308 FONTS1, 89 FONTS2, 113 FONTS3, 98 FONTS4, 9 preference, 17 production-provider checks. |
| `TrueTypeRuntimeFoundation` with `FontNotificationDiagnostics=true` | Same 634 historical checks and pixel result; 19 diagnostic notification checks passed; zero failures. |
| Established warm-draw pixel hash | Preserved: `0xEC1A69C86C9C5CC6`. |
| `UefiDesktopInteractionTests` | 42 assertions passed. Its generated `bin/` and `obj/` remain untracked. |
| Notification boot-reset regression | Passed. |
| Task Manager/memory-details/focus regression | Passed. |
| Authentic default build and managed artifact audit | Passed using exact SDK 10.0.401 and VS native tools; audit agreement 41/41. |
| Opt-in diagnostic build | Passed using exact SDK 10.0.401 after the compile-time helper fix; audit agreement 41/41. |

The 634 historical checks and pixel hash are retained separately from the new 11/19 notification checks. Hosted SDK 10.0.404 results are not presented as the exact-toolchain build result.

## 8. QAC and guest evidence

QAC is at `D:\dev\QAC`; the documented CLI apphost was used directly, with QEMU as its direct child. QAC’s pre-existing `.vs/` cache was not touched. Before admission, QAC reported Online, zero reservations, zero queued/blocked requests, and zero QEMU processes.

Two preboot launches were immediately rejected by QEMU and were released by QAC: the first used `-bios` with the OVMF pflash image; the second used a read-only vvfat block node with an IDE device that required writable attachment. Neither reached guest boot. The successful launch used the repository’s pflash recipe, a per-run writable vars copy, and a disposable writable ESP copy. Its four ESP files matched the built ESP manifest exactly before boot; the source build ESP was not mounted writable.

| Run | Reservation | QEMU PID / result |
|---|---|---|
| Preboot attempt 1 | `dc254b3ba6da413cac3f7f78cd99f4f0` | PID 10940; firmware load rejected the `-bios` invocation; exit 1 and automatically released. |
| Preboot attempt 2 | `17b074996b37455b889aa38d02656948` | PID 25500; read-only vvfat/IDE attachment rejected; exit 1 and automatically released. |
| UEFI desktop session | `83cf6a659fd744699aecf5c3f295e685`, project `guideXOSServer`, mode `acceptance` | Owner `LEON2_RDT\guideX` PID 18996; direct QEMU child PID 16824; `degraded=false`, owner verified, one managed QEMU and zero foreign. UEFI boot reached LiveMode desktop; HMP `quit` ended it with exit 0 and QAC released the reservation. |

The guest serial log is `D:\dev\FONTS9R1_BUILD\out\fons9r1-guest\serial.log`. The initial Bitmap desktop screenshot is `D:\dev\FONTS9R1_BUILD\out\fons9r1-guest\bitmap-desktop.ppm` (1280×800 PPM; SHA-256 `40D4E347DCECEE94090659A7F2E7F3A1E73E51091DBF3583F8F238BC043DA65E`). The post-run status/list/queue, reservation inspection, and process census files are in the same `out\fons9r1-guest` directory.

The QEMU window reported mouse capture (“Press Ctrl+Alt+G to release grab”). Desktop context-menu interaction worked, but automated clicks were translated through the captured relative pointer and did not activate Start/Calculator; the advertised release chord did not release the grab through the Windows UI automation path. The run was stopped rather than treating a draw call or the Bitmap desktop as notification evidence. Final QAC status: zero QEMU processes, zero reservations, zero managed sessions, zero queued/blocked requests; independent process census: no QEMU process. No guest notification screenshot or TrueType guest result is claimed.

## 9. Integration readiness and outstanding classifications

| Classification | Status |
|---|---|
| Font-specific defects | None demonstrated. Both providers pass hosted notification checks. No guest Bitmap-versus-TrueType notification comparison was reached. |
| General desktop notification defects | Original missing toast remains unresolved. The guest run did not invoke a production notification action, so service/runtime behavior is not classified. |
| Build-environment dependencies | Recovered and precisely qualified: SDK 10.0.401 exact pin plus VS native linker environment; 10.0.404 is same-band compatible but rejected by current exact policy. |
| Mainline compatibility risks | Four commits of live mainline and 12 overlapping paths reviewed; framebuffer pitch/masks/presentation and UEFI bootloader handoff require joint reconciliation. No integration performed. |
| Remaining guest-coverage exceptions | Production notification action, qualification trigger, notification expiry, TrueType provider switch, and 24 px rendering remain unverified in the guest because pointer capture prevented app navigation. |
| Installed-system persistence | Unqualified. The guest reported LiveMode (USB/CD); no installed-system save/reboot/restore test was run. |

This is not full release acceptance. Historical FONTS8 guest qualification and its evidence remain intact and are not substituted for the missing FONTS9R1 guest notification evidence.

## 10. Recommended next action

Use the retained instrumented image and a QEMU input path that provides reliable guest pointer positioning (or an interactive operator session) to complete one QAC acceptance session: trigger a real Calculator notification with Bitmap first, capture appearance and expiration, switch through Display Options to TrueType 24 px, then use the qualification-only request and capture the same evidence plus serial correlation records. Keep the build ESP and QAC cache untouched. The first missing correlation stage will then distinguish publication/state, redraw, layout/font, clipping/compositor, or UEFI-runtime behavior.

After guest diagnostics, start integration as a separate milestone from refreshed live `main` in an isolated worktree. Reconcile the 12 paths and framebuffer/bootloader/UEFI handoff contract there. Do not declare release acceptance until guest notification evidence and installed-system persistence qualification are addressed.

## 11. Changes and final repository state

FONTS9R1 source work is committed locally on `FONT_SUPPORT`:

| Commit | Change |
|---|---|
| `ec364c0f485c2d5eea6dd2fa71379b48c9d1a985` | Add bounded notification lifecycle diagnostics and Bitmap/TrueType hosted pipeline checks. |
| `ac8b5cba4650c3c04c4cbfbd5b426260469fe29f` | Make the opt-in diagnostic helper compile with the freestanding corelib. |
| This report commit | Record live Git, SDK, build, hosted, QAC, and integration findings. |

The report commit is the only report/source-tracking change beyond those two source commits. The primary worktree is otherwise clean; the two untracked desktop interaction test output directories and ignored font-test outputs are retained. Relative to live `origin/FONT_SUPPORT`, the branch is three local commits ahead and zero behind, with no push. Relative to live `main`, it is 24 ahead and 4 behind. The detached build worktree and its generated outputs are retained separately. No mainline integration or release acceptance was performed.
