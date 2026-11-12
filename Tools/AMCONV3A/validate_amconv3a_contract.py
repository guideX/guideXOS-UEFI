#!/usr/bin/env python3
"""Check the AMCONV3A Server-root-to-C#-Root source contract."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def method_body(source: str, signature: str) -> str | None:
    match = re.search(signature, source)
    if match is None:
        return None
    opening = source.find("{", match.end())
    if opening < 0:
        return None
    depth = 1
    for index in range(opening + 1, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1 : index]
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    parser.add_argument("--server-root", type=Path, default=Path("D:/dev/guideXOSServer"))
    args = parser.parse_args()
    repo = args.repo_root.resolve()
    server = args.server_root.resolve()

    def read(root: Path, relative: str) -> str:
        return (root / relative).read_text(encoding="utf-8-sig")

    modern = read(repo, "guideXOS/OS/ModernAppModel.cs")
    compatibility = read(
        repo, "guideXOS/OS/ServerShellObjectCompatibilityAdapter.cs"
    )
    shell_objects = read(repo, "guideXOS/OS/AppModel.cs")
    services = read(repo, "guideXOS/OS/ApplicationShellServices.cs")
    factories = read(repo, "guideXOS/OS/ApplicationFactories.cs")
    binding = read(repo, "guideXOS/OS/ShellFolderMountBinding.cs")
    model_tests = read(repo, "Tests/AMCONV3AServerRootTests/Program.cs")
    server_registry = read(server, "shell_object_registry.h")
    server_service = read(server, "desktop_service.cpp")
    server_explorer = read(server, "file_explorer.cpp")

    modern_shell = modern[modern.index("public static class ModernShellAdapter") :]
    compatibility_map = method_body(
        compatibility, r"internal static bool TryMapToCSharpShellId\s*\("
    )
    shell_object_open = method_body(
        services, r"private static LaunchResult OpenShellObject\s*\("
    )
    prepared_folder_launch = method_body(
        services, r"private static LaunchResult LaunchPreparedFolderRequest\s*\("
    )
    folder_binding_validation = method_body(
        binding, r"private static bool ValidateFolderRequest\s*\("
    )
    files_factory = factories[factories.index("internal sealed class ComputerFilesApplicationFactory") :]
    server_root_dispatch = method_body(
        server_service, r"bool DesktopService::OpenFolder\s*\("
    )

    checks: list[tuple[str, bool]] = [
        (
            "Server This System is exactly a filesystem-folder root target",
            '"gxos.shell.this-system"' in server_registry
            and 'ShellObjectTargetKind::FilesystemFolder, "/"' in server_registry,
        ),
        (
            "Server root dispatch opens a folder and does not create the root target",
            server_root_dispatch is not None
            and "FileExplorer::InspectVirtualPath" in server_root_dispatch
            and "ResolveFolderActivation" in server_root_dispatch
            and "dispatchFolderActivation" in server_root_dispatch
            and '"/"' not in server_root_dispatch,
        ),
        (
            "Server File Explorer consumes a typed owned folder activation",
            'activation.kind != AppActivationKind::Folder' in server_explorer
            and 'activation.appId != "gxos.builtin.fileexplorer"' in server_explorer
            and "activation.folderPath" in server_explorer,
        ),
        (
            "Server root ID and aliases map only to the C# Root shell identity",
            all(
                token in compatibility
                for token in (
                    'input == "gxos.shell.this-system"',
                    'input == "This System"',
                    'input == "Computer"',
                    'CSharpRootShellId = "gxos.shell.root"',
                )
            )
            and compatibility_map is not None
            and '"gxos.shell.documents"' not in compatibility_map,
        ),
        (
            "C# Root projects to OpenFolder at slash with the Files app ID",
            'resolution.ShellId == "gxos.shell.root"' in modern_shell
            and "ApplicationShellOperation.OpenFolder" in modern_shell
            and 'handlerAppId = "gxos.builtin.files"' in modern_shell
            and 'canonicalFolderPath != "/"' in modern_shell
            and "LaunchRequest.ForShellObject" in modern_shell,
        ),
        (
            "Shell service routes folders through the registered Files factory",
            shell_object_open is not None
            and "LaunchPreparedFolderRequest(request)" in shell_object_open
            and prepared_folder_launch is not None
            and "TryBindFolderRequest" in prepared_folder_launch
            and "LaunchModern(request)" in prepared_folder_launch
            and 'RegisterInitial("gxos.builtin.files",' in factories
            and "new ComputerFilesApplicationFactory()" in factories,
        ),
        (
            "Folder binding acquires and validates only the local C# mount",
            folder_binding_validation is not None
            and 'request.SourceShellObjectId != "gxos.shell.root"' in folder_binding_validation
            and 'request.TargetAppId != "gxos.builtin.files"' in folder_binding_validation
            and "TryAcquireActive" in binding
            and "InspectDirectory" in binding,
        ),
        (
            "Server root projection preserves app-instance MultiInstance policy",
            'files.ShellPolicy.InstancePolicy ==\n' in modern
            and "ApplicationInstancePolicy.MultiInstance" in modern
            and "InstancePolicy.MultiInstance" in modern,
        ),
        (
            "Documents and Server panels or virtual objects remain unsupported",
            all(
                token in compatibility
                for token in (
                    '"gxos.shell.documents"',
                    '"gxos.shell.settings"',
                    '"gxos.shell.control-panel"',
                    '"gxos.shell.desktop"',
                    '"gxos.shell.trash-open"',
                )
            )
            and "serverNonRootFolderBindingUnsupported" in modern,
        ),
        (
            "Server root requests preserve typed result and reject path widening",
            "Server This System only identifies the root folder" in modern_shell
            and "LaunchErrorCode.MalformedRequest" in modern_shell
            and "LaunchErrorCode.UnsupportedTarget" in modern_shell
            and "LaunchErrorCode.NotFound" in modern_shell,
        ),
        (
            "Hosted compatibility regression covers exact and unknown identities",
            "CheckServerRootIdentity(\"gxos.shell.this-system\")" in model_tests
            and '"Computer"' in model_tests
            and '"gxos.shell.documents"' in model_tests
            and '"gxos.shell.not-real"' in model_tests
            and "case-sensitive" in model_tests,
        ),
    ]

    failures = 0
    for index, (label, passed) in enumerate(checks, start=1):
        status = "PASS" if passed else "FAIL"
        print(f"AMCONV3A_SOURCE_CHECK_{index:02d}={status}: {label}")
        if not passed:
            failures += 1
    print(f"AMCONV3A_SOURCE_CHECKS={len(checks) - failures}/{len(checks)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
