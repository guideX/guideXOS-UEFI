using System;

namespace guideXOS.Misc {
    internal enum KernelThreadState : byte {
        Created, Runnable, Running, Blocked, Terminating, Terminated
    }

    internal static class KernelThreadStateTransitions {
        internal static bool TryStart(ref KernelThreadState state) {
            if (state != KernelThreadState.Created) return false;
            state = KernelThreadState.Runnable;
            return true;
        }

        internal static bool TryRun(ref KernelThreadState state) {
            if (state != KernelThreadState.Runnable) return false;
            state = KernelThreadState.Running;
            return true;
        }

        internal static bool TryPreempt(ref KernelThreadState state) {
            if (state != KernelThreadState.Running) return false;
            state = KernelThreadState.Runnable;
            return true;
        }

        internal static bool TryBlock(ref KernelThreadState state,
                bool current, bool ownerLive, bool schedulingEnabled,
                bool schedulerLockHeld, bool directUser) {
            if (state != KernelThreadState.Running || !current || !ownerLive ||
                !schedulingEnabled || schedulerLockHeld || directUser)
                return false;
            state = KernelThreadState.Blocked;
            return true;
        }

        internal static bool TryWake(ref KernelThreadState state,
                                     bool ownerLive) {
            if (state != KernelThreadState.Blocked || !ownerLive) return false;
            state = KernelThreadState.Runnable;
            return true;
        }

        internal static void RequestTermination(ref KernelThreadState state) {
            if (state != KernelThreadState.Terminated &&
                state != KernelThreadState.Terminating)
                state = KernelThreadState.Terminating;
        }

        internal static void CompleteTermination(ref KernelThreadState state) {
            state = KernelThreadState.Terminated;
        }
    }

    internal enum KernelWaitResult : uint {
        Signaled = 0,
        Pending = 0x100,
        Timeout = 0x102,
        Failed = 0xFFFFFFFF
    }

    /// <summary>
    /// Bounded event state and waiter bookkeeping shared by the kernel event
    /// object and its hosted interleaving tests.  The caller serializes every
    /// operation with the scheduler's single-CPU interrupt boundary.
    /// </summary>
    internal sealed class KernelEventWaitCore {
        internal const int MaximumWaiters = 32;
        internal const ulong InfiniteTimeout = 0xFFFFFFFFFFFFFFFFUL;

        private struct Waiter {
            internal ulong ThreadId;
            internal ulong Deadline;
            internal bool Infinite;
            internal bool Occupied;
        }

        private readonly Waiter[] _waiters = new Waiter[MaximumWaiters];
        private readonly bool _manualReset;
        private bool _signaled;
        private bool _closed;
        private int _waiterCount;

        internal KernelEventWaitCore(bool manualReset, bool initiallySignaled) {
            _manualReset = manualReset;
            _signaled = initiallySignaled;
        }

        internal bool IsClosed => _closed;
        internal bool IsSignaled => _signaled;
        internal int WaiterCount => _waiterCount;

        internal KernelWaitResult BeginWait(ulong threadId, ulong now,
                ulong timeoutTicks) {
            if (_closed || threadId == 0) return KernelWaitResult.Failed;
            if (_signaled) {
                if (!_manualReset) _signaled = false;
                return KernelWaitResult.Signaled;
            }
            if (timeoutTicks == 0) return KernelWaitResult.Timeout;
            if (timeoutTicks != InfiniteTimeout &&
                timeoutTicks > 0x7FFFFFFFFFFFFFFFUL)
                return KernelWaitResult.Failed;
            if (Contains(threadId) || _waiterCount == MaximumWaiters)
                return KernelWaitResult.Failed;

            ulong deadline = timeoutTicks == InfiniteTimeout ?
                0UL : unchecked(now + timeoutTicks);
            for (int i = 0; i < _waiters.Length; i++) {
                if (_waiters[i].Occupied) continue;
                _waiters[i].ThreadId = threadId;
                _waiters[i].Deadline = deadline;
                _waiters[i].Infinite = timeoutTicks == InfiniteTimeout;
                _waiters[i].Occupied = true;
                _waiterCount++;
                return KernelWaitResult.Pending;
            }
            return KernelWaitResult.Failed;
        }

        internal bool CancelWait(ulong threadId) {
            if (threadId == 0) return false;
            for (int i = 0; i < _waiters.Length; i++) {
                if (!_waiters[i].Occupied ||
                    _waiters[i].ThreadId != threadId) continue;
                RemoveAt(i);
                return true;
            }
            return false;
        }

        internal bool Signal(ulong[] wakeIds, out int wakeCount) {
            wakeCount = 0;
            if (_closed || wakeIds == null ||
                wakeIds.Length < (_manualReset ? _waiterCount : 1)) return false;
            if (_manualReset) {
                _signaled = true;
                for (int i = 0; i < _waiters.Length; i++) {
                    if (!_waiters[i].Occupied) continue;
                    wakeIds[wakeCount++] = _waiters[i].ThreadId;
                    RemoveAt(i);
                }
                return true;
            }
            if (_waiterCount == 0) {
                _signaled = true;
                return true;
            }
            for (int i = 0; i < _waiters.Length; i++) {
                if (!_waiters[i].Occupied) continue;
                wakeIds[wakeCount++] = _waiters[i].ThreadId;
                RemoveAt(i);
                _signaled = false;
                return true;
            }
            return false;
        }

        internal bool Reset() {
            if (_closed) return false;
            _signaled = false;
            return true;
        }

        internal int Expire(ulong now, ulong[] wakeIds) {
            if (_closed || wakeIds == null || wakeIds.Length < _waiterCount)
                return 0;
            int count = 0;
            for (int i = 0; i < _waiters.Length; i++) {
                if (!_waiters[i].Occupied ||
                    _waiters[i].Infinite ||
                    !DeadlineReached(now, _waiters[i].Deadline)) continue;
                if (count >= wakeIds.Length) break;
                wakeIds[count++] = _waiters[i].ThreadId;
                RemoveAt(i);
            }
            return count;
        }

        internal int Close(ulong[] wakeIds) {
            if (_closed || wakeIds == null || wakeIds.Length < _waiterCount)
                return 0;
            _closed = true;
            _signaled = false;
            int count = 0;
            for (int i = 0; i < _waiters.Length && count < wakeIds.Length; i++) {
                if (!_waiters[i].Occupied) continue;
                wakeIds[count++] = _waiters[i].ThreadId;
                RemoveAt(i);
            }
            return count;
        }

        private bool Contains(ulong threadId) {
            for (int i = 0; i < _waiters.Length; i++)
                if (_waiters[i].Occupied && _waiters[i].ThreadId == threadId)
                    return true;
            return false;
        }

        private void RemoveAt(int index) {
            _waiters[index].ThreadId = 0;
            _waiters[index].Deadline = 0;
            _waiters[index].Infinite = false;
            _waiters[index].Occupied = false;
            _waiterCount--;
        }

        private static bool DeadlineReached(ulong now, ulong deadline) =>
            unchecked((long)(now - deadline)) >= 0;
    }
}
