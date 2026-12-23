namespace guideXOS.OS {
    /// <summary>
    /// System Mode Detection - determines if OS is running in LiveMode or Installed Mode
    /// Until the bootloader provides verified boot-device provenance and the
    /// kernel mounts a writable root volume, the only safe classification is
    /// LiveMode. A configuration file in the ramdisk is not installation proof.
    /// </summary>
    internal static class SystemMode {
        private static bool _isLiveMode = true;
        private static bool _detected = false;
        private const string LiveBootDevice = "ramdisk";
        private static string _bootDevice = LiveBootDevice;
        
        /// <summary>
        /// True until the boot path and a writable installed root are verified.
        /// </summary>
        public static bool IsLiveMode {
            get {
                if (!_detected) {
                    DetectMode();
                }
                return _isLiveMode;
            }
        }
        
        /// <summary>
        /// Verified installed root identity, or the safe LiveMode fallback.
        /// </summary>
        public static string BootDevice => _bootDevice;
        
        /// <summary>
        /// Detect if system is running in LiveMode or Installed mode
        /// Called automatically on first access to IsLiveMode
        /// </summary>
        public static void DetectMode() {
            if (_detected) return;
            
            _isLiveMode = InstalledStorage.Root == null;
            _bootDevice = _isLiveMode ? LiveBootDevice : InstalledStorage.RootDevice;
            BootConsole.WriteLine(_isLiveMode
                ? "[BOOT] System Mode: LiveMode (installed root not verified)"
                : "[BOOT] System Mode: Installed (writable root verified)");
            _detected = true;
        }
    }
}
