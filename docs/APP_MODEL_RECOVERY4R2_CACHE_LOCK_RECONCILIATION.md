# guideXOS UEFI APP_MODEL — RECOVERY4R2 Cache-Lock Reconciliation

**Outcome: RECOVERY4R2_RECONCILIATION_PARTIAL**
**Date:** 2026-12-13

The recovered runtime source content is reproducible from the pinned dotnet/runtime revision and the recorded Phase 21–23 transforms. The Phase 26 CoreLib/thread content also reproduces from the historical transform at commit 5de2723, with two files differing only in line-ending representation. That resolver-transform commit is reachable from the local `origin/main` ref, but not from `APP_MODEL` or `origin/APP_MODEL`, and is unsigned; its acceptance into the APP_MODEL production source contract remains unresolved. The historical cache-recovery lock does not faithfully describe the recovered tree: a fresh byte-level recount finds 14 mismatched hashes, not the 13 reported in R4R1; it counts an unchanged upstream file as patched; and it requires six generated paths that are absent and have no locked content hashes.

This explains the source content but does not qualify the existing production source-provenance gate. The lock remains unchanged, the candidate record remains blocked, and no candidate was approved.

## 1. Baseline and preservation

| Item | Finding |
|---|---|
| Checkout | D:\dev\guideXOSUEFI_APP_MODEL |
| Branch and upstream | APP_MODEL tracking origin/APP_MODEL |
| Starting HEAD | d47c58ebc6ad55e88afcac642b15c72efb6cbd11 |
| Starting relation to origin/APP_MODEL | Equal; zero ahead and zero behind |
| Starting tracked worktree | Clean |
| Pre-existing untracked item | Tools/AMCONV2G/__pycache__/; preserved |
| Source checkout | out/rt at 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3 |
| E: snapshot inspected read-only | E:\CodexArtifacts\guideXOSUEFI_RC3_clean_20261108 |
| Evidence-capture ending HEAD | d47c58ebc6ad55e88afcac642b15c72efb6cbd11 |

The evidence replay, PDB reader, and audit CSVs were written only under ignored out/recovery4r2/. The E: snapshot and candidate binaries were read-only. The report commit is the only tracked change from this work; it is created locally after evidence capture and is not pushed.

## 2. Cache-lock origin, authority, and scope

Tools/Phase23/runtime-source-cache-recovery.lock.json has SHA-256 2B9C3ADE7DEF3FB11CEB7D8627859E622F83ECFD81BF90475D279257B211A659. It was added in commit b4af3c8fd92dcbd35ec594bd33e6b1d87d521d41 (2026-10-17) in the same commit as Tools/Phase23/recover_source_patch_evidence.ps1. No separate lock-generation script, source capture log, signature, expected file-size record, or source-output archive accompanies it. The E: snapshot has the same lock bytes and therefore corroborates that the record was retained, not how its values were generated.

The lock names runtime commit 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3 and cache profile phase21-phase22-phase23-plus-phase26-corelib. It is a mixed-stage recovery inventory:

- 54 tracked source paths with raw SHA-256 values;
- five repository-owned source templates with SHA-256 values; and
- six path-allowlisted generated DLL/XML outputs with no hashes or sizes.

It is not an upstream checkout manifest: the 54 list includes patched outputs and one unmodified upstream source. It is not a complete private runtime-pack manifest: generated output content is not hashed and compiler, SDK, and package identities are outside this lock. It is not a staged-build tree definition: the six generated paths are nested below the runtime source root even though the Phase 27/28/30 builders pass external out/dotnet PackRoot paths to the Phase 26 builder.

The lock’s direct purpose is to gate recovery of Phase 21–23 patch evidence from one expected cached tree. Its companion script checks the pinned Git commit, exact tracked/untracked status sets, all 54 raw source hashes, five template hashes, and existence of the six generated paths. Only after those checks does it write Phase 21/22/23 recovery records and bind the lock hash. The generated-file check is existence-only. The script does not authenticate the toolchain or complete package inputs. The lock is a strict recovery input in that script, but the available evidence does not establish it as an approved production trust authority.

## 3. Fourteen cache-hash discrepancies

The lock stores no expected sizes, and the E: source snapshot contains no bytes matching these expected hashes at their corresponding paths. “Expected size” is therefore unrecorded and unrecoverable; it is not inferred from a similar source file. All 14 rows are tracked files. The 13 rows other than StartupCodeHelpers.cs are modified in the recovered source tree. The E: source path equals the recovered file for 13 rows; the InteropHelpers.cs E: copy is the exception.

Git blob object IDs below are SHA-1 object IDs. The following SHA-256 values are over the raw pinned Git blob bytes. Replay compares the recovered file to an isolated checkout of that pinned commit after reapplying the relevant tracked patch code.

| Relative path | Cache expected SHA-256; expected size | Recovered SHA-256; size | Pinned Git blob ID; raw SHA-256; size | Patch order and byte comparison | PDB source checksum | E: archive; classification |
|---|---|---|---|---|---|---|
| Directory.Build.props | 360A1B727DCF5115C37931DBAD21E0A70A278DE095DF7A4C49C34B7D9A2B3495; not recorded | 7AF5F1F893672C9B38803A22431BB4029BE94BFA0F825D74EE9E6C2EDB9A045A; 40,839 B | 688fcaec63b4f6b91f7a0526dc9619ff48ea9a85; 3249FEF51A438CE5B309960A86D7996D627A0B2873C89DB5E4DFD7603E5BC5F5; 40,252 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D: expected lock value conflicts with deterministic Phase 21 output. High confidence. |
| eng/native/configurecompiler.cmake | 0AD8DA4A91CCA6F9339EA17E9E491868E76EE6CBE7E158AA6F4DA2DDD3564993; not recorded | E194024A1171FE156EA53917730E563BBA60EF209DE6AAA88E29B4D1132D9BF6; 54,265 B | ebb4a427f2896f88a5b9706c8c778629fb3fbc69; DDCB98687E92798A6DA1594A3AF626A8D8FCDD6D0BCE3EDC31A2F986337DBFE0; 53,096 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| eng/native/configureplatform.cmake | 933C0FF257ED065F748D5253B8C03517492982ECECC7FA425BF9394DCFA4DB07; not recorded | 0D56E0BEE50C2227D728607A98CB7A8F10AA92290EFFB7DA55E45D49B9B0A2DF; 21,006 B | 2de5e5215db5f7af4da57d4da4393d096b39547b; 7297B902BC632B3A4D6BA571499BC90E26ABB9A86D82F9203793D29EFCD9FC85; 20,190 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| src/coreclr/clrdefinitions.cmake | E2E6EB66780F83A85BB99299CB2EC8B3943E1EBD859702584ED9B5FAB10E7520; not recorded | F8B19C1917436BB066095A3B3F80D154CE5B46162E86590155089A359EF03076; 13,621 B | 0a7a73bd4f1061af255b0f996232f6c9ac1e7c47; 59CD09D02F3A69FAD69F5EAA48FB7244B014D996BDB477AF1AA790403660E2B3; 13,205 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| src/coreclr/gc/env/gcenv.structs.h | 32FE695D6ADF1CB84AB6EDAB016F118E43E786A21705481B0C01E390553A94F9; not recorded | 4FB525CBB9193040352C5694D841BE5ADE9F0CF43116450536B4E61D5ED021FF; 2,795 B | 9f287ec7bf8c26090a3704127e01d88f224d4055; EABAFA1782821183AD2BBD81E749EAF325B3832D757886345ADB37B120759FC5; 2,076 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs | 2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F; not recorded | FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3; 16,904 B | 039b586c01eccc5b390063b842d1bbc9db2afd27; D93AC7FF135842974A71A1F5BA87BA2D8CAB6E3878B7E1D9026071AE666BC427; 16,561 B | No Phase 21–23 or Phase 26 patch; removing 343 CR bytes from recovered CRLF produces exact upstream bytes; isolated replay equals recovered raw bytes | Phase 23 and 26 CoreLib PDBs both record FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3 | E: equals recovered. A for the source/upstream difference (EOL only), and D for the unsupported cache value. High confidence. |
| src/coreclr/nativeaot/Directory.Build.props | 9C54A1ED7851F351ADADAE0392325625D58EEF5CD550D7068C1207FB072E4C3D; not recorded | 3197D96AE515E73AF07B690517744D11C61A3957EDA662AAD98A9FF942490DB9; 6,461 B | c01756cfc8aba269c14649ca84a55fd950cc290d; A993B763386A41B786DC4A6D4ABF4BE0F73AD3C319A892F336B004870613862E; 6,210 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| src/coreclr/nativeaot/Runtime/CMakeLists.txt | A9B093ADF5889488132CF39CC8740C376F57AD0C5209DFD6F2513BBECCD962F6; not recorded | 37A9C70CC54EB3B1056CB649E7DDE08EB84D203AB58E97BBC0E428CB0C2C810E; 9,831 B | b763e76af80e960f3531caf925b2476b33d022eb; DB821804122D9F1BC035BF488906530110F6FBED606AB0E74D8FE346DABF678D; 8,883 B | Phase 21 followed by Phase 22; recovered bytes equal ordered isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| src/coreclr/nativeaot/Runtime/Full/CMakeLists.txt | 1EB7F544DD8142C54834C5672037B7BB078A6A1BD464C7A78AA76D340ECE8B7B; not recorded | 3F407748492BF618028B81DE75590636EA0E953FCC0C7B6EAABC7ABBDD618BA5; 6,713 B | f9b390e18d117a36e3c33f7b8e0791c08ef766c3; 4527C082637D6561372840DAEF9F6924571646A7BD9758C967E77BD37A3651AE; 6,127 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/Internal/Runtime/CompilerHelpers/InteropHelpers.cs | 61CCB6826931C0E2B475D5E5D509A97782AF686A63CCCC950E4B2231515DFE8F; not recorded | 80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1; 29,082 B | 6b246e4ee4567e2ff813bf26de6fbaa89ac2b34e; 6C1BEB27D5BEB17A97A5A2B39F149C8131E0A254F7A845EFE7C6E059E0EDED50; 26,960 B | Phase 26 resolver transform from commit 5de2723; replay content equals after LF normalization, with raw EOL representation difference | Phase 23 PDB: 0B904E6C5720985A21DE7155D6DDB3DC84D6C8592A0FEDCCC2728395AE9B7274; Phase 26 PDB: 80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1 | E: 7DA23C3C3C70164E47988CB5AA455296EBAB34FBB6F6C16AD8C8A437A5F757FB / 54,480 B, with 107 TARGET_GUIDEXOS and 52 GetLastPInvokeError occurrences; it does not match the lock, replay, or current PDB. B for reproduced patch content and D for the unsupported cache value; commit 5de2723 is present on local origin/main, but unsigned and absent from APP_MODEL/origin/APP_MODEL. High content confidence; APP_MODEL production authority unresolved. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/System/Threading/Thread.NativeAot.Windows.cs | 2B707CE189F9C733085949C012824A32DC4E718539477E54CA4C3B9BF28EF796; not recorded | C7D810BBB1B7A590128E4B2C3BA5BE236722CA980D0403B65A44364BBB3E6A19; 18,698 B | d6ea54412e1058629bd78a18143a6ab3985c99ae; 6FA5FEDF82EC682CB14EFB5544FF2B175D426471F21A131214B6B6B5912C85C2; 17,776 B | Phase 26 thread transform; recovered content equals isolated replay after LF normalization, with raw EOL representation difference | Phase 23 PDB: 62EC6A6C781F77305AA14AD70C50ACDD8171F404AB51592FB545D4A377419809; Phase 26 PDB: C7D810BBB1B7A590128E4B2C3BA5BE236722CA980D0403B65A44364BBB3E6A19 | E: equals recovered. B for patch output and D for lock. High content confidence. |
| src/coreclr/tools/aot/ILCompiler.Compiler/Compiler/ObjectWriter/ObjectWriter.cs | BF54FF10DAA919C7688E079D2DE5930991F21ECCF4E9F54676E8D65DBAA0C4AF; not recorded | C9A882471875EFD2E92E6805A3AECC184F85A87C5B616FE956BCA4A69254DBAC; 25,393 B | b3203d08b0d6fd2f0c03c85f929a71a53425d954; 98926DC92CCA634A67199A0617FC76869DF551BE54E7FA84AFE605E34BD16779; 24,829 B | Phase 23 ILC; recovered bytes equal isolated replay | Phase 23 ILCompiler.Compiler PDB: C9A882471875EFD2E92E6805A3AECC184F85A87C5B616FE956BCA4A69254DBAC | E: equals recovered. B for the patch output and D for the expected lock value. High confidence. |
| src/coreclr/tools/Common/TypeSystem/Common/TargetDetails.cs | 8941B7ABCDCEC62B6933E7FC98B8E4B7616828CEB2EDCC6A4AD93ECCF253D5E5; not recorded | 804F4F369749A1B5357DB56264DC48EF7BF8EAF9F7B3D982113911AD516EF1CA; 12,488 B | bb7929b88affe2106ca37dc2b69806b870c32625; AA81C37EA6E0D288EC58A3582A214BB51D3717183D94ABCAA3B1811892CE2F66; 11,396 B | Phase 23 ILC; recovered bytes equal isolated replay | Phase 23 ILCompiler.TypeSystem PDB: 804F4F369749A1B5357DB56264DC48EF7BF8EAF9F7B3D982113911AD516EF1CA | E: equals recovered. B for the patch output and D for the expected lock value. High confidence. |
| src/native/libs/CMakeLists.txt | 74205B92B7A11E53408FF2875678BB1523FAD4987E1F4E88C18A9F05EAAF2F05; not recorded | 38F955AB3B78391F53359C910C65D9C9974B79066CBD1C6D0434816659E16D31; 6,886 B | 23bdf3c26d37a4b65bf8cf2e7471ae43e30ac0d7; DCAFC639A36465BD0715023045EE289DBA9FA9CC9634EFE232F75AB5EDCC50E1; 6,691 B | Phase 21; recovered bytes equal isolated replay; semantic patch differs from upstream | None retained | E: equals recovered. D; high confidence. |

This is 14 discrepancies, leaving 40/54 cache hashes matching the recovered paths. R4R1 reported 13 discrepancies and 41/54; the present count was recomputed by raw SHA-256 over every lock path, compared with Get-FileHash-compatible bytes, and confirmed against the E: snapshot. All 14 recovered hashes also differ from their cache expected values. None of these rows is a generated output.

The isolated replay was made under out/recovery4r2/replay from the pinned source commit. Phase 21, Phase 22, and Phase 23 scripts from APP_MODEL reproduced their current patched files. The Phase 26 transform was isolated from the script at commit 5de2723 and applied only to the replay clone; 51 of 53 modified tracked files matched recovered bytes exactly and the two Phase 26 files matched after CRLF-to-LF normalization. Their raw recovered SHA-256 values are separately recorded by the Phase 26 PDB. No source in out/rt was changed.

## 4. StartupCodeHelpers.cs reconciliation

The canonical path at the pinned commit is src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs. Its Git blob ID is 039b586c01eccc5b390063b842d1bbc9db2afd27; the blob bytes have SHA-256 D93AC7FF135842974A71A1F5BA87BA2D8CAB6E3878B7E1D9026071AE666BC427 and size 16,561 bytes. This is a Git blob ID, not a raw-file SHA-256.

The recovered out/rt file and E: snapshot file both have SHA-256 FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3 and size 16,904 bytes. They are UTF-8 without BOM, with exactly 343 CRLF endings and no LF-only endings. Removing the 343 CR bytes produces the pinned blob byte-for-byte; the 343-byte size delta is exactly the line-ending representation. The file has no guideXOS patch in Phase 21, 22, 23, or 26. It is tracked and unchanged in the runtime checkout.

The expected cache hash 2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F has no corresponding file or supported patch/build record. It is not the pinned blob hash, the recovered raw SHA-256, or the SHA-256 after EOL normalization. Phase 23 and Phase 26 CoreLib Portable PDBs both record the recovered raw SHA-256 FB29E5... for this source document. The Phase 23 PDB hash is 56DECF605776ABB93136EEB357574A2FCF73CA0405F1339065DB5CD0426CB33F; the Phase 26 PDB hash is 02CF8873C4CFB432AAF1D405F9C02BBA452CE69E57BEF8CC17C96D9D81FFBADD.

This establishes the source identity and the representation included in the Phase 23/26 CoreLib builds: recovered CRLF bytes. The line-ending conversion does not alter source content. A PDB proves the document checksum used for that compilation; by itself it does not authenticate the complete toolchain or runtime package.

## 5. Fifty-four versus fifty-three

The exact extra cache-lock path is StartupCodeHelpers.cs. It is not in the Phase 21, Phase 22, Phase 23, or Phase 26 modified-file set. It is already present from the pinned upstream commit and remains clean in out/rt. No intended patch is missing, no rename or relocation is involved, and no artificial change should be created to meet the count.

The actual modified tracked-source inventory is 53 files: 11 Phase 21 paths, seven additional Phase 22 paths (with Runtime/CMakeLists.txt shared with Phase 21), 32 Phase 23 ILC paths, and three Phase 26 CoreLib paths. This union exactly matches the 53 modified tracked paths in out/rt and the 53 modified paths in the independently replayed tree. The five untracked files are the four Phase 21 and one Phase 22 repository-owned runtime templates; all five appear in the cache lock’s requiredTemplates list and match their template/source identities.

Thus the source-patch denominator is 53 modified tracked files, not 54. This is a reconciliation finding, not a replacement for the official 54-entry production contract. No verifier requirement or expected hash was changed.

## 6. Six generated-output entries

The six paths are in allowedGeneratedArtifacts, not trackedFiles. The cache lock gives none of them a hash or size and says their contents are not used as source-patch evidence. All six are absent at the listed paths under both out/rt and the E: source snapshot.

| Cache path under the runtime source root | Expected stage and generator | Runtime/build role | Identity and availability |
|---|---|---|---|
| src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/phase27-managed-service-proof/success-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll | Likely Phase 26 CoreLib build invoked by Tools/Phase27/build_phase27_managed_service_proof.ps1; Phase 26 writes its corelib-output beneath the supplied PackRoot | A Phase 27 managed-proof PackRoot contains a CoreLib DLL used to build the proof payload. This nested copy is not runtime source. | No lock hash/size and no file at the listed path. Phase 27 output tree is not retained under current out/dotnet or the E: source tree. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/phase27-managed-service-proof/success-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.xml | Same Phase 27/26 stage | XML documentation output; not executable runtime input. | No lock hash/size and no file at the listed path. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/phase28-managed-sdk/success-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll | Likely Phase 26 CoreLib build invoked by Tools/Phase28/build_phase28_managed_sdk.ps1 | A Phase 28 success PackRoot contains a CoreLib DLL used to build its managed SDK proof. This nested copy is not runtime source. | No lock hash/size and no file at the listed path. Phase 28 output tree is not retained under current out/dotnet or the E: source tree. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/phase28-managed-sdk/success-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.xml | Same Phase 28/26 stage | XML documentation output; not executable runtime input. | No lock hash/size and no file at the listed path. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/phase30-managed-clipboard/oversize-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll | Likely Phase 26 CoreLib build invoked by Tools/Phase30/build_phase30_managed_clipboard.ps1 | A Phase 30 oversize-test PackRoot contains a CoreLib DLL for the managed proof build; it is not runtime source or a candidate runtime binary. | No lock hash/size and no file at the listed path. Current Phase 30 has mode records but no retained CoreLib output at this path. |
| src/coreclr/nativeaot/System.Private.CoreLib/src/out/dotnet/phase30-managed-clipboard/oversize-runtime-pack/_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.xml | Same Phase 30/26 stage | XML documentation output; not executable runtime input. | No lock hash/size and no file at the listed path. |

The named Phase 27/28/30 builders call the Phase 26 builder with PackRoot paths under workspace `out/dotnet`; no script found writes those six nested source-root paths explicitly. The DLL copies are intermediate inputs to their respective managed-proof builds; the XML files are documentation outputs. They are not runtime source files or candidate binaries. The cache only requires their existence and does not use their contents as patch evidence. The build scripts could produce new copies when supplied the Phase 23 private pack and a compatible toolchain, but the cache lock does not pin the compiler/SDK or hash the outputs, and the Phase 26 builder selects installed Visual Studio/Windows SDK versions dynamically. Exact historical regeneration with an authenticated pinned toolchain therefore cannot be claimed. Regeneration was unnecessary to identify source files and would not establish historical byte identity, so it was not attempted. Their absence blocks the old recovery script’s path-existence check and prevents reproducing those specific Phase 27/28/30 private proof packs from the retained tree; it does not change current candidate bytes or independently resolve their already-blocked source-provenance gate. The actual Phase 26 CoreLib PDB and DLL remain separately available under out/dotnet/phase26-runtime-pack.

## 7. Patch provenance and source-tree construction

The pinned revision is verified directly from the local dotnet/runtime Git checkout: HEAD is 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3, matching Phase 20–23 lock commits. The replay began from that commit in a separate ignored clone. The Phase 21 script verified its locked CRLF source contexts, applied its transforms, and produced the same raw bytes as the recovered files. Phase 22 was then applied in order, followed by Phase 23’s guidexos-ilc-target-v1 script. The Phase 23 record’s 32 current changed-file hashes match the recovered tree and replay; it is a target patch-path lock, not a full raw-hash manifest for the source tree.

The Phase 26 CoreLib P/Invoke resolver transform has a separate branch provenance. Its exact code is in commit 5de2723caa96c9de444f94343b1de99d36215f99, which is reachable from the local remote-tracking `origin/main` ref but not from `APP_MODEL` or `origin/APP_MODEL`. The commit is unsigned (`git show` reports `%G?` as `N`) and changes `Tools/Phase26/build_phase26_managed_proof.ps1`; replay of that code and the Phase 23/26 PDB checksums explain the recovered file content. This corrects the earlier description of the object as detached: its Git history is available, but it is not part of the APP_MODEL patch sequence and its presence on `origin/main` is not owner approval for this production contract. The tracked APP_MODEL Phase 26 builder at the starting HEAD contains the thread/StartupCodeHelpers transformations but expects the resolver adaptation to be present; it does not itself apply that resolver patch. Formal acceptance of the resolver transform remains an owner decision.

The retained Portable PDB document hashes use algorithm ID 8829d00f-11b8-4213-878b-770e8597ac16 (SHA-256). The source documents demonstrate:

- Phase 23 and Phase 26 CoreLib both used StartupCodeHelpers.cs SHA-256 FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3.
- Phase 23 CoreLib used InteropHelpers.cs 0B904E6C5720985A21DE7155D6DDB3DC84D6C8592A0FEDCCC2728395AE9B7274 and Thread.NativeAot.Windows.cs 62EC6A6C781F77305AA14AD70C50ACDD8171F404AB51592FB545D4A377419809.
- Phase 26 CoreLib used InteropHelpers.cs 80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1 and Thread.NativeAot.Windows.cs C7D810BBB1B7A590128E4B2C3BA5BE236722CA980D0403B65A44364BBB3E6A19.
- Phase 23 ILCompiler.Compiler PDB SHA-256 DDD6787CC37F80970C764985928648E5AB254BBDCC14E24F077AFDC0C71F6537 records ObjectWriter.cs C9A882471875EFD2E92E6805A3AECC184F85A87C5B616FE956BCA4A69254DBAC.
- Phase 23 ILCompiler.TypeSystem PDB SHA-256 5EB5E0E6DCC65856BA33015C9B5343F1BE7C6294A9A6015A36D97E3565023AE8 records TargetDetails.cs 804F4F369749A1B5357DB56264DC48EF7BF8EAF9F7B3D982113911AD516EF1CA.

These PDB checksums tie those source document bytes to the recorded builds. They do not alone authenticate every SDK/toolchain component or the provenance of all private runtime packages. The known Phase 23 reconstructed package identities still differ from the E: copies and shared cache; the Phase 26 CoreLib DLL identity 36C86F292B446B129C367DBC5F2F3F04FA7B74E0013DD79931F2C17734525345 differs from BUILD1E’s 373893E91406AA9EE831CA3B6C42B29781FE18DB183AAB13855393B260466B98. Those broader build/package gaps remain.

## 8. Phase 23 source-evidence contract and status

The existing recovery verifier has a strict contract: the pinned Git commit must match; tracked and untracked path sets must exactly match the cache profile; all 54 tracked hashes must match raw file bytes; five template hashes must match; and all six generated paths must exist. It then writes recovery records. Running it with an isolated output root stopped at the tracked-file-set check:

Runtime cache tracked-file set does not match the locked Phase 21/22/23 plus Phase 26 profile. No evidence records were written.

It stopped before evaluating hashes or generated paths. No records were written. This is not a parser defect; the script enforces its current contract faithfully. Later checks would also fail on the 14 hashes and the six absent generated outputs.

The results support distinct claims:

| Claim | Status |
|---|---|
| Upstream source authentication | Pass for the pinned Git commit and the StartupCodeHelpers upstream blob identity. |
| Phase 21–23 patch authentication | Pass by ordered replay of tracked patch scripts; Phase 23’s 32 changed-file hashes match. |
| Phase 26 patch content | Reproduced from commit 5de2723 and bound to Phase 26 PDB source checksums; formal authorization remains unresolved because that commit is not reachable from APP_MODEL refs. |
| Source-tree construction | 53 modified tracked files and five repository templates match the replayed source content; two Phase 26 files differ only in line-ending representation. |
| Build provenance | PDBs bind listed source bytes to CoreLib/ILCompiler builds, but do not establish the complete private toolchain/package chain. |
| Historical cache inventory | Fails as an exact inventory: 14/54 hashes disagree, one extra tracked path is unchanged upstream, and six unhashed generated paths are absent. |

An independent verifier could legitimately establish the source identity without relying on the cache inventory, if an approved versioned contract bound the upstream commit, ordered patch identities, all 53 modified source outputs, five repository-owned source templates, and any generated artifacts required by the actual build stage. The current candidate approval workflow does not consume such a contract. Its signed-record validator requires managed_artifact_source.status to be verified, matched_modified_files to equal expected_modified_files, and mismatch to be null. The proposed record still reports expected 54, matched 53, blocked, with StartupCodeHelpers.cs as the mismatch. The production source-provenance gate therefore remains blocked; no bypass or verifier weakening was made.

## 9. Audit and test outcomes

| Check | Result |
|---|---|
| Baseline path, branch, HEAD, upstream relation | Pass at evidence capture; expected APP_MODEL HEAD, equal to origin/APP_MODEL |
| Pinned runtime commit | Pass; out/rt HEAD is 9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3 |
| Phase 21/22 patch replay | Pass; recovered source bytes reproduced from pinned upstream |
| Phase 23 patch replay and retained record | Pass; 32/32 changed files match |
| Phase 26 source-transform replay | Pass for content after EOL normalization; commit authorization remains unresolved |
| Complete patch inventory replay | Pass for 53 modified tracked paths and five templates; this is evidence, not an approved 54-entry production audit |
| Original cache-lock byte audit | Fail: 40/54 match; 14 hashes disagree |
| Original modified-path audit | Fail: 54 expected, 53 actually modified; extra path is unchanged StartupCodeHelpers.cs |
| Generated-path inventory | Fail: 0/6 exist at the locked source-tree paths; no content hashes are present |
| Tools/Phase23/recover_source_patch_evidence.ps1 | Blocked at exact tracked-path-set check; wrote no evidence records |
| Candidate A managed-artifact audit | Pass: 41 artifacts; descriptor, build/staging, RDSK/staging, and compiled-allowlist agreement 41/41 |
| Candidate B managed-artifact audit | Pass: same four checks 41/41 |
| Tests/Phase35VerifierTests/test_verify_phase35_map.py | Pass: 6 tests |
| Tools/AMCONV2G/test_candidate_approval.py | Pass: 8 tests, including Ed25519 approval workflow regressions |

Audit CSVs and the PDB reader are under ignored out/recovery4r2/. Candidate audits used the retained out/recovery2 ramdisk source, identity source, and candidate images. No candidate package was regenerated.

## 10. Candidate identities and trust boundary

The resolution is evidence-only. No runtime source, private runtime package, compiled kernel, loader, RDSK, ESP, or candidate trust input was edited. The retained component hashes were rechecked:

| Candidate component | SHA-256 |
|---|---|
| Candidate A loader; Candidate B loader | 61109AEEBC68853D7EC196984D412AF4DF04D59697AB79752CD9678C0BC90628 |
| Candidate A kernel; Candidate B kernel | E929BBCDD9CA8D38AFEE59023108F82C223563575590CAAA15C8FF46C1F02D84 |
| Candidate A RDSK v1 | 52B504E591D76B51FCE1164B7DBD6C0660F2130EAAC331F0BEED7E54BD1E321A |
| Candidate B RDSK v2 | 0064D2B4BD3FA76581482F3D5E473CA4212A24D8780C9DD2F2EC42ECB6BEF714 |

Candidate identities remain the same proposed identities. Tools/AMCONV2G/candidate_approval_keys.json still has an empty keys list. The candidate approval record remains proposed with managed source status blocked at 53/54. No production key was generated or enrolled; no approval was signed; no loader or RDSK identity was authorized; no package manifest was issued.

No QEMU, QAC, guest acceptance, package admission, or GitHub push was run.

## 11. Reconciliation decision and required next step

The historical cache-recovery lock is not a trustworthy byte-for-byte representation of the recovered pinned, patched source tree. The 13 modified-source hashes across Phases 21, 22, 23, and 26 are reproduced by the patch source but conflict with the cache values; the remaining discrepancy is the unsupported hash for unchanged upstream StartupCodeHelpers.cs. Its six generated paths are unhashed recovery-inventory assumptions, not source patches. The underlying source content is substantially explained, but this does not make the original 54/54 check pass and does not qualify a replacement production baseline.

Before setting managed_artifact_source.status to verified, the project owner must authorize the Phase 26 resolver transform at commit 5de2723 as an accepted patch input and approve a distinct versioned source-evidence contract. That contract should bind the pinned runtime commit, Phase 21/22 script identities and ordering, Phase 23 guidexos-ilc-target-v1 patch record, Phase 26 resolver/thread edits, the 53 modified tracked files, five templates, and only those generated artifacts proven necessary for the selected build stage. Keep the original cache lock immutable. Engineering must then implement and run that approved verifier against authenticated inputs and rerun the production candidate-source gate. Production key enrollment and candidate signing remain separate owner decisions.

No standalone correction to the old verifier or cache lock is justified: the existing verifier’s failure accurately reflects its manifest contract, while that manifest’s source hashes and generated-path scope lack supporting provenance.

## 12. Follow-up verification from the committed report baseline

The original recovery evidence capture began at `d47c58ebc6ad55e88afcac642b15c72efb6cbd11`, matching the requested R4R1 starting HEAD. The report was then committed locally as `68bdb51638514eb08b8542e90332eb56baef7c69`. This follow-up verification began at that report commit on `APP_MODEL`; the local branch was one commit ahead of `origin/APP_MODEL`, and the only pre-existing untracked item was `Tools/AMCONV2G/__pycache__/`, which remains preserved. The code/evidence HEAD at the end of the follow-up checks was still `68bdb51638514eb08b8542e90332eb56baef7c69`; this documentation-only follow-up is committed after evidence capture.

Fresh checks confirmed:

- All 54 cache entries were rehashed against `out/rt`: 40 match and 14 differ. Expected sizes are absent from the lock. For each discrepancy, the recovered bytes were compared with the pinned Git object, isolated replay, and E: snapshot; there are no unreconciled differences between `out/rt` and replay (51 byte-identical files, two equal after line-ending normalization).
- `out/rt` and replay each have 53 modified tracked paths and the same five untracked templates. The sole extra expected tracked path is unchanged upstream `StartupCodeHelpers.cs`.
- The StartupCodeHelpers pinned blob is Git blob `039b586c01eccc5b390063b842d1bbc9db2afd27`, raw SHA-256 `D93AC7FF135842974A71A1F5BA87BA2D8CAB6E3878B7E1D9026071AE666BC427`. The recovered raw SHA-256 remains `FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3`; removing its 343 CR bytes gives the exact pinned bytes. The lock still expects unsupported SHA-256 `2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F`.
- A fresh Portable PDB read confirmed the Phase 23 and Phase 26 CoreLib PDB SHA-256 values and their SHA-256 document checksum for `StartupCodeHelpers.cs` (`FB29E5...`), plus the Phase 23/26 InteropHelpers and Thread source checksums and Phase 23 ObjectWriter/TargetDetails checksums listed above.
- The retained Phase 23 source-patch record still matches 32/32 files. `Tools/Phase23/recover_source_patch_evidence.ps1` exited 1 at the exact tracked-path-set check (`54` expected, `53` actual) and stated that no evidence records were written.
- Candidate A and B managed-artifact audits each passed 41/41 for descriptors, build staging, RDSK staging, and compiled allowlists. The Phase 35 verifier tests passed 6/6; the Ed25519 candidate-approval workflow regressions passed 8/8.
- Candidate loader, kernel, and RDSK hashes remain identical to the proposed values in Section 10. The approval record is still `proposed`, `managed_artifact_source` remains blocked at 53/54, and the production keyring remains empty.

Follow-up audit outputs are isolated under ignored `out/recovery4r2/final-confirmation/`. No runtime source, cache lock, private package, candidate binary, approval record, or keyring was edited. The only tracked follow-up change is this report update; it is committed locally on `APP_MODEL` without pushing.
