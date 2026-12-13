using System;
using guideXOS.FS;
using guideXOS.GUI;
using guideXOS.Misc;

namespace guideXOS.FontTests {
    internal static class SettingsSaveContractChecks {
        private static int _checks;
        private static int _failures;

        internal static int Run() {
            _checks = 0;
            _failures = 0;
            CheckSuccessfulWriteAndSync();
            CheckWriteFailures();
            CheckSyncFailures();
            CheckAvailabilityAndMessages();
            CheckSerializedSettings();
            Console.WriteLine("Settings save contract checks: " + _checks +
                ", failures: " + _failures);
            return _failures;
        }

        private static void CheckSuccessfulWriteAndSync() {
            int writeCount = 0;
            int syncCount = 0;
            SettingsSaveResult result = SettingsSaveContract.Save(() => {
                writeCount++;
                return FatOperationResult.Success;
            }, () => {
                syncCount++;
                return FatOperationResult.Success;
            });
            Check(result.Succeeded && !result.IsError && result.WriteCompleted &&
                  writeCount == 1 && syncCount == 1 &&
                  result.UserMessage.IndexOf("Reboot restoration is unverified",
                      StringComparison.Ordinal) >= 0,
                  "success requires one successful write and one successful sync");
        }

        private static void CheckWriteFailures() {
            int syncCount = 0;
            SettingsSaveResult returnedFailure = SettingsSaveContract.Save(
                () => FatOperationResult.WriteFailure, () => {
                    syncCount++;
                    return FatOperationResult.Success;
                });
            Check(!returnedFailure.Succeeded && returnedFailure.IsError &&
                  !returnedFailure.WriteCompleted && syncCount == 0 &&
                  returnedFailure.UserMessage.IndexOf("were not saved",
                      StringComparison.Ordinal) >= 0,
                  "returned write failure is reported without sync or success");

            SettingsSaveResult thrownFailure = SettingsSaveContract.Save(
                () => { throw new InvalidOperationException("injected"); },
                () => FatOperationResult.Success);
            Check(!thrownFailure.Succeeded &&
                  thrownFailure.State == SettingsSaveState.WriteException &&
                  thrownFailure.IsError,
                  "write exception is reported as failure");

            SettingsSaveResult readOnly = SettingsSaveContract.Save(
                () => FatOperationResult.ReadOnly,
                () => FatOperationResult.Success);
            Check(!readOnly.Succeeded &&
                  readOnly.OperationResult == FatOperationResult.ReadOnly,
                  "read-only storage result is preserved for the UI");

            SettingsSaveResult unavailable = SettingsSaveContract.Save(
                () => FatOperationResult.NotMounted,
                () => FatOperationResult.Success);
            Check(!unavailable.Succeeded &&
                  unavailable.OperationResult == FatOperationResult.NotMounted,
                  "unavailable backing storage is reported");

            SettingsSaveResult missingParent = SettingsSaveContract.Save(
                () => FatOperationResult.NotFound,
                () => FatOperationResult.Success);
            Check(!missingParent.Succeeded &&
                  missingParent.OperationResult == FatOperationResult.NotFound,
                  "missing config directory or backing file is reported");

            SettingsSaveResult unsupportedStorage = SettingsSaveContract.Save(
                () => FatOperationResult.Unsupported,
                () => FatOperationResult.Success);
            Check(!unsupportedStorage.Succeeded &&
                  unsupportedStorage.UserMessage.IndexOf("Unsupported",
                      StringComparison.Ordinal) >= 0,
                  "storage without a reliable write result is not reported as success");

            bool partialBytesWritten = false;
            SettingsSaveResult incomplete = SettingsSaveContract.Save(() => {
                partialBytesWritten = true;
                return FatOperationResult.WriteFailure;
            }, () => FatOperationResult.Success);
            Check(partialBytesWritten && !incomplete.Succeeded &&
                  incomplete.State == SettingsSaveState.WriteFailed,
                  "incomplete write result cannot produce success");
        }

        private static void CheckSyncFailures() {
            SettingsSaveResult failedFlush = SettingsSaveContract.Save(
                () => FatOperationResult.Success,
                () => FatOperationResult.FlushFailure);
            Check(!failedFlush.Succeeded && failedFlush.WriteCompleted &&
                  failedFlush.State == SettingsSaveState.SyncFailed &&
                  failedFlush.UserMessage.IndexOf("persistence is unconfirmed",
                      StringComparison.Ordinal) >= 0,
                  "flush failure distinguishes accepted write from unconfirmed persistence");

            SettingsSaveResult unsupportedFlush = SettingsSaveContract.Save(
                () => FatOperationResult.Success,
                () => FatOperationResult.FlushUnsupported);
            Check(!unsupportedFlush.Succeeded && unsupportedFlush.WriteCompleted &&
                  unsupportedFlush.State == SettingsSaveState.SyncUnavailable,
                  "unsupported flush is represented as unconfirmed persistence");

            SettingsSaveResult absentSync = SettingsSaveContract.Save(
                () => FatOperationResult.Success, null);
            Check(!absentSync.Succeeded &&
                  absentSync.State == SettingsSaveState.SyncUnavailable,
                  "missing sync contract cannot be called success");

            SettingsSaveResult thrownFlush = SettingsSaveContract.Save(
                () => FatOperationResult.Success,
                () => { throw new InvalidOperationException("injected"); });
            Check(!thrownFlush.Succeeded && thrownFlush.WriteCompleted &&
                  thrownFlush.State == SettingsSaveState.SyncException,
                  "sync exception is reported as uncertain persistence");
        }

        private static void CheckAvailabilityAndMessages() {
            Check(!SettingsSaveContract.IsAvailable(true) &&
                  SettingsSaveContract.IsAvailable(false),
                  "Save Settings remains unavailable only in LiveMode");

            SettingsSaveResult readFailed = SettingsSaveContract.ReadFailed(
                FatOperationResult.ReadFailure);
            SettingsSaveResult liveMode = SettingsSaveContract.LiveMode();
            Check(readFailed.IsError &&
                  readFailed.State == SettingsSaveState.ReadFailed &&
                  liveMode.IsError &&
                  liveMode.State == SettingsSaveState.LiveMode,
                  "read and LiveMode restrictions have distinct UI outcomes");
        }

        private static void CheckSerializedSettings() {
            string[] keys = new string[] {
                "icon_size", "show_widgets_on_startup", "enable_fade_animations",
                "enable_window_slide_animations", "enable_auto_background_rotation",
                "background_rotation_interval_minutes", "font_provider", "font_size"
            };
            string[] values = new string[] {
                "48", "false", "true", "false", "true", "30", "truetype", "18"
            };
            string existing = "# guideXOS Configuration\n" +
                "owner=keep-me\nicon_size=16\ncustom_color=blue\n" +
                "font_provider=bitmap\nfont_size=20\n";
            string serialized = SharedSettingsConfig.Update(existing, keys, values);
            Check(serialized.IndexOf("owner=keep-me\n",
                      StringComparison.Ordinal) >= 0 &&
                  serialized.IndexOf("custom_color=blue\n",
                      StringComparison.Ordinal) >= 0 &&
                  serialized.IndexOf("icon_size=48\n",
                      StringComparison.Ordinal) >= 0 &&
                  serialized.IndexOf("font_provider=truetype\n",
                      StringComparison.Ordinal) >= 0 &&
                  serialized.IndexOf("font_size=18\n",
                      StringComparison.Ordinal) >= 0,
                  "serialization updates owned keys and retains unrelated settings");

            int[] sizes = new int[] { 12, 14, 16, 18, 20, 24 };
            bool sizesRoundTrip = true;
            for (int i = 0; i < sizes.Length; i++) {
                values[6] = "bitmap";
                values[7] = sizes[i].ToString();
                string bitmapText = SharedSettingsConfig.Update(existing, keys,
                    values);
                SharedFontProviderKind provider;
                int parsedSize;
                bool hasSettings;
                bool bitmapRead = SharedFontPreferenceConfig.TryRead(bitmapText,
                    out provider, out parsedSize, out hasSettings);
                bool validBitmap = bitmapRead && hasSettings &&
                    provider == SharedFontProviderKind.BitmapAtlas &&
                    parsedSize == sizes[i];
                values[6] = "truetype";
                string trueTypeText = SharedSettingsConfig.Update(existing, keys,
                    values);
                bool trueTypeRead = SharedFontPreferenceConfig.TryRead(trueTypeText,
                    out provider, out parsedSize, out hasSettings);
                bool validTrueType = trueTypeRead && hasSettings &&
                    provider == SharedFontProviderKind.TrueType &&
                    parsedSize == sizes[i];
                sizesRoundTrip = sizesRoundTrip && validBitmap && validTrueType;
            }
            Check(sizesRoundTrip,
                  "Bitmap and TrueType serialize all six supported font sizes");

            SharedFontProviderKind invalidProviderResult;
            int invalidProviderSize;
            bool hasInvalidProviderSettings;
            bool invalidProvider = SharedFontPreferenceConfig.TryRead(
                "font_provider=other\nfont_size=16\n", out invalidProviderResult,
                out invalidProviderSize, out hasInvalidProviderSettings);
            SharedFontProviderKind invalidSizeProvider;
            int invalidSizeFallback;
            bool hasInvalidSizeSettings;
            bool invalidSize = SharedFontPreferenceConfig.TryRead(
                "font_provider=truetype\nfont_size=13\n", out invalidSizeProvider,
                out invalidSizeFallback, out hasInvalidSizeSettings);
            Check(!invalidProvider && hasInvalidProviderSettings &&
                      invalidProviderResult == SharedFontProviderKind.BitmapAtlas &&
                      invalidProviderSize == 16 && !invalidSize &&
                  hasInvalidSizeSettings && invalidSizeProvider ==
                      SharedFontProviderKind.BitmapAtlas && invalidSizeFallback == 20,
                  "invalid saved provider and size retain Bitmap fallback");

            string fresh = SharedSettingsConfig.Update(string.Empty, keys, values);
            Check(fresh.StartsWith("# guideXOS Configuration\n",
                      StringComparison.Ordinal) &&
                  fresh.IndexOf("enable_fade_animations=", StringComparison.Ordinal) >= 0,
                  "new config serialization keeps the legacy header and setting keys");
        }

        private static void Check(bool condition, string description) {
            _checks++;
            if (condition) return;
            _failures++;
            Console.Error.WriteLine("SETTINGS SAVE FAIL: " + description);
        }
    }
}

namespace guideXOS.FS {
    // Hosted-only API contract shape. Production builds use the enum declared
    // by Kernel/FS/FAT.cs.
    public enum FatOperationResult : byte {
        Success = 0,
        NotMounted = 1,
        NotFound = 3,
        ReadFailure = 5,
        WriteFailure = 6,
        FlushUnsupported = 7,
        FlushFailure = 8,
        Unsupported = 9,
        ReadOnly = 10
    }
}
