# FONT_SUPPORT Organization 1 Recovery Status

**Inspection date:** 2026-12-04  
**Outcome B — RECOVERED_WITH_GAPS.** The primary checkout, Git history, font source, archived qualification evidence, and most build tools are present. The checkout is safe to resume from, but generated production build inputs are absent, the FONTS5 artifact directory was not recovered, and the notification, full MessageBox, and installed-preference guest gates remain open.

## Repository and Git integrity

| Check | Result |
|---|---|
| Primary path | `D:\dev\guideXOSUEFI_FONT_SUPPORT` exists and is the Git top level. |
| Branch and HEAD | `FONT_SUPPORT`, `127d53987372594bb1fdc87191be9ece91bf9b7c` (`docs: record FONTS8R2 final guest coverage`). |
| Origin | `git@github.com:guideX/guideXOS-UEFI.git`, the expected repository. |
| Live remote tips | Read-only `git ls-remote` returned `FONT_SUPPORT` at `127d53987372594bb1fdc87191be9ece91bf9b7c` and `main` at `4b899bf080ac64e8698459524c79aef53e5a293c`. Both match the local remote-tracking refs. |
| Local versus `origin/FONT_SUPPORT` | Same commit; ahead 0, behind 0. |
| Worktree state | Tracked files clean; no untracked or ignored files were reported. The previously mentioned `Tests/UefiDesktopInteractionTests/bin/` and `obj/` directories are absent in this checkout. |
| Clone/worktree | `.git` is a directory and the common Git directory is this checkout’s `.git`; `git worktree list` reports only this worktree. It is an independent clone, not a linked worktree. |
| Other D: directory | `D:\dev\guideXOSUEFI_FONT_SUPPORT_` exists but is empty and has no `.git` entry. |
| Object integrity | `git fsck --full` exited 0 with no reported errors. The object database has one pack, 6,837 packed objects, and no garbage objects. |

No reset, clean, fetch, branch switch, merge, rebase, cherry-pick, or push was performed. No build, hosted test, guest, QEMU, or QAC reservation was started.

## History and recovered reports

All supplied checkpoints resolve to commits and are ancestors of both local `FONT_SUPPORT` and `origin/FONT_SUPPORT`:

| Milestone | Checkpoint | Recovery status |
|---|---|---|
| FONTS5 | `d5e6c92` | Commit and `docs/FONTS5_BUILD_GUEST_QUALIFICATION.md` present; E: artifact directory absent. |
| FONTS6 | `22d5b16` | Commit, report, and E: artifact directory present. |
| FONTS6R1 | `21d8018` | Commit, report, and E: artifact directory present. |
| FONTS7 | `9b91b33` | Commit, report, and E: artifact directory present. |
| FONTS7R1 | `7af27ae` | Commit, report, and E: artifact directory present. |
| FONTS8 | `6ef0379` | Commit, report, and E: artifact directory present. |
| FONTS8R1 | `cb5c4b7` | Commit, report, and E: artifact directory present. |
| FONTS8R2 | `d71f004`, `127d539` | Both commits, final report, and E: artifact directory present. |

The checkout contains the FONTS1–FONTS8R2 reports (12 font milestone documents). No FONTS9 report, commit, or source reference was found; FONTS9 implementation has not started. FONTS8R2’s report contains an older mainline comparison and must be read as historical. Current branch position is recorded below.

The E: archive at `E:\CodexArtifacts\guideXOSUEFI_FONT_SUPPORT` contains FONTS6 through FONTS8R2. FONTS8R2 retains production build logs, the 82-row managed-artifact audit (41 `.exe` and 41 `.gxmi` pairs), package hash CSV, hosted logs, serial and QMP logs, and guest screenshots including the TrueType MessageBox and notification attempts. The report records kernel, ramdisk, ESP, and firmware identities. The E: volume had about 5.45 TB free at inspection; D: had about 894 GB free. Continue the existing archive arrangement under E:, for example `E:\CodexArtifacts\guideXOSUEFI_FONT_SUPPORT\FONTS9`, when new evidence is authorized. No artifacts were moved or regenerated.

The FONTS8R2 documentation and retained logs agree on the previously accepted results: 634 hosted font checks with zero failures, 42 desktop interaction assertions, warm-draw pixel hash `0xEC1A69C86C9C5CC6`, and 41/41 managed executable/descriptor pairs across the recorded agreement gates. The log breaks the hosted total into 308 FONTS1, 89 FONTS2, 113 FONTS3, 98 FONTS4, 9 preference-configuration, and 17 production-provider checks. These are historical candidate results, not tests rerun from this inspection.

## Source and test inventory

The production TrueType parser/rasterizer is present at `guideXOS/Kernel/Misc/TrueTypeFont.cs`; it includes bounded glyph parsing, rasterization, and a glyph cache. The shared provider and selection code is in `Kernel/Misc/SharedTextFont.cs` (`SharedTextFontSelection`), with provider-aware measurement and wrapping in `Kernel/Misc/SharedTextLayout.cs` and drawing/clipping in `guideXOS/GUI/ShellTextSurfaceRenderer.cs`. The bitmap atlas interface remains in `Kernel/Misc/IFont.cs`. `WindowManager` loads Roboto and selects Bitmap or TrueType at runtime. There is no separately named `FontRegistry` type; provider selection and cached renderer ownership are handled by these existing components.

Font preference parsing is in `Kernel/Misc/SharedFontPreferenceConfig.cs`; runtime settings integration is in `guideXOS/OS/Configuration.cs` and `guideXOS/GUI/DisplayOptions.cs`. The six selectable sizes, Bitmap fallback, and settings write/read integration are present in source. Guest persistence is still unqualified.

Font-aware rendering changes remain in the desktop, Start Menu, taskbar, window, MessageBox, notification, and fixed-dialog source files, including `Desktop.cs`, `StartMenu.cs`, `Taskbar.cs`, `MessageBox.cs`, and `NotificationManager.cs`. Four Roboto TTF assets exist in both `ramdisk_src/Fonts/roboto` and `Ramdisk/Fonts/roboto`. No separate font manifest was identified; the existing source tree is the packaging input.

Hosted coverage source remains under `Tests/TrueTypeRuntimeFoundation`, with desktop interaction coverage under `Tests/UefiDesktopInteractionTests` and the notification boot-reset script at `Tests/NotificationBootResetRegression.ps1`. Test `bin/` and `obj/` outputs are absent. No test project was run during this inventory.

## Current qualification status

The FONTS8R2 report and E: evidence record authentic UEFI guest TrueType rendering at 24 px and a production Notepad “Saved” MessageBox showing its title and body prefix. Closing the titlebar dismissed the dialog and the desktop continued responding. The body did not establish multiline wrapping, full body fit, a content button, or strict modal behavior.

The real Calculator action and the explicitly opted-in FONTS8R2 long-notification trigger both produced no visible toast in that guest. The root cause was not isolated. Notification display, animation, dismissal, full text layout, clipping, and provider-switch behavior remain open guest gates. The guest was LiveMode; installed-system font preference persistence was not attempted. The FONTS8R2 report is correctly marked Outcome B.

## Build environment and prerequisites

| Component | Inspection finding |
|---|---|
| .NET | .NET SDK 10.0.404 and runtimes 8, 9, and 10 are installed. The application targets `net7.0`; the archived FONTS8R2 build log records `NETSDK1138` and `NETSDK1201` warnings. |
| NativeAOT | Phase19–23 build, runtime-source, patch, and verification scripts are present. The repository includes `microsoft.dotnet.ilcompiler` 7.0.0-alpha.1.22074.1 packages and runtime source/lock files. |
| Native build tools | Visual Studio 18 Community MSBuild and MSVC `cl.exe` toolsets 14.44 and 14.51 exist; `cl.exe` is not on the current shell PATH, but `VsDevCmd.bat` is present. The EDK II header tree is present under `edk2-master`. NASM and Python 3.12 are available. |
| QEMU | `C:\Program Files\qemu\qemu-system-x86_64.exe` exists. It was not launched. |
| Phase29 | The Phase29 descriptor/managed-notification scripts and `.exe`/`.gxmi` payloads are present under `Tools/Phase29` and `ramdisk_src/Native`. The separate staged `Ramdisk/Native` payload directory is absent. |
| Build and identity outputs | `out/`, `out/rt/`, `guideXOS/obj`, `guideXOS/bin`, `kernel.elf`, and `ESP/EFI/BOOT/BOOTX64.EFI` are absent. `ManagedArtifactIdentities.g.cs` has not been generated in this checkout. The tracked root `ramdisk.img` and `ramdisk_test.img` and kernel ELF variants are present (hash inventory below). `ESP` currently contains only `startup.nsh`. |
| Build/package scripts | `build.ps1`, `Scripts/FullBuild.bat`, the bootloader project, Phase29 scripts, and ramdisk/ESP staging logic are present. |

The host has the principal SDK, C++ toolchain, EDK II headers, NASM, Python, and QEMU. However, the generated NativeAOT runtime pack and a matching current kernel/ESP package are absent. The source and generation scripts provide a recovery path, but authentic production-build reproducibility from this checkout has not been established. Regenerating `out/rt`, managed identity output, kernel, ramdisk, and ESP artifacts is prerequisite work for a new production build; do not substitute unrelated artifacts or fabricate metadata.

The following root image/ELF files are tracked and were left untouched:

| File | Bytes | SHA-256 |
|---|---:|---|
| `kernel_py.elf` | 4,341,760 | `2D6788F3DAEAE8AD4B5F0FD2A54D076978A14F26C7B4A22D1FBC49133A98C586` |
| `kernel_test.elf` | 4,313,088 | `FDD13FC9D53252B514D3CEFAA8F4F0142DE9EB97AD15BAE72F8B608B00666E12` |
| `kernel2.elf` | 4,322,304 | `C53277E7BED644082AF62B4780DE8F6BCB74F2FDA1E3571815909CEE4521E512` |
| `kernel3.elf` | 4,322,304 | `C53277E7BED644082AF62B4780DE8F6BCB74F2FDA1E3571815909CEE4521E512` |
| `ramdisk.img` | 57,132,084 | `F7EFBFF3BC4B845303419DDF523EBC27DBFD01D9174EBEEF5F8A7009E8D780A8` |
| `ramdisk_test.img` | 22,473,292 | `2485A200AFEA81C7C2BD6163E7B20ECDBECA88B638BBFCA5F8CA3285EA4560CB` |

Their presence preserves useful build outputs but does not establish that they match the archived FONTS8R2 production/guest package or the current mainline build inputs.

## QAC integration

`D:\dev\QAC` exists on branch `main` at `1ea193258690f9e7b39390b101a117166ef8bbdd`. Its README documents direct-child QEMU launches through `qac run --mode acceptance`, and the FONTS8R2 report records a prior managed acceptance session and release. The QAC CLI is not on the current PATH. The QAC checkout has eight untracked `.vs` IDE-cache files; they were left untouched. No QAC status command or reservation request was made, so active reservation state was not inspected. Do not treat this inventory as a QAC lane-clearance check.

## Mainline compatibility

The merge base is `a239589403d277adf8d089d714dbfc4e450e0c76`. Relative to current `origin/main`, `FONT_SUPPORT` is 19 commits ahead and 4 behind. Current `origin/main` is `4b899bf080ac64e8698459524c79aef53e5a293c`, whose four main-only commits cover RC3 release/framebuffer fixes and qualification closeout.

There are 12 paths changed on both sides since the merge base: `build.ps1`, `guideXOS/guideXOS.csproj`, `Kernel/Kernel.projitems`, and the Phase26/Phase31–35 build, staging, and verification scripts. Current mainline also changes framebuffer and graphics sources (`Kernel/Drivers/Framebuffer.cs`, `Kernel/Graph/FramebufferSurface.cs`, `Kernel/Graph/Graphics.cs`), bootloader framebuffer code, and Phase19/22 runtime-pack tooling. Those are not font-specific edits, but they can affect text blitting, clipping, NativeAOT inputs, or the shared build path.

The FONT_SUPPORT branch changes 56 paths from the merge base, including the shared font provider/layout, full application TrueType renderer, UI surfaces, tests, settings, and build/packaging scripts. No Roboto TTF asset is changed by the branch; the four assets are already present on both histories. No merge or integration test was performed.

## FONTS9 starting point

1. Start with a source-and-runtime trace of the existing notification path: application publish, service dispatch, notification queue/state, `NotificationManager.Update`, sizing/animation, and the active provider’s draw path. Capture where the request stops or ceases to be visible before changing production behavior.
2. Keep the existing `FontGuestQualification` / `FONT_GUEST_QUALIFICATION` Calculator trigger qualification-only. It is opt-in at build time and was excluded from normal builds. Use it alongside a real producer to distinguish producer/service failures from notification rendering; do not treat its presence as a fix.
3. Qualify the production MessageBox separately with a long body, the expected acknowledgement/content-button row, wrapping/clipping, and modal input behavior. The existing guest run only established a title/body prefix and titlebar dismissal.
4. Keep installed-system preference persistence as a separate gate requiring a disposable writable UEFI-installed guest and the existing Save Settings path.
5. Before integration, compare the font series against the then-current mainline and preserve all shared project/build includes. Review the newer framebuffer/graphics contract and Phase19/22 runtime-pack changes in an isolated integration workspace; then run focused hosted coverage and the authentic build before guest qualification.

**Resume recommendation:** FONTS9 source investigation may begin from the verified `127d539` baseline. A full build or guest qualification should wait until the runtime pack is regenerated and the QAC CLI/coordinator path is available and checked. Keep notification and MessageBox guest gates visible in any integration decision.
