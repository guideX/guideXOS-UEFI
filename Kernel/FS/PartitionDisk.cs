namespace guideXOS.FS {
    /// <summary>A bounded view of a partition. All addresses are relative to its start.</summary>
    internal sealed class PartitionDisk : Disk {
        private readonly Disk _parent;
        private readonly ulong _start;
        private readonly ulong _length;

        internal PartitionDisk(Disk parent, ulong start, ulong length) {
            if (parent == null || length == 0 || start > parent.BlockCount ||
                length > parent.BlockCount - start) return;
            _parent = parent;
            _start = start;
            _length = length;
        }

        public override uint BlockSize => _parent == null ? 0 : _parent.BlockSize;
        public override ulong BlockCount => _length;
        public override bool IsAvailable => _parent != null && _parent.IsAvailable &&
            _start <= _parent.BlockCount && _length <= _parent.BlockCount - _start;
        public override DiskCapabilities Capabilities => _parent == null ? DiskCapabilities.None : _parent.Capabilities;
        protected override unsafe DiskIoResult ReadCore(ulong lba, uint count, byte* data) =>
            _parent.ReadBlocks(_start + lba, count, data, (ulong)count * BlockSize);
        protected override unsafe DiskIoResult WriteCore(ulong lba, uint count, byte* data) =>
            _parent.WriteBlocks(_start + lba, count, data, (ulong)count * BlockSize);
        protected override DiskIoResult FlushCore() => _parent.Flush();
    }
}
