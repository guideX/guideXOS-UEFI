using guideXOS.GUI;

namespace guideXOS.OS {
    internal sealed class CSharpApplicationNotificationService :
            ApplicationNotificationService {
        public override ApplicationServiceResult Publish(
                ApplicationServiceContext context,
                ApplicationNotificationRequest request) {
#if FONT_GUEST_QUALIFICATION
            uint diagnosticId = request == null ? 0 : request.DiagnosticId;
            ApplicationNotificationDiagnostics.Record(diagnosticId, "service",
                "invoked operation=publish");
#endif
            ApplicationInstance instance;
            ApplicationServiceResult valid;
            if (!ApplicationServiceRegistry.TryValidateContext(
                    context, ApplicationServiceId.Notifications,
                    out instance, out valid)) {
#if FONT_GUEST_QUALIFICATION
                ApplicationNotificationDiagnostics.Record(diagnosticId,
                    "publication", "result=rejected reason=context code=" +
                    (valid == null ? "unknown" : valid.Code.ToString()));
#endif
                return valid;
            }
            if (request == null || !request.IsValid) {
#if FONT_GUEST_QUALIFICATION
                ApplicationNotificationDiagnostics.Record(diagnosticId,
                    "publication", "result=rejected reason=invalid-request");
#endif
                return ApplicationServiceResult.InvalidRequestResult();
            }
            NotificationLevel level =
                request.Severity == ApplicationNotificationSeverity.Error
                    ? NotificationLevel.Error : NotificationLevel.None;
#if FONT_GUEST_QUALIFICATION
            int queueCountBefore = NotificationManager.NotificationCount;
            NotificationManager.AddForApplication(
                context.ApplicationId, request.RenderedMessage, level,
                diagnosticId);
#else
            NotificationManager.AddForApplication(
                context.ApplicationId, request.RenderedMessage, level);
#endif
#if FONT_GUEST_QUALIFICATION
            int queueCountAfter = NotificationManager.NotificationCount;
            ApplicationNotificationDiagnostics.Record(diagnosticId,
                "publication", "result=success queue_inserted=" +
                (queueCountAfter > queueCountBefore ? "yes" : "no") +
                " queue_count=" + queueCountAfter.ToString());
#endif
            return ApplicationServiceResult.SuccessResult();
        }

        public override ApplicationServiceResult Clear(
                ApplicationServiceContext context) {
            ApplicationInstance instance;
            ApplicationServiceResult valid;
            if (!ApplicationServiceRegistry.TryValidateContext(
                    context, ApplicationServiceId.Notifications,
                    out instance, out valid)) return valid;
            NotificationManager.ClearForApplication(context.ApplicationId);
            return ApplicationServiceResult.SuccessResult();
        }
    }
}
