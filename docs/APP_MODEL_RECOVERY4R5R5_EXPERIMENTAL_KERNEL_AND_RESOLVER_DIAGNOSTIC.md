# RECOVERY4R5R5 experimental kernel and resolver diagnostic

**Outcome B — RECOVERY4R5R5_EXPERIMENTAL_BUILD_PARTIAL**

Starting HEAD: 1c359825fe5658026493ce885be0fecc9348370d. Branch APP_MODEL, checkout D:\dev\guideXOSUEFI_APP_MODEL. Ending evidence HEAD is the starting commit before the local commit containing this report.

## Admission and isolation

The historical Phase 26 digest B9E1A4E1B90A95953703F06B064FE9DBF01E10DCA59906B7981C63F008371589 rejects the finalized resolver image. The descriptor and image agree on the new digest below. The new ExperimentalResolverAdmission selection compiles an additional exact 0x1F identity comparison. The existing production branch and raw image/descriptor integrity checks remain in place. The generated source and proposed record are under Tools/Recovery4R5R5. No managed-proof allowlist changes were made. This selection does not schedule the historical Phase 26 diagnostic.

## Inputs and build chain

The retained V2 source transformation and Phase 21–23 runtime construction are described in the R4R5R3 and R4R5R4 reports. Build the private .NET 9 runtime pack and native PAL inputs, link the resolver, apply the Phase 26 post-link adaptations, measure the finalized EXE and GXMI, generate the experimental identity, then compile the .NET 7 NativeAOT kernel and convert its PE to ELF. Stage the compatible loader, new kernel and a separately generated RDSK v1 into an isolated ESP. The 41-entry generated identity source is a separate dependency. Do not regenerate it from the resolver. The test image must precede the kernel; no reverse dependency has been established.

The retained finalized EXE SHA-256 is 1D18C6D33D64F9358D69AC0DD4269BC5A3FDA219D5A7FCEEC781F57D9D32E819. GXMI SHA-256 is CC8AC394CA4403C4AE6B86CC5C852D648757AA454798042EBC511C76FC5384CD. The proposed record binds both, while the compiled comparison binds the executable digest and flags. The package verifier must independently bind the entire descriptor.

## Diagnostic and target readiness

The existing diagnostic expects 42 and four lifetimes. The resolver workload returns 0 only after positive, repeated and missing-symbol checks and error restoration. The offline contract in qualification_contract.py requires one lifetime, zero return and exit codes, ordered observations, and no fault or timeout. It validates supplied trace content only. Authentic instrumentation in the actual CoreLib resolver and PAL and kernel-side lifecycle integration remain unimplemented. There is no target diagnostic capable of producing the required authenticated observations yet. Never treat a workload exit code or a fabricated trace as proof of resolver execution.

CoreLib accepts sentinel handle 1 and rejects other nonzero values before PAL lookup. The PAL name table ignores the module argument. Arbitrary pointers are unsafe. A target-only controlled cell test is needed to exercise invalid handles; the existing hosted stub test does not establish target behavior. Missing symbol is the supported negative case in the retained workload.

## Verification and blockers

Run python -B -m unittest discover -s Tests/Phase26 -p test_recovery4r5r5_contract.py -v. These tests check retained identities and the offline trace contract, including missing evidence, incorrect diagnostic, wrong identity, timeout, fault and wrong result. They do not execute the compiled kernel admission reader. Production isolation follows from the conditional compilation change and still requires compiled production/experimental negative testing.

No new kernel, loader, ramdisk or ESP was built in this phase. The historical proposed loader is 61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628; it has not been qualified as part of a new package. No new kernel, RDSK or ESP hashes exist. No complete package validator, package substitution tests, or compiled admission negatives have been completed. These are prerequisites for readiness.

The proposed APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1 contract remains unapproved. The historical lock retains 14 mismatches, 54 listed versus 53 modified paths, and six missing generated paths without hashes. Complete independent clean replay and source-to-artifact verification remain outstanding. No self-generated record grants authority.

## Decisions and future execution

Technical build qualification remains partial. Experimental provenance remains incomplete. The owner must separately authorize the exact experimental image and isolated admission policy, then separately authorize a bounded QAC run of the exact verified package. Production authorization for V2 and the production evidence baseline remains absent.

After those gates, verify the approved complete inventory and diagnostic selection, reserve QAC exclusively, launch and register managed QEMU, observe authentic runtime startup and exact image admission, and require real resolver entry, PAL lookup and return, positive and missing-symbol results, and controlled invalid-handle coverage where supported. Require clean termination and resource release with no unexpected fault or fallback. Shut down through QMP and verify process and reservation cleanup. No guest run, QAC, signing or production approval was performed here.
