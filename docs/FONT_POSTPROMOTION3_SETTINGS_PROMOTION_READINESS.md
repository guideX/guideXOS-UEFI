# FONT_POSTPROMOTION3 — Save Settings Promotion Readiness

**Date:** 2026-12-13 (America/Los_Angeles)

**Outcome:** `SETTINGS_REPAIR_PROMOTION_READY` — the accepted repair is staged locally as a history-preserving fast-forward candidate. No remote ref or release artifact was published.

## Verified revisions and worktrees

| Item | Revision or state |
| --- | --- |
| Published `origin/main` at verification | `e87ceea4a17082e63855834417c23f8b38257314` |
| Qualification source branch | `FONT_POSTPROMOTION_QUALIFICATION` |
| Accepted repair | `6115747a8cec956acb4e0a7b0137e61189a2618c` |
| Pre-repair evidence commit | `3257a0af70775459717a03904da5882044b3b6c6` |
| Promotion worktree | `D:\dev\guideXOSUEFI_SETTINGS_PROMOTION` |
| Promotion branch | `codex/settings-promotion` |

The live `main` ref was fetched from the public repository over HTTPS on 2026-12-13 and resolved to the SHA above. The connected GitHub repository view independently reported the same SHA. The accepted repair descends directly from the live mainline through the evidence commit: merge base is `e87ceea4a17082e63855834417c23f8b38257314`, and the repair is two commits ahead with no mainline-only commits. No divergent compatibility review is required.

The source checkout at the accepted repair commit had no tracked modifications. Its existing untracked `Tests/UefiDesktopInteractionTests/bin/` and `obj/` directories were left in place. The separate `D:\dev\guideXOSUEFI_FONT_SUPPORT` checkout was on branch `FONT_SUPPORT` at `451740b729a9a97398a34e482e260699680b1e37`; its existing untracked test `bin/` and `obj/` directories and `docs/FONT_INTEGRATION1_READINESS_REVIEW.md` were not modified. The promotion worktree was created at the requested unused path from the accepted repair commit.

Local SSH authentication to GitHub returned `Permission denied (publickey)`; the read-only HTTPS Git fetch succeeded. No push was attempted. This does not change the local fast-forward result, but publication must use an authenticated transport.

## Production repair reviewed

The accepted change adds a typed `SettingsSaveResult` contract and connects it to the existing settings flow:

- `Configuration.SaveConfiguration` returns a result with distinct saved, LiveMode, read, write, sync, and serialization outcomes. It reports the result to the boot log for every caller.
- The settings path reads the existing configuration through a result-bearing filesystem read. A missing file can be created; other read failures stop before writing.
- It changes only guideXOS-owned key/value lines. Existing comments, unrelated keys, and their line endings are retained. Existing duplicate owned keys collapse to one current value.
- A failed write or exception cannot become a success result. Sync is called once after a successful write, and success requires both write and sync to report success. Unsupported or failed sync is described as an unconfirmed persistence result.
- The context-menu caller displays the returned message as a success or error notification. Desktop icon-position auto-save callers use the same result and logging path; neither can produce a false success message.
- The old write-probe side effect was removed. LiveMode detection and Save Settings availability remain tied to LiveMode, and LiveMode still has no Save Settings menu action.
- The existing configuration header, key names, Bitmap/TrueType values, and supported sizes (`12, 14, 16, 18, 20, 24`) remain compatible. The TrueType parser, renderer, defaults, and font assets are unchanged.

## Generated artifacts

The repair commit updates `ramdisk.img` and 47 tracked `.exe`/`.gxmi` proof pairs (94 files) under `ramdisk_src/Native`. These are retained. The repository already tracks the RAMDISK image and 102 files under `ramdisk_src/Native` at the published mainline baseline; prior integration promotion records also retain these generated deliverables. The accepted build record attributes the changed files to the authentic production pipeline and its managed-artifact audit, so removing them would discard accepted build output rather than clean an accidental artifact.

The existing qualification record says the full run rebuilt the registered proof cohort and the resumed authentic `build.ps1 -SkipManagedProofs` pipeline completed with exit code 0, rebuilding the bootloader, NativeAOT kernel, ELF, RAMDISK, and ESP. The audit reported 41/41 agreements in each of the descriptor, build-staging, RAMDISK-staging, and compiled-allowlist categories. The tracked `ramdisk.img` independently hashes to the recorded `9E36DAFF9A0934E8FB4C01D437AAA515C8E1AEA1891B676C5F63C9B5439CC049`. The report also records matching staged/source and ESP copies for the kernel ELF and bootloader. No accepted artifacts were altered cosmetically.

## Qualification evidence and applicability

The existing `FONT_POSTPROMOTION2_SAVE_SETTINGS_RESULT_INTEGRITY.md` acceptance record reports:

- 18 Save Settings contract checks, including write failure/exception, read failure, sync failure/unsupported/exception, write/sync call counts, settings preservation, and Bitmap/TrueType serialization.
- 312 FONTS1 checks and 89 FONTS2 checks.
- 42 desktop interaction assertions and the notification boot-reset regression.
- Authentic production build exit code 0.
- Phase19 exact contract of 132 imports across 11 DLLs, plus five Phase19 regression checks.
- Unchanged font pixel hashes: desktop Bitmap `0x516CF4DDDD592FA5`, desktop TrueType `0xCA072B25DA72092E`, notification Bitmap `0xD6B530CE181F1CF4`, notification TrueType `0xF0BC7E0EFCD0350D`, dialog Bitmap `0xD6B530CE181F1CF4`, and dialog TrueType `0xECA211AF908DE598`.

The promotion candidate contains the exact accepted source and artifact commit, its preceding qualification-evidence commit, and this readiness document. It introduces no additional production or generated-file changes. The accepted evidence therefore applies unchanged; no additional qualification run or QAC guest run was needed for this candidate.

## Local candidate and publication operation

The isolated candidate is a direct descendant of live `main` and preserves the accepted commits in order:

`e87ceea4` → `3257a0af` → `6115747a` → this report commit.

After separate authorization to publish, re-fetch `main`, confirm it is still `e87ceea4a17082e63855834417c23f8b38257314`, and perform this fast-forward ref update using an authenticated Git transport:

```powershell
git push origin codex/settings-promotion:main
```

This recommendation records the exact publication operation; it was not run. The GitHub branch endpoint reported `main` unprotected at verification. Recheck the current branch policy and ref immediately before any separately authorized publication.

## Qualification boundaries and remaining work

**Gate P — Open.** Installed Save Settings followed by reboot restoration and restored desktop rendering remain unverified. Do not describe installed-system persistence as passed.

**Gate E — E2 accepted.** The archived EDK II header snapshot is verified by its 628-file content manifest (tree SHA-256 `760fce97e324d5d9a62434e45e15721b004f62f068819262bf140015eb48b8b6`). Its upstream commit and local patch state remain unknown; this task makes no further EDK II investigation.

The separate installer workstream needs the minimum capability to create a legitimate UEFI-installed test guest:

1. Boot through the production UEFI path from a GPT disk with an EFI System Partition containing the accepted UEFI boot files, including `EFI/BOOT/BOOTX64.EFI`.
2. Create a newly provisioned disposable writable virtual disk and have the ordinary installed boot path persistently mount the same system filesystem containing the `/boot/config.txt` installed-mode marker and the existing settings location `/etc/guidexos/config.ini`. Normal mode detection must identify installed mode; tests must not force it.
3. In that installed guest, choose TrueType and a supported size, invoke the real Save Settings menu action, and capture its successful write-and-sync result.
4. Shut down or reboot genuinely, boot again from the same virtual disk, verify that TrueType and the selected size restore, and confirm the desktop renders with the restored TrueType provider.

This phase did not implement installer functionality, create or modify a virtual disk, or touch physical media. Remaining boundaries are the separately authorized publication operation, open Gate P, and the E2 provenance limit described above.
