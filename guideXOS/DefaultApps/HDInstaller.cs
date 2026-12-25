using guideXOS.GUI;
using guideXOS.Kernel.Drivers;
using guideXOS.OS;
using System.Windows.Forms;

namespace guideXOS.DefaultApps {
    /// <summary>UEFI installer for the explicitly identified disposable target.</summary>
    internal sealed class HDInstaller : Window {
        private NativeInstaller.Target _target;
        private int _step;
        private bool _selected, _clickLock;
        private string _message="";

        public HDInstaller(int x,int y) : base(x,y,700,430) {
            Title="Install guideXOS";
            IsResizable=false; ShowMaximize=false; ShowMinimize=true;
            ShowInTaskbar=true; ShowInStartMenu=false;
            _target=NativeInstaller.Discover();
        }

        private static bool Hit(int mx,int my,int x,int y,int w,int h) =>
            mx>=x && mx<x+w && my>=y && my<y+h;

        public override void OnInput() {
            base.OnInput();
            if (!Visible) return;
            bool left=Control.MouseButtons.HasFlag(MouseButtons.Left);
            if (!left) { _clickLock=false; return; }
            if (_clickLock) return;
            _clickLock=true;
            int mx=Control.MousePosition.X, my=Control.MousePosition.Y;
            if (Hit(mx,my,X+20,Y+Height-58,120,34)) { Visible=false; return; }
            if (_step==0 && _target!=null && Hit(mx,my,X+20,Y+155,Width-40,52)) {
                _selected=true; return;
            }
            if (!Hit(mx,my,X+Width-160,Y+Height-58,140,34)) return;
            if (_step==0 && _selected) {
                _step=1; _message=""; return;
            }
            if (_step==1) {
                // This second click is the destructive confirmation.
                _step=2;
                try {
                    _message=NativeInstaller.InstallConfirmed(_target);
                    if (_message==null) { _step=3; _message="Installation verified and flushed."; }
                } catch {
                    _message="Installation failed. The target may be incomplete.";
                }
            } else if (_step>=2) Visible=false;
        }

        private void Line(int y,string text) {
            WindowManager.font.DrawString(X+20,Y+y,text,Width-40,WindowManager.font.FontSize);
        }
        private void Button(int x,int width,string text,bool enabled) {
            int y=Y+Height-58;
            Framebuffer.Graphics.FillRectangle(x,y,width,34,enabled ? 0xFF3A5577u : 0xFF292929u);
            WindowManager.font.DrawString(x+10,y+8,text);
        }
        public override void OnDraw() {
            base.OnDraw();
            Framebuffer.Graphics.FillRectangle(X+1,Y+1,Width-2,Height-2,0xFF2B2B2B);
            if (_step==0) {
                Line(28,"Select the installation target");
                Line(78,_target != null && _target.Recovery != null
                    ? "An interrupted install can be restarted on this identified disk."
                    : "Only a blank, identified disposable QEMU disk is eligible.");
                if (_target==null) Line(155,"No eligible disk or verified boot ESP was found.");
                else {
                    Framebuffer.Graphics.FillRectangle(X+20,Y+155,Width-40,52,
                        _selected ? 0xFF3A5577u : 0xFF383838u);
                    Line(169,_target.Model+"  "+_target.Serial);
                    Line(218,"Capacity: "+(_target.Blocks/2048UL).ToString()+" MiB");
                }
            } else if (_step==1) {
                Line(28,"Confirm installation");
                Line(78,_target.Recovery == null
                    ? "All data on the selected disk will be overwritten."
                    : "An interrupted install will be restarted from the beginning.");
                Line(120,_target.Model+"  "+_target.Serial);
                Line(160,"Install writes GPT, an EFI partition and a writable root.");
                Line(200,"Capacity: "+(_target.Blocks/2048UL).ToString()+" MiB");
            } else {
                Line(28,_step==3 ? "Installation complete" : "Installation stopped");
                if (_message!=null) Line(85,_message);
                if (_step==3) Line(130,"Remove installer media before booting the installed disk.");
            }
            Button(X+20,120,"Close",true);
            Button(X+Width-160,140,_step==0 ? "Continue" : _step==1 ? "Install" : "Done",
                _step!=0 || _selected);
        }
    }
}
