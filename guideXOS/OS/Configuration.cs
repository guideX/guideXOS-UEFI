using guideXOS.FS;
using guideXOS.GUI;
using guideXOS.Misc;
using System;

namespace guideXOS.OS {
    /// <summary>
    /// System Configuration - saves and loads user settings
    /// Only functional when NOT in LiveMode
    /// </summary>
    internal static class Configuration {
        private const string ConfigFile = "/etc/guidexos/config.ini";
        private static readonly string[] SavedSettingKeys = new string[] {
            "icon_size",
            "show_widgets_on_startup",
            "enable_fade_animations",
            "enable_window_slide_animations",
            "enable_auto_background_rotation",
            "background_rotation_interval_minutes",
            "font_provider",
            "font_size"
        };
        
        private static bool _initialized = false;
        internal static SharedFontProviderKind FontProviderPreference {
            get; private set;
        } = SharedFontProviderKind.BitmapAtlas;
        internal static int TrueTypeFontSizePreference {
            get; private set;
        } = SharedTextFontSelection.DefaultTrueTypeFontSize;

        internal static bool SetFontPreferences(
                SharedFontProviderKind provider, int trueTypeSize) {
            if ((provider != SharedFontProviderKind.BitmapAtlas &&
                    provider != SharedFontProviderKind.TrueType) ||
                    !SharedTextFont.IsSupportedTrueTypeSize(trueTypeSize))
                return false;
            FontProviderPreference = provider;
            TrueTypeFontSizePreference = trueTypeSize;
            return true;
        }
        
        /// <summary>
        /// Initialize configuration system
        /// </summary>
        public static void Initialize() {
            if (_initialized) return;

            BootConsole.WriteLine("[CONFIG] Initializing configuration system...");
            
            if (SystemMode.IsLiveMode) {
                BootConsole.WriteLine("[CONFIG] LiveMode detected - settings will not be saved");
                _initialized = true;
                return;
            }
            
            // Load saved configuration
            LoadConfiguration();
            
            _initialized = true;
            BootConsole.WriteLine("[CONFIG] Configuration system initialized");
        }
        
        /// <summary>
        /// Load all configuration from disk
        /// </summary>
        public static void LoadConfiguration() {
            if (SystemMode.IsLiveMode) return;
            
            try {
                // Load UI settings
                LoadUISettings();
                BootConsole.WriteLine("[CONFIG] Configuration loaded from disk");
            } catch {
                BootConsole.WriteLine("[CONFIG] Error loading configuration");
            }
        }
        
        /// <summary>
        /// Save all configuration to disk
        /// </summary>
        internal static bool IsSaveSettingsAvailable =>
            SettingsSaveContract.IsAvailable(SystemMode.IsLiveMode);

        public static SettingsSaveResult SaveConfiguration() {
            if (!SettingsSaveContract.IsAvailable(SystemMode.IsLiveMode)) {
                SettingsSaveResult liveMode = SettingsSaveContract.LiveMode();
                BootConsole.WriteLine("[CONFIG] " + liveMode.UserMessage);
                return liveMode;
            }

            SettingsSaveResult result = SaveUISettings();
            if (result.Succeeded) {
                BootConsole.WriteLine("[CONFIG] Settings write and storage sync completed; reboot restoration is unverified");
            } else {
                BootConsole.WriteLine("[CONFIG] " + result.UserMessage);
            }
            return result;
        }
        
        /// <summary>
        /// Load UI settings from config file
        /// </summary>
        private static void LoadUISettings() {
            try {
                // FAT stores short names in uppercase. Resolve through the
                // filesystem's case-insensitive lookup used by reads.
                FatOperationResult result = File.TryReadAllBytes(ConfigFile, out byte[] data);
                if (result == FatOperationResult.NotFound) return;
                if (result != FatOperationResult.Success || data == null) {
                    BootConsole.WriteLine("[CONFIG] UI settings read failed");
                    return;
                }
                string content = GetStringFromBytes(data);
                data.Dispose();
                
                // Parse simple key=value pairs
                // Look for icon_size
                string iconSizeStr = FindValue(content, "icon_size=");
                if (iconSizeStr != null) {
                    int iconSize = ParseInt(iconSizeStr);
                    if (iconSize > 0) {
                        Desktop.SetIconSize(iconSize);
                    }
                    iconSizeStr.Dispose();
                }
                
                // Look for show_widgets_on_startup
                string widgetsStr = FindValue(content, "show_widgets_on_startup=");
                if (widgetsStr != null) {
                    bool show = ParseBool(widgetsStr);
                    UISettings.ShowWidgetsOnStartup = show;
                    widgetsStr.Dispose();
                }

                LoadFontSettings(content);
                
                content.Dispose();
                BootConsole.WriteLine("[CONFIG] UI settings loaded");
            } catch {
                BootConsole.WriteLine("[CONFIG] Error loading UI settings");
            }
        }
        
        /// <summary>
        /// Save UI settings to config file
        /// </summary>
        private static SettingsSaveResult SaveUISettings() {
            byte[] existingData = null;
            byte[] data = null;
            string existingContent = string.Empty;
            string content = null;
            FatOperationResult readResult;
            try {
                readResult = File.TryReadAllBytes(ConfigFile, out existingData);
            } catch {
                return SettingsSaveContract.ReadFailed(
                    FatOperationResult.ReadFailure);
            }
            if (readResult == FatOperationResult.Success) {
                if (existingData == null)
                    return SettingsSaveContract.ReadFailed(
                        FatOperationResult.ReadFailure);
                existingContent = GetStringFromBytes(existingData);
            } else if (readResult != FatOperationResult.NotFound) {
                return SettingsSaveContract.ReadFailed(readResult);
            }

            try {
                string[] values = new string[] {
                    Desktop.IconSize.ToString(),
                    UISettings.ShowWidgetsOnStartup ? "true" : "false",
                    UISettings.EnableFadeAnimations ? "true" : "false",
                    UISettings.EnableWindowSlideAnimations ? "true" : "false",
                    UISettings.EnableAutoBackgroundRotation ? "true" : "false",
                    UISettings.BackgroundRotationIntervalMinutes.ToString(),
                    FontProviderPreference == SharedFontProviderKind.TrueType
                        ? "truetype" : "bitmap",
                    TrueTypeFontSizePreference.ToString()
                };
                content = SharedSettingsConfig.Update(existingContent,
                    SavedSettingKeys, values);
                data = GetBytesFromString(content);
                return SettingsSaveContract.Save(
                    () => File.TryWriteAllBytes(ConfigFile, data),
                    () => File.TrySync());
            } catch {
                return SettingsSaveContract.SerializationFailed();
            } finally {
                if (existingData != null) existingData.Dispose();
                if (data != null) data.Dispose();
                if (existingContent != null) existingContent.Dispose();
                if (content != null) content.Dispose();
            }
        }

        private static void LoadFontSettings(string content) {
            SharedFontProviderKind provider;
            int trueTypeSize;
            bool hasFontSettings;
            SharedFontPreferenceConfig.TryRead(content, out provider,
                out trueTypeSize, out hasFontSettings);
            if (!hasFontSettings) return;

            // Invalid or partial values normalize to Bitmap and a supported
            // size in the parser. Older files with neither key keep defaults.
            if (!SetFontPreferences(provider, trueTypeSize)) {
                provider = SharedFontProviderKind.BitmapAtlas;
                trueTypeSize = SharedTextFontSelection.DefaultTrueTypeFontSize;
                SetFontPreferences(provider, trueTypeSize);
            }

            ApplyLoadedFontPreferences();
        }

        /// <summary>
        /// Apply the validated startup preference after the window manager has
        /// initialized its bitmap font and provider selector.
        /// </summary>
        internal static void ApplyLoadedFontPreferences() {
            if (SystemMode.IsLiveMode || WindowManager.font == null) return;

            if (FontProviderPreference == SharedFontProviderKind.TrueType) {
                if (!WindowManager.TrySelectShellTrueTypeFromResource(
                        TrueTypeFontSizePreference)) {
                    SetFontPreferences(SharedFontProviderKind.BitmapAtlas,
                        TrueTypeFontSizePreference);
                }
            } else {
                WindowManager.SelectBitmapShellTextFont();
            }
        }
        
        /// <summary>
        /// Find value after key= in content
        /// </summary>
        private static string FindValue(string content, string key) {
            if (content == null || key == null) return null;
            
            // Manual string search since IndexOf only takes char
            int idx = -1;
            for (int i = 0; i <= content.Length - key.Length; i++) {
                bool match = true;
                for (int j = 0; j < key.Length; j++) {
                    if (content[i + j] != key[j]) {
                        match = false;
                        break;
                    }
                }
                if (match) {
                    idx = i;
                    break;
                }
            }
            
            if (idx < 0) return null;
            
            int startIdx = idx + key.Length;
            int endIdx = startIdx;
            
            // Find end of line
            while (endIdx < content.Length && content[endIdx] != '\n' && content[endIdx] != '\r') {
                endIdx++;
            }
            
            if (endIdx > startIdx) {
                char[] value = new char[endIdx - startIdx];
                for (int i=0; i<value.Length; i++) value[i]=content[startIdx+i];
                string result = new string(value);
                value.Dispose();
                return result;
            }
            
            return null;
        }
        
        /// <summary>
        /// Parse integer from string
        /// </summary>
        private static int ParseInt(string str) {
            if (str == null || str.Length == 0) return 0;
            
            int result = 0;
            bool negative = false;
            int startIdx = 0;
            
            if (str[0] == '-') {
                negative = true;
                startIdx = 1;
            }
            
            for (int i = startIdx; i < str.Length; i++) {
                char c = str[i];
                if (c >= '0' && c <= '9') {
                    result = result * 10 + (c - '0');
                } else {
                    break; // Stop at first non-digit
                }
            }
            
            return negative ? -result : result;
        }
        
        /// <summary>
        /// Parse boolean from string
        /// </summary>
        private static bool ParseBool(string str) {
            if (str == null || str.Length == 0) return false;
            
            // Check for "true"
            if (str.Length >= 4) {
                char c0 = str[0];
                char c1 = str[1];
                char c2 = str[2];
                char c3 = str[3];
                
                // Convert to lowercase
                if (c0 >= 'A' && c0 <= 'Z') c0 = (char)(c0 + 32);
                if (c1 >= 'A' && c1 <= 'Z') c1 = (char)(c1 + 32);
                if (c2 >= 'A' && c2 <= 'Z') c2 = (char)(c2 + 32);
                if (c3 >= 'A' && c3 <= 'Z') c3 = (char)(c3 + 32);
                
                if (c0 == 't' && c1 == 'r' && c2 == 'u' && c3 == 'e') {
                    return true;
                }
            }
            
            // Check for "1"
            if (str.Length >= 1 && str[0] == '1') {
                return true;
            }
            
            return false;
        }
        
        /// <summary>
        /// Convert string to byte array (ASCII)
        /// </summary>
        private static byte[] GetBytesFromString(string str) {
            if (string.IsNullOrEmpty(str)) return new byte[0];
            
            byte[] data = new byte[str.Length];
            for (int i = 0; i < str.Length; i++) {
                data[i] = (byte)(str[i] & 0x7F);
            }
            return data;
        }
        
        /// <summary>
        /// Convert byte array to string (ASCII)
        /// </summary>
        private static string GetStringFromBytes(byte[] data) {
            if (data == null || data.Length == 0) return "";
            
            char[] chars = new char[data.Length];
            for (int i = 0; i < data.Length; i++) {
                chars[i] = (char)data[i];
            }
            return new string(chars);
        }
    }
}
