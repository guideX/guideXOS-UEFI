# FONT_INTEGRATION2 Candidate Qualification

**Outcome:** `INTEGRATION_CANDIDATE_PARTIAL`

**Qualification date:** 2026-12-11 (Pacific)

The isolated source integration and hosted regressions pass. The authentic production pipeline stops at the mainline Phase19 stock-import audit, so there is no integrated kernel/ESP to boot. The QAC guest gate was not started.

## 1. Source revisions and merge base

| Ref | Full revision |
|---|---|
| Mainline `main` | `4b899bf080ac64e8698459524c79aef53e5a293c` |
| Accepted `FONT_SUPPORT` | `451740b729a9a97398a34e482e260699680b1e37` |
| Merge base | `a239589403d277adf8d089d714dbfc4e450e0c76` |
| Candidate merge | `c990f34b98ddc74c5f21e2154b840788b262d787` |

The two source tips were verified against GitHub before construction. The divergence is 4 mainline-only and 31 FONT_SUPPORT-only commits. Candidate `c990f34` has mainline as its first parent and FONT_SUPPORT as its second parent, preserving both histories. It is on local branch `FONT_INTEGRATION` in the independent clone `D:\dev\guideXOSUEFI_FONT_INTEGRATION`.

The source `FONT_SUPPORT` worktree and protected mainline were not changed. Their pre-existing untracked test outputs and readiness report remain in place. The untracked readiness review was copied unchanged into this candidate as `docs/FONT_INTEGRATION1_READINESS_REVIEW.md`.

## 2. Integration strategy

An independent no-hardlinks clone was created only after confirming the destination did not exist. The candidate branch starts at the verified mainline SHA; a normal two-parent merge incorporates the accepted font tip. The three-way merge preview identified 12 common changed paths and 9 content conflicts. Conflicts were resolved at the shared build and proof contracts, not by replacing whole files from one branch.

## 3. Conflict resolutions

| Path | Resolution |
|---|---|
| `Kernel/Kernel.projitems` | Clean union keeps mainline `FramebufferSurface.cs` and all three shared font files. |
| `Tools/Phase26/build_phase26_managed_proof.ps1` | Retains mainline's GUIDEXOS P/Invoke/module adaptation and map/RVA-based PE marker validation. Uses the font-side newline-aware, unique-match transforms for `GetLastPInvokeError` and `SetLastPInvokeError`. |
| Phase31/32/33 image staging | Uses the current `obj\Release\net9.0\...\link.rsp` path first, with the font-side `obj\x64\Release\...` fallback and explicit missing-file error. |
| Phase34/35 managed proof builders | Selects and archives the response file discovered through the same two-layout check; preserves the current mainline artifact/map staging. |
| `Tools/Phase35/verify_phase35.py` | Keeps the newer mainline verifier: requires the `syscall5` helper, checks the persistent-read helper when required, rejects it in no-read mode, and checks address ranges and host imports. |
| `build.ps1` | Keeps mainline Phase19/20/22/23 and Phase26+ build flow, pinned runtime-source checks, `SkipISO`, and artifact identity generation. Adds the font-side `SkipManagedProofs` option and opt-in `FontGuestQualification` publish property. |
| `guideXOS/guideXOS.csproj` | Keeps mainline's unconditional generated native-stub item for clean builds and the font-side conditional qualification define. |

The other two overlapping paths, Phase34 and Phase35 staging, merged cleanly. The source changes outside these overlaps preserve the font runtime/UI and the newer GOP handoff, framebuffer surface, and bounds/pitch/pixel-format behavior.

## 4. Build-script and project reconciliation

The candidate pins SDK selection with `global.json` at `10.0.401` (`rollForward: disable`). The selected `C:\Users\guideX\.dotnet\dotnet.exe` has a valid Microsoft Authenticode signature. The production property query returned `Kernel;NETWORK;X64;UseAPIC;DEBUG` and did not contain `FONT_GUEST_QUALIFICATION`; the production build was invoked without the qualification switch.

The normal `build.ps1` invocation retained the mainline runtime-pack and managed-identity pipeline. It did not request `SkipManagedProofs`, did not create production stubs, and did not reach final ramdisk or EFI packaging. The tracked Roboto and bitmap font assets exist in both ramdisk source trees and have matching SHA-256 for `Roboto-Regular.ttf` (`DBD285B518E398832F6F4A736109C355CE25A49546BFCE41BAB256C9EF7E56EB`).

## 5. Runtime, typography, and IRQ0 findings

The hosted font suite passed parser/rasterizer, cache/fallback, preference, shell text, provider selection, notification, MessageBox/layout, and Save As ownership checks. The bitmap provider remains the missing-settings default. `DisplayOptions` exposes six sizes: 12, 14, 16, 18, 20, and 24 px. The lower-level parser and its valid-size matrix also accept 32 px; it is not an extra UI menu choice.

For IRQ0, mainline has no changes to `IDT.cs`, `Interrupts.cs`, or EOI ownership since the merge base. The font change's dedicated timer path calls `HandleTimerInterrupt` (one `Timer.OnInterrupt`, then callbacks registered for vector `0x20`), sends one EOI through the APIC/PIC abstraction, and only then calls the scheduler. Non-timer vectors retain generic dispatch followed by one EOI. The hosted timer check is included in the notification pipeline suite and passed. APIC guest cadence evidence in the historical FONT_SUPPORT reports is not evidence for this candidate binary; PIC and device callback behavior remain unqualified here.

## 6. Framebuffer compatibility

The combined source retains the current mainline framebuffer/GOP contract. `FramebufferContractRegression` passed all 872 assertions, including format, stride, clipping, bounds, and canary coverage. The hosted font, text-layout, and notification suites also passed. These results do not qualify combined UEFI scanout, alpha blending/compositing, notification presentation, window redraw ordering, or font switching on a booted integrated image; the production kernel build did not reach that point.

## 7. Hosted regression results

| Suite | Result |
|---|---|
| `TrueTypeRuntimeFoundation` normal | 659 checks, 0 failures: FONTS1 312; FONTS2 89; shell text 113; normal notification pipeline 13; layout/UI 104; font preferences 9; production providers 17; Save As ownership 2. |
| `TrueTypeRuntimeFoundation` with `FontNotificationDiagnostics=true` | 667 checks, 0 failures; diagnostic notification subset 21. The historical 665-check run predates the two Save As ownership checks, so the current +2 is accounted for without changing expected results. |
| TrueType pixel hash | `0xEC1A69C86C9C5CC6` in both runs; unchanged. |
| `UefiDesktopInteractionTests` | 42 assertions passed. |
| `FramebufferContractRegression` | 872 assertions passed. |
| `PciMmioResourceRegression` | 29 checks passed. |
| `NotificationBootResetRegression.ps1` | Passed. |
| `TaskManagerMemoryDetailsRegression.ps1` | Passed under PowerShell 7. Windows PowerShell's first invocation rejected the script's `[ulong]` cast. |

The tests used SDK 10.0.401. This user-level installation has .NET 10.0.12 but not .NET 8 or 9 runtimes, so net8/net9 hosted executables used `DOTNET_ROLL_FORWARD=Major` to run on .NET 10. Test logs and generated `bin/obj` outputs are preserved under `out\integration2\hosted`; none of the source worktree's pre-existing test outputs were touched.

## 8. Authentic build and artifact audit

`build.ps1` successfully built the UEFI bootloader and began the normal managed-proof workflow. The pinned Phase19 PAL contract object/archive were produced. The build then stopped in `Tools/Phase19/phase19_runtime_audit.py`:

- Expected stock managed-image imports: **131 across 11 DLLs**.
- Generated manifest: **132 across the same 11 DLLs**; it includes `KERNEL32.dll!InitializeSListHead`.
- The Phase19 audit source and lock are unchanged from mainline. No reviewed expected import-symbol list is available here to establish the delta, so the expected count was not edited and the gate was not bypassed.
- NuGet also reported `NU1903` for the locked `Microsoft.DotNet.ILCompiler` 9.0.0 package. No dependency version was changed.

Partial candidate build artifacts are kept in this clone, separate from historical FONT_SUPPORT evidence:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `guideXOSBootLoader/x64/Release/guideXOSBootLoader.exe` | 50,688 | `CF0674224B5C7B240151917BBD7CE4E6E3933EBBC0B7BF3C4EAF724A281006C5` |
| `bin/UserManagedProof/guideXOS.UserManagedProof.exe` | 886,272 | `3CFA94E281117AB9BA68D1EF023CD71C70BF29106D2DB3E6876143225FC57680` |
| `bin/UserManagedProof/managed-image-manifest.json` | 10,587 | `642FD4850C23D0A090C294FC51D78B2341DE47BA215C7D377F36AEC30126A2D3` |
| `bin/UserManagedProof/managed-loader-probe.json` | 1,931 | `06B03E4F31722C771DB3AEF31518EDDEBF29EEC438CE658117D8373ECF11760B` |
| Phase19 PAL contract object | 3,961 | `F8997C485BFB2FA20DCFBFED661FF8044E55E23CAD24F81A885614C0EB4D02D4` |
| Phase19 PAL contract archive | 5,726 | `00A36D68078188352D80AF2A59F8180C50F0931B91B52907D5AF3F554578EF2E` |

The full Phase20/22/23 runtime workflow, kernel, ramdisk rebuild, managed identity agreement, ESP packaging, and final artifact provenance were not reached. No integrated `kernel.elf` or `ESP/EFI/BOOT/BOOTX64.EFI` was produced by this run. An ignored `ramdisk.img` was present before the build invocation and is byte-identical to the source worktree's older image (`F7EFBFF3BC4B845303419DDF523EBC27DBFD01D9174EBEEF5F8A7009E8D780A8`); it is excluded from candidate build claims.

Build log: `out\integration2\build\production-build.log`.

## 9. QAC guest qualification

Not run. The mission gates QAC admission on successful hosted and authentic-build gates; the Phase19 audit stopped the build. No QAC reservation, QEMU launch, screenshot, serial capture, or guest result is claimed. Historical FONT_SUPPORT guest acceptance does not qualify this merged source.

## 10. Installed-system persistence

Installed-system font preference persistence remains open and unverified. No writable installed-system guest or installation infrastructure was created.

## 11. Recommendation

Keep this local candidate at `INTEGRATION_CANDIDATE_PARTIAL`. Do not integrate it into protected mainline or publish it. First resolve the Phase19 stock-import manifest mismatch without weakening its gate, then rerun the full authentic runtime-pack, managed-identity, kernel/ramdisk/ESP build and qualify that exact artifact through QAC. Reassess installed-system persistence separately.
