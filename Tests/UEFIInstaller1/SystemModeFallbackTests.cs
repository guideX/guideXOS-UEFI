using System;
using System.Reflection;
using guideXOS.OS;

namespace guideXOS {
    internal static class BootConsole {
        public static string LastMessage;

        public static void WriteLine(string message) {
            LastMessage = message;
        }
    }
}

namespace guideXOS.FS {
    internal static class File {
        public static bool ExistsResult;
        public static int ExistsCalls;

        public static bool Exists(string path) {
            ExistsCalls++;
            return ExistsResult;
        }
    }
}

namespace guideXOS.OS {
    internal static class InstalledStorage {
        public static object Root => null;
        public static string RootDevice => "ramdisk";
    }
}

internal static class Program {
    private static int _checks;

    private static void Check(bool condition, string description) {
        if (!condition) throw new InvalidOperationException("FAIL: " + description);
        _checks++;
    }

    private static int Main() {
        guideXOS.FS.File.ExistsResult = true;
        SystemMode.DetectMode();
        Check(SystemMode.IsLiveMode,
              "configuration-file presence cannot establish Installed Mode");
        Check(SystemMode.BootDevice == "ramdisk",
              "unknown boot provenance remains identified as the ramdisk fallback");
        Check(guideXOS.FS.File.ExistsCalls == 0,
              "mode detection does not query /boot/config.txt");
        Check(guideXOS.BootConsole.LastMessage != null &&
              guideXOS.BootConsole.LastMessage.Contains("installed root not verified"),
              "boot log explains the conservative LiveMode classification");
        Check(typeof(SystemMode).GetMethod("ForceLiveMode",
              BindingFlags.Public | BindingFlags.Static) == null,
              "no test hook can force Installed Mode");

        Console.WriteLine("PASS: " + _checks + " SystemMode fail-safe checks passed.");
        return 0;
    }
}
