namespace guideXOS.OS {
    /// <summary>
    /// Explicit bridge for Server shell identities whose operation is backed by
    /// an equivalent C# shell object. The bridge preserves each platform's app
    /// IDs and never treats a shell target as a global application alias.
    /// </summary>
    internal static class ServerShellObjectCompatibilityAdapter {
        internal const string CSharpFilesShellId =
            "gxos.shell.computerfiles";
        internal const string CSharpRootShellId = "gxos.shell.root";

        internal static bool TryMapToCSharpShellId(string input,
                                                   out string csharpShellId) {
            csharpShellId = null;
            if (input == "gxos.shell.files" || input == "Files" ||
                    input == "File Manager" || input == "FileExplorer") {
                csharpShellId = CSharpFilesShellId;
                return true;
            }
            if (input == "gxos.shell.this-system" ||
                    input == "This System" || input == "Computer") {
                csharpShellId = CSharpRootShellId;
                return true;
            }
            return false;
        }

        internal static bool IsKnownUnsupportedServerObject(string input) {
            return input == "gxos.shell.desktop" ||
                input == "Desktop" || input == "Desktop Home" ||
                input == "Go to Desktop" ||
                input == "gxos.shell.documents" || input == "Documents" ||
                input == "gxos.shell.pictures" || input == "Pictures" ||
                input == "gxos.shell.music" || input == "Music" ||
                input == "gxos.shell.network" || input == "Network" ||
                input == "gxos.shell.settings" || input == "Settings" ||
                input == "System Settings" || input == "Display Options" ||
                input == "Display Settings" || input == "Desktop Background" ||
                input == "Wallpaper" ||
                input == "gxos.shell.control-panel" ||
                input == "Control Panel" ||
                input == "gxos.shell.trash-open" || input == "Trash";
        }
    }
}
