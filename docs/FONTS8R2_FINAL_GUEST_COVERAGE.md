# FONTS8R2 Final Guest Coverage

**Outcome B — guest coverage remains incomplete.** The authentic UEFI guest rendered TrueType at 24 px and exercised the production Notepad information-dialog path. Its visible title and body prefix were confirmed, the titlebar close control dismissed it, and the desktop remained responsive. Notification rendering did not appear after either the real Calculator action or the qualification-only long-notification trigger. The dialog body was not long enough to qualify wrapping, and the notification display, animation, dismissal, and provider-switch checks remain open. No confirmed TrueType rasterizer defect was found.

**Installed-system persistence: open.** The available guest was LiveMode. No disposable writable UEFI-installed system or safe established UEFI installation workflow was available for the save-and-reboot sequence.

## Scope and preflight

- Repository: `D:\dev\guideXOSUEFI_FONT_SUPPORT`
- Branch: `FONT_SUPPORT`
- Starting HEAD: `cb5c4b7ce4b5f3512fc4ae8b3863e65b61ab447e`
- Source commit used for the candidate: `d71f004d15b3ceffe27d8ca04593849243ef0b2d` (`test: add opt-in FONTS8R2 notification trigger`)
- The original untracked `Tests/UefiDesktopInteractionTests/bin/` and `obj/` directories were preserved. At close, the main worktree contains only these untracked paths; the FONTS8R2 build outputs and guest evidence are outside it under `E:\CodexArtifacts\guideXOSUEFI_FONT_SUPPORT\FONTS8R2`.
- The FONTS8 and FONTS8R1 completion reports and available guest evidence were reviewed. FONTS8R1 had no reachable modern MessageBox action and no visible notification from its Calculator and Visual Effects actions. It also records the lack of an installed UEFI persistence test environment.
- No host disk was mounted or modified. No merge, rebase, cherry-pick, or push was performed.

## Candidate and regression evidence

The qualification build adds a `FONT_GUEST_QUALIFICATION`-guarded Calculator button. It sends a long notification request through the existing application notification service and manager; it does not inject a `Notify` object, replace a production implementation, or change notification timing. It is excluded unless `FontGuestQualification` is explicitly enabled. The `build.ps1 -FontGuestQualification` switch passes that opt-in property to the candidate build. Ordinary builds omit it.

The detached candidate source is `E:\CodexArtifacts\guideXOSUEFI_FONT_SUPPORT\FONTS8R2\build\candidate-source`, at the source commit above. Verification completed for this candidate:

| Check | Result | Evidence |
|---|---:|---|
| Hosted font suite | 634 checks, 0 failures | `evidence\hosted-font-regression.log` |
| Desktop interaction suite | 42 assertions passed | `evidence\desktop-interaction-regression.log` |
| Task Manager/focus regression | Existing accepted evidence reused; these sources were unchanged | FONTS8 completion evidence and `evidence\build-input-reuse.txt` |
| Notification boot-reset regression | Existing accepted evidence reused; reset code was unchanged | FONTS8 completion evidence and `evidence\build-input-reuse.txt` |
| FONTS1 warm-draw pixel hash | `0xEC1A69C86C9C5CC6` | `evidence\hosted-font-regression.log` |
| Managed artifact agreement | 41/41 across the five build/stage/descriptor/allowlist/ramdisk agreement gates | `evidence\managed-artifact-stage-reuse.csv`, `evidence\production-build-r2-second.log` |

The 41 accepted FONTS8 managed executable/descriptor pairs (82 files), seven build records, and unchanged `out` inputs were reused and hash-checked. The packaging-only build stopped at the expected missing-bootloader guard because the bootloader was intentionally skipped. The accepted FONTS8 loader was then copied into the isolated ESP after hash verification, and ESP packaging completed. No production bootloader build was performed.

Guest-run payload hashes are in `evidence\guest-run-package-sha256.csv`:

| Payload | Bytes | SHA-256 |
|---|---:|---|
| `EFI/BOOT/BOOTX64.EFI` | 49,664 | `89EF110B0F317CA77BCDC91DC8F90840AC47AAA8AD14D9905B3D8910F3C1F593` |
| `kernel.elf` | 4,771,840 | `B3B2318964569508CE1CCF308710A93306F773ED74C0CD618FDD9A82B420E6AD` |
| `ramdisk.img` | 56,972,518 | `CBCC55BD2BDCF5F1A0FAFE1CEA504DCC6026B3725E8AC15A31F39A930A561DDA` |

The firmware code and fresh writable variables-copy hashes are recorded in that same CSV. The candidate booted through the UEFI path; the writable variables file and ESP were isolated in `build\guest-run-001`.

## QAC and guest session

QAC 2.0.0 granted exclusive acceptance reservation `2ce27cb50c5d4078a8c1ae2b9f463778` for project `guideXOSUEFI-FONTS8R2`. It launched QEMU as a direct child (PID 30884) at `2026-11-14T23:57:31.1428797Z`. The single bounded guest session ran against the isolated R2 ESP and firmware copy. QMP requested a normal `quit`; QEMU exited with code 0 at `2026-11-15T00:23:02.7561407Z`, and QAC released the reservation. The final QAC status reported zero QEMU processes, zero reservations, zero managed sessions, and an empty queue. No second QEMU session was started.

Guest screenshots, serial output, and QMP actions are under `E:\CodexArtifacts\guideXOSUEFI_FONT_SUPPORT\FONTS8R2\build\guest-run-001`:

- `initial-desktop.png` shows the initial Bitmap desktop. Serial reports `requested=Bitmap initialized=Bitmap active=Bitmap` and actual Bitmap drawing.
- `display-truetype-24-confirmed.png` shows TrueType selected at 24 px. Serial reports `requested=TrueType initialized=TrueType active=TrueType`, followed by `used=TrueType drawCalls=19 rasterizations=42 cacheHits=607 cacheMisses=42 cacheEntries=42 cacheBytes=7907 generation=3`. This confirms drawing occurred, beyond the selected-provider flag.
- `calculator-open-24.png` shows the qualification Calculator control. `calculator-addition-tt24-{immediate,early,mid,late,after-timeout}.png` capture the real `2 + 3 =` action and visible result `5`. `calculator-long-toast-{immediate,early,mid,late,after-timeout}.png` capture the qualification-only long request at multiple points. None shows a notification toast.
- `messagebox-saved-truetype-24.png` captures the actual production Notepad “Saved” MessageBox while TrueType 24 px was active. It displays the `Saved` title and the body prefix `Saved:`. `messagebox-dismissed.png` and `notepad-closed-after-messagebox.png` show dismissal and subsequent operation.
- `guest-serial.log` and `qmp-interactions.log` preserve provider, input, heartbeat, and interaction records. At the last heartbeat, dropped key and mouse input counts were zero, allocator invalid frees were zero, and allocator corruption reports were zero.

## Production MessageBox path and limits

The active guest path was a real production caller, so no separate MessageBox test hook was necessary:

`Notepad Save As → Notepad.SaveTo(path) → ShowInformation("Saved", "Saved: " + path) → ApplicationDialogService.Begin → CSharpApplicationDialogService.CreateWindow → guideXOS.GUI.MessageBox.OnDraw`

This reached the production MessageBox renderer and showed its title and body prefix using TrueType at 24 px. Clicking the titlebar close control dismissed it, and Notepad/the desktop continued to respond afterward. Bitmap MessageBox rendering was not exercised in the guest; it remains covered by the hosted regression baseline only.

The text was not sufficient to qualify multiline wrapping or full message text. The long Save As filename used while trying to create a wrapping case overflowed the Save As field and did not produce a visible saved path; the screenshot shows `Notepad -` and `Saved:` only. Therefore full body measurement, wrapping, and clipping are **not guest-verified**. The large stray white area behind Notepad in that capture is also not evidence of correct dialog compositing.

The information request declares an `Acknowledge` response, but the current service creates the MessageBox without a content-button row. The observed dialog offered titlebar chrome, including close, rather than a rendered OK/Acknowledge button. MessageBox OnDraw uses the selected shared font and wrapped layout in source, with hosted coverage in the accepted 634 checks; the guest screenshot did not exercise the wrapped case. Window ordering places the dialog at the top, but WindowManager does not enforce strict global modal input. Dismissal and return to normal operation passed; modal-focus behavior, button geometry, and content-button labels were not verified. The missing acknowledgement button and lack of strict modal input are general dialog/service behavior, not evidence of a TrueType defect.

The `System.Windows.Forms.MessageBox.Show` calls in `guideXOS\DefaultApps\VirtualDiskManager.cs` and `AutoMountConfig.cs` belong to legacy classes not present in the active UEFI app catalog. The modern Notepad service path supplied a legitimate production caller.

## Production notification path and result

The ordinary action was Calculator `2 + 3 =`. It executes the Calculator notification call for the arithmetic action through `ApplicationNotificationService.Publish`; the notification backend calls `NotificationManager.AddForApplication`. The qualification-only QA button uses that same service and manager route with a long, explicit 24 px qualification message. In the active UEFI frame path, `NotificationManager.Update()` runs after taskbar drawing. Its production code refreshes bounds from the selected `SharedTextFont`, starts the existing animation, draws the toast, and removes it after its existing timer interval.

Neither the ordinary action nor the long QA request produced a visible toast in any retained capture, including immediate, early, mid, late, and after-timeout captures. A successful publish/service return was not instrumented in the guest serial trace, and the toast never became visible for visual measurement. Therefore the guest run does **not** verify notification provider propagation, title/body text, wrapping, bounds, animation, compositing, timed dismissal, or stale-glyph behavior after a provider switch. The earlier FONTS8R1 Calculator and Visual Effects actions also had no visible toast. This is an observable notification runtime/UI gap whose precise cause was not isolated in this bounded run; it must not be described as a font pass or as a proven font renderer defect.

## Installed-system persistence

Persistence remains **open**, separate from the rendering result. The available candidate is LiveMode, whose Display Options identifies font selections as session-only and has no usable Save Settings action. The repository and FONTS8/R1/R2 artifact areas contain no disposable writable UEFI-installed disk image. The previously documented HDInstaller flow installs an MBR/GRUB layout and does not provide an established safe UEFI-installed test environment. The missing prerequisite is therefore a disposable writable UEFI-installed system with the existing persistent configuration path available. The TrueType 18 px save, normal reboot, and restore check was not attempted. No storage format or installation workflow was added, and host disks were not touched.

## Integration review and work classification

At review, local `origin/main` was `a239589403d277adf8d089d714dbfc4e450e0c76`, an ancestor of `FONT_SUPPORT`; the branch was 18 commits ahead. No mainline operation was performed. The branch's typography changes depend on the shared font compile includes in `Kernel/Kernel.projitems`, the `guideXOS` application project, `build.ps1`, and Phase26/Phase31–35 build, stage, and verification scripts. Keep those build/package paths with the renderer changes and retain the accepted 41/41 managed artifact checks.

Current `origin/APP_MODEL` and `origin/MODERN_INPUT` tips are moving branches. Compared from their common ancestor with `FONT_SUPPORT`, APP_MODEL shares the path `Kernel/Kernel.projitems`; MODERN_INPUT shares `Kernel/Kernel.projitems`, `guideXOS/Kernel/Misc/UefiBootInfo.cs`, `Kernel/Misc/EntryPoint.cs`, `Kernel/Misc/PageTable.cs`, and `guideXOSBootLoader/paging.h`. These are path overlaps, not a tested integration result. In particular, preserve all project includes in `Kernel/Kernel.projitems` and reconcile the UEFI entry-point, paging, and boot-info changes against the then-current branch tips during integration.

| Category | Finding |
|---|---|
| Font implementation defects | No confirmed TrueType rasterizer or font-measurement defect from this guest run. Actual TrueType drawing at 24 px and the hosted MessageBox/notification provider suites are evidenced. Guest MessageBox wrap and notification rendering remain unqualified. |
| Guest coverage gaps | Long MessageBox body wrapping, content-button geometry, strict modal focus, and every notification visual/lifecycle check remain incomplete. Both real Calculator and qualification notification actions yielded no visible toast; investigate the runtime path before treating that gate as passed. |
| Installed-system dependencies | A disposable writable UEFI-installed guest and accessible existing Save Settings path are missing; persistence remains open. |
| General OS improvements | Notification visibility/root cause; information-dialog acknowledgement button and strict modal input behavior; and the Save As long-filename overflow observed while preparing a wrapping message. These are separate OS/UI follow-ups unless investigation ties one to the font renderer. |

**Recommendation: ready with documented qualification exceptions for the font implementation, but Outcome A is not met.** The branch retains the accepted hosted and build baseline and has no confirmed font defect from R2. The notification display gap and MessageBox wrap/button/modal limits must remain explicit at integration review; acceptance of those exceptions is a release decision, not a result established by this guest. Installed persistence is a separate open gate. Recheck the moving integration branches and shared build manifests at the time of integration.
