namespace guideXOS.OS {
    /// <summary>Identity rules shared by target selection and write authorization.</summary>
    internal static class InstallationPolicy {
        internal const string DisposableSerial = "GXIN2DISPOSABLE";
        internal static bool Eligible(string serial,string model,ulong blocks,uint blockSize,
                int serialMatches,bool isBootDevice) =>
            !isBootDevice && serialMatches == 1 && serial == DisposableSerial &&
            model == "QEMU HARDDISK" && blockSize == 512 &&
            blocks >= 786500UL && blocks <= 0xFFFFFFFFUL;
        internal static bool Same(string serial,string model,ulong blocks,uint blockSize,
                string currentSerial,string currentModel,ulong currentBlocks,uint currentBlockSize) =>
            serial == currentSerial && model == currentModel &&
            blocks == currentBlocks && blockSize == currentBlockSize;
    }
}
