namespace guideXOS.FS {
    /// <summary>GPT using 512-byte sectors and the standard 128-entry table.</summary>
    internal static unsafe class Gpt {
        internal const int SectorSize = 512;
        private const int EntryBytes = 128, EntryCount = 128, TableSectors = 32;
        internal static readonly byte[] EspType = {
            0x28,0x73,0x2A,0xC1,0x1F,0xF8,0xD2,0x11,0xBA,0x4B,0,0xA0,0xC9,0x3E,0xC9,0x3B };
        // Microsoft basic data, used for the writable FAT root.
        internal static readonly byte[] RootType = {
            0xA2,0xA0,0xD0,0xEB,0xE5,0xB9,0x33,0x44,0x87,0xC0,0x68,0xB6,0xB7,0x26,0x99,0xC7 };

        internal sealed class Partition {
            internal byte[] Type, Id;
            internal ulong First, Last;
            internal ulong Count => Last - First + 1;
            internal PartitionDisk Open(Disk disk) => new PartitionDisk(disk, First, Count);
        }

        internal sealed class Table {
            internal byte[] Id;
            internal Partition[] Partitions;
        }

        internal static bool Equal(byte[] a, byte[] b) {
            if (a == null || b == null || a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
            return true;
        }
        private static bool Nonzero(byte[] a) {
            if (a == null || a.Length != 16) return false;
            for (int i = 0; i < 16; i++) if (a[i] != 0) return true;
            return false;
        }
        private static ushort U16(byte[] b, int p) => (ushort)(b[p] | b[p+1] << 8);
        private static uint U32(byte[] b, int p) => (uint)(b[p] | b[p+1] << 8 | b[p+2] << 16 | b[p+3] << 24);
        private static ulong U64(byte[] b, int p) => U32(b,p) | ((ulong)U32(b,p+4) << 32);
        private static void Put(byte[] b, int p, ulong value, int size) {
            for (int i = 0; i < size; i++) b[p+i] = (byte)(value >> (8*i));
        }
        private static byte[] Slice(byte[] b, int p, int n) {
            byte[] r = new byte[n];
            for (int i = 0; i < n; i++) r[i] = b[p+i];
            return r;
        }
        private static void Copy(byte[] dst, int p, byte[] src) {
            for (int i = 0; i < src.Length; i++) dst[p+i] = src[i];
        }
        internal static uint Crc(byte[] b, int length) {
            uint crc = 0xFFFFFFFFU;
            for (int i = 0; i < length; i++) {
                crc ^= b[i];
                for (int j = 0; j < 8; j++) crc = (crc >> 1) ^ ((crc & 1) != 0 ? 0xEDB88320U : 0U);
            }
            return ~crc;
        }
        private static bool Read(Disk d, ulong lba, byte[] b) {
            fixed (byte* p = b) return d.ReadBlocks(lba, 1, p, 512) == DiskIoResult.Success;
        }
        private static bool Write(Disk d, ulong lba, byte[] b, int offset = 0) {
            fixed (byte* p = b) return d.WriteBlocks(lba, 1, p + offset, 512) == DiskIoResult.Success;
        }
        private static bool ReadTable(Disk d, ulong lba, byte[] data) {
            fixed (byte* p = data) {
                for (uint i = 0; i < TableSectors; i++)
                    if (d.ReadBlocks(lba+i, 1, p+i*512, 512) != DiskIoResult.Success) return false;
            }
            return true;
        }
        private static bool ValidHeader(byte[] h, ulong current, ulong alternate, ulong table,
                ulong lastUsable) {
            if (U64(h,0) != 0x5452415020494645UL || U32(h,8) != 0x00010000 ||
                U32(h,12) != 92 || U32(h,20) != 0 || U64(h,24) != current ||
                U64(h,32) != alternate || U64(h,40) != 34 || U64(h,48) != lastUsable ||
                U64(h,72) != table || U32(h,80) != EntryCount || U32(h,84) != EntryBytes ||
                !Nonzero(Slice(h,56,16))) return false;
            uint expected = U32(h,16);
            Put(h,16,0,4);
            uint actual = Crc(h,92);
            Put(h,16,expected,4);
            return actual == expected;
        }
        internal static bool TryRead(Disk d, out Table table) {
            table = null;
            if (d == null || d.BlockSize != 512 || d.BlockCount < 68 || !d.IsAvailable) return false;
            ulong end = d.BlockCount - 1, last = end - 33;
            byte[] a = new byte[512], b = new byte[512], mbr = new byte[512];
            if (!Read(d,0,mbr) || mbr[510] != 0x55 || mbr[511] != 0xAA ||
                mbr[450] != 0xEE || U32(mbr,454) != 1 ||
                U32(mbr,458) != (end > 0xFFFFFFFFUL ? 0xFFFFFFFFU : (uint)end)) return false;
            for (int i=462; i<510; i++) if (mbr[i] != 0) return false;
            if (!Read(d,1,a) || !Read(d,end,b) || !ValidHeader(a,1,end,2,last) ||
                !ValidHeader(b,end,1,end-32,last) || !Equal(Slice(a,56,16),Slice(b,56,16)) ||
                U32(a,88) != U32(b,88)) return false;
            byte[] entries = new byte[EntryCount*EntryBytes], backup = new byte[EntryCount*EntryBytes];
            if (!ReadTable(d,2,entries) || !ReadTable(d,end-32,backup) ||
                Crc(entries,entries.Length) != U32(a,88) || !Equal(entries,backup)) return false;
            int count = 0;
            for (int i = 0; i < EntryCount; i++) if (Nonzero(Slice(entries,i*128,16))) count++;
            Partition[] parts = new Partition[count];
            int n = 0;
            for (int i = 0; i < EntryCount; i++) {
                int p = i*128;
                byte[] type = Slice(entries,p,16);
                if (!Nonzero(type)) continue;
                byte[] id = Slice(entries,p+16,16);
                ulong first = U64(entries,p+32), final = U64(entries,p+40);
                if (!Nonzero(id) || first < 34 || first % 2048 != 0 ||
                    first > final || final > last) return false;
                for (int j = 0; j < n; j++)
                    if (Equal(id,parts[j].Id) || (first <= parts[j].Last && final >= parts[j].First)) return false;
                parts[n++] = new Partition { Type=type, Id=id, First=first, Last=final };
            }
            table = new Table { Id=Slice(a,56,16), Partitions=parts };
            return true;
        }

        private static byte[] Header(ulong current, ulong alternate, ulong entries,
                ulong last, byte[] id, uint crc) {
            byte[] h = new byte[512];
            Put(h,0,0x5452415020494645UL,8); Put(h,8,0x10000,4); Put(h,12,92,4);
            Put(h,24,current,8); Put(h,32,alternate,8); Put(h,40,34,8); Put(h,48,last,8);
            Copy(h,56,id); Put(h,72,entries,8); Put(h,80,EntryCount,4);
            Put(h,84,EntryBytes,4); Put(h,88,crc,4); Put(h,16,Crc(h,92),4);
            return h;
        }
        private static void Entry(byte[] b, int offset, Partition p, string name) {
            Copy(b,offset,p.Type); Copy(b,offset+16,p.Id);
            Put(b,offset+32,p.First,8); Put(b,offset+40,p.Last,8);
            for (int i=0; i<name.Length && i<36; i++) Put(b,offset+56+i*2,name[i],2);
        }
        /// <summary>Creates a fixed aligned ESP and root. Caller must authorize the device first.</summary>
        internal static bool Create(Disk d, byte[] diskId, byte[] espId, byte[] rootId, out Table result) {
            result = null;
            if (d == null || d.BlockSize != 512 || d.BlockCount < 786500 ||
                !Nonzero(diskId) || !Nonzero(espId) || !Nonzero(rootId) ||
                Equal(diskId,espId) || Equal(diskId,rootId) || Equal(espId,rootId) ||
                (d.Capabilities & (DiskCapabilities.Writable | DiskCapabilities.FlushSupported)) !=
                    (DiskCapabilities.Writable | DiskCapabilities.FlushSupported)) return false;
            ulong end = d.BlockCount-1, last = end-33;
            Partition esp = new Partition { Type=EspType, Id=espId, First=2048, Last=264191 };
            Partition root = new Partition { Type=RootType, Id=rootId, First=264192, Last=last };
            if (root.Last < root.First) return false;
            byte[] entries = new byte[EntryCount*EntryBytes];
            Entry(entries,0,esp,"EFI System"); Entry(entries,128,root,"guideXOS root");
            uint crc = Crc(entries,entries.Length);
            byte[] primary = Header(1,end,2,last,diskId,crc);
            byte[] backup = Header(end,1,end-32,last,diskId,crc);
            byte[] mbr = new byte[512];
            mbr[447]=0; mbr[448]=2; mbr[449]=0;
            mbr[446+4]=0xEE; mbr[451]=0xFF; mbr[452]=0xFF; mbr[453]=0xFF;
            Put(mbr,446+8,1,4);
            Put(mbr,446+12,end > 0xFFFFFFFFUL ? 0xFFFFFFFFUL : end,4);
            mbr[510]=0x55; mbr[511]=0xAA;
            // Backup first, then primary. An interrupted write cannot pass TryRead.
            for (int i=0; i<TableSectors; i++)
                if (!Write(d,end-32+(ulong)i,entries,i*512)) return false;
            if (!Write(d,end,backup) || d.Flush() != DiskIoResult.Success) return false;
            for (int i=0; i<TableSectors; i++)
                if (!Write(d,2+(ulong)i,entries,i*512)) return false;
            if (!Write(d,1,primary) || !Write(d,0,mbr) || d.Flush() != DiskIoResult.Success) return false;
            if (!TryRead(d,out Table readback) || !Equal(readback.Id,diskId)) return false;
            result = readback;
            return true;
        }
    }
}
