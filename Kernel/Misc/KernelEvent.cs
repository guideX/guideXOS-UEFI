using System;
using guideXOS.Kernel.Drivers;

namespace guideXOS.Misc {
    internal readonly struct KernelEventHandle {
        internal readonly ulong Value;
        internal KernelEventHandle(ulong value) { Value = value; }
        internal bool IsValid => Value != 0;
        internal int Slot => (int)(Value & 0xFFFFFFFFUL) - 1;
        internal uint Generation => (uint)(Value >> 32);
    }

    internal sealed class KernelEventObject {
        private readonly Ring3Process _owner;
        private readonly ulong[] _wakeIds = new ulong[KernelEventWaitCore.MaximumWaiters];
        private readonly KernelEventWaitCore _waitCore;
        private bool _closed;

        internal KernelEventObject(Ring3Process owner, bool manualReset,
                                   bool initiallySignaled) {
            _owner = owner;
            _waitCore = new KernelEventWaitCore(manualReset, initiallySignaled);
        }

        internal Ring3Process Owner => _owner;
        internal bool IsClosed => _closed || _waitCore.IsClosed;

        internal KernelWaitResult Wait(Thread thread, ulong timeoutTicks) {
            if (_closed || _owner == null || _owner.IsTerminal || thread == null ||
                SMP.ThisCPU != 0 ||
                thread.OwnerProcess != _owner || !thread.IsUserThread ||
                thread != ThreadPool.CurrentThread)
                return KernelWaitResult.Failed;

            KernelWaitResult result = _waitCore.BeginWait(thread.Id,
                Timer.Ticks, timeoutTicks);
            if (result != KernelWaitResult.Pending) return result;
            if (!ThreadPool.BlockCurrent(thread, this)) {
                _waitCore.CancelWait(thread.Id);
                return KernelWaitResult.Failed;
            }
            return KernelWaitResult.Pending;
        }

        internal bool Signal() {
            if (SMP.ThisCPU != 0 || _closed ||
                !_waitCore.Signal(_wakeIds, out int count))
                return false;
            for (int i = 0; i < count; i++)
                _owner.WakeEventWaiter(_wakeIds[i], this,
                                       KernelWaitResult.Signaled);
            return true;
        }

        internal bool Reset() => SMP.ThisCPU == 0 && !_closed &&
                                 _waitCore.Reset();

        internal bool Close(bool wakeWaiters) {
            if (SMP.ThisCPU != 0 || _closed) return false;
            int count = _waitCore.Close(_wakeIds);
            _closed = true;
            if (wakeWaiters) {
                for (int i = 0; i < count; i++)
                    _owner.WakeEventWaiter(_wakeIds[i], this,
                                           KernelWaitResult.Failed);
            }
            return true;
        }

        internal void ProcessTimeouts(ulong now) {
            if (_closed) return;
            int count = _waitCore.Expire(now, _wakeIds);
            for (int i = 0; i < count; i++)
                _owner.WakeEventWaiter(_wakeIds[i], this,
                                       KernelWaitResult.Timeout);
        }
    }

    /// <summary>Process-owned, generation-checked event handles.</summary>
    internal sealed class KernelEventTable {
        internal const int Capacity = 16;
        private readonly Ring3Process _owner;
        private readonly KernelEventObject[] _slots =
            new KernelEventObject[Capacity];
        private readonly uint[] _generations = new uint[Capacity];

        internal KernelEventTable(Ring3Process owner) { _owner = owner; }

        internal bool TryCreate(bool manualReset, bool initiallySignaled,
                                out KernelEventHandle handle) {
            handle = default(KernelEventHandle);
            if (SMP.ThisCPU != 0 || _owner == null || _owner.IsTerminal)
                return false;
            for (int i = 0; i < Capacity; i++) {
                if (_slots[i] != null) continue;
                uint generation = NextGeneration(_generations[i]);
                KernelEventObject candidate;
                try {
                    candidate = new KernelEventObject(_owner, manualReset,
                                                      initiallySignaled);
                } catch {
                    return false;
                }
                _generations[i] = generation;
                _slots[i] = candidate;
                handle = new KernelEventHandle(((ulong)generation << 32) |
                                               (uint)(i + 1));
                return true;
            }
            return false;
        }

        internal KernelEventObject Resolve(KernelEventHandle handle) {
            int slot = handle.Slot;
            if (!handle.IsValid || handle.Generation == 0 || slot < 0 ||
                slot >= Capacity || _slots[slot] == null ||
                _generations[slot] != handle.Generation ||
                _slots[slot].IsClosed) return null;
            return _slots[slot];
        }

        internal bool Close(KernelEventHandle handle) {
            if (SMP.ThisCPU != 0) return false;
            KernelEventObject value = Resolve(handle);
            if (value == null) return false;
            _slots[handle.Slot] = null;
            return value.Close(wakeWaiters: true);
        }

        internal void CloseAll(bool wakeWaiters) {
            if (SMP.ThisCPU != 0) return;
            for (int i = 0; i < Capacity; i++) {
                KernelEventObject value = _slots[i];
                _slots[i] = null;
                if (value != null) value.Close(wakeWaiters);
            }
        }

        internal void ProcessTimeouts(ulong now) {
            for (int i = 0; i < Capacity; i++)
                if (_slots[i] != null) _slots[i].ProcessTimeouts(now);
        }

        private static uint NextGeneration(uint current) =>
            current == 0xFFFFFFFFU ? 1U : current + 1U;
    }
}
