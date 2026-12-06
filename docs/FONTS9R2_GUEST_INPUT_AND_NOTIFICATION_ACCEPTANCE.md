# FONTS9R2 Guest Input and Notification Acceptance

**Outcome:** `NOTIFICATION_DIAGNOSED`

**Repository:** `D:\dev\guideXOSUEFI_FONT_SUPPORT`

**Branch:** `FONT_SUPPORT`

**Starting HEAD:** `f7e436ccd74ece7f7a6380f25e2e3edcffa42147`

**IRQ0 repair commit:** `9673628d8a0cabace992d26fbf19eb9ec0a24ebc`

## 1. Repository and environment preflight

The requested starting HEAD and `FONT_SUPPORT` branch matched. Git integrity checks completed; two pre-existing dangling blobs (`79496d9b4998d8dfdfd257329eb651d6193792ed` and `dc9595c74a816953bbd2f7beb047295e1b5f71c2`) were left untouched. The three pre-existing local commits, untracked `Tests/UefiDesktopInteractionTests/bin/` and `obj/`, ignored font-test outputs, and all existing build and guest evidence were preserved. No reset, clean, rebase, merge, or push was performed.

The detached build worktree `D:\dev\FONTS9R1_BUILD` remains at `ec364c0f485c2d5eea6dd2fa71379b48c9d1a985` with its prior tracked build-stage modifications and ignored outputs intact. The exact privately installed .NET SDK `10.0.401` was available at `C:\Users\guideX\AppData\Local\Temp\FONTS9R1-SDK-10.0.401`. Authentic QEMU and QAC binaries were also available. A separate detached worktree, `D:\dev\FONTS9R2_BUILD`, was used for qualification; the main worktree was not used to stage build artifacts.

The three earlier unpushed commits remain in history. This phase adds the IRQ0 repair and this report as two further local commits; nothing was pushed or merged.

## 2. Input failure and reproducible procedure

### Finding

The guest is configured with the QEMU `pc-q35-8.2` machine and its emulated i8042 PS/2 keyboard and relative mouse. The guest device tree showed those PS/2 devices and no USB tablet or other absolute pointing device. The display screenshots are 1280 x 800. Host pointer capture only controls how the host desktop routes its physical pointer; it does not establish whether an injected event reached or was handled by the guest.

QMP `input-send-event` worked through the QAC-owned QEMU process. Relative pointer events, button press/release, and Q-code key press/release were accepted. The repeatable pointer reset/move/click sequence used by the saved `qmp-control.ps1` was:

1. Confirm the QAC reservation is live and exclusive; obtain the QMP loopback port from that managed QEMU's command line.
2. Establish the display as 1280 x 800 with a QMP screendump and use the screenshot coordinates below.
3. Reset the relative pointer by sending 32 paired x/y events of -100 with 3 ms spacing; wait 30 ms.
4. Move each positive axis toward the target in increments no larger than 100, with 2 ms spacing; wait 120 ms.
5. Send left-button down for 1,000 ms, send left-button up, then wait 450 ms.
6. Capture another screenshot and check the serial log for guest mouse IRQ/move/down/up and `INPUT_GUI_MOUSE_ROUTED` evidence. Check that dropped input remains zero.
7. Repeat on an independent control and confirm the changed desktop state in a second screenshot.

Useful 1280 x 800 desktop coordinates from the captured UI were Start `(30,780)`, All Programs `(100–103,693)`, Calculator `(110,78)`, context-menu invocation `(700,400)`, and Display Options `(800,406)`. These are guest-screen coordinates, not host-window coordinates. Settings controls used for the provider comparison were Fonts `(1160,235)`, TrueType `(1196,276)`, 24 px `(888,378)`, and close `(1258,180)`. Coordinate confirmation was made against screenshots and guest serial pointer positions.

The procedure was repeated for Calculator, Settings/provider selection, and Notepad controls. Real calculator buttons entered and evaluated `2 + 3`; the production Calculator notification action then produced a toast. In Notepad, real Save and Save As controls led to a production MessageBox. Keyboard input used QMP key events and was confirmed in the Save As field and serial input counters. The old QAC/FONTS6R1/FONTS7R1 interaction notes and scripts were inspected; the QMP relative-event and paired-button method follows their successful guest-input pattern. QMP acknowledgement alone was never treated as guest-delivery evidence.

The saved procedure and interaction logs are under `D:\dev\FONTS9R2_BUILD\out\fons9r2-guest-patched\` (`qmp-control.ps1`, `qmp-interactions.log`, `qemu-command.json`, serial logs, and screenshots). The first unpatched input-recovery run is under `D:\dev\FONTS9R1_BUILD\out\fons9r2-guest\`.

## 3. QAC authorization and cleanup

Both guest launches used the QAC-managed `guideXOSServer` acceptance lane. No standalone QEMU instance was launched, and QAC itself was not modified. For the patched diagnostic run, reservation `743a501e285548e6ad50dde63c545993` was granted exclusively with one managed QEMU child (PID 25632), zero foreign processes, zero queued reservations, and a verified live owner before guest interaction. The earlier input-recovery run likewise used QAC reservation `d713d118d9d54dd598275599a4e00c65` and managed QEMU PID 24600.

Each guest was shut down through QMP `quit` and exited with code 0. QAC briefly reported a degraded census during shutdown while the managed process was exiting. The final census after each run showed zero QEMU processes (zero foreign), zero reservations, zero sessions, and an empty queue. The patched reservation is recorded as `Released`, `degraded=false`; final process census files are empty. No foreign session was terminated.

## 4. Bitmap notification lifecycle and first failing stage

The source path identified the first failure: `Animator.Initialize()` registers `Animator.OnInterrupt` for IRQ0 (`0x20`), but the dedicated IRQ0 branch in `Kernel/Misc/IDT.cs` called `Timer.OnInterrupt()` and returned after EOI/scheduler work without going through generic registered-handler dispatch. Thus the notification entrance animation did not advance. The notification was published and queued, but remained at its initial right-edge position with x=1280, wholly outside the 1280-pixel framebuffer. It could not start the visible-lifetime timer, so it did not expire and could hold the queue head.

The minimum repair routes IRQ0 through `Interrupts.HandleTimerInterrupt()`, which advances the timer and dispatches the registered `0x20` handler before the existing EOI/scheduling path. The source change is in `Kernel/Misc/Interrupts.cs` and `Kernel/Misc/IDT.cs`. A hosted regression compiles the actual `Interrupts.cs`, checks timer increment and registered IRQ0 callback dispatch, and guards the IRQ0 branch in `IDT.cs` against bypassing the helper.

After the repair, a real Calculator notification was generated under Bitmap, using Calculator's production UI action rather than the gated diagnostic trigger. For notification instance **id=1**:

- UI action and publication succeeded; queue insertion was true at position 0, count 1.
- Bitmap was active, size 20, generation 1. Layout was 193 x 20, not truncated.
- The initial draw was at `(1280,60)` and offscreen. After IRQ0 animation dispatch, it was drawn at `(1247,60)` with visibility true.
- Framebuffer submission returned; the scanout sample changed and matched the draw hash.
- Visible lifetime began at tick 58653 with deadline 59653; expiry was recorded at tick 59663.
- Screenshot `bitmap-notification-04-early.png` shows the toast text `Calculator: Add 2 to 3`; `bitmap-notification-07-after-timeout.png` shows it gone after timeout.

This sequence identifies the pre-repair failure at animation/timer dispatch and confirms publication, queue activation, in-bounds drawing, framebuffer delivery, visible lifetime, and expiry after repair.

## 5. TrueType notification lifecycle

Without rebooting, TrueType 24 px was selected through the production Display Options / Fonts UI. Serial evidence shows TrueType provider activation and actual rasterization/cache activity at generations 2 and 3. The same Calculator action was used for notification **id=2**, after id=1 had expired.

- Publication succeeded and the queue received id=2 at position 0, count 1.
- TrueType size 24, generation 3; layout was 230 x 29 and `truncated=no`.
- Initial draw at `(1280,60)` was offscreen; animation advanced it to `(1242,60)` and the draw was marked visible.
- Framebuffer submission returned and the scanout sample changed and matched the draw hash.
- Visible lifetime began at tick 96818 with deadline 97818; expiry was recorded at tick 97838.
- Screenshots `truetype-notification-01` through `07-after-timeout.png` capture the interaction and timeout. The early toast is visible and the after-timeout frame has no toast.

The TrueType toast screenshot has a visual text anomaly: the final expected body glyph appears boxed/malformed in the zoom crop `D:\dev\FONTS9R2_TESTS\truetype-toast-zoom.png`. Serial layout says 230 x 29 and not truncated, so the notification lifecycle is healthy but this image does not establish perfect glyph fidelity. The evidence does not isolate whether this is a glyph-specific rasterization issue or a capture/rendering artifact. No font-rendering change was made.

TrueType was then returned to Bitmap through Settings without reboot. Serial reports requested/active/used Bitmap at generation 4; `patched-font-settings-bitmap-returned.png` and `patched-final-bitmap-desktop.png` capture the return state. The underlying notification lifecycle defect was provider-independent and fixed in IRQ0 dispatch.

## 6. Screenshot and serial correlation

The guest diagnostic IDs correlate the serial lifecycle to the screenshots: Bitmap id=1 and TrueType id=2. For each ID, serial records request generation, caller/service publication, queue position/count, provider and generation, layout, initial offscreen draw, visible draw, framebuffer submission, scanout match, visible interval, and expiry. QMP capture logs record the screenshot times around those events. The images and logs are in `D:\dev\FONTS9R2_BUILD\out\fons9r2-guest-patched\`.

The diagnostic formatter in this freestanding build mangles some field separators and enum values (for example `requestggenerated` and `System.Object`). IDs, numeric dimensions, queue state, coordinates, hashes, and tick values remain readable. No lifecycle conclusion above depends on those malformed names or enum strings.

## 7. MessageBox coverage

After notification diagnosis, the same authorized patched guest session was used to exercise the real Notepad Save/Save As path and its `ShowInformation("Saved", "Saved: " + path)` MessageBox. A long filename was typed into the actual Save As field. Screenshot `patched-notepad-messagebox-long-body.png` shows only the `Saved:` prefix; the remainder of the body is not visible. No content Acknowledge/OK control is present, only titlebar controls.

Clicking an underlying Save As control while the MessageBox was open brought Notepad forward and hid the box; the pending request then prevented reopening the save dialog. Minimizing Notepad revealed the box behind it. This is evidence that modal focus is not enforced and the message can be obscured without being dismissed. Escape returned to the desktop. A titlebar close click did not visibly dismiss the box, so successful close-button dismissal was not established. This remains partial coverage; the FONTS8R2 partial acceptance history is preserved and not replaced by this run.

## 8. Regression and build qualification

The exact private .NET SDK 10.0.401 was used for hosted checks and both diagnostic and production builds. Test outputs were written under `D:\dev\FONTS9R2_TESTS`, preserving the main checkout's existing `bin/` and `obj/` outputs.

- Historical hosted font checks: 634 passed in both normal and diagnostic runs.
- Notification checks: the FONTS9R1 baseline of 11 normal + 19 diagnostic checks (30 total) was retained; R2 runs passed 13 normal and 21 diagnostic checks, including the IRQ0 regression coverage.
- Pixel hash remained `0xEC1A69C86C9C5CC6`.
- Desktop interaction assertions: 42 passed. The desktop project targets .NET 8, while the available runtime was .NET 10; it was run with `DOTNET_ROLL_FORWARD=Major`. This is a runtime-roll-forward qualification, not a .NET 8 runtime qualification.
- Managed artifact agreement remained 41/41, including descriptor, build staging, ramdisk staging, and compiled allowlist agreement.
- Production Bitmap remains the default.

The diagnostic build used `build.ps1 -SkipBootloader -SkipManagedProofs -FontGuestQualification`; the ordinary production build used `build.ps1 -SkipBootloader -SkipManagedProofs`, without the compile-time diagnostic trigger. Both completed with 41/41 managed artifact agreement. The unchanged authenticated bootloader was reused from the preserved R1 build evidence with matching source/destination SHA-256 `AF3324D1DBD28F03BA672EE13076D6396C59A9CDD59E760EE7F08E554F7B568E`.

| Artifact | Diagnostic candidate | Ordinary production |
| --- | --- | --- |
| `kernel.elf` | 4,788,224 bytes; SHA-256 `727D55F56E777CAF53917F2B782C0077A2B647B3DE7E6E63C307E2070DC2B7E3` | 4,767,744 bytes; SHA-256 `2418396BF8FDE5BDCCB377FEE43B870CA6B3ECEBBF81453C6EF86590696D0CC6` |
| `ramdisk.img` | SHA-256 `ACF1F608DDF9BBED3C852B22C9B13C8E62194330549868DB8E1A0646D7001231` | SHA-256 `ACF1F608DDF9BBED3C852B22C9B13C8E1A0646D7001231` |
| `startup.nsh` | SHA-256 `C85192F8D943A29FF810EEAB440FE0B05EEFB642600710918C8505ABB37B6782` | SHA-256 `C85192F8D943A29FF810EEAB440FE0B05EEFB642600710918C8505ABB37B6782` |

Build logs are `D:\dev\FONTS9R2_BUILD\out\fons9r2-build.log` and `D:\dev\FONTS9R2_BUILD\out\fons9r2-production-build.log`. Existing authenticated outputs and provenance were reused where unchanged; the original R1 build worktree and its evidence were left intact.

## 9. Integration implications and next frontier

The immediate notification failure is localized and repaired: the IRQ0 special path must dispatch registered timer handlers so animation and other timer-driven callbacks progress. Hosted regression coverage protects this path, and QAC guest evidence confirms the real notification now reaches scanout and expires under both providers.

The TrueType trailing-glyph visual anomaly and MessageBox text/modal-focus issues remain separate follow-up findings. They were not broadened into font, compositor, or notification-framework rewrites. Production Bitmap default and accepted TrueType functionality were preserved. This phase does not begin mainline integration; the next frontier is review of the narrow IRQ0 fix plus separate, evidence-led follow-up for the TrueType glyph and MessageBox acceptance gaps.
