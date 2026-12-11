using System;
using guideXOS.OS;

namespace guideXOS.FontTests {
    internal static class FileDialogPathOwnershipChecks {
        private static int _checks;
        private static int _failures;

        internal static int Run() {
            _checks = 0;
            _failures = 0;

            const string expected = "Programs/notes.txt";
            string borrowedPath = new string(expected.ToCharArray());
            ApplicationFileDialogResult result =
                ApplicationFileDialogResult.From(
                    ApplicationFileDialogOutcome.Selected, borrowedPath);
            Check(result.IsValid && result.SelectedPath == expected &&
                  !object.ReferenceEquals(result.SelectedPath, borrowedPath),
                  "selected path results own a copy of callback text");

            string oversizePath = new string('x',
                ApplicationFileDialogResult.MaxSelectedPathLength + 1);
            ApplicationFileDialogResult oversize =
                ApplicationFileDialogResult.From(
                    ApplicationFileDialogOutcome.Selected, oversizePath);
            Check(!oversize.IsValid && oversize.SelectedPath.Length == 0,
                  "oversize paths are rejected before result copying");

            Console.WriteLine("FONTS9R3 file-dialog ownership checks: " +
                _checks + ", failures: " + _failures);
            return _failures;
        }

        private static void Check(bool condition, string name) {
            _checks++;
            if (condition) return;
            _failures++;
            Console.WriteLine("FAIL: " + name);
        }
    }
}
