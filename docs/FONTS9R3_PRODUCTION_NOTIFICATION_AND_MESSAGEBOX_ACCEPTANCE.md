# FONTS9R3 Production Notification and MessageBox Acceptance

**Outcome: FONTS9R3_ACCEPTED**  
**Qualification date:** 2026-12-10 Pacific (guest logs are dated 2026-12-11 UTC)  
**Branch:** `FONT_SUPPORT`  
**Source revision used for the ordinary production candidate:** `90492f1084b7cc923a14281d685785150e83b80c`

Gates N, G, M and I passed with the evidence and scope limits below. Gate P remains unverified. This result qualifies the FONTS9R3 work for a separate integration-candidate review; it does not perform or authorize mainline integration.

## 1. Repository state and provenance

The checkout was `D:\dev\guideXOSUEFI_FONT_SUPPORT`, on `FONT_SUPPORT`. The expected starting revision and fetched `origin/FONT_SUPPORT` were both `9eb7f6fdbb7dd911e04b09596d08e6f7df3965ca`. The source work was committed locally in these three commits:

| Commit | Change |
| --- | --- |
| `a5d1a249146a65dfeba0ec427bcae03b8701519f` | Fix service MessageBox modal behavior |
| `6b24e297ec3696e8ee093439e5c2051e147dbf00` | Use target ConsoleKey names in dialogs |
| `90492f1084b7cc923a14281d685785150e83b80c` | Preserve selected file dialog paths |

At qualification time, `FONT_SUPPORT` was three commits ahead of `origin/FONT_SUPPORT`. The untracked `Tests/UefiDesktopInteractionTests/bin/` and `obj/` directories were present before this work and were preserved. No branch synchronization, push, merge, rebase, or cleanup was performed.

The detached historical worktrees were retained: `D:\dev\FONTS9R1_BUILD`, `D:\dev\FONTS9R2_BUILD`, `C:\Users\guideX\.codex\worktrees\fonts9r3\guideXOS-UEFI`, and `C:\Users\guideX\.codex\worktrees\fonts9r3-final\guideXOS-UEFI`. New build, test, and guest evidence is isolated under `D:\dev\FONTS9R3_ARTIFACTS`.

## 2. Gate results

| Gate | Result | Evidence summary |
| --- | --- | --- |
| N — Notification | **PASS** | Real Calculator actions produced readable Bitmap and TrueType 24 px notifications in the ordinary production candidate; both animated onscreen and expired. |
| G — Glyph correctness | **PASS** | The expected trailing `3` is UTF-16 code unit `0x0033`; diagnostic draw and scanout samples agree, and settled Bitmap/TrueType screenshots show the full text. The earlier appearance was a slide-in capture, not a malformed glyph. |
| M — MessageBox | **PASS** | Hosted layout, overflow, keyboard paging and acknowledgement checks pass. Bitmap and TrueType 24 px guest tests show the full body and OK button; attempts to activate Taskbar or Notepad behind the modal leave it open, and OK restores Notepad. |
| I — IRQ0 safety | **PASS, bounded** | The existing R2 dispatch correction was reviewed and exercised in the APIC-mode QAC image. Timer cadence and GUI animation remained healthy. PIC mode and physical NIC/audio devices were not runtime-tested. |
| P — Persistence | **UNVERIFIED** | No suitable writable installed-system guest was available. No installation machinery was added. |

## 3. TrueType trailing-glyph finding

The production Calculator notification text is `Calculator: Add 5 to 3`. The diagnostic build recorded UTF-16 length `22` and final code unit `51` (`0x0033`, ASCII `3`) at notification draw time. The text draw succeeded. A scanout sample matched the draw sample, and the diagnostic lifecycle record showed a visible interval followed by expiration.

The diagnostic screenshots and the ordinary production Bitmap and TrueType 24 px screenshots show the final `3` intact. The apparently malformed edge in the FONTS9R2 observation was captured while the toast was moving in from the right edge. The diagnostic build's bounded trace distinguished the expected character from the partial onscreen area during that animation. No glyph mapping, rasterizer, cache, alpha-compositing, or golden-hash change was needed.

Diagnostic trace and image evidence:

- `D:\dev\FONTS9R3_ARTIFACTS\guest\diagnostic\serial.log`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\diagnostic\calculator-toast-visible.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\diagnostic\calculator-toast-entering.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\diagnostic\calculator-toast-late.png`

## 4. MessageBox findings and fixes

### Layout and overflow

The clipping issue was separate from TrueType glyph rendering. The service MessageBox now measures wrapped text through the selected shared text provider, bounds its window to the screen work area, clips body text to the available body rectangle, and reserves a footer for its acknowledgement button. Long service messages remain readable through scroll paging; PageUp, PageDown, Up, Down, Home and End are handled by the modal.

Hosted coverage draws long messages through Bitmap and TrueType providers, checks for invalid drawing outside the dialog, verifies bounded service-dialog geometry and the visible acknowledgement button, pages body text, and tests keyboard navigation. The 256-character hosted service message uses the TrueType 24 px provider.

### Ownership, input and restoration

Service MessageBoxes now capture the prior visible foreground window, remain above ordinary activation and newly registered windows, receive the modal pointer scope, and prevent Taskbar and context-menu input from bypassing the request. The OK acknowledgement completes once and restores the prior foreground window. Hosted checks verify z-order, one-shot completion and foreground restoration.

The authentic production guest exercised both Bitmap and TrueType 24 px Notepad Save confirmations. The title and complete body were visible in both cases. Clicking the Notepad Taskbar entry or the underlying Notepad client area left the modal in place. Clicking OK dismissed it and returned Notepad to the foreground.

The live guest redraws by clearing the framebuffer and then drawing the desktop, windows and Taskbar. A few QMP screendumps taken close to injected clicks captured an intermediate cleared frame. Follow-up captures show the expected stable window state; the recorded QMP input counts remained balanced. These intermediate frames are retained as evidence of capture timing, not treated as application state.

Guest evidence:

- Bitmap MessageBox: `D:\dev\FONTS9R3_ARTIFACTS\guest\production-bitmap-messagebox\notepad-messagebox-bitmap.png`
- Bitmap modality and restoration: `D:\dev\FONTS9R3_ARTIFACTS\guest\production-bitmap-messagebox\messagebox-after-taskbar-attempt.png`, `D:\dev\FONTS9R3_ARTIFACTS\guest\production-bitmap-messagebox\after-underlying-click-next-frame.png`, and `D:\dev\FONTS9R3_ARTIFACTS\guest\production-bitmap-messagebox\after-ack-settled.png`
- TrueType 24 px MessageBox: `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\notepad-messagebox-truetype24.png`
- TrueType modality and restoration: `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\messagebox-after-taskbar-attempt.png`, `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\modal-after-background-click-plus3s-repeat.png`, and `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\after-ack-plus10s.png`
- QMP action logs: `D:\dev\FONTS9R3_ARTIFACTS\guest\production-bitmap-messagebox\qmp-actions.log` and `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\qmp-actions.log`

### Save confirmation path ownership

The first production Save As run showed title `Notepad -` and body `Saved:`. The file-dialog completion callback passed a path string whose storage was disposed before Notepad polled the completed result. `ApplicationFileDialogResult` retained that borrowed string, so the filename was lost. `ApplicationFileDialogServices.cs` now validates the bound and copies the path into owned storage before retaining it. The focused hosted ownership checks pass, and both final Bitmap and TrueType guest confirmations show `Notepad - notes.txt` and `Saved: notes.txt`.

## 5. IRQ0 safety review

The IRQ0 dispatch correction is the FONTS9R2 commit `9673628d8a0cabace992d26fbf19eb9ec0a24ebc`; FONTS9R3 did not alter it. `IDT.intr_handler` takes the dedicated vector `0x20` branch, calls `Interrupts.HandleTimerInterrupt()` once, acknowledges through `Interrupts.EndOfInterrupt()` once, schedules, restores interrupt context and returns before generic vector dispatch. `HandleTimerInterrupt()` advances `Timer` and invokes registered `0x20` handlers in registration order. The generic path for other vectors remains one handler dispatch followed by one EOI. APIC and PIC EOI ownership remains behind the existing `UseAPIC` conditional. The native IDT gates are interrupt gates (`0x8E`), so the normal same-CPU IRQ path does not re-enter while the handler runs.

The hosted timer dispatch check verifies one tick, one registered timer callback, no keyboard callback, and handler dispatch before EOI. The QAC production build defines `UseAPIC`; its heartbeat advanced from frame 60/timer 1094 through frame 1800/timer 31095 while the UI, notification animation and expiration ran. Invalid allocator free counters remained zero. The PIC code path was reviewed statically but not run in this APIC-mode guest.

The call-site scan found the expected animation timer registration and legacy NIC/audio handlers that also register on vector `0x20`; the Intel NIC source labels its device IRQ as unavailable. Those callbacks therefore run at timer cadence when their drivers are initialized. The QAC q35 guest did not initialize or qualify physical NIC/audio hardware. No regression was observed in the exercised configuration; device-specific behavior remains a follow-up check if those drivers are enabled on target hardware.

## 6. Hosted regression results

The final post-path-fix hosted log reports:

- FONTS1: 312 checks, 0 failures
- FONTS2: 89 checks, 0 failures
- FONTS3 shell text: 113 checks, 0 failures
- FONTS4 layout and UI: 104 checks, 0 failures
- Font preference configuration: 9 checks, 0 failures
- FONTS6 provider production checks: 17 checks, 0 failures
- Normal notification pipeline: 13 checks, 0 failures
- FONTS9R3 file-dialog path ownership: 2 checks, 0 failures

That is 659 checks across the post-path-fix TrueType/runtime foundation run. The separate diagnostic notification run reports 21 notification checks and 0 failures, with 665 total checks in that run. The UEFI desktop interaction suite reports 42 passing assertions; it used `.NET 10` runtime roll-forward because the native `.NET 8` runtime was unavailable. Those desktop assertions ran before the final file-path ownership-only fix. The path fix has its own post-change hosted regression.

The FONTS1 pixel hash remains `0xEC1A69C86C9C5CC6`. No golden pixel hash was changed.

Logs:

- `D:\dev\FONTS9R3_ARTIFACTS\tests\post-path-fix\run.log`
- `D:\dev\FONTS9R3_ARTIFACTS\tests\font-r3-finaldiag\run.log`
- `D:\dev\FONTS9R3_ARTIFACTS\tests\desktop-r3-final\run.log`

## 7. Authentic build and candidate provenance

Both candidates used the pinned .NET SDK `10.0.401` and recovered legitimate runtime-pack inputs. The ordinary production build was made from source revision `90492f1084b7cc923a14281d685785150e83b80c`; `fontGuestQualification` is `false`, and the qualification-only notification trigger was excluded. The managed artifact audit reports 41 managed artifacts and 41/41 agreement across descriptors, staging, ramdisk staging and compiled allowlist. ESP kernel and ramdisk copies match the archived artifacts.

| Candidate | Source | Qualification trigger | Kernel SHA-256 | Role |
| --- | --- | --- | --- | --- |
| `build/production-final/candidate` | `90492f1084b7cc923a14281d685785150e83b80c` | disabled | `A4CE5772BF87E06766F940381F8FD7132C32C2283084458A01FAB5FD37A5520B` | Ordinary production guest qualification |
| `build/diagnostic/candidate` | `6b24e297ec3696e8ee093439e5c2051e147dbf00` | enabled | `F0CDE284E75B25D7559A100DF9A4956485733CFB828953EF02691E3F1481DC1E` | Bounded glyph and notification diagnosis |

The production kernel is 4,771,840 bytes, SHA-256 `A4CE5772BF87E06766F940381F8FD7132C32C2283084458A01FAB5FD37A5520B`. The ramdisk is 57,053,414 bytes, SHA-256 `ACF1F608DDF9BBED3C852B22C9B13C8E62194330549868DB8E1A0646D7001231`. `ESP/EFI/BOOT/BOOTX64.EFI` is 49,664 bytes, SHA-256 `AF3324D1DBD28F03BA672EE13076D6396C59A9CDD59E760EE7F08E554F7B568E`. The firmware input hashes are recorded in each guest directory's `firmware-inputs.txt`.

The first final-source build attempt stopped at ESP assembly because a bootloader input was absent; its partial kernel and ramdisk were preserved under `build/production-final/attempt1-partial`. The accepted FONTS9R2 QAC bootloader was reused for the retry, and the complete production candidate was archived. Build warnings included unused-field, `CA2014` stackalloc and linker base-address diagnostics; the build completed successfully.

Build evidence:

- `D:\dev\FONTS9R3_ARTIFACTS\build\production-final\build-retry1.log`
- `D:\dev\FONTS9R3_ARTIFACTS\build\production-final\candidate\manifest.json`
- `D:\dev\FONTS9R3_ARTIFACTS\build\diagnostic\candidate\manifest.json`

## 8. Ordinary production guest results

The ordinary production candidate was launched only through QAC's `guideXOSServer` acceptance mode, using QMP input and QMP screendumps. The QEMU machine was `pc-q35-8.2`, with 1024 MiB and the archived candidate ESP. No standalone QEMU process was used.

### Bitmap notification

The production guest reported Bitmap as the active default provider. The actual Calculator UI accepted `5`, `+`, `3`, `=` and generated `Calculator: Add 5 to 3`. Screenshots show the toast visible, still present later in its lifetime, and expired after its timeout.

- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\calculator-bitmap-toast.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\calculator-bitmap-toast-late.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\calculator-bitmap-toast-expired.png`

### TrueType 24 px notification

Display Options switched the running production desktop to TrueType 24 px. The guest serial log confirms the TrueType provider was initialized and used. The same Calculator action displayed the expected full text, including the final `3`, progressed onscreen, and expired.

- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\display-options-truetype24.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\calculator-truetype24-toast.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\calculator-truetype24-toast-late.png`
- `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\calculator-truetype24-toast-expired.png`

Production serial evidence is in `D:\dev\FONTS9R3_ARTIFACTS\guest\production-final\serial.log`. The production candidate contains no `FONT_GUEST_QUALIFICATION` trace; that trace belongs only to the separate diagnostic candidate.

## 9. QAC release and final process census

The final TrueType/notification guest reservation `1bf4ebdba7b9469f94fb2f5e853c94f6` exited 0 and released at `2026-12-11T06:01:34Z`. The focused Bitmap MessageBox reservation `2b8ea8fab6c5418a9dfd065963a07280` exited 0 and released at `2026-12-11T06:13:22Z`. One preliminary Bitmap follow-up launch used a malformed firmware-drive argument, exited before guest qualification, and was automatically released; the corrected run above used the same production candidate.

Final QAC census: 0 QEMU processes, 0 foreign processes, 0 reservations, 0 managed sessions, 0 queued sessions and 0 blocked sessions. The host process census also found no `qemu-system-x86_64.exe` process. Full output is in `D:\dev\FONTS9R3_ARTIFACTS\guest\qac-final-census.txt`.

## 10. Remaining exception and recommendation

Gate P remains unverified because these runs did not use an installed system with a suitable writable persistent settings store. Notification, glyph, MessageBox and IRQ0 gates passed within the stated QAC/APIC scope.

Recommendation: conduct a separate integration-candidate review of the local `FONT_SUPPORT` commits and this report. Keep that review separate from protected UEFI mainline integration. No changes have been pushed or merged.
