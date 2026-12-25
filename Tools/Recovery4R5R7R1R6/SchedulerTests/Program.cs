using guideXOS.Misc;

int checks = 0;
void Check(bool value, string name) {
    checks++;
    if (!value) throw new InvalidOperationException("FAIL: " + name);
}

var wake = new ulong[KernelEventWaitCore.MaximumWaiters];

var immediate = new KernelEventWaitCore(manualReset: false,
                                        initiallySignaled: false);
Check(immediate.BeginWait(1, 12, 0) == KernelWaitResult.Timeout,
      "zero timeout returns immediately");

var auto = new KernelEventWaitCore(manualReset: false,
                                   initiallySignaled: true);
Check(auto.BeginWait(2, 0, 1) == KernelWaitResult.Signaled,
      "auto event consumes pre-signal");
Check(auto.BeginWait(3, 0, 0) == KernelWaitResult.Timeout,
      "auto event signal is consumed once");

var manual = new KernelEventWaitCore(manualReset: true,
                                     initiallySignaled: true);
Check(manual.BeginWait(4, 0, 1) == KernelWaitResult.Signaled &&
      manual.BeginWait(5, 0, 1) == KernelWaitResult.Signaled,
      "manual pre-signal remains signaled");
Check(manual.Reset() && manual.BeginWait(6, 0, 0) == KernelWaitResult.Timeout,
      "manual reset clears signal");

var autoMany = new KernelEventWaitCore(manualReset: false,
                                       initiallySignaled: false);
Check(autoMany.BeginWait(10, 10, KernelEventWaitCore.InfiniteTimeout) ==
      KernelWaitResult.Pending &&
      autoMany.BeginWait(11, 10, KernelEventWaitCore.InfiniteTimeout) ==
      KernelWaitResult.Pending, "two auto waiters register");
Check(autoMany.Signal(wake, out int autoWakeOne) && autoWakeOne == 1 &&
      autoMany.WaiterCount == 1, "auto signal wakes one waiter");
Check(autoMany.Signal(wake, out int autoWakeTwo) && autoWakeTwo == 1 &&
      autoMany.WaiterCount == 0, "second auto signal wakes next waiter");

var manualMany = new KernelEventWaitCore(manualReset: true,
                                         initiallySignaled: false);
manualMany.BeginWait(20, 10, KernelEventWaitCore.InfiniteTimeout);
manualMany.BeginWait(21, 10, KernelEventWaitCore.InfiniteTimeout);
Check(manualMany.Signal(wake, out int manualWake) && manualWake == 2 &&
      manualMany.WaiterCount == 0 && manualMany.IsSignaled,
      "manual signal wakes all and remains set");

var finite = new KernelEventWaitCore(manualReset: false,
                                     initiallySignaled: false);
finite.BeginWait(30, 100, 10);
Check(finite.Expire(109, wake) == 0 && finite.WaiterCount == 1,
      "finite waiter stays blocked before deadline");
Check(finite.Expire(110, wake) == 1 && wake[0] == 30 &&
      finite.WaiterCount == 0, "finite waiter expires at deadline");

var cancelledTimeout = new KernelEventWaitCore(manualReset: false,
                                               initiallySignaled: false);
cancelledTimeout.BeginWait(31, 100, 5);
Check(cancelledTimeout.Signal(wake, out int cancelledSignal) &&
      cancelledSignal == 1 && cancelledTimeout.Expire(200, wake) == 0,
      "signal cancels timeout registration");

var rollover = new KernelEventWaitCore(manualReset: false,
                                       initiallySignaled: false);
rollover.BeginWait(32, ulong.MaxValue - 2, 5);
Check(rollover.Expire(1, wake) == 0 && rollover.Expire(2, wake) == 1,
      "deadline comparison handles counter rollover");

var maximumDeadline = new KernelEventWaitCore(manualReset: false,
                                              initiallySignaled: false);
maximumDeadline.BeginWait(34, ulong.MaxValue - 4, 4);
Check(maximumDeadline.Expire(ulong.MaxValue - 1, wake) == 0 &&
      maximumDeadline.Expire(ulong.MaxValue, wake) == 1,
      "finite deadline may equal the counter maximum");

var infinite = new KernelEventWaitCore(manualReset: false,
                                       initiallySignaled: false);
infinite.BeginWait(33, ulong.MaxValue - 1,
                   KernelEventWaitCore.InfiniteTimeout);
Check(infinite.Expire(ulong.MaxValue, wake) == 0 &&
      infinite.WaiterCount == 1, "infinite waiter never times out");

var closing = new KernelEventWaitCore(manualReset: false,
                                      initiallySignaled: false);
closing.BeginWait(40, 1, KernelEventWaitCore.InfiniteTimeout);
closing.BeginWait(41, 1, KernelEventWaitCore.InfiniteTimeout);
Check(closing.Close(wake) == 2 && closing.IsClosed &&
      closing.WaiterCount == 0 &&
      closing.BeginWait(42, 1, 1) == KernelWaitResult.Failed,
      "close cancels waiters and rejects future waits");

var capacity = new KernelEventWaitCore(manualReset: true,
                                       initiallySignaled: false);
bool filled = true;
for (ulong id = 100; id < 100 + KernelEventWaitCore.MaximumWaiters; id++)
    filled &= capacity.BeginWait(id, 1,
        KernelEventWaitCore.InfiniteTimeout) == KernelWaitResult.Pending;
Check(filled && capacity.WaiterCount == KernelEventWaitCore.MaximumWaiters &&
      capacity.BeginWait(999, 1, KernelEventWaitCore.InfiniteTimeout) ==
          KernelWaitResult.Failed,
      "waiter capacity is bounded");

var duplicate = new KernelEventWaitCore(manualReset: false,
                                        initiallySignaled: false);
duplicate.BeginWait(50, 1, KernelEventWaitCore.InfiniteTimeout);
Check(duplicate.BeginWait(50, 1, KernelEventWaitCore.InfiniteTimeout) ==
      KernelWaitResult.Failed && duplicate.CancelWait(50) &&
      duplicate.WaiterCount == 0, "duplicate registration and cancellation");

var threadState = KernelThreadState.Created;
Check(KernelThreadStateTransitions.TryStart(ref threadState) &&
      threadState == KernelThreadState.Runnable,
      "created thread becomes runnable once");
Check(!KernelThreadStateTransitions.TryStart(ref threadState),
      "thread cannot be published twice");
Check(KernelThreadStateTransitions.TryRun(ref threadState) &&
      KernelThreadStateTransitions.TryPreempt(ref threadState) &&
      threadState == KernelThreadState.Runnable,
      "scheduler dispatch and preemption transitions");
Check(KernelThreadStateTransitions.TryRun(ref threadState) &&
      KernelThreadStateTransitions.TryBlock(ref threadState, true, true,
          true, false, false) && threadState == KernelThreadState.Blocked,
      "running thread blocks through enabled scheduler");
Check(!KernelThreadStateTransitions.TryBlock(ref threadState, true, true,
          true, true, false) && threadState == KernelThreadState.Blocked,
      "blocked transition rejects scheduler lock holder");
Check(KernelThreadStateTransitions.TryWake(ref threadState, true) &&
      threadState == KernelThreadState.Runnable,
      "event wake makes blocked thread runnable");
KernelThreadStateTransitions.RequestTermination(ref threadState);
Check(threadState == KernelThreadState.Terminating &&
      !KernelThreadStateTransitions.TryWake(ref threadState, true),
      "terminating thread cannot be awakened");
KernelThreadStateTransitions.CompleteTermination(ref threadState);
Check(threadState == KernelThreadState.Terminated,
      "termination completes before reclamation");

Console.WriteLine($"scheduler event core: {checks}/{checks} checks passed");
