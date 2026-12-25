using guideXOS.Kernel.Drivers;
using Internal.Runtime.CompilerServices;
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
namespace guideXOS.Misc {
    public unsafe class Thread {
        internal KernelThreadState _state;
        public bool Terminated {
            get => _state == KernelThreadState.Terminating ||
                   _state == KernelThreadState.Terminated;
            set {
                if (value)
                    KernelThreadStateTransitions.CompleteTermination(ref _state);
                else if (_state == KernelThreadState.Terminated)
                    _state = KernelThreadState.Created;
            }
        }
        internal KernelThreadState State => _state;
        public ulong Id { get; private set; }
        internal object WaitObject;
        public IDT.IDTStackGeneric* Stack;
        public int RunOnWhichCPU;
        public bool IsIdleThread = false;
        public Ring3Process OwnerProcess;
        public ulong KernelStackBase;
        public ulong KernelStackSize;
        public ulong KernelStackTop;
        public bool IsUserThread;
        internal ulong UserStackVirtualBase;
        internal ulong UserStackPhysicalBase;
        internal ulong UserStackSize;
        internal bool IsMainProcessThread;
        // X3 runtime state is user-owned and never a kernel object pointer.
        public ulong UserGsBase;
        internal bool IsValid => Stack != null && KernelStackBase != 0;

        internal void RequestTermination() {
            KernelThreadStateTransitions.RequestTermination(ref _state);
        }

        public Thread(delegate*<void> method, ulong stack_size = 16384) {
            NewThread(method, stack_size);
        }

        private void NewThread(delegate*<void> method, ulong stack_size) {
            Id = ThreadPool.AllocateThreadId();
            _state = KernelThreadState.Created;
            if (Id == 0) {
                _state = KernelThreadState.Terminated;
                return;
            }
            Stack = (IDT.IDTStackGeneric*)Allocator.Allocate((ulong)sizeof(IDT.IDTStackGeneric));
            KernelStackSize = stack_size;
            KernelStackBase = (ulong)Allocator.Allocate(stack_size);
            KernelStackTop = KernelStackBase + stack_size;

            if (Stack == null || KernelStackBase == 0) {
                if (Stack != null) Allocator.Free((IntPtr)Stack, "Threading");
                if (KernelStackBase != 0)
                    Allocator.Free((IntPtr)KernelStackBase, "Threading");
                Stack = null;
                KernelStackBase = 0;
                KernelStackSize = 0;
                KernelStackTop = 0;
                _state = KernelThreadState.Terminated;
                return;
            }

            Stack->irs.cs = 0x08;
            Stack->irs.ss = 0x10;
            Stack->irs.rsp = KernelStackTop;

            Stack->irs.rsp -= 8;
            *(ulong*)(Stack->irs.rsp) = (ulong)(delegate*<void>)&ThreadPool.Terminate;

            Stack->irs.rflags = 0x202;

            Stack->irs.rip = (ulong)method;

            _state = KernelThreadState.Created;
        }

        public static Thread CreateUser(Ring3Process process, ulong rip, ulong rsp,
                                        ulong stack_size) {
            if (process == null) return null;
            Thread thread = new Thread(&ThreadPool.Terminate, stack_size);
            if (!thread.IsValid) return null;
            thread.OwnerProcess = process;
            thread.IsUserThread = true;
            thread.UserGsBase = 0;
            Ring3ProcessDiagnostics.KernelStacksCreated++;
            thread.Stack->irs.cs = GDT.UserCodeSelector;
            thread.Stack->irs.ss = GDT.UserDataSelector;
            thread.Stack->irs.rip = rip;
            thread.Stack->irs.rsp = rsp;
            thread.Stack->irs.rflags = 0x202;
            return thread;
        }

        public Thread(Action action, ulong stack_size = 16384) {
            NewThread((delegate*<void>)action.m_functionPointer, stack_size);
        }

        public Thread Start() {
            lock (this) {
                if (!IsValid || _state != KernelThreadState.Created ||
                    !KernelThreadStateTransitions.TryStart(ref _state)) return this;
                //Bootstrap CPU
                this.RunOnWhichCPU = 0;
                ThreadPool.Threads.Add(this);
                return this;
            }
        }

        public Thread Start(int run_on_which_cpu) {
            lock (this) {
                if (!IsValid || _state != KernelThreadState.Created ||
                    !KernelThreadStateTransitions.TryStart(ref _state)) return this;
                // UEFI bring-up: ACPI MADT parsing may be unavailable or deferred.
                // Guard against null/empty CPU list and fall back to BSP.
                if (ACPI.LocalAPIC_CPUIDs == null || ACPI.LocalAPIC_CPUIDs.Count == 0) {
                    run_on_which_cpu = 0;
                } else {
                    bool hasThatCPU = false;
                    for (int i = 0; i < ACPI.LocalAPIC_CPUIDs.Count; i++) {
                        if (ACPI.LocalAPIC_CPUIDs[i] == run_on_which_cpu) {
                            hasThatCPU = true;
                        }
                    }
                    if (!hasThatCPU) {
                        run_on_which_cpu = 0;
                    }
                }

                this.RunOnWhichCPU = run_on_which_cpu;
                ThreadPool.Threads.Add(this);
                return this;
            }
        }

        public static void Sleep(ulong Millionsecos) {
            Timer.Sleep(Millionsecos);
        }
    }

    internal static unsafe class ThreadPool {
        internal const ulong Ring0ContextSwitchMarker = 0x52494E473352304CUL;
        public static List<Thread> Threads;
        public static bool Initialized = false;
        public static bool Locked = false;
        public static long Locker = 0;
        // The current managed Monitor facade maps every object lock to this
        // scheduler-wide lock. Track same-CPU nesting so a nested lock's Exit
        // cannot release an outer critical section prematurely.
        private static uint _lockDepth;
        
        /// <summary>
        /// When true, timer interrupts will perform context switching.
        /// When false, timer interrupts just update Timer.Ticks and return.
        /// This allows boot to complete without being interrupted by scheduling.
        /// </summary>
        public static bool SchedulingEnabled = false;
        public static ulong KernelCr3 { get; private set; }
        private static Thread _directUserThread;
        private static ulong _nextThreadId;
        private static ulong _bootstrapKernelStackTop;

        internal static bool IsDirectUser => _directUserThread != null;

        public static Thread CurrentThread {
            get {
                if (_directUserThread != null) return _directUserThread;
                if (Threads == null || Threads.Count == 0 || Index < 0 || Index >= Threads.Count)
                    return null;
                return Threads[Index];
            }
        }

        public static Ring3Process CurrentProcess => CurrentThread?.OwnerProcess;

        internal static ulong AllocateThreadId() {
            if (_nextThreadId == 0xFFFFFFFFFFFFFFFFUL) return 0;
            _nextThreadId++;
            return _nextThreadId;
        }

        internal static bool HasThreadId(ulong threadId, Ring3Process owner) {
            Thread ignored;
            return TryGetThread(threadId, owner, out ignored);
        }

        private static int Index {
            get {
                return Indexs[SMP.ThisCPU];
            }
            set {
                Indexs[SMP.ThisCPU] = value;
            }
        }

        public static void Initialize() {
            Native.Cli();
            // Enable architectural NX before the loader publishes any
            // non-executable user mappings.  Phase 24's R/RW pages otherwise
            // would only carry an advisory software permission bit.
            ulong efer = Native.Rdmsr(0xC0000080UL);
            Native.Wrmsr(0xC0000080UL, efer | (1UL << 11));
            // The kernel has no GS-backed trusted data path.  User GS is
            // installed only when a user thread is selected by the scheduler.
            Native.Wrmsr(0xC0000101UL, 0);
            KernelCr3 = Native.ReadCR3() & PageTable.PageMask;
            _bootstrapKernelStackTop = GDT.KernelStackTop;

            // Debug: entering ThreadPool.Initialize (no wait loop - just blast it out)
            BootConsole.WriteLine("TP1");
            
            //Bootstrap CPU
            if (SMP.ThisCPU == 0) {
                // Debug: bootstrap CPU path
                BootConsole.WriteLine("TP2");
                
                // In UEFI mode, ACPI might not be fully initialized
                // Use a default size of 1 for single-CPU operation
                byte size = 0;

                // Debug: checking ACPI CPUIDs
                BootConsole.WriteLine("TP2A");
                // Guard against null LocalAPIC_CPUIDs (UEFI mode)
                bool hasCpuIds = ACPI.LocalAPIC_CPUIDs != null;

                // Debug: null check done
                BootConsole.WriteLine("TP2B");

                if (hasCpuIds) {
                    int count = ACPI.LocalAPIC_CPUIDs.Count;

                    // Debug: got count - simplified without wait
                    BootConsole.Write("TP2C=");
                    Native.Out8(0x3F8, (byte)('0' + (count % 10)));
                    Native.Out8(0x3F8, (byte)'\n');
                    
                    // Skip the loop entirely for now - just use size = 0 (single CPU)
                    // The loop accessing List[i] may be causing issues
                    // if (count > 0) {
                    //     for (int i = 0; i < count; i++) {
                    //         byte cpuId = ACPI.LocalAPIC_CPUIDs[i];
                    //         if (cpuId > size) size = cpuId;
                    //     }
                    // }
                    
                    // For UEFI single-core boot, just use size = 0
                    // This creates a single-element Indexs array which is fine
                }
                
                // Debug: ACPI CPU IDs processed
                BootConsole.WriteLine("TP2D");

                // Debug: allocating Indexs array
                BootConsole.WriteLine("TP3");
                
                Indexs = new int[size + 1];

                Locked = false;
                Initialized = false;
                Threads = new();

                // Debug: creating idle thread
                BootConsole.WriteLine("TP4");
                
                //At least a thread for each CPU to make Thread Pool work
                var t = new Thread(&IdleThread);
                t.IsIdleThread = true;
                t.Start(0);
                Initialized = true;

                // Debug: idle thread created
                BootConsole.WriteLine("TP5");
            }
            //Application CPU
            else {
                //At least a thread for each CPU to make Thread Pool work
                var t = new Thread(&IdleThread);
                t.IsIdleThread = true;
                t.Start((int)SMP.ThisCPU);
            }

            // Debug: done - enable interrupts now (scheduling still disabled)
            BootConsole.WriteLine("TP6");

            // Debug: about to call Sti
            BootConsole.WriteLine("STI-");

            // Enable interrupts so timer can fire (but scheduling is disabled via SchedulingEnabled flag)
            Native.Sti();

            // Debug: Sti returned! This should print after interrupts are enabled
            BootConsole.WriteLine("OK");

            // Debug: function is about to return
            BootConsole.WriteLine("RET");

            // NOTE: Schedule_Next() moved to explicit StartScheduling() call
            // to prevent thread switching during boot initialization
            // Schedule_Next(); //start scheduling
        }
        
        /// <summary>
        /// Explicitly start thread scheduling.
        /// Call this AFTER all kernel initialization is complete.
        /// </summary>
        public static void StartScheduling() {
            if (!Initialized || Threads == null || Threads.Count == 0) {
                BootConsole.WriteLine("[SCHED] ThreadPool not initialized - scheduling disabled");
                for (; ; ) Native.Hlt();
            }

            BootConsole.WriteLine("[SCHED] Enabling preemptive scheduling");
            
            // Enable context switching in the timer interrupt handler
            SchedulingEnabled = true;

            BootConsole.WriteLine("[SCHED] Using IRQ0-driven scheduling");
            BootConsole.WriteLine("[SCHED] Waiting for timer interrupts");

            // Do NOT call Schedule_Next() directly here.
            // Scheduling occurs from IDT.intr_handler on IRQ 0x20 via ThreadPool.Schedule(stack).
            for (; ; ) {
                Native.Hlt();
            }
        }

        /// <summary>
        /// Enables timer-driven scheduling without taking over the current
        /// kernel thread.  The UEFI desktop owns a continuous render loop,
        /// so the old StartScheduling() handoff is unreachable there.
        /// </summary>
        internal static void EnableScheduling() {
            if (!Initialized || Threads == null || Threads.Count == 0) {
                BootConsole.WriteLine("[SCHED] ThreadPool not initialized - scheduling disabled");
                return;
            }

            SchedulingEnabled = true;
            BootConsole.WriteLine("[SCHED] Enabling preemptive scheduling");
            BootConsole.WriteLine("[SCHED] Using IRQ0-driven scheduling");
        }

        internal static void BeginDirectUser(Thread thread) {
            if (thread == null || thread.OwnerProcess == null ||
                thread.OwnerProcess.Space == null) return;
            _directUserThread = thread;
            GDT.SetKernelStack(thread.KernelStackTop);
            Native.WriteCR3(thread.OwnerProcess.Space.RootPhysical);
            ApplyUserGs(thread);
        }

        internal static void EndDirectUser() {
            _directUserThread = null;
            Native.Wrmsr(0xC0000101UL, 0);
            GDT.SetKernelStack(_bootstrapKernelStackTop);
            Native.WriteCR3(KernelCr3);
        }

        public static void Terminate() {
            //Console.Write("Thread ");
            //Console.Write(Index.ToString());
            BootConsole.WriteLine(" Has Exited");
            KernelThreadStateTransitions.CompleteTermination(
                ref Threads[Index]._state);
            Schedule_Next();
            // Schedule_Next is a native hook retained for the legacy path.
            // The IRQ scheduler performs the actual handoff; if this hook
            // returns, keep the terminated frame parked until the next IRQ
            // selects a runnable thread instead of executing a panic path on
            // a thread that has already been retired.
            Native.Sti();
            for (;;) Native.Hlt();
        }

        internal static bool RemoveThread(Thread thread) {
            if (thread == null || Threads == null || Threads.Count == 0)
                return false;
            if (CurrentThread == thread) return false;

            for (int i = 0; i < Threads.Count; i++) {
                if (Threads[i] != thread) continue;
                Threads.RemoveAt(i);
                if (Threads.Count == 0) return true;
                int current = Index;
                if (i < current) current--;
                if (current >= Threads.Count) current = Threads.Count - 1;
                if (current < 0) current = 0;
                Index = current;
                return true;
            }
            return false;
        }

        internal static bool ContainsThread(Thread thread) {
            if (thread == null || Threads == null) return false;
            for (int i = 0; i < Threads.Count; i++)
                if (Threads[i] == thread) return true;
            return false;
        }

        internal static bool IsProcessActive(Ring3Process process) {
            if (process == null) return false;
            Thread current = CurrentThread;
            if (current != null && current.OwnerProcess == process) return true;
            if (process.Space != null && process.Space.RootPhysical != 0 &&
                (Native.ReadCR3() & PageTable.PageMask) ==
                    process.Space.RootPhysical) return true;
            return false;
        }

        internal static bool TryGetThread(ulong threadId, Ring3Process owner,
                                          out Thread thread) {
            thread = null;
            if (threadId == 0 || owner == null || Threads == null) return false;
            for (int i = 0; i < Threads.Count; i++) {
                Thread candidate = Threads[i];
                if (candidate != null && candidate.Id == threadId &&
                    candidate.OwnerProcess == owner &&
                    candidate.IsUserThread) {
                    thread = candidate;
                    return true;
                }
            }
            if (_directUserThread != null && _directUserThread.Id == threadId &&
                _directUserThread.OwnerProcess == owner) {
                thread = _directUserThread;
                return true;
            }
            return false;
        }

        internal static bool BlockCurrent(Thread thread, object waitObject) {
            if (thread == null || waitObject == null ||
                SMP.ThisCPU != 0 ||
                thread != CurrentThread || thread.State != KernelThreadState.Running ||
                thread.OwnerProcess == null || thread.OwnerProcess.IsTerminal ||
                !SchedulingEnabled || Locked || IsDirectUser)
                return false;
            if (!KernelThreadStateTransitions.TryBlock(ref thread._state,
                    current: true, ownerLive: true,
                    schedulingEnabled: SchedulingEnabled,
                    schedulerLockHeld: Locked, directUser: IsDirectUser))
                return false;
            thread.WaitObject = waitObject;
            return true;
        }

        internal static bool Wake(Thread thread, object waitObject,
                                  KernelWaitResult result) {
            if (SMP.ThisCPU != 0 || thread == null || waitObject == null ||
                thread.State != KernelThreadState.Blocked ||
                !ReferenceEquals(thread.WaitObject, waitObject) ||
                thread.OwnerProcess == null || thread.OwnerProcess.IsTerminal)
                return false;
            if (!KernelThreadStateTransitions.TryWake(ref thread._state,
                                                       ownerLive: true))
                return false;
            thread.WaitObject = null;
            if (thread.Stack != null) thread.Stack->rs.rax = (ulong)result;
            return true;
        }

        internal static int RunnableUserThreadCount(Ring3Process process) {
            if (process == null || Threads == null) return 0;
            int count = 0;
            for (int i = 0; i < Threads.Count; i++) {
                Thread thread = Threads[i];
                if (thread != null && thread.IsUserThread &&
                    thread.OwnerProcess == process &&
                    (thread.State == KernelThreadState.Runnable ||
                     thread.State == KernelThreadState.Running))
                    count++;
            }
            return count;
        }

        internal static int LiveUserThreadCount {
            get {
                if (Threads == null) return 0;
                int count = 0;
                for (int i = 0; i < Threads.Count; i++) {
                    Thread thread = Threads[i];
                    if (thread != null && thread.IsUserThread) count++;
                }
                return count;
            }
        }

        [DllImport("*")]
        public static extern void Schedule_Next();

        public static void TestThread() {
            BootConsole.WriteLine("Non-Loop Thread Test!");
            return;
        }

        public static void A() {
            for (; ; ) BootConsole.WriteLine("Thread A");
        }

        public static void B() {
            for (; ; ) BootConsole.WriteLine("Thread B");
        }

        public static void IdleThread() {
            for (; ; ) Schedule_Next();
        }

        private static int[] Indexs;

        public static bool CanLock => Unsafe.As<bool, ulong>(ref Initialized);

        public static void Lock() {
            long cpu = SMP.ThisCPU;
            if (Locked && Locker == cpu) {
                if (_lockDepth != 0xFFFFFFFFu) _lockDepth++;
                return;
            }

            // Managed execution is serialized by this lock across scheduler
            // ticks. If another CPU owns it, wait until its outermost Exit.
            while (Locked) Native.Nop();

            Locker = cpu;
            _lockDepth = 1;
            Locked = true;
            LocalAPIC.SendAllInterrupt(0x20);
        }

        public static void UnLock() {
            if (!Locked || Locker != SMP.ThisCPU) return;
            if (_lockDepth > 1) {
                _lockDepth--;
                return;
            }
            _lockDepth = 0;
            Locked = false;
        }

        public static int ThreadCount => Threads.Count;

        private static uint TickAll;
        private static uint TickIdle;

        public static uint CPUUsage;
        public static void Schedule(IDT.IDTStackGeneric* stack) {
            if (!Initialized) return;
            // The scheduler's per-CPU index array is intentionally BSP-only
            // in this UEFI configuration.  Worker and wait transitions share
            // the same single-CPU interrupt boundary.
            if (SMP.ThisCPU != 0) return;
            
            // If scheduling is not enabled, just return without context switching
            // This allows boot to complete with interrupts enabled but no preemption
            if (!SchedulingEnabled) return;

            //Lock all processors except locker CPU
            if (Locked && Locker != SMP.ThisCPU) {
                while (Locked) Native.Nop();
                return;
            }

            //Lock locker CPU
            if (Locked && Locker == SMP.ThisCPU) return;

            Ring3ProcessTable.PollWaitTimeouts(Timer.Ticks);

            Thread current = Threads[Index];
            if (current.State != KernelThreadState.Terminated &&
                current.State != KernelThreadState.Terminating &&
                current.RunOnWhichCPU == SMP.ThisCPU) {
                bool allowed = true;
                if (current.IsUserThread && current.OwnerProcess != null &&
                    stack != null && (stack->irs.cs & 3UL) == 3UL) {
                    allowed = current.OwnerProcess.TryAuthorizeUserEntry(
                        stack->irs.rip);
                }
                if (!allowed) {
                    current.OwnerProcess.RejectUserDispatch(stack->irs.rip);
                } else {
                    CaptureUserGs(current);
                    Native.Movsb(current.Stack, stack, (ulong)sizeof(IDT.IDTStackGeneric));
                    KernelThreadStateTransitions.TryPreempt(ref current._state);
                    if (current.IsUserThread && current.OwnerProcess != null) {
                        current.OwnerProcess.RecordTimerPreemption(current, stack);
                    }
                }
                if (allowed && stack != null && (stack->irs.cs & 3UL) == 0) {
                    // The native ISR preserves the interrupted kernel RSP in
                    // the managed irs.rsp slot for the ring-0 scheduler path.
                    // Retain that exact value; deriving it from the managed
                    // field address would point 24 bytes below the caller
                    // stack with this ISR's native frame layout.
                    ulong interruptedRsp = stack->irs.rsp;
                    Threads[Index].Stack->irs.rsp = interruptedRsp;
                }
            }

            int fallbackIndex = -1;
            int preferredIndex = -1;
            for (int step = 1; step <= Threads.Count; step++) {
                int candidate = (Index + step) % Threads.Count;
                Thread candidateThread = Threads[candidate];
                if ((candidateThread.State != KernelThreadState.Runnable &&
                     candidateThread.State != KernelThreadState.Running) ||
                    (candidateThread.IsUserThread &&
                     (candidateThread.OwnerProcess == null ||
                      candidateThread.OwnerProcess.IsTerminal)) ||
                    candidateThread.RunOnWhichCPU != SMP.ThisCPU)
                    continue;
                if (candidateThread.IsUserThread &&
                    candidateThread.OwnerProcess != null &&
                    !candidateThread.OwnerProcess.TryAuthorizeUserEntry(
                        candidateThread.Stack == null ? 0UL :
                        candidateThread.Stack->irs.rip)) {
                    candidateThread.OwnerProcess.RejectUserDispatch(
                        candidateThread.Stack == null ? 0UL :
                        candidateThread.Stack->irs.rip);
                    KernelThreadStateTransitions.CompleteTermination(
                        ref candidateThread._state);
                    continue;
                }
                if (fallbackIndex < 0) fallbackIndex = candidate;
                if (candidate != Index && !candidateThread.IsIdleThread) {
                    preferredIndex = candidate;
                    break;
                }
            }
            if (preferredIndex >= 0) Index = preferredIndex;
            else if (fallbackIndex >= 0) Index = fallbackIndex;
            else return;

            KernelThreadStateTransitions.TryRun(ref Threads[Index]._state);
            ReapTerminatedWorkers(current, Threads[Index]);

            #region CPU Usage
            if (SMP.ThisCPU == 0) {
                if ((Timer.Ticks % 100) == 0) {
                    if (TickAll != 0 && TickIdle != 0)
                        CPUUsage = 100 - ((TickIdle * 100) / TickAll);
                    TickIdle = 0;
                    TickAll = 0;
                }
            }
            if (Threads[Index].IsIdleThread) {
                TickIdle++;
            }
            TickAll++;
            #endregion

            // A saved ring-0 RSP points into the target thread's live kernel
            // stack. Copying any selected frame over the active IDT frame can
            // overwrite caller bytes at that RSP, so pass the stable frame
            // pointer through the dummy error slot for every handoff. The
            // native epilogue chooses JMP/RSP or IRETQ from that frame.
            Threads[Index].Stack->vectorSlot = Ring0ContextSwitchMarker;
            stack->vectorSlot = Ring0ContextSwitchMarker;
            stack->errorCode = (ulong)Threads[Index].Stack;
            PrepareThreadForRun(Threads[Index]);
        }

        private static void ReapTerminatedWorkers(Thread previous,
                                                  Thread selected) {
            if (Threads == null) return;
            for (int i = 0; i < Threads.Count;) {
                Thread candidate = Threads[i];
                if (candidate == null || candidate == previous ||
                    candidate == selected || candidate.IsMainProcessThread ||
                    (candidate.State != KernelThreadState.Terminated &&
                     candidate.State != KernelThreadState.Terminating) ||
                    !candidate.IsUserThread || candidate.OwnerProcess == null) {
                    i++;
                    continue;
                }
                KernelThreadStateTransitions.CompleteTermination(
                    ref candidate._state);
                Ring3Process owner = candidate.OwnerProcess;
                owner.RetireWorker(candidate);
                RemoveThread(candidate);
            }
        }

        private static void PrepareThreadForRun(Thread thread) {
            if (thread == null) return;
            if (thread.IsUserThread && thread.OwnerProcess != null &&
                !thread.OwnerProcess.IsTerminal &&
                thread.OwnerProcess.Space != null) {
                if (!thread.OwnerProcess.TryAuthorizeUserEntry(
                        thread.Stack == null ? 0UL : thread.Stack->irs.rip)) {
                    thread.OwnerProcess.RejectUserDispatch(
                        thread.Stack == null ? 0UL : thread.Stack->irs.rip);
                    KernelThreadStateTransitions.CompleteTermination(
                        ref thread._state);
                    Native.WriteCR3(KernelCr3);
                    Native.Wrmsr(0xC0000101UL, 0);
                    return;
                }
                GDT.SetKernelStack(thread.KernelStackTop);
                Native.WriteCR3(thread.OwnerProcess.Space.RootPhysical);
                ApplyUserGs(thread);
                thread.OwnerProcess.RecordSchedulerDispatch(thread);
            } else {
                GDT.SetKernelStack(thread.KernelStackTop);
                Native.WriteCR3(KernelCr3);
                Native.Wrmsr(0xC0000101UL, 0);
            }
        }

        private static void CaptureUserGs(Thread thread) {
            if (thread != null && thread.IsUserThread)
                thread.UserGsBase = Native.Rdmsr(0xC0000101UL);
        }

        private static void ApplyUserGs(Thread thread) {
            if (thread == null || !thread.IsUserThread || thread.UserGsBase == 0) {
                Native.Wrmsr(0xC0000101UL, 0);
                return;
            }
            // No swapgs is used.  Kernel code does not trust or dereference
            // GS; the scheduler owns the user value and restores it only for
            // the selected user thread.
            Native.Wrmsr(0xC0000101UL, thread.UserGsBase);
        }
    }
}
