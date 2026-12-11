namespace guideXOS.OS {
    /// <summary>
    /// Bounded serial trace used only by the opt-in font qualification build.
    /// Normal production builds allocate no identifiers and emit no records.
    /// </summary>
    internal static class ApplicationNotificationDiagnostics {
#if FONT_GUEST_QUALIFICATION
        private const uint MaximumTraceRecords = 256;
        private static uint _nextRequestId;
        private static uint _recordCount;
        private static bool _limitReported;
#endif

        internal static uint NextRequestId() {
#if FONT_GUEST_QUALIFICATION
            // The freestanding kernel core library has no UInt32.MaxValue
            // member; keep this compile-time bound compatible with its API.
            if (_nextRequestId == 0xFFFFFFFFU) _nextRequestId = 0;
            _nextRequestId++;
            if (_nextRequestId == 0) _nextRequestId = 1;
            return _nextRequestId;
#else
            return 0;
#endif
        }

        internal static void Record(uint requestId, string stage,
                                    string details) {
#if FONT_GUEST_QUALIFICATION
            if (_recordCount >= MaximumTraceRecords) {
                if (!_limitReported) {
                    _limitReported = true;
                    guideXOS.BootConsole.WriteLine(
                        "[FONT_NOTIFY] stage=trace-limit reason=max-records-" +
                        MaximumTraceRecords.ToString());
                }
                return;
            }

            _recordCount++;
            if (stage == null) stage = "unknown";
            if (details == null) details = string.Empty;
            if (details.Length > 180) details = details.Substring(0, 180);
            guideXOS.BootConsole.WriteLine(
                "[FONT_NOTIFY] id=" + requestId.ToString() +
                " stage=" + stage + " " + details);
#endif
        }
    }
}
