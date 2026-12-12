# FONT_INTEGRATION2R1 Phase19 Recovery and Guest Qualification

| Field | Value |
|---|---|
| Outcome | INTEGRATION_CANDIDATE_ACCEPTED |
| Qualification date | 2026-12-11 (Pacific) |
| Built and guest-tested source SHA | 28b3f7da215e38c7bf13319684d4ddb863b0c310 |
| Branch | FONT_INTEGRATION |

The strict Phase19 comparison now matches its exact import inventory. The authentic build, managed artifact audit, hosted suites, and authorized QAC guest sequence passed on the exact source SHA above. Installed-system font preference persistence remains an independent open gate.

## 1. Starting revision and Git state

Preflight began on local FONT_INTEGRATION at the expected full revision f4a731362276d725e7ad099a83ce4484c282c598. The accepted integration commit is c990f34b98ddc74c5f21e2154b840788b262d787, a two-parent merge preserving mainline and FONT_SUPPORT history. The earlier qualification report, docs/FONT_INTEGRATION2_CANDIDATE_QUALIFICATION.md, and its conflict-resolution record were reviewed. No merge was restarted; no reset, rebase, clean, or history rewrite was performed.

At preflight, git status reported a clean source checkout at that revision. Existing ignored and partial evidence artifacts were reviewed and preserved. The separate short-path build worktree now retains generated binaries, ramdisk, and test outputs; it was not cleaned. After the report commit, the original FONT_INTEGRATION checkout is clean.

The candidate was advanced through local commits only. The source SHA used for the production build and guest qualification is 28b3f7da215e38c7bf13319684d4ddb863b0c310. It includes the Phase19 contract correction and the narrowly scoped pinned-toolchain/build fixes listed below. Build outputs were written under out/integration2r1 in an isolated short-path worktree. The original FONT_INTEGRATION checkout was fast-forwarded locally; main, FONT_SUPPORT, and other development branches were not modified, pushed, merged, or tagged.

Before launching the production build, existing parent-history Phase19 evidence and the partial build artifacts were reviewed. The original 131-import expectation came from the stock comparison contract; a fresh no-op NativeAOT proof was then built and inspected independently before changing that contract.

## 2. Exact Phase19 artifact and import origin

Phase19 examines the generated inventory for the stock host comparison PE at bin/UserManagedProof/guideXOS.UserManagedProof.exe. Its matching manifest is bin/UserManagedProof/managed-image-manifest.json. The no-op reference PE used to characterize the comparison hashed to 3cfa94e281117ab9ba68d1ef023cd71c70bf29106d2db3e6876143225fc57680; the integrated production run's PE hashed to b87981fc18782e1171c23d51e20d952e491b2c51456c9d6ac3ac462043b343ac, as recorded in the manifest's sha256 field. The proof entry is an unchanged Program.Main returning 42.

The mismatch was 131 expected imports versus 132 actual imports across the same 11 DLLs. The additional symbol was KERNEL32.dll!InitializeSListHead. It entered the linked stock win-x64 NativeAOT comparison PE during MSVC linking: LIBCMT.lib member tncleanup.obj references it from __scrt_initialize_type_info / __type_info_root_node while the CRT initializes its type-information cleanup SList. The observed linker was MSVC 14.52.37025 with Windows SDK 10.0.26100.0.

This is a Windows CRT dependency of the host comparison proof, not a dependency introduced by mainline, FONT_SUPPORT, their integration, the private guideXOS runtime pack, or guideXOS PAL code. The stock proof is used to audit NativeAOT metadata and is never packaged or run by the guest. Its import is therefore not reachable during guideXOS guest execution. The guest kernel is built from the private freestanding target; Phase23 confirms that the target runtime pack has no direct P/Invokes, no Windows SDK native libraries, and default libraries disabled. The 20-symbol guideXOS PAL contract continues to exclude InitializeSListHead, and the custom-image verifier continues to reject Windows DLL imports and Windows CRT startup/default-library dependencies.

## 3. Root cause and corrective change

The failure was an audit-baseline/provenance mismatch: the exact stock comparison PE already contained the CRT import, while the Phase19 contract still described a 131-symbol inventory. The linked proof, import data, and object-level attribution agree; this was not a missing freestanding SList implementation.

The repair pins the complete 132-import, 11-DLL inventory in Tools/Phase19/stock-import-contract.json and records the known CRT resolution and its scope. The audit still compares every DLL and symbol exactly. It was not weakened, bypassed, or changed to count-only matching. No stub was added and no synchronized operation was replaced. Microsoft API documentation and an isolated NativeAOT behavior probe were used to verify the Windows SList initialization semantics; because this API remains only in the Windows host proof, no guest implementation or synchronization change is needed.

## 4. Phase19 regression guard

The fresh standalone proof was built from the unchanged Main returning 42. Its manifest reports 132 imports across 11 DLLs and importsComparedExactly=true. The independent Phase19 run and the full production build both passed the same strict comparison.

The new regression runner, python Tests/Phase19/test_phase19_stock_import_contract.py, passed these checks:

- Exact 132/11 inventory matches.
- Removing InitializeSListHead is rejected.
- Replacing it with another symbol while keeping the same count is rejected.
- An additional unreviewed import is rejected.
- InitializeSListHead remains absent from the 20-symbol guideXOS PAL contract.

The regression test therefore guards the original unexpected dependency from silently returning while keeping the contract scoped to the host comparison PE.

## 5. Authentic integrated build

The production pipeline completed with exit code 0 on source SHA 28b3f7da215e38c7bf13319684d4ddb863b0c310, using the pinned .NET SDK 10.0.401, NativeAOT/ILCompiler 9.0.0, and the private runtime source at commit 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3. It freshly built the bootloader, managed proofs, NativeAOT kernel, ELF kernel, ramdisk, and ESP. No historical FONT_SUPPORT kernel or ESP binaries were substituted.

The authentic run exposed additional concrete pinned-toolchain integration problems after Phase19. These were corrected locally in commits 1891c9b, 09c6873, 382fd76, 0a371c9, aeb4c9f, b91c2db, and 28b3f7d: toolchain bootstrap/provenance, MSVC probe parsing, serialized runtime native compilation, the short-path requirement, Phase22 lock usage, and CoreLib resolution. This work stays in the build/runtime-pack pipeline and does not alter the guest font or window behavior.

Build log: out/integration2r1/logs/production-build-candidate-28b3f7d.log. Non-fatal toolchain/package warnings remained, including NU1903 for the pinned ILCompiler 9.0.0 package; all mandatory build gates passed.

## 6. Managed artifact and runtime audit

The independent post-build managed artifact audit passed:

| Agreement | Result |
|---|---:|
| Managed artifacts | 41 |
| Descriptor agreement | 41/41 |
| Build staging agreement | 41/41 |
| Ramdisk staging agreement | 41/41 |
| Compiled allowlist agreement | 41/41 |

The audited CSV is out/integration2r1/managed-artifact-audit-after.csv. The Phase23 runtime-pack manifest records defaultLibraries disabled, sdkNativeLibraries empty, and directPInvokes empty. The rebuilt ramdisk contains 595 files (56,293,606 bytes), including the bitmap assets and 16 font entries. Roboto-Regular.ttf is 146,004 bytes with SHA-256 DBD285B518E398832F6F4A736109C355CE25A49546BFCE41BAB256C9EF7E56EB. Source configuration and the guest serial trace confirm Bitmap remains the default provider.

## 7. Source provenance and binary hashes

The candidate manifest is out/integration2r1/candidate/candidate-artifact-manifest.json. It records source branch FONT_INTEGRATION, exact build SHA, and the matching source/staging hashes. The copied candidate ESP files match the production ESP files byte for byte.

| Candidate binary | Bytes | SHA-256 |
|---|---:|---|
| Bootloader / ESP EFI/BOOT/BOOTX64.EFI | 50,688 | 6A74AFFB69FA0EC332362B2F63A834D40736755485398781AB8BE1E5B8D30895 |
| NativeAOT kernel PE, guideXOS.exe | 4,763,136 | BB4822104B6B94EF477B392142E1B3635694B0DD71EE07BD52914CC1CC740FF8 |
| kernel.elf and ESP copy | 4,780,032 | 46E1B7FE1C84FA38ED5E89712214A4378179D34FD2D68FBE2847D6FF518728B5 |
| ramdisk.img and ESP copy | 56,293,606 | 9E36DAFF9A0934E8FB4C01D437AAA515C8E1AEA1891B676C5F63C9B5439CC049 |

The candidate manifest also captured the 540,672-byte OVMF variable store before guest execution (5D2AC383371B408398ACCEE7EC27C8C09EA5B74A0DE0CEEA6513388B15BE5D1E). QEMU updated that mutable guest state during boot; its retained post-run SHA-256 is 71D934C7D1E33C4F55317FA398DCF16F9963466F53C0E061114793711F7E6CB8. It is excluded from the production binary identity above. At final inspection, the other 10 manifest entries matched their recorded sizes and hashes.

## 8. Hosted regression qualification

All accepted hosted baselines were retained:

| Suite | Result |
|---|---|
| TrueTypeRuntimeFoundation, normal | 659 checks, 0 failures |
| TrueTypeRuntimeFoundation, FontNotificationDiagnostics=true | 667 checks, 0 failures |
| TrueType pixel hash | 0xEC1A69C86C9C5CC6 in both runs |
| UEFI desktop interaction | 42 assertions passed |
| Framebuffer contract | 872 assertions passed |
| PCI MMIO resource regression | 29 checks passed |
| Notification boot-reset regression | Passed |
| Task Manager/focus regression | Passed under PowerShell 7.7 |

The normal font run includes FONTS1 parser/rasterizer 312, FONTS2 cache/fallback 89, shell text 113, notification/timer pipeline 13, FONTS4 layout/UI 104, font preferences 9, production providers 17, and Save As ownership 2. The diagnostic run has 667 total checks and 21 notification-pipeline checks. These suites cover TrueType rendering and caching, Bitmap/TrueType provider switching, notification drawing/lifetime, MessageBox text/layout, Save As ownership, and timer/IRQ0 dispatch. The Bitmap production default and accepted pixel hash are unchanged.

The net8/net9 hosted executables used DOTNET_ROLL_FORWARD=Major because those runtimes were absent in the test environment; the runs used the pinned SDK and completed successfully.

## 9. Authorized QAC guest qualification

QAC exclusive acceptance reservations were obtained only after the authentic build and artifact audit passed. An initial read-only FAT attempt exited before boot and was released without a qualification claim. The successful writable candidate runs used the exact ESP described by the candidate manifest:

| Run | Reservation | QEMU PID | Result |
|---|---|---:|---|
| Full guest sequence | 9e250ef7e241498c8e3a151b10764a68 | 15036 | QMP quit; exit 0; released |
| Notification animation capture | c9e6899dbf0f4a3b9fa474275a479452 | 18820 | QMP quit; exit 0; released |

The guest booted to the UEFI desktop in LiveMode. Serial evidence reports runtime allocation-test pass, framebuffer initialization, triple buffering, and an initialized application model. Bitmap was active on boot. The desktop, taskbar, Start Menu, Calculator, and production Display Options flow were exercised. Settings switched to TrueType at 20 px and 24 px; serial output reports TrueType active with rasterizations and cache hits. Calculator rendered and produced notification results in Bitmap and TrueType 24 px. Screenshots show the toast entering, moving, settling, and expiring; the second-session animation sequence and hashes are in out/integration2r1/guest/guest-animation-evidence-manifest.json.

Notepad text entry and Save As completed; the Saved: notes.txt MessageBox and its OK button were visible. Review of the retained QMP captures shows that the MessageBox remained visible after clicks on the underlying Save As button and Notepad minimize/close controls, and was dismissed by OK. An early provisional note in the first-session evidence manifest suggested possible obscuring; the visual reinspection resolves that note, and out/integration2r1/guest/guest-modality-reconciliation.json records the screenshot hashes and result without altering the original evidence. The modal and Save As checks pass.

Bitmap was restored through Settings and the desktop remained stable. Guest heartbeat frames and timer ticks advanced continuously; the first run recorded timer progress through frame 9000 and 399,723 ticks with valid graphics, zero invalid frees, and zero dropped mouse packets. The hosted timer suite independently verifies IRQ0 dispatch. First-run screenshots, serial, QMP log, and source identity are indexed by out/integration2r1/guest/guest-evidence-manifest.json.

After the second run, QAC status/list/queue/inspect reported the animation reservation Released, zero QEMU processes, zero reservations, zero managed sessions, zero queued requests, and zero blocked requests. The final census is out/integration2r1/guest/qac-animation-final-census.txt.

## 10. Installed-system persistence

Installed-system font preference persistence remains open and was not tested. No disposable writable installed-system guest was available. The qualified guest was in LiveMode, so session-only preference behavior is not treated as a persistence failure. No installation environment or destructive disk operation was created.

## 11. Integration review and remaining exceptions

The candidate preserves the accepted FONT_SUPPORT typography/provider behavior and the newer mainline framebuffer/runtime/application behavior exercised by the hosted and guest checks. The default Bitmap provider, real TrueType rendering and cache, notifications, Save As, MessageBox modality, PCI initialization, and live timer operation passed. No additional integration-specific regression was observed in the required qualification sequence.

The only remaining qualification exception is installed-system preference persistence, which the mission defines as an independent gate. The host comparison import is resolved at the audit-contract level and remains isolated from the guest PAL and kernel.

## 12. Recommendation

Outcome A — INTEGRATION_CANDIDATE_ACCEPTED. Phase19 now has a safe, explained exact inventory; the authentic production build, managed artifact agreement, hosted regressions, and authorized guest qualification passed on the same integrated source SHA. Recommend this candidate for protected-mainline integration review, with installed-system preference persistence tracked separately if required by release policy.

This report and its source changes are local to FONT_INTEGRATION. No protected branch was changed, and nothing was pushed, merged into mainline, or tagged.
