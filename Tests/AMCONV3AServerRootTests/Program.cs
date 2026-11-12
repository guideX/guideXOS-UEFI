using System;
using guideXOS.OS;

internal static class Program {
    private static int _passed;
    private static int _failed;

    private static int Main() {
        CheckServerRootIdentity("gxos.shell.this-system");
        CheckServerRootIdentity("This System");
        CheckServerRootIdentity("Computer");

        CheckMappedIdentity("gxos.shell.files", "gxos.shell.computerfiles");
        CheckMappedIdentity("Files", "gxos.shell.computerfiles");
        CheckMappedIdentity("File Manager", "gxos.shell.computerfiles");
        CheckMappedIdentity("FileExplorer", "gxos.shell.computerfiles");

        CheckKnownUnsupported("gxos.shell.documents");
        CheckKnownUnsupported("gxos.shell.pictures");
        CheckKnownUnsupported("gxos.shell.music");
        CheckKnownUnsupported("gxos.shell.network");
        CheckKnownUnsupported("gxos.shell.settings");
        CheckKnownUnsupported("gxos.shell.control-panel");
        CheckKnownUnsupported("gxos.shell.desktop");
        CheckKnownUnsupported("gxos.shell.trash-open");

        string mapped;
        Check(!ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                "computer", out mapped) && mapped == null,
            "compatibility aliases remain case-sensitive");
        Check(!ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                "gxos.shell.not-real", out mapped) && mapped == null &&
                !ServerShellObjectCompatibilityAdapter
                    .IsKnownUnsupportedServerObject("gxos.shell.not-real"),
            "unknown Server IDs remain unknown");
        Check(!ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                "gxos.builtin.fileexplorer", out mapped) && mapped == null,
            "Server app IDs are not global shell aliases");

        Console.WriteLine("AMCONV3A Server root hosted checks: {0} passed, {1} failed",
            _passed, _failed);
        return _failed == 0 ? 0 : 1;
    }

    private static void CheckServerRootIdentity(string input) {
        string mapped;
        Check(ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                input, out mapped) && mapped == "gxos.shell.root" &&
                !ServerShellObjectCompatibilityAdapter
                    .IsKnownUnsupportedServerObject(input),
            input + " maps explicitly to the local C# Root identity");
    }

    private static void CheckMappedIdentity(string input, string expected) {
        string mapped;
        Check(ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                input, out mapped) && mapped == expected,
            input + " maps to " + expected);
    }

    private static void CheckKnownUnsupported(string input) {
        string mapped;
        Check(!ServerShellObjectCompatibilityAdapter.TryMapToCSharpShellId(
                input, out mapped) && mapped == null &&
                ServerShellObjectCompatibilityAdapter
                    .IsKnownUnsupportedServerObject(input),
            input + " remains unsupported");
    }

    private static void Check(bool passed, string description) {
        if (passed) {
            _passed++;
        } else {
            _failed++;
            Console.Error.WriteLine("FAIL: " + description);
        }
    }
}
