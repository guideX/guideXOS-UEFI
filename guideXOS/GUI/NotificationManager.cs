using guideXOS.Kernel.Drivers;
using System;
using System.Collections.Generic;
using guideXOS.Misc;
using guideXOS.OS;

namespace guideXOS.GUI {
    public enum NotificationLevel {
        None,
        Error
    }

    public class Notify {
        public int X, Y;
        public string Message;
        internal string SourceApplicationId;
        public NotificationLevel NotificationLevel;
        public int SWidth;
        public int SHeight;
        internal int AnimationWidth;

        public ulong DisposeUntil;
        public Animation ani;
        internal int LayoutFontGeneration = -1;
        internal int LayoutMaximumWidth = -1;
        internal string LayoutMessage;
#if FONT_GUEST_QUALIFICATION
        internal uint DiagnosticId;
        internal bool DiagnosticTextTailLogged;
        internal bool DiagnosticActivationLogged;
        internal bool DiagnosticLifetimeLogged;
        internal bool DiagnosticExpirationLogged;
        internal bool DiagnosticLayoutUnavailableLogged;
        internal int DiagnosticLastProviderGeneration = int.MinValue;
        internal int DiagnosticLastLayoutGeneration = int.MinValue;
        internal bool DiagnosticVisibleDrawLogged;
        internal bool DiagnosticOffscreenDrawLogged;
        internal bool DiagnosticSubmitLogged;
        internal bool DiagnosticOffscreenLogged;
        internal bool DiagnosticPresentationComplete;
        internal int DiagnosticPresentationAttempts;
        internal int DiagnosticDrawFrame;
        internal int DiagnosticDrawX;
        internal int DiagnosticDrawY;
        internal int DiagnosticDrawWidth;
        internal int DiagnosticDrawHeight;
        internal int DiagnosticVisibleX;
        internal int DiagnosticVisibleY;
        internal int DiagnosticVisibleWidth;
        internal int DiagnosticVisibleHeight;
        internal ulong DiagnosticDrawPriorHash;
        internal ulong DiagnosticDrawHash;
#endif

        public Notify(string msg, NotificationLevel level = NotificationLevel.None) {
            Initialize(msg, level, null, 0);
        }

        internal Notify(string msg, NotificationLevel level,
                        string sourceApplicationId) {
            Initialize(msg, level, sourceApplicationId, 0);
        }

        internal Notify(string msg, NotificationLevel level,
                        string sourceApplicationId, uint diagnosticId) {
            Initialize(msg, level, sourceApplicationId, diagnosticId);
        }

        private void Initialize(string msg, NotificationLevel level,
                                 string sourceApplicationId,
                                 uint diagnosticId) {
            DisposeUntil = 0;
            Message = msg ?? string.Empty;
            SourceApplicationId = sourceApplicationId;
            X = 0; Y = 0;
            SWidth = WindowManager.font == null ? 0 :
                WindowManager.font.MeasureString(Message);
            AnimationWidth = SWidth > int.MaxValue - NotificationManager.Threshold
                ? int.MaxValue - NotificationManager.Threshold : SWidth;
            SHeight = WindowManager.font == null ? 0 : WindowManager.font.FontSize;
            LayoutMessage = Message;
            NotificationLevel = level;
#if FONT_GUEST_QUALIFICATION
            DiagnosticId = diagnosticId;
#endif

            ani = new Animation()
            {
                MaximumValue = NotificationManager.Threshold + AnimationWidth,
                Stopped = true,
            };
            Animator.AddAnimation(ani);
        }

#if Kernel
        public override void Dispose() {
#else
        public void Dispose() {
#endif
            Message.Dispose();
            Animator.DisposeAnimation(ani);
#if Kernel
            base.Dispose();
#endif
        }
    }

    public static class NotificationManager {
        static List<Notify> Notifications;
        internal static int NotificationCount {
            get { return Notifications == null ? 0 : Notifications.Count; }
        }

        public static unsafe void Initialize() {
            Notifications = new();

            Add(new Notify("Welcome to guideX os"));
            //Add(new Nofity(Audio.HasAudioDevice ? "Info: Audio controller available" : "Warn: No audio controller found on this PC", Audio.HasAudioDevice ? NotificationLevel.None : NotificationLevel.Error));
            Add(new Notify(HID.Mouse ? "Info: USB mouse available" : "Warn: No USB mouse found on this PC", HID.Mouse ? NotificationLevel.None : NotificationLevel.Error));
            Add(new Notify(HID.Keyboard ? "Info: USB keyboard available" : "Warn: No USB keyboard found on this PC", HID.Keyboard ? NotificationLevel.None : NotificationLevel.Error));
            //if (VMwareTools.Available)
            //Add(new Nofity("VMware Tools is working", NotificationLevel.None));
        }

        internal static void ResetForKernelBoot() {
            // Previous boot objects may belong to a different allocator. Drop the root
            // without traversing or disposing the old notification and animation graph.
            Notifications = new List<Notify>();
        }

        public static void Add(Notify nofity) {
            if (Notifications != null) {
                Notifications.Add(nofity);
            }
        }

        /// <summary>
        /// Enqueue one service-created toast with an internal source tag.
        /// Notify and animation fields remain outside the application service
        /// contract.
        /// </summary>
        public static void AddForApplication(string applicationId,
                                             string message,
                                             NotificationLevel level) {
            AddForApplication(applicationId, message, level, 0);
        }

        internal static void AddForApplication(string applicationId,
                                               string message,
                                               NotificationLevel level,
                                               uint diagnosticId) {
            if (string.IsNullOrEmpty(applicationId)) {
#if FONT_GUEST_QUALIFICATION
                ApplicationNotificationDiagnostics.Record(diagnosticId,
                    "queue", "inserted=no reason=application-id-empty");
#endif
                return;
            }
            if (Notifications == null) Notifications = new();
            int countBefore = Notifications.Count;
            Notifications.Add(new Notify(message, level, applicationId,
                diagnosticId));
#if FONT_GUEST_QUALIFICATION
            ApplicationNotificationDiagnostics.Record(diagnosticId, "queue",
                "inserted=yes position=" + countBefore.ToString() +
                " queue_count=" + Notifications.Count.ToString());
#endif
        }

        /// <summary>
        /// Clear only service-created notifications from one application
        /// identity.  Legacy source-less notifications are preserved.
        /// </summary>
        public static void ClearForApplication(string applicationId) {
            if (Notifications == null || string.IsNullOrEmpty(applicationId)) return;
            for (int i = Notifications.Count - 1; i >= 0; i--) {
                Notify notification = Notifications[i];
                if (notification == null ||
                        notification.SourceApplicationId != applicationId) continue;
                Notifications.RemoveAt(i);
#if FONT_GUEST_QUALIFICATION
                ApplicationNotificationDiagnostics.Record(
                    notification.DiagnosticId, "lifetime",
                    "ended reason=application-clear");
#endif
                notification.Dispose();
            }
        }

        public const int Devide = 30;

        public const int Threshold = 50;

        public const int DisposeUntil = 1000;

        public static void Update() {
            if (Notifications == null) return;
            if (Framebuffer.Graphics == null) {
#if FONT_GUEST_QUALIFICATION
                for (int i = 0; i < Notifications.Count; i++) {
                    Notify pending = Notifications[i];
                    if (pending == null || pending.DiagnosticId == 0 ||
                            pending.DiagnosticLayoutUnavailableLogged) continue;
                    ApplicationNotificationDiagnostics.Record(
                        pending.DiagnosticId, "manager-update",
                        "skipped reason=graphics-null");
                    pending.DiagnosticLayoutUnavailableLogged = true;
                }
#endif
                return;
            }

            SharedTextFont selected = WindowManager.ShellTextFont;
            int fontGeneration = WindowManager.ShellTextFontGeneration;
#if FONT_GUEST_QUALIFICATION
            _diagnosticFrame++;
#endif
            int maximumTextWidth = Framebuffer.Width - Threshold;
            if (maximumTextWidth < 0) maximumTextWidth = 0;
            for (int i = 0; i < Notifications.Count; i++) {
                Notify notification = Notifications[i];
#if FONT_GUEST_QUALIFICATION
                if (notification != null && notification.DiagnosticId != 0 &&
                        notification.DiagnosticLastProviderGeneration !=
                            fontGeneration) {
                    string provider = selected == null ? "none" :
                        selected.Provider.ToString();
                    int fontSize = selected == null ? 0 : selected.FontSize;
                    ApplicationNotificationDiagnostics.Record(
                        notification.DiagnosticId, "font",
                        "provider=" + provider + " size=" + fontSize.ToString() +
                        " generation=" + fontGeneration.ToString());
                    notification.DiagnosticLastProviderGeneration =
                        fontGeneration;
                }
#endif
                RefreshTextBounds(notification, selected,
                    fontGeneration, maximumTextWidth);
            }

            if (Notifications.Count > 0) {
                var v = Notifications[0];
                if (v.X < (Threshold + v.AnimationWidth)) {
#if FONT_GUEST_QUALIFICATION
                    if (v.DiagnosticId != 0 &&
                            !v.DiagnosticActivationLogged) {
                        ApplicationNotificationDiagnostics.Record(
                            v.DiagnosticId, "activation",
                            "started queue_position=0 tick=" +
                            Timer.Ticks.ToString());
                        v.DiagnosticActivationLogged = true;
                    }
#endif
                    v.ani.Stopped = false;
                    v.X = v.ani.Value;
                }
            }

            if (Notifications.Count > 0) {
                var v = Notifications[0];
                if (v.X >= (Threshold + v.AnimationWidth)) {
                    if (v.DisposeUntil == 0) {
                        v.DisposeUntil = Timer.Ticks + DisposeUntil;
#if FONT_GUEST_QUALIFICATION
                        if (v.DiagnosticId != 0 &&
                                !v.DiagnosticLifetimeLogged) {
                            ApplicationNotificationDiagnostics.Record(
                                v.DiagnosticId, "lifetime",
                                "visible_interval_started tick=" +
                                Timer.Ticks.ToString() + " expires=" +
                                v.DisposeUntil.ToString());
                            v.DiagnosticLifetimeLogged = true;
                        }
#endif
                    }
                    if (Timer.Ticks > v.DisposeUntil) {
                        Notifications.Remove(v);
#if FONT_GUEST_QUALIFICATION
                        if (v.DiagnosticId != 0 &&
                                !v.DiagnosticExpirationLogged) {
                            ApplicationNotificationDiagnostics.Record(
                                v.DiagnosticId, "lifetime",
                                "expired tick=" + Timer.Ticks.ToString() +
                                " deadline=" + v.DisposeUntil.ToString());
                            v.DiagnosticExpirationLogged = true;
                        }
#endif
                        v.Dispose();
                    }
                }
            }

            int y = Devide * 2;
            for (int i = 0; i < Notifications.Count; i++) {
                var v = Notifications[i];

                long boxXValue = (long)Framebuffer.Width - v.X +
                    ((long)v.AnimationWidth - v.SWidth);
                if (boxXValue < int.MinValue) boxXValue = int.MinValue;
                if (boxXValue > int.MaxValue) boxXValue = int.MaxValue;
                int boxX = (int)boxXValue;
                int boxY = v.Y + y;
#if FONT_GUEST_QUALIFICATION
                int boxWidth = v.SWidth + Devide;
                int boxHeight = v.SHeight + Devide;
                int visibleX, visibleY, visibleWidth, visibleHeight;
                GetVisibleRect(boxX, boxY, boxWidth, boxHeight,
                    Framebuffer.Width, Framebuffer.Height,
                    out visibleX, out visibleY, out visibleWidth,
                    out visibleHeight);
                ulong drawPriorHash = v.DiagnosticId == 0 ? 0 :
                    HashGraphicsRegion(Framebuffer.Graphics, visibleX,
                        visibleY, visibleWidth, visibleHeight);
#endif
                Framebuffer.Graphics.FillRectangle(boxX, boxY,
                    v.SWidth + Devide, v.SHeight + Devide, 0xFF111111);
                Framebuffer.Graphics.DrawRectangle(boxX, boxY,
                    v.SWidth + Devide, v.SHeight + Devide, 0xFF222222);
                Framebuffer.Graphics.FillRectangle(boxX, boxY, 5,
                    v.SHeight + Devide,
                    v.NotificationLevel == NotificationLevel.None
                        ? 0xFF80B000 : 0xFFE74C3C);
                bool textDrawSucceeded = false;
                if (selected != null && v.SWidth > 0 && v.SHeight > 0) {
                    int textX = boxX + (Devide / 2);
                    int textY = boxY + (Devide / 2);
                    textDrawSucceeded = ShellTextSurfaceRenderer.DrawWrappedText(
                        Framebuffer.Graphics, selected, v.Message, textX,
                        textY, v.SWidth, 0, 0xFFFFFFFFu, textX, textY,
                        v.SWidth, v.SHeight, SharedTextAlignment.Left);
                }
#if FONT_GUEST_QUALIFICATION
                if (v.DiagnosticId != 0) {
                    int textX = boxX + (Devide / 2);
                    int textY = boxY + (Devide / 2);
                    if (!v.DiagnosticTextTailLogged) {
                        int messageLength = v.Message == null ? 0 :
                            v.Message.Length;
                        int tailCodeUnit = messageLength == 0 ? 0 :
                            v.Message[messageLength - 1];
                        ApplicationNotificationDiagnostics.Record(
                            v.DiagnosticId, "text-tail",
                            "stage=draw utf16_length=" +
                            messageLength.ToString() +
                            " tail_codeunit=" + tailCodeUnit.ToString());
                        v.DiagnosticTextTailLogged = true;
                    }
                    v.DiagnosticDrawFrame = _diagnosticFrame;
                    v.DiagnosticDrawX = boxX;
                    v.DiagnosticDrawY = boxY;
                    v.DiagnosticDrawWidth = boxWidth;
                    v.DiagnosticDrawHeight = boxHeight;
                    v.DiagnosticVisibleX = visibleX;
                    v.DiagnosticVisibleY = visibleY;
                    v.DiagnosticVisibleWidth = visibleWidth;
                    v.DiagnosticVisibleHeight = visibleHeight;
                    v.DiagnosticDrawPriorHash = drawPriorHash;
                    v.DiagnosticDrawHash = HashGraphicsRegion(
                        Framebuffer.Graphics, visibleX, visibleY,
                        visibleWidth, visibleHeight);
                    if (visibleWidth > 0 && visibleHeight > 0 &&
                            !v.DiagnosticVisibleDrawLogged) {
                        ApplicationNotificationDiagnostics.Record(
                            v.DiagnosticId, "draw",
                            "invoked=yes text_result=" +
                            (textDrawSucceeded ? "success" : "failed") +
                            " rect=" + boxX.ToString() + "," +
                            boxY.ToString() + "," + boxWidth.ToString() +
                            "," + boxHeight.ToString() + " clip=" +
                            textX.ToString() + "," + textY.ToString() +
                            "," + v.SWidth.ToString() + "," +
                            v.SHeight.ToString() + " visible=" +
                            "yes");
                        v.DiagnosticVisibleDrawLogged = true;
                    } else if ((visibleWidth <= 0 || visibleHeight <= 0) &&
                            !v.DiagnosticOffscreenDrawLogged) {
                        ApplicationNotificationDiagnostics.Record(
                            v.DiagnosticId, "draw",
                            "invoked=yes text_result=" +
                            (textDrawSucceeded ? "success" : "failed") +
                            " rect=" + boxX.ToString() + "," +
                            boxY.ToString() + "," + boxWidth.ToString() +
                            "," + boxHeight.ToString() + " visible=no");
                        v.DiagnosticOffscreenDrawLogged = true;
                    }
                }
#endif

                y += v.SHeight + Devide;
                y += Devide;
            }
        }

        private static void RefreshTextBounds(Notify notification,
                                              SharedTextFont selected,
                                              int fontGeneration,
                                              int maximumTextWidth) {
            if (notification == null) return;
            if (selected == null) {
#if FONT_GUEST_QUALIFICATION
                if (notification.DiagnosticId != 0 &&
                        notification.DiagnosticLastLayoutGeneration !=
                            fontGeneration) {
                    ApplicationNotificationDiagnostics.Record(
                        notification.DiagnosticId, "layout",
                        "failed reason=no-selected-font generation=" +
                        fontGeneration.ToString());
                    notification.DiagnosticLastLayoutGeneration =
                        fontGeneration;
                }
#endif
                return;
            }
            if (notification.LayoutFontGeneration == fontGeneration &&
                notification.LayoutMaximumWidth == maximumTextWidth &&
                object.ReferenceEquals(notification.LayoutMessage,
                                       notification.Message)) return;

            SharedTextMeasurement measurement;
            bool truncated;
            if (!ShellTextSurfaceRenderer.MeasureWrappedText(selected,
                    notification.Message, maximumTextWidth, 0,
                    out measurement, out truncated)) {
#if FONT_GUEST_QUALIFICATION
                if (notification.DiagnosticId != 0 &&
                        notification.DiagnosticLastLayoutGeneration !=
                            fontGeneration) {
                    ApplicationNotificationDiagnostics.Record(
                        notification.DiagnosticId, "layout",
                        "failed reason=measurement-rejected provider=" +
                        selected.Provider.ToString() + " max_width=" +
                        maximumTextWidth.ToString());
                    notification.DiagnosticLastLayoutGeneration =
                        fontGeneration;
                }
#endif
                return;
            }

            notification.SWidth = measurement.Width;
            notification.SHeight = measurement.Height;
            int oldAnimationWidth = notification.AnimationWidth;
            int oldMaximum = Threshold + oldAnimationWidth;
            int newAnimationWidth = measurement.Width;
            if (newAnimationWidth > int.MaxValue - Threshold)
                newAnimationWidth = int.MaxValue - Threshold;
            if (newAnimationWidth < 0) newAnimationWidth = 0;
            int newMaximum = Threshold + newAnimationWidth;
            if (notification.DisposeUntil == 0) {
                int oldValue = notification.ani == null ? 0 :
                    notification.ani.Value;
                if (oldValue < 0) oldValue = 0;
                if (oldValue > oldMaximum) oldValue = oldMaximum;
                int newValue = oldMaximum <= 0 ? 0 :
                    (int)((long)oldValue * newMaximum / oldMaximum);
                notification.X = newValue;
                if (notification.ani != null) {
                    notification.ani.Value = newValue;
                    notification.ani.MaximumValue = newMaximum;
                }
            } else {
                notification.X = newMaximum;
                if (notification.ani != null) {
                    notification.ani.Value = newMaximum;
                    notification.ani.MaximumValue = newMaximum;
                }
            }
            notification.AnimationWidth = newAnimationWidth;
            notification.LayoutFontGeneration = fontGeneration;
            notification.LayoutMaximumWidth = maximumTextWidth;
            notification.LayoutMessage = notification.Message;
#if FONT_GUEST_QUALIFICATION
            if (notification.DiagnosticId != 0 &&
                    notification.DiagnosticLastLayoutGeneration !=
                        fontGeneration) {
                ApplicationNotificationDiagnostics.Record(
                    notification.DiagnosticId, "layout",
                    "calculated provider=" + selected.Provider.ToString() +
                    " max_width=" + maximumTextWidth.ToString() +
                    " text_width=" + measurement.Width.ToString() +
                    " text_height=" + measurement.Height.ToString() +
                    " truncated=" + (truncated ? "yes" : "no"));
                notification.DiagnosticLastLayoutGeneration = fontGeneration;
            }
#endif
        }

#if FONT_GUEST_QUALIFICATION
        private static int _diagnosticFrame;
        private const int MaximumPresentationSamples = 4;

        /// <summary>
        /// Called only after Framebuffer.Update returns.  The checksum reads
        /// the framebuffer's scanout memory; it does not claim that a physical
        /// display or screenshot showed the pixels.
        /// </summary>
        public static unsafe void RecordPresentationSample(uint* scanout,
                int width, int height) {
            if (Notifications == null) return;
            for (int i = 0; i < Notifications.Count; i++) {
                Notify notification = Notifications[i];
                if (notification == null || notification.DiagnosticId == 0 ||
                        notification.DiagnosticDrawFrame != _diagnosticFrame ||
                        notification.DiagnosticPresentationComplete) continue;
                if (notification.DiagnosticVisibleWidth <= 0 ||
                        notification.DiagnosticVisibleHeight <= 0) {
                    if (!notification.DiagnosticOffscreenLogged) {
                        ApplicationNotificationDiagnostics.Record(
                            notification.DiagnosticId, "scanout-sample",
                            "deferred reason=notification-offscreen");
                        notification.DiagnosticOffscreenLogged = true;
                    }
                    continue;
                }
                if (!notification.DiagnosticSubmitLogged) {
                    ApplicationNotificationDiagnostics.Record(
                        notification.DiagnosticId, "submit",
                        "framebuffer_update=returned");
                    notification.DiagnosticSubmitLogged = true;
                }
                if (scanout == null) {
                    ApplicationNotificationDiagnostics.Record(
                        notification.DiagnosticId, "scanout-sample",
                        "failed reason=scanout-pointer-null");
                    notification.DiagnosticPresentationComplete = true;
                    continue;
                }
                if (width <= 0 || height <= 0) {
                    ApplicationNotificationDiagnostics.Record(
                        notification.DiagnosticId, "scanout-sample",
                        "failed reason=invalid-framebuffer-dimensions");
                    notification.DiagnosticPresentationComplete = true;
                    continue;
                }

                int visibleX, visibleY, visibleWidth, visibleHeight;
                GetVisibleRect(notification.DiagnosticDrawX,
                    notification.DiagnosticDrawY,
                    notification.DiagnosticDrawWidth,
                    notification.DiagnosticDrawHeight, width, height,
                    out visibleX, out visibleY, out visibleWidth,
                    out visibleHeight);
                ulong scanoutHash = HashScanoutRegion(scanout, width,
                    visibleX, visibleY, visibleWidth, visibleHeight);
                bool matchesDraw = scanoutHash ==
                    notification.DiagnosticDrawHash;
                notification.DiagnosticPresentationAttempts++;
                ApplicationNotificationDiagnostics.Record(
                    notification.DiagnosticId, "scanout-sample",
                    "attempt=" +
                    notification.DiagnosticPresentationAttempts.ToString() +
                    " rect=" + visibleX.ToString() + "," +
                    visibleY.ToString() + "," + visibleWidth.ToString() +
                    "," + visibleHeight.ToString() +
                    " draw_changed=" +
                    (notification.DiagnosticDrawHash !=
                     notification.DiagnosticDrawPriorHash ? "yes" : "no") +
                    " matches_draw=" + (matchesDraw ? "yes" : "no") +
                    " draw_hash=0x" +
                    notification.DiagnosticDrawHash.ToString("X16") +
                    " scanout_hash=0x" + scanoutHash.ToString("X16"));
                if (matchesDraw || notification.DiagnosticPresentationAttempts >=
                        MaximumPresentationSamples) {
                    notification.DiagnosticPresentationComplete = true;
                }
            }
        }

        private static void GetVisibleRect(int x, int y, int rectangleWidth,
                int rectangleHeight, int surfaceWidth, int surfaceHeight,
                out int visibleX, out int visibleY, out int visibleWidth,
                out int visibleHeight) {
            long left = x;
            long top = y;
            long right = left + rectangleWidth;
            long bottom = top + rectangleHeight;
            if (left < 0) left = 0;
            if (top < 0) top = 0;
            if (right > surfaceWidth) right = surfaceWidth;
            if (bottom > surfaceHeight) bottom = surfaceHeight;
            if (right <= left || bottom <= top) {
                visibleX = visibleY = visibleWidth = visibleHeight = 0;
                return;
            }
            visibleX = (int)left;
            visibleY = (int)top;
            visibleWidth = (int)(right - left);
            visibleHeight = (int)(bottom - top);
        }

        private static ulong HashGraphicsRegion(
                guideXOS.Graph.Graphics graphics, int x, int y,
                int width, int height) {
            if (graphics == null || width <= 0 || height <= 0) return 0;
            ulong hash = 14695981039346656037UL;
            for (int py = y; py < y + height; py++) {
                for (int px = x; px < x + width; px++) {
                    uint pixel = graphics.GetPoint(px, py);
                    hash = (hash ^ (byte)(pixel >> 24)) * 1099511628211UL;
                    hash = (hash ^ (byte)(pixel >> 16)) * 1099511628211UL;
                    hash = (hash ^ (byte)(pixel >> 8)) * 1099511628211UL;
                    hash = (hash ^ (byte)pixel) * 1099511628211UL;
                }
            }
            return hash;
        }

        private static unsafe ulong HashScanoutRegion(uint* scanout,
                int surfaceWidth, int x, int y, int width, int height) {
            if (scanout == null || width <= 0 || height <= 0) return 0;
            ulong hash = 14695981039346656037UL;
            for (int py = y; py < y + height; py++) {
                for (int px = x; px < x + width; px++) {
                    uint* pixelAddress = scanout +
                        (ulong)(uint)py * (ulong)(uint)surfaceWidth +
                        (ulong)(uint)px;
                    uint pixel = *pixelAddress;
                    hash = (hash ^ (byte)(pixel >> 24)) * 1099511628211UL;
                    hash = (hash ^ (byte)(pixel >> 16)) * 1099511628211UL;
                    hash = (hash ^ (byte)(pixel >> 8)) * 1099511628211UL;
                    hash = (hash ^ (byte)pixel) * 1099511628211UL;
                }
            }
            return hash;
        }
#endif
    }
}
