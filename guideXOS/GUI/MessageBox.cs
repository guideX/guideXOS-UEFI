using guideXOS.GUI;
using guideXOS.Kernel.Drivers;
using guideXOS.Kernel.Drivers.Input;
using guideXOS.Misc;
using System;
using System.Windows.Forms;
namespace guideXOS.GUI {
    /// <summary>
    /// Message Box
    /// </summary>
    internal class MessageBox : Window {
        private const int HorizontalPadding = 12;
        private const int VerticalPadding = 12;
        private const int MaximumWindowWidth = 640;
        private const int TaskbarHeight = 40;

        /// <summary>
        /// Message
        /// </summary>
        string _message;
        private System.Action _serviceCloseCallback;
        private bool _serviceCallbackRaised;
        private IFont _bitmapFallbackSource;
        private SharedTextFont _bitmapFallbackFont;
        private bool _serviceDialog;
        private Window _servicePreviousForeground;
        private bool _serviceAcknowledgePressed;
        private int _serviceButtonX;
        private int _serviceButtonY;
        private int _serviceButtonWidth;
        private int _serviceButtonHeight;
        private int _serviceMaximumScrollLine;
        private int _serviceVisibleLineCount;
        private int _serviceScrollLine;

        private const int ServiceButtonWidth = 72;
        private const int ServiceButtonHeight = 28;
        private const int ServiceFooterGap = 8;
        // The Cosmos ConsoleKey enum names these Up/Down/Space; their byte
        // values match the standard .NET UpArrow/DownArrow/Spacebar keys used
        // by the hosted regression build.
        private const ConsoleKey ServiceScrollUpKey = (ConsoleKey)38;
        private const ConsoleKey ServiceScrollDownKey = (ConsoleKey)40;
        private const ConsoleKey ServiceAcknowledgeKey = (ConsoleKey)32;
        /// <summary>
        /// Constructor
        /// </summary>
        /// <param name="X"></param>
        /// <param name="Y"></param>
        public MessageBox(int X, int Y) : base(X, Y, 200, WindowManager.font.FontSize * 2) {
            this._message = null;
            this.Title = "MessageBox";
        }
        /// <summary>
        /// On Draw
        /// </summary>
        public override void OnDraw() {
            SharedTextFont selected = ResolveTextFont();
            if (Framebuffer.Graphics == null) return;
            if (_message == null) {
                base.OnDraw();
                return;
            }

            int screenWidth = Framebuffer.Graphics.Width;
            int screenHeight = Framebuffer.Graphics.Height;
            if (screenWidth <= 0 || screenHeight <= 0) return;

            int maximumWidth = screenWidth - (HorizontalPadding * 2);
            if (maximumWidth > MaximumWindowWidth)
                maximumWidth = MaximumWindowWidth;
            if (maximumWidth <= 0) maximumWidth = screenWidth;
            int maximumTextWidth = maximumWidth - (HorizontalPadding * 2);
            if (maximumTextWidth <= 0) maximumTextWidth = maximumWidth;

            SharedTextMeasurement preferred = new SharedTextMeasurement();
            bool textMeasured = selected != null &&
                ShellTextSurfaceRenderer.MeasureWrappedText(selected, _message,
                    maximumTextWidth, 0, out preferred, out _);
            if (!textMeasured) {
                preferred = new SharedTextMeasurement();
                if (WindowManager.font != null) {
                    preferred.Width = WindowManager.font.MeasureString(_message);
                    preferred.Height = WindowManager.font.FontSize;
                    preferred.LineCount = 1;
                }
            }

            int desiredWidth = preferred.Width + HorizontalPadding * 2;
            int minimumWidth = maximumWidth < 200 ? maximumWidth : 200;
            if (_serviceDialog && minimumWidth < 240)
                minimumWidth = maximumWidth < 240 ? maximumWidth : 240;
            if (desiredWidth < minimumWidth) desiredWidth = minimumWidth;
            if (desiredWidth > maximumWidth) desiredWidth = maximumWidth;
            if (desiredWidth <= 0) desiredWidth = screenWidth;
            Width = desiredWidth;

            int bodyWidth = Width - HorizontalPadding * 2;
            if (bodyWidth < 0) bodyWidth = 0;
            SharedTextMeasurement bodyMeasurement =
                new SharedTextMeasurement();
            bool bodyMeasured = selected != null &&
                ShellTextSurfaceRenderer.MeasureWrappedText(selected, _message,
                    bodyWidth, 0, out bodyMeasurement, out _);
            if (!bodyMeasured) bodyMeasurement = preferred;

            int serviceFooterHeight = _serviceDialog
                ? ServiceFooterGap + ServiceButtonHeight : 0;
            int maximumBodyHeight = screenHeight - TaskbarHeight - BarHeight -
                VerticalPadding * 2 - serviceFooterHeight;
            if (maximumBodyHeight < 0) maximumBodyHeight = 0;
            int bodyHeight = bodyMeasurement.Height;
            if (bodyHeight > maximumBodyHeight)
                bodyHeight = maximumBodyHeight;
            if (bodyHeight < 0) bodyHeight = 0;
            Height = bodyHeight + VerticalPadding * 2 + serviceFooterHeight;

            X = (screenWidth - Width) / 2;
            if (X < 0) X = 0;
            int workTop = BarHeight;
            int workBottom = screenHeight - TaskbarHeight;
            if (workBottom < workTop) workBottom = workTop;
            int availableBodyHeight = workBottom - workTop;
            if (Height > availableBodyHeight) Height = availableBodyHeight;
            Y = workTop + (availableBodyHeight - Height) / 2;
            base.OnDraw();

            int textX = X + HorizontalPadding;
            int clipY = Y + VerticalPadding;
            int textY = clipY;
            int clipHeight = Height - VerticalPadding * 2;
            if (_serviceDialog) clipHeight -= serviceFooterHeight;
            if (clipHeight < 0) clipHeight = 0;
            int lineHeight = 0;
            bool hasLineHeight = selected != null &&
                selected.GetLineHeight(out lineHeight);
            if (!hasLineHeight)
                lineHeight = WindowManager.font == null ? 1 :
                    WindowManager.font.FontSize;
            if (lineHeight < 1) lineHeight = 1;
            int visibleLines = clipHeight / lineHeight;
            if (visibleLines < 1 && clipHeight > 0) visibleLines = 1;
            _serviceVisibleLineCount = visibleLines;
            _serviceMaximumScrollLine = bodyMeasurement.LineCount - visibleLines;
            if (_serviceMaximumScrollLine < 0) _serviceMaximumScrollLine = 0;
            if (_serviceScrollLine > _serviceMaximumScrollLine)
                _serviceScrollLine = _serviceMaximumScrollLine;
            if (_serviceScrollLine < 0) _serviceScrollLine = 0;
            if (_serviceDialog) textY -= _serviceScrollLine * lineHeight;
            if (selected != null && selected.IsAvailable) {
                ShellTextSurfaceRenderer.DrawWrappedText(
                    Framebuffer.Graphics, selected, _message, textX, textY,
                    bodyWidth, 0, 0xFFFFFFFFu, textX, clipY, bodyWidth,
                    clipHeight, SharedTextAlignment.Left);
            } else if (WindowManager.font != null) {
                WindowManager.font.DrawStringClipped(textX, textY, _message,
                    Framebuffer.Graphics, textX, clipY, bodyWidth,
                    clipHeight);
            }

            if (_serviceDialog) DrawServiceFooter(selected);
        }

        private void DrawServiceFooter(SharedTextFont selected) {
            if (Framebuffer.Graphics == null || WindowManager.font == null)
                return;
            int footerBottom = Y + Height - VerticalPadding;
            _serviceButtonX = X + Width - HorizontalPadding - ServiceButtonWidth;
            _serviceButtonY = footerBottom - ServiceButtonHeight;
            _serviceButtonWidth = ServiceButtonWidth;
            _serviceButtonHeight = ServiceButtonHeight;
            Framebuffer.Graphics.FillRectangle(_serviceButtonX,
                _serviceButtonY, _serviceButtonWidth, _serviceButtonHeight,
                0xFF35699Au);
            Framebuffer.Graphics.DrawRectangle(_serviceButtonX,
                _serviceButtonY, _serviceButtonWidth, _serviceButtonHeight,
                0xFF8BB8E8u, 1);
            if (selected != null && selected.IsAvailable) {
                ShellTextSurfaceRenderer.DrawFittedText(
                    Framebuffer.Graphics, selected, "OK",
                    _serviceButtonX, _serviceButtonY +
                        (_serviceButtonHeight - selected.FontSize) / 2,
                    _serviceButtonWidth, _serviceButtonX, _serviceButtonY,
                    _serviceButtonWidth, _serviceButtonHeight,
                    0xFFFFFFFFu, SharedTextAlignment.Center);
            } else {
                int labelWidth = WindowManager.font.MeasureString("OK");
                WindowManager.font.DrawStringClipped(
                    _serviceButtonX + (_serviceButtonWidth - labelWidth) / 2,
                    _serviceButtonY + (_serviceButtonHeight -
                        WindowManager.font.FontSize) / 2, "OK",
                    Framebuffer.Graphics, _serviceButtonX, _serviceButtonY,
                    _serviceButtonWidth, _serviceButtonHeight);
            }

            if (_serviceMaximumScrollLine > 0) {
                int statusWidth = _serviceButtonX - HorizontalPadding -
                    (X + HorizontalPadding);
                if (statusWidth > 0) {
                    int pageCount = _serviceMaximumScrollLine / PageStep() + 1;
                    int page = _serviceScrollLine / PageStep() + 1;
                    if (page > pageCount) page = pageCount;
                    string status = "PgUp/PgDn " + page.ToString() +
                        "/" + pageCount.ToString();
                    if (selected != null && selected.IsAvailable) {
                        ShellTextSurfaceRenderer.DrawFittedText(
                            Framebuffer.Graphics, selected, status,
                            X + HorizontalPadding,
                            _serviceButtonY +
                                (_serviceButtonHeight - selected.FontSize) / 2,
                            statusWidth, X + HorizontalPadding,
                            _serviceButtonY, statusWidth,
                            _serviceButtonHeight, 0xFFD8D8D8u,
                            SharedTextAlignment.Left);
                    } else {
                        WindowManager.font.DrawStringClipped(
                            X + HorizontalPadding, _serviceButtonY +
                                (_serviceButtonHeight -
                                    WindowManager.font.FontSize) / 2,
                            status, Framebuffer.Graphics,
                            X + HorizontalPadding, _serviceButtonY,
                            statusWidth, _serviceButtonHeight);
                    }
                }
            }
        }

        private int PageStep() {
            int step = _serviceVisibleLineCount - 1;
            return step < 1 ? 1 : step;
        }

        internal bool IsModalServiceDialog {
            get { return _serviceDialog && Visible; }
        }

        internal int ServiceScrollLine { get { return _serviceScrollLine; } }
        internal int ServiceMaximumScrollLine {
            get { return _serviceMaximumScrollLine; }
        }
        internal bool ServiceAcknowledgeButtonVisible {
            get { return _serviceDialog && _serviceButtonWidth > 0; }
        }
        internal int ServiceAcknowledgeButtonCenterX {
            get { return _serviceButtonX + _serviceButtonWidth / 2; }
        }
        internal int ServiceAcknowledgeButtonCenterY {
            get { return _serviceButtonY + _serviceButtonHeight / 2; }
        }

        internal void ScrollServiceBody(int lines) {
            if (!_serviceDialog) return;
            int next = _serviceScrollLine + lines;
            if (next < 0) next = 0;
            if (next > _serviceMaximumScrollLine)
                next = _serviceMaximumScrollLine;
            _serviceScrollLine = next;
        }

        internal void HandleServiceAcknowledgeInput(bool pressed,
                bool released, int mouseX, int mouseY) {
            if (!_serviceDialog || !Visible) return;
            if (pressed) {
                _serviceAcknowledgePressed =
                    mouseX >= _serviceButtonX &&
                    mouseX < _serviceButtonX + _serviceButtonWidth &&
                    mouseY >= _serviceButtonY &&
                    mouseY < _serviceButtonY + _serviceButtonHeight;
            }
            if (!released) return;
            bool activate = _serviceAcknowledgePressed &&
                mouseX >= _serviceButtonX &&
                mouseX < _serviceButtonX + _serviceButtonWidth &&
                mouseY >= _serviceButtonY &&
                mouseY < _serviceButtonY + _serviceButtonHeight;
            _serviceAcknowledgePressed = false;
            if (activate) Visible = false;
        }

        public override void OnInput() {
            base.OnInput();
            if (!_serviceDialog || !Visible) return;
            HandleServiceAcknowledgeInput(
                MouseEventDispatcher.WasPressedThisFrame(MouseButtons.Left),
                MouseEventDispatcher.WasReleasedThisFrame(MouseButtons.Left),
                Control.MousePosition.X, Control.MousePosition.Y);
        }

        public override void OnGlobalKey(ConsoleKeyInfo key) {
            if (!_serviceDialog || !Visible) {
                base.OnGlobalKey(key);
                return;
            }
            switch (key.Key) {
                case ConsoleKey.PageUp:
                    ScrollServiceBody(-PageStep());
                    break;
                case ConsoleKey.PageDown:
                    ScrollServiceBody(PageStep());
                    break;
                case ServiceScrollUpKey:
                    ScrollServiceBody(-1);
                    break;
                case ServiceScrollDownKey:
                    ScrollServiceBody(1);
                    break;
                case ConsoleKey.Home:
                    _serviceScrollLine = 0;
                    break;
                case ConsoleKey.End:
                    _serviceScrollLine = _serviceMaximumScrollLine;
                    break;
                case ConsoleKey.Enter:
                case ServiceAcknowledgeKey:
                    Visible = false;
                    break;
                default:
                    base.OnGlobalKey(key);
                    break;
            }
        }

        private SharedTextFont ResolveTextFont() {
            SharedTextFont selected = WindowManager.ShellTextFont;
            IFont bitmap = WindowManager.font;
            if (selected != null || bitmap == null) return selected;
            if (!object.ReferenceEquals(_bitmapFallbackSource, bitmap)) {
                _bitmapFallbackSource = bitmap;
                _bitmapFallbackFont = SharedTextFont.CreateDefaultBitmap(bitmap);
            }
            return _bitmapFallbackFont;
        }

        /// <summary>
        /// Set Text
        /// </summary>
        /// <param name="text"></param>
        public void SetText(string text) {
            if (this._message != null) this._message.Dispose();
            this._message = text;
        }

        internal void ConfigureService(string title, string text,
                System.Action onClose) {
            _serviceDialog = true;
            _serviceAcknowledgePressed = false;
            _serviceScrollLine = 0;
            _servicePreviousForeground = null;
            if (WindowManager.Windows != null) {
                for (int i = WindowManager.Windows.Count - 1; i >= 0; i--) {
                    Window candidate = WindowManager.Windows[i];
                    if (candidate != null && candidate != this &&
                            candidate.Visible) {
                        _servicePreviousForeground = candidate;
                        break;
                    }
                }
            }
            Title = title;
            SetText(text);
            _serviceCloseCallback = onClose;
            _serviceCallbackRaised = false;
        }

        public override void OnSetVisible(bool value) {
            base.OnSetVisible(value);
            if (!value && _serviceDialog &&
                    _servicePreviousForeground != null &&
                    _servicePreviousForeground.Visible &&
                    WindowManager.Windows != null &&
                    WindowManager.Windows.IndexOf(
                        _servicePreviousForeground) >= 0) {
                WindowManager.MoveToEnd(_servicePreviousForeground);
                _servicePreviousForeground = null;
            }
            if (!value && _serviceCloseCallback != null &&
                    !_serviceCallbackRaised) {
                _serviceCallbackRaised = true;
                System.Action callback = _serviceCloseCallback;
                _serviceCloseCallback = null;
                callback();
            }
        }
    }
}
namespace System.Windows.Forms {
    /// <summary>
    /// Message Box
    /// </summary>
    public static class MessageBox {
        /// <summary>
        /// Show
        /// </summary>
        /// <param name="text"></param>
        public static void Show(string text) {
            guideXOS.GUI.MessageBox box = Desktop.EnsureMessageBox();
            if (box == null || WindowManager.Windows == null ||
                WindowManager.Windows.Count == 0) return;
            box.X = WindowManager.Windows[0].X + 75;
            box.Y = WindowManager.Windows[0].Y + 75;
            box.SetText(text);
            WindowManager.MoveToEnd(box);
            box.Visible = true;
        }
    }
}
