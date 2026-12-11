# FONT_INTEGRATION2 Candidate Qualification

**Status:** In progress — isolated candidate construction.

## Verified inputs and pre-merge plan

- Mainline base: `4b899bf080ac64e8698459524c79aef53e5a293c` (`origin/main`).
- Accepted font tip: `451740b729a9a97398a34e482e260699680b1e37` (`FONT_SUPPORT`).
- Merge base: `a239589403d277adf8d089d714dbfc4e450e0c76`.
- Divergence: 4 mainline-only commits and 31 FONT_SUPPORT-only commits.
- Strategy: preserve the complete histories with a normal two-parent merge on this new branch. Mainline is the candidate base so RC3 GOP/framebuffer, boot handoff and build fixes stay intact. Manually reconcile shared build/proof files, retaining mainline runtime/native inputs and font-side source/artifact identity checks. Keep the qualification trigger opt-in and absent from production. The original readiness review is included unchanged as the integration reference.
- A three-way merge preview identifies content conflicts in `Tools/Phase26/build_phase26_managed_proof.ps1`, Phase31/32/33 staging, Phase34 and Phase35 managed proof builders, `Tools/Phase35/verify_phase35.py`, `build.ps1`, and `guideXOS/guideXOS.csproj`. `Kernel/Kernel.projitems` and Phase34/35 staging merge cleanly.

No source branch will be changed. Hosted tests, authentic build and artifact audit are still pending. Guest qualification and installed-system persistence are separate gates.
