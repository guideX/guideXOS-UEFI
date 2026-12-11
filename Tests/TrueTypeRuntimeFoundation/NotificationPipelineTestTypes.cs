using System;
using System.Collections.Generic;

namespace guideXOS {
    /// <summary>Captures serial trace output from the linked production helper.</summary>
    public static class BootConsole {
        private static readonly List<string> _records = new List<string>();

        public static void WriteLine(string value) {
            _records.Add(value ?? string.Empty);
        }

        internal static string[] Snapshot() {
            return _records.ToArray();
        }

        internal static void ClearRecords() {
            _records.Clear();
        }
    }
}

namespace guideXOS.OS {
    public enum ApplicationServiceId {
        Notifications = 1
    }

    public enum ApplicationServiceResultCode {
        Success = 0,
        InvalidContext,
        InvalidRequest
    }

    public enum ApplicationNotificationSeverity {
        Info = 0,
        Error = 1
    }

    public sealed class ApplicationServiceContext {
        public string ApplicationId { get; private set; }
        public bool IsEligible { get; private set; }

        public static bool IsBoundedText(string value, int maximumLength,
                bool allowEmpty) {
            return value != null && value.Length <= maximumLength &&
                (allowEmpty || value.Length > 0);
        }

        public ApplicationServiceContext(string applicationId,
                                          bool isEligible = true) {
            ApplicationId = applicationId;
            IsEligible = isEligible;
        }
    }

    public sealed class ApplicationServiceResult {
        public ApplicationServiceResultCode Code { get; private set; }
        public bool Succeeded {
            get { return Code == ApplicationServiceResultCode.Success; }
        }

        private ApplicationServiceResult(ApplicationServiceResultCode code) {
            Code = code;
        }

        public static ApplicationServiceResult SuccessResult() {
            return new ApplicationServiceResult(
                ApplicationServiceResultCode.Success);
        }

        public static ApplicationServiceResult InvalidContextResult() {
            return new ApplicationServiceResult(
                ApplicationServiceResultCode.InvalidContext);
        }

        public static ApplicationServiceResult InvalidRequestResult() {
            return new ApplicationServiceResult(
                ApplicationServiceResultCode.InvalidRequest);
        }
    }

    public struct ApplicationServiceRequestHandle { }
    public sealed class ApplicationServiceResult<T> { }
    public sealed class ApplicationServiceRequestStatus<T> { }
    public sealed class OpenFileRequest { }
    public sealed class SaveFileRequest { }

    public sealed class ApplicationInstance { }

    public sealed class ApplicationNotificationRequest {
        public const int MaxTitleLength = 64;
        public const int MaxBodyLength = 256;

        public string Title { get; private set; }
        public string Body { get; private set; }
        public ApplicationNotificationSeverity Severity { get; private set; }
        public bool IsValid { get; private set; }
        public string RenderedMessage {
            get {
                if (string.IsNullOrEmpty(Body)) return Title ?? string.Empty;
                if (string.IsNullOrEmpty(Title)) return Body;
                return Title + ": " + Body;
            }
        }
#if FONT_GUEST_QUALIFICATION
        internal uint DiagnosticId { get; private set; }
#endif

        private ApplicationNotificationRequest(string title, string body,
                ApplicationNotificationSeverity severity) {
            Title = title ?? string.Empty;
            Body = body ?? string.Empty;
            Severity = severity;
            IsValid = title != null && title.Length > 0 &&
                title.Length <= MaxTitleLength && body != null &&
                body.Length <= MaxBodyLength &&
                (severity == ApplicationNotificationSeverity.Info ||
                 severity == ApplicationNotificationSeverity.Error);
#if FONT_GUEST_QUALIFICATION
            DiagnosticId = ApplicationNotificationDiagnostics.NextRequestId();
            ApplicationNotificationDiagnostics.Record(DiagnosticId,
                "request", "generated title_length=" + Title.Length.ToString() +
                " body_length=" + Body.Length.ToString() +
                " severity=" + severity.ToString() + " valid=" +
                (IsValid ? "yes" : "no"));
#endif
        }

        public static ApplicationNotificationRequest Create(string title,
                string body, ApplicationNotificationSeverity severity) {
            return new ApplicationNotificationRequest(title, body, severity);
        }
    }

    public abstract class ApplicationNotificationService {
        public abstract ApplicationServiceResult Publish(
            ApplicationServiceContext context,
            ApplicationNotificationRequest request);
        public abstract ApplicationServiceResult Clear(
            ApplicationServiceContext context);
    }

    internal static class ApplicationServiceRegistry {
        internal static bool TryValidateContext(
                ApplicationServiceContext context,
                ApplicationServiceId serviceId,
                out ApplicationInstance instance,
                out ApplicationServiceResult result) {
            instance = null;
            if (serviceId != ApplicationServiceId.Notifications ||
                    context == null || !context.IsEligible ||
                    string.IsNullOrEmpty(context.ApplicationId)) {
                result = ApplicationServiceResult.InvalidContextResult();
                return false;
            }
            instance = new ApplicationInstance();
            result = ApplicationServiceResult.SuccessResult();
            return true;
        }
    }
}
