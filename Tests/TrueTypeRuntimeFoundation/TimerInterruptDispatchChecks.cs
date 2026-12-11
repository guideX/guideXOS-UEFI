using System;
using System.IO;
using guideXOS.Kernel.Drivers;
using guideXOS.Misc;

namespace guideXOS.FontTests {
    internal static unsafe class TimerInterruptDispatchChecks {
        private static int _timerCallbacks;
        private static int _keyboardCallbacks;

        public static void Run(Action<bool, string> check) {
            _timerCallbacks = 0;
            _keyboardCallbacks = 0;
            Timer.Ticks = 100;
            Timer.InterruptCount = 0;
            Interrupts.Initialize();
            Interrupts.EnableInterrupt(0x20, &OnTimer);
            Interrupts.EnableInterrupt(0x21, &OnKeyboard);

            Interrupts.HandleTimerInterrupt();

            check(Timer.Ticks == 101 && Timer.InterruptCount == 1 &&
                  _timerCallbacks == 1 && _keyboardCallbacks == 0,
                  "timer interrupt advances ticks and dispatches only registered IRQ0 handlers");

            string idtPath = Path.Combine(AppContext.BaseDirectory, "IDT.cs");
            string idtSource = File.ReadAllText(idtPath);
            int irq0 = idtSource.IndexOf("if (irq == 0x20)",
                StringComparison.Ordinal);
            int timerDispatch = irq0 < 0 ? -1 : idtSource.IndexOf(
                "Interrupts.HandleTimerInterrupt();", irq0,
                StringComparison.Ordinal);
            int endOfInterrupt = irq0 < 0 ? -1 : idtSource.IndexOf(
                "Interrupts.EndOfInterrupt((byte)irq);", irq0,
                StringComparison.Ordinal);
            check(irq0 >= 0 && timerDispatch > irq0 &&
                  endOfInterrupt > timerDispatch,
                  "dedicated IDT IRQ0 path dispatches registered timer handlers before EOI");
        }

        private static void OnTimer() { _timerCallbacks++; }
        private static void OnKeyboard() { _keyboardCallbacks++; }
    }
}
