# AMCONV3A — Server/C# Application Contract Convergence

**Outcome:** `AMCONV3A_CONVERGENCE_HOSTED_VERIFIED`  
**Date:** 2026-11-11  
**Scope:** One bounded shell-object compatibility mapping: Server “This System” to the existing C# Root folder operation.  
**Guest status:** No AMCONV3A guest run was performed; this outcome is hosted/source qualified, not guest acceptance.

## Decision

The Server shell identity `gxos.shell.this-system` and its `This System` and
`Computer` aliases now resolve to the existing C# shell object
`gxos.shell.root`. The request is restricted to `OpenFolder` at `/` and uses
the existing C# application ID `gxos.builtin.files` and
`ComputerFilesApplicationFactory`.

The two operating systems keep their own application IDs and filesystems. The
Server opens `/` through its native virtual filesystem. C# opens `/` on its
currently active local mount and retains the existing mount lease. The mapping
establishes the same root-folder operation; it does not claim that the two
roots contain the same files. Server app ID `gxos.builtin.fileexplorer` is not
aliased to the C# app ID `gxos.builtin.files`.

## Checkout and provenance

| Checkout | State |
| --- | --- |
| `D:\dev\guideXOSUEFI_APP_MODEL` | Branch `APP_MODEL`; starting HEAD `8339891a1d9e22a0d663be3be74620f11ad4708b`; tracked worktree clean before this phase. Source/test implementation commit: `58282cf547ea523d14510db98b1d9b303e3bc3c5`. This report is committed separately on top of that implementation commit. |
| `D:\dev\guideXOSServer` | Read-only reference; branch `main`; HEAD `56057228c9b5ab1a1d313c776b0af0313e8c76e3`; tracked worktree unchanged. A pre-existing untracked `assets/Backgrounds/troncity.png` was left untouched. |

Pre-existing untracked test output directories were preserved. Generated
AMCONV3A build, ELF, audit, and hosted-test files remain under ignored or
untracked `out/` and test output paths and are not committed. The accepted
AMCONV2G R4R5 Candidate A and Candidate B packages were only read by
`--check-only` validation and were not overwritten. No branch switch, merge,
rebase, cherry-pick, push, QEMU, or QAC operation occurred.

## Verification status

| Behavior | Evidence class | Result |
| --- | --- | --- |
| C# Computer Files, typed Root, multiple Root instances, and RDSK v1/v2 mount-lease lifecycle | Guest verified before AMCONV3A | Accepted by AMCONV2G R4R6. That acceptance remains intact. |
| New Server `This System`/`Computer` identity mapping | Hosted verified | New hosted harness links the production compatibility adapter and passes all 18 mapping, unsupported-target, case-sensitivity, unknown-ID, and app-ID separation checks. |
| Server root operation and C# typed folder/factory/mount route | Source verified; production builds pass | The source contract validator checks Server dispatch, C# typed request projection, factory selection, local mount binding, and retained `MultiInstance` policy. The new alias was not exercised in a guest. |
| C# mount inspection, error paths, and lease cleanup | Hosted verified by existing regression suites | AMCONV2B/E/F hosted suites pass; these exercise production folder binding and v1/v2 mount lifetime behavior. |
| Server root implementation at runtime from this C# checkout | Unverified | Server was a read-only source reference; no Server binary or runtime was run. |
| Documents, Pictures, Music, Network, system panels, Desktop, Trash | Unsupported in this bridge | They remain explicit unsupported Server shell identities; no filesystem or panel mapping was added. |

## Updated Server/C# compatibility matrix

“Partially compatible” means the concepts overlap while at least one identity,
request, resource, or lifecycle contract remains platform-specific. The status
does not imply shared data or binary/API compatibility.

| Contract area | Server source behavior | C# source behavior | AMCONV3A assessment |
| --- | --- | --- | --- |
| Application IDs and registration | Manifest/registry entries include `gxos.builtin.fileexplorer`, `gxos.builtin.settings`, and `gxos.builtin.displayoptions`. The shell registry uses File Explorer as the handler for folder targets. | The C# catalog exposes `gxos.builtin.files` and its existing factory registration. Display Options is a distinct C# built-in identity. | **Partially compatible.** Keep `fileexplorer` and `files` distinct; no app-ID alias was added. Settings identities remain unresolved. |
| Shell-object identities | `gxos.shell.this-system` is `Root`, with target kind `FilesystemFolder`, path `/`, and File Explorer handler. `gxos.shell.files` is an `AppSystemPanel`; Documents/Pictures/Music/Network are folder targets; Settings/Control Panel are system panels; Desktop/Trash are virtual targets. | C# has `gxos.shell.root`, `gxos.shell.computerfiles`, typed folder/device/action/virtual target kinds, and the existing Server Files aliases. | **Partially compatible.** Only Server This System and its two aliases are newly mapped to C# Root. The prior Server Files mapping is unchanged. |
| Typed folder operation | `DesktopService::OpenFolder` inspects the requested virtual path, resolves a folder activation, and dispatches it to File Explorer. The root record itself does not create a directory. | `ModernShellAdapter` emits a typed `OpenFolder` shell request for `/`; `ApplicationShellServices` routes it to folder binding and then the Files factory. | **Compatible for the root-folder operation.** The Server identity is preserved in resolution input/matched-alias fields while the emitted target uses the C# canonical Root ID. |
| Filesystem resource | Server File Explorer validates and reads paths through the Server virtual filesystem. | C# acquires the active local mount, inspects the directory, and holds a lease for the window lifetime. The mapping makes no mount or filesystem changes. | **Platform-local resources.** Each OS opens its own `/`; matching path spelling is not evidence of matching contents. |
| Factory selection | Folder activation names `gxos.builtin.fileexplorer`; Server File Explorer validates the activation and starts through `ProcessTable::spawn`. | The typed request selects `gxos.builtin.files`, registered to `ComputerFilesApplicationFactory`. | **Operation-compatible; app identities and factory implementations remain distinct.** |
| Application-instance ownership and windows | The Server launch path creates process/runtime ownership under its process table and activation context. | C# uses a generation-safe `ApplicationInstanceRegistry`; Computer Files retains `MultiInstance`, and instances own their windows. Root launch reuses this policy. | **Partially compatible.** C# instance and window lifecycle is preserved; Server process identity is not projected into a C# instance ID. |
| Mount and termination lifetime | Server process/window cleanup follows Server process and desktop ownership. | C# folder bindings retain a mount lease; closing windows releases it under the existing instance lifecycle. | **Different lifetime models.** Existing C# lease cleanup is preserved and remains covered by v1/v2 hosted and guest evidence. |
| Shell services and errors | Desktop folder operations return `bool` with an error string and use Server activation/registry results. | Shell adapters and services use `LaunchRequest`, `LaunchResult`, and typed `LaunchErrorCode` results such as `MalformedRequest`, `UnsupportedTarget`, and `NotFound`. | **Partially compatible.** No error ABI or global service contract was introduced. |
| Associations | Server associations are registry/manifest backed and include handler availability and metadata. | C# retains its static bounded extension associations and separate document launch route. | **Partially compatible; unchanged.** The root-folder path does not fall back to document associations. |
| Common folders | Server Documents/Pictures/Music/Network point to `/Documents`, `/Pictures`, `/Music`, and `/Network`. | C# typed folder activation is available for its own Root target, but the Server identities and Server filesystem namespace are not bound to the C# mount by this change. | **Unsupported as Server mappings.** A Server folder path other than `/` is rejected or reported unsupported; no directories are created. |
| System panels | Server Settings targets DisplayOptions; Control Panel targets `gxos.builtin.controlpanel`. Server metadata also contains a separate unified Settings app identity. | C# has its own Display Options and shell-action/system-panel behavior. No matching Server panel dispatch was proven for this adapter. | **Unsupported.** Settings identity ambiguity and Control Panel remain open contract work. |
| Virtual shell objects | Server Desktop is a virtual object; Trash is a separate virtual target. | No equivalent C# target operation is established by this phase. | **Unsupported.** No Desktop or Trash mapping was added. |
| Unknown and invalid targets | Server desktop APIs return Server-specific errors. | Unknown targets remain `NotFound`; malformed input remains `MalformedRequest`; known unsupported Server objects remain `UnsupportedTarget`. A mapped Server root request with a value other than `/` is malformed. | **C# typed errors preserved.** Unknown IDs and Server app IDs do not become shell aliases. |

### Source evidence

Server evidence is from the read-only `main` checkout:

- `D:\dev\guideXOSServer\shell_object_registry.h:105-115` defines Desktop,
  This System, Files, Documents, Pictures, Music, Network, Settings, Control
  Panel, and Trash target kinds and paths.
- `D:\dev\guideXOSServer\built_in_app_metadata.h:112,125-126` records the
  distinct File Explorer, unified Settings, and Display Options app IDs.
- `D:\dev\guideXOSServer\desktop_service.cpp:5817,5897-5937` routes folder
  opens through path inspection, folder activation resolution, and dispatch.
- `D:\dev\guideXOSServer\file_explorer.cpp:522-639` validates the typed
  folder activation, checks its application ID and path, and starts the
  File Explorer process.
- `D:\dev\guideXOSServer\app_activation.h:18-28` defines the Server-owned
  activation context.

C# evidence is in this checkout:

- `guideXOS/OS/AppModel.cs:507-546` registers the C# Root and Computer Files
  shell objects.
- `guideXOS/OS/ModernAppModel.cs:977-1108,1447-1680` resolves shell targets,
  asserts the typed Root operation, preserves the input alias, rejects a
  widened Server root path, and keeps unsupported/unknown errors distinct.
- `guideXOS/OS/ServerShellObjectCompatibilityAdapter.cs` contains the
  explicit Server shell-ID map. It maps shell identities only, not app IDs.
- `guideXOS/OS/ApplicationShellServices.cs:364-460` routes folder targets to
  the folder binder and modern factory launch path.
- `guideXOS/OS/ApplicationFactories.cs:231-253,1129-1250` registers and
  implements `ComputerFilesApplicationFactory` under `gxos.builtin.files`.
- `guideXOS/OS/ShellFolderMountBinding.cs:10-84,142-228` acquires the active
  C# mount, validates the request, and inspects the target directory while
  retaining the existing lease behavior.
- `guideXOS/OS/ApplicationInstance.cs:642-770` applies the C# instance policy;
  `guideXOS/DefaultApps/ComputerFiles.cs:116-154` constructs the folder window
  from its bound request.

## Implemented compatibility behavior

`ServerShellObjectCompatibilityAdapter` now maps exactly these Server root
inputs to local C# `gxos.shell.root`:

- `gxos.shell.this-system`
- `This System`
- `Computer`

The shell adapter resolves those inputs through the existing Root descriptor
and emits an `OpenFolder` request to `/` for `gxos.builtin.files`. The original
input and matched alias remain available on the resolution. A Server-root
request for `/Documents` is rejected as `MalformedRequest`; Server Documents
and the other unsupported shell identities remain `UnsupportedTarget`. An
unknown ID remains `NotFound`. Matching remains case-sensitive.

The previous Server Files aliases still map to C#
`gxos.shell.computerfiles`. No document-association fallback, new registry,
global app-ID alias, filesystem mutation, factory, or instance policy was
introduced. Root launches continue through the existing active-mount binding,
Files factory, multi-instance policy, and lease cleanup paths.

## Hosted regressions and source checks

All checks below completed with zero reported failures. Source checks are
listed separately from hosted behavior tests; they do not claim GUI or guest
execution.

| Check | Result |
| --- | --- |
| `Tests/AMCONV3AServerRootTests` | 18 passed; links and tests the production Server-shell compatibility adapter. |
| `Tools/AMCONV3A/validate_amconv3a_contract.py` | 11/11 source-contract checks passed across Server and C# dispatch, typed route, factory, mount, policy, and unsupported cases. |
| AMCONV1 and AMCONV2B source regressions | 9/9 and 25/25 passed after updating them to follow the extracted adapter. |
| AMCONV2B folder binding/mount lifetime | 71 assertions passed. |
| AMCONV2D FAT inspection | 11 assertions passed. |
| AMCONV2E RDSK v1 inspection and Root binding | 32 assertions passed. |
| AMCONV2F RDSK v2 generator and hosted reader | 12 generator checks and 69 hosted assertions passed, including accepted Candidate B wallpaper reads. |
| AMCONV2G Root UI routing and chooser-close source/forensics | 21/21 and 28/28 passed. These are source/forensics checks, not a new guest run. |
| AMCONV2G services diagnostic and packaging | 11 service assertions and 4 packaging unit tests passed. |
| UEFI desktop interaction | 42 assertions passed. |
| Accepted R4R5 package validation | Candidate A RDSK v1 and Candidate B RDSK v2 both passed `validate_candidate_packages.py --check-only`. |

The new alias’s actual C# GUI launch and window-close path remains
guest-pending. Existing R4R6 guest verification applies to the C# Computer
Files and Root behavior that this adapter reuses; it does not establish guest
acceptance for the new Server aliases.

## Release builds and NativeAOT/ELF

The full Release compile runs completed before the final incremental
verification builds:

| Configuration | Accepted warning baseline | AMCONV3A result |
| --- | ---: | ---: |
| Release/AppModel | 137 warnings | 135 warnings, 0 errors |
| Release/AppRuntime | 141 warnings | 139 warnings, 0 errors |

Each result is two warnings below its accepted baseline. Comparing the
captured logs showed no new warning codes; the difference is from fewer
repeated SDK notices (`NETSDK1138` and `NETSDK1201`). Existing source warnings
remain. Subsequent incremental AppModel and AppRuntime compile checks both
completed with 0 warnings and 0 errors.

The supported NativeAOT AppRuntime publish completed with
`SkipISO=true`. It produced
`out/amconv3a-20261111/builds/nativeaot/publish/guideXOS.exe` (4,873,216
bytes) and a linker map. `pe_to_elf_v2.py` resolved `KMain` to
`0x1004E058` and generated
`out/amconv3a-20261111/builds/nativeaot/guideXOS-amconv3a.elf` (4,894,720
bytes). `check_elf.py` and an independent header/program-header check verified
ELF64, little-endian x86-64, eight `PT_LOAD` segments, and an entry point
inside a loaded segment. No forced unresolved-symbol option was present; the
native link completed without unresolved-symbol diagnostics. The existing
fixed-base linker argument remains in the project. The link reported
`LNK4281` for that fixed base.

An initial publish with the ISO post-step enabled reached native linking but
failed at ISO packaging because `boot/grub/i386-pc/eltorito.img` is absent.
The generated tracked ramdisk was restored immediately. The final publish
used the project’s `SkipISO` property and succeeded; no ISO or guest result is
claimed.

## Managed artifacts and package protection

Audit-only checks ran before and after the final incremental builds against
the accepted Candidate A v1 and Candidate B v2 ramdisk images. Each of the
four audits reported:

- 41 managed artifacts;
- descriptor agreement: 41/41;
- build/staging agreement: 41/41;
- ramdisk/staging agreement: 41/41;
- compiled allowlist agreement: 41/41.

CSV evidence is under `out/amconv3a-20261111/` as
`managed-artifacts-before-v1.csv`, `managed-artifacts-before-v2.csv`,
`managed-artifacts-after-v1.csv`, and `managed-artifacts-after-v2.csv`.
Existing R4R5 package candidate data and historical evidence were not
regenerated or edited.

## Unsupported capabilities retained

- Server Documents, Pictures, Music, and Network are not mapped into the C#
  active mount. Matching path names alone do not establish resource identity.
- Server Settings, Control Panel, Desktop, and Trash remain unsupported.
- Server File Explorer and C# Files app IDs remain distinct.
- No Server process/runtime ID is converted into a C# application-instance
  ID; C# retains its existing `MultiInstance` and window ownership policy.
- No shared error ABI, application registry, filesystem namespace, or
  system-panel service was added.
- The new Server aliases have no AMCONV3A guest acceptance.

## Recommended AMCONV3B scope

Run an isolated guest acceptance for this single compatibility route on fresh
AMCONV3B package outputs, leaving the accepted R4R5 packages untouched. Verify
that each of the three Server root inputs opens the C# Files window at the
active mount’s `/`, that the root listing is readable without mutation, and
that multiple Root windows keep the existing independent-instance and
mount-lease cleanup behavior. Exercise the accepted RDSK v1 and v2 paths if
the guest lane permits. Record any alias-specific failure before considering
common-folder mappings. Keep Documents, system panels, Desktop, and Trash
unsupported until their resource and operation contracts are separately
proven.

## Commit record

The source/test implementation ended at
`58282cf547ea523d14510db98b1d9b303e3bc3c5`. This report is committed as a
separate local documentation closeout on top of that implementation commit.
Nothing was pushed.
