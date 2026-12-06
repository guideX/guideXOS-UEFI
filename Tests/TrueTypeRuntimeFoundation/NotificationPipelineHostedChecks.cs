using System;
using System.Collections.Generic;
using System.Drawing;
using guideXOS;
using guideXOS.GUI;
using guideXOS.Graph;
using guideXOS.Kernel.Drivers;
using guideXOS.Misc;
using guideXOS.OS;

namespace guideXOS.FontTests {
    internal static class NotificationPipelineHostedChecks {
        private const uint Background = 0xFF18212Au;
        private static int _checks;
        private static int _failures;

        public static int Run(byte[] fontBytes) {
            _checks = 0;
            _failures = 0;
            IFont bitmapOwner = CreateBitmapFont(12);
            SharedTextFont bitmap = SharedTextFont.CreateDefaultBitmap(
                bitmapOwner);
            Check(bitmap != null && bitmap.IsAvailable &&
                  bitmap.Provider == SharedFontProviderKind.BitmapAtlas,
                  "notification pipeline uses the production Bitmap provider");

            TimerInterruptDispatchChecks.Run(Check);

            CheckServiceRejections();
            ulong bitmapHash = RunProvider("Bitmap", bitmap, bitmapOwner);

            TrueTypeFont renderer = null;
            SharedTextFont trueType = null;
            bool trueTypeReady = TrueTypeFont.TryCreate(fontBytes, 24,
                out renderer) && SharedTextFont.TrySelectTrueType(renderer,
                    bitmapOwner, out trueType);
            Check(trueTypeReady && trueType != null &&
                  trueType.Provider == SharedFontProviderKind.TrueType &&
                  trueType.FontSize == 24,
                  "notification pipeline initializes the production TrueType 24 px provider");
            ulong trueTypeHash = trueTypeReady
                ? RunProvider("TrueType24", trueType, bitmapOwner) : 0;
            Check(bitmapHash != 0 && trueTypeHash != 0 &&
                  bitmapHash != trueTypeHash,
                  "service-published toast pixels differ across Bitmap and TrueType 24 px");

            Console.WriteLine("FONTS9R1 notification pipeline checks: " +
                _checks + ", failures: " + _failures);
            return _failures;
        }

        private static void CheckServiceRejections() {
            NotificationManager.ResetForKernelBoot();
            CSharpApplicationNotificationService service =
                new CSharpApplicationNotificationService();
#if FONT_GUEST_QUALIFICATION
            BootConsole.ClearRecords();
#endif
            ApplicationNotificationRequest request =
                ApplicationNotificationRequest.Create("Hosted", "Body",
                    ApplicationNotificationSeverity.Info);
            ApplicationServiceResult invalidContext = service.Publish(
                new ApplicationServiceContext("Hosted", false), request);
            Check(invalidContext != null && !invalidContext.Succeeded &&
                  invalidContext.Code ==
                      ApplicationServiceResultCode.InvalidContext &&
                  NotificationManager.NotificationCount == 0,
                  "production notification service rejects invalid context before queue insertion");
#if FONT_GUEST_QUALIFICATION
            Check(Contains(BootConsole.Snapshot(), request.DiagnosticId,
                      "publication", "result=rejected reason=context"),
                  "invalid notification context records a correlated rejection reason");
            BootConsole.ClearRecords();
#endif

            ApplicationNotificationRequest invalidRequest =
                ApplicationNotificationRequest.Create(
                    new string('T', ApplicationNotificationRequest.MaxTitleLength + 1),
                    "Body", ApplicationNotificationSeverity.Info);
            ApplicationServiceResult invalidResult = service.Publish(
                new ApplicationServiceContext("Hosted"), invalidRequest);
            Check(invalidResult != null && !invalidResult.Succeeded &&
                  invalidResult.Code ==
                      ApplicationServiceResultCode.InvalidRequest &&
                  NotificationManager.NotificationCount == 0,
                  "production notification service rejects invalid request without queue insertion");
#if FONT_GUEST_QUALIFICATION
            Check(Contains(BootConsole.Snapshot(), invalidRequest.DiagnosticId,
                      "publication", "result=rejected reason=invalid-request"),
                  "invalid notification payload records a correlated rejection reason");
#endif
        }

        private static ulong RunProvider(string name, SharedTextFont font,
                                         IFont bitmapOwner) {
            NotificationManager.ResetForKernelBoot();
            Framebuffer.Graphics = new Graphics(320, 240, Background);
            WindowManager.font = bitmapOwner;
            WindowManager.ShellTextFont = font;
            WindowManager.ShellTextFontGeneration++;
            Timer.Ticks = 100;

            ApplicationServiceContext context =
                new ApplicationServiceContext("Calculator");
#if FONT_GUEST_QUALIFICATION
            BootConsole.ClearRecords();
#endif
            ApplicationNotificationRequest request =
                ApplicationNotificationRequest.Create("Calculator",
                    name + " hosted service notification",
                    ApplicationNotificationSeverity.Info);
            CSharpApplicationNotificationService service =
                new CSharpApplicationNotificationService();
#if FONT_GUEST_QUALIFICATION
            ApplicationNotificationDiagnostics.Record(request.DiagnosticId,
                "caller", "publish_invoked");
#endif
            ApplicationServiceResult result = service.Publish(context, request);
#if FONT_GUEST_QUALIFICATION
            ApplicationNotificationDiagnostics.Record(request.DiagnosticId,
                "caller", "publish_returned code=" + result.Code.ToString());
#endif
            Check(result != null && result.Succeeded &&
                  NotificationManager.NotificationCount == 1,
                  name + " production service publishes exactly one toast");

            NotificationManager.Update();
            Animator.AdvanceMostRecentAnimationToEnd();
            Framebuffer.Graphics = new Graphics(320, 240, Background);
            NotificationManager.Update();
            Graphics drawn = Framebuffer.Graphics;
            ulong drawnHash = drawn.PixelHash();
            Check(drawn.ChangedPixelCount > 0 &&
                  drawn.InvalidDrawAttempts == 0 && drawnHash != 0,
                  name + " production manager draws bounded pixels after activation");

#if FONT_GUEST_QUALIFICATION
            uint diagnosticId = request.DiagnosticId;
            uint[] scanout = new uint[drawn.Width * drawn.Height];
            for (int y = 0; y < drawn.Height; y++) {
                for (int x = 0; x < drawn.Width; x++) {
                    scanout[y * drawn.Width + x] = drawn.GetPoint(x, y);
                }
            }
            unsafe {
                fixed (uint* scanoutPixels = scanout) {
                    NotificationManager.RecordPresentationSample(
                        scanoutPixels, drawn.Width, drawn.Height);
                }
            }
            CheckTraceOrder(diagnosticId, name);
#endif

            Timer.Ticks = 1101;
            Framebuffer.Graphics = new Graphics(320, 240, Background);
            NotificationManager.Update();
            Check(NotificationManager.NotificationCount == 0,
                  name + " production manager expires the published notification");
#if FONT_GUEST_QUALIFICATION
            Check(Contains(BootConsole.Snapshot(), request.DiagnosticId,
                      "lifetime", "expired tick="),
                  name + " correlated trace records expiration");
#endif
            return drawnHash;
        }

#if FONT_GUEST_QUALIFICATION
        private static void CheckTraceOrder(uint id, string name) {
            string[] records = BootConsole.Snapshot();
            int request = Find(records, id, "request", "generated");
            int callerInvoke = Find(records, id, "caller", "publish_invoked");
            int service = Find(records, id, "service", "invoked operation=publish");
            int queue = Find(records, id, "queue", "inserted=yes");
            int publication = Find(records, id, "publication", "result=success");
            int font = Find(records, id, "font", "provider=");
            int layout = Find(records, id, "layout", "calculated");
            int activation = Find(records, id, "activation", "started");
            int lifetime = Find(records, id, "lifetime",
                "visible_interval_started");
            int draw = Find(records, id, "draw", "visible=yes");
            int submit = Find(records, id, "submit", "framebuffer_update=returned");
            int sample = Find(records, id, "scanout-sample", "matches_draw=yes");

            Check(request >= 0 && callerInvoke > request &&
                  service > callerInvoke && queue > service &&
                  publication > queue && font > publication &&
                  layout > font && activation > layout &&
                  lifetime > activation && draw > lifetime &&
                  submit > draw && sample > submit,
                  name + " correlated trace distinguishes request through scanout stages");
            if (request < 0 || callerInvoke <= request || service <= callerInvoke ||
                    queue <= service || publication <= queue ||
                    font <= publication || layout <= font ||
                    activation <= layout || lifetime <= activation ||
                    draw <= lifetime || submit <= draw ||
                    sample <= submit) {
                for (int i = 0; i < records.Length; i++)
                    Console.Error.WriteLine("FONT_NOTIFY_TEST_TRACE: " + records[i]);
            }
            Check(Contains(records, id, "lifetime", "visible_interval_started") &&
                  Contains(records, id, "scanout-sample", "draw_changed=yes"),
                  name + " trace records visible lifetime and changed framebuffer memory");
        }

        private static int Find(string[] records, uint id, string stage,
                                string fragment) {
            string prefix = "[FONT_NOTIFY] id=" + id.ToString() +
                " stage=" + stage + " ";
            for (int i = 0; i < records.Length; i++) {
                if (records[i].StartsWith(prefix, StringComparison.Ordinal) &&
                        records[i].Contains(fragment)) return i;
            }
            return -1;
        }

        private static bool Contains(string[] records, uint id, string stage,
                                     string fragment) {
            return Find(records, id, stage, fragment) >= 0;
        }
#endif

        private static IFont CreateBitmapFont(int size) {
            string charset = string.Empty;
            for (int code = 32; code <= 126; code++) charset += (char)code;
            Image atlas = new Image(charset.Length * size, size);
            for (int i = 0; i < charset.Length; i++) {
                char ch = charset[i];
                int inkWidth = ch == ' ' ? 0 :
                    ch == 'i' || ch == 'l' ? size / 4 :
                    ch == 'W' ? size - 1 : size / 2;
                if (ch != ' ' && inkWidth < 1) inkWidth = 1;
                for (int y = 1; y < size - 1; y++) {
                    for (int x = 0; x < inkWidth; x++) {
                        atlas.RawData[y * atlas.Width + i * size + x] =
                            unchecked((int)0xFFFFFFFFu);
                    }
                }
            }
            return new IFont(atlas, charset, size, false, 0, 0);
        }

        private static void Check(bool condition, string description) {
            _checks++;
            if (condition) return;
            _failures++;
            Console.Error.WriteLine("FONTS9R1 FAIL: " + description);
        }
    }
}
