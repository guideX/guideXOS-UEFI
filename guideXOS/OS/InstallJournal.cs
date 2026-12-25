using guideXOS.FS;

namespace guideXOS.OS {
    internal enum InstallJournalReadResult : byte {
        Unavailable = 0,
        Empty = 1,
        InProgress = 2,
        Complete = 3,
        Invalid = 4
    }

    internal sealed class InstallJournalRecord {
        internal readonly ulong Blocks;
        internal readonly bool Complete;
        internal readonly byte[] DiskId, EspId, RootId;
        internal InstallJournalRecord(ulong blocks,bool complete,byte[] disk,byte[] esp,byte[] root) {
            Blocks=blocks; Complete=complete; DiskId=disk; EspId=esp; RootId=root;
        }
    }

    /// <summary>
    /// Durable transaction gate in the first GPT usable sector, outside both
    /// installed partitions. A started record permits replay after interruption;
    /// boot accepts only a completed record matching both partition markers.
    /// </summary>
    internal static unsafe class InstallJournal {
        internal const ulong Lba = 34;
        private const int RecordBytes = 72;

        private static bool AllZero(byte[] b) {
            for (int i=0; i<b.Length; i++) if (b[i] != 0) return false;
            return true;
        }
        private static byte U8(byte[] b,int p) => b[p];
        private static uint U32(byte[] b,int p) => (uint)(b[p] | b[p+1]<<8 | b[p+2]<<16 | b[p+3]<<24);
        private static ulong U64(byte[] b,int p) => U32(b,p) | ((ulong)U32(b,p+4)<<32);
        private static void Put(byte[] b,int p,ulong v,int n) {
            for (int i=0; i<n; i++) b[p+i]=(byte)(v>>(8*i));
        }
        private static bool Nonzero(byte[] b) {
            if (b == null || b.Length != 16) return false;
            byte any=0; for (int i=0; i<16; i++) any |= b[i];
            return any != 0;
        }
        private static bool Same(byte[] a,byte[] b) => Gpt.Equal(a,b);
        private static byte[] Slice(byte[] b,int p) {
            byte[] r=new byte[16]; for (int i=0; i<16; i++) r[i]=b[p+i]; return r;
        }
        internal static unsafe bool GptAreasBlank(Disk disk) {
            if (disk == null || disk.BlockSize != 512 || disk.BlockCount < 67 || !disk.IsAvailable)
                return false;
            byte[] sector=new byte[512];
            fixed (byte* p=sector) {
                for (ulong lba=0; lba<34; lba++) {
                    if (disk.ReadBlocks(lba,1,p,512) != DiskIoResult.Success) return false;
                    for (int i=0; i<512; i++) if (sector[i]!=0) return false;
                }
                for (ulong lba=disk.BlockCount-33; lba<disk.BlockCount; lba++) {
                    if (disk.ReadBlocks(lba,1,p,512) != DiskIoResult.Success) return false;
                    for (int i=0; i<512; i++) if (sector[i]!=0) return false;
                }
            }
            return true;
        }
        private static bool ValidIds(ulong blocks,byte[] disk,byte[] esp,byte[] root) =>
            blocks >= 786500UL && Nonzero(disk) && Nonzero(esp) && Nonzero(root) &&
            !Same(disk,esp) && !Same(disk,root) && !Same(esp,root);

        private static byte[] Serialize(InstallJournalRecord record) {
            byte[] b=new byte[512];
            b[0]=0x47; b[1]=0x58; b[2]=0x49; b[3]=0x4A;
            b[4]=1; b[5]=record.Complete ? (byte)2 : (byte)1;
            Put(b,8,record.Blocks,8);
            for (int i=0; i<16; i++) {
                b[16+i]=record.DiskId[i]; b[32+i]=record.EspId[i]; b[48+i]=record.RootId[i];
            }
            Put(b,64,Gpt.Crc(b,64),4);
            return b;
        }

        internal static InstallJournalReadResult Read(Disk disk,out InstallJournalRecord record) {
            record=null;
            if (disk == null || disk.BlockSize != 512 || disk.BlockCount <= Lba || !disk.IsAvailable)
                return InstallJournalReadResult.Unavailable;
            byte[] b=new byte[512];
            fixed (byte* p=b) {
                if (disk.ReadBlocks(Lba,1,p,512) != DiskIoResult.Success)
                    return InstallJournalReadResult.Unavailable;
            }
            if (AllZero(b)) return InstallJournalReadResult.Empty;
            if (U8(b,0)!=0x47 || U8(b,1)!=0x58 || U8(b,2)!=0x49 || U8(b,3)!=0x4A ||
                U8(b,4)!=1 || (U8(b,5)!=1 && U8(b,5)!=2) || U8(b,6)!=0 || U8(b,7)!=0 ||
                U32(b,64)!=Gpt.Crc(b,64) || U32(b,68)!=0)
                return InstallJournalReadResult.Invalid;
            for (int i=RecordBytes; i<512; i++) if (b[i]!=0) return InstallJournalReadResult.Invalid;
            ulong blocks=U64(b,8);
            byte[] diskId=Slice(b,16), espId=Slice(b,32), rootId=Slice(b,48);
            if (blocks != disk.BlockCount || !ValidIds(blocks,diskId,espId,rootId))
                return InstallJournalReadResult.Invalid;
            bool complete=U8(b,5)==2;
            record=new InstallJournalRecord(blocks,complete,diskId,espId,rootId);
            return complete ? InstallJournalReadResult.Complete : InstallJournalReadResult.InProgress;
        }

        private static bool Persist(Disk disk,InstallJournalRecord record) {
            byte[] expected=Serialize(record), actual=new byte[512];
            fixed (byte* p=expected)
                if (disk.WriteBlocks(Lba,1,p,512) != DiskIoResult.Success) return false;
            if (disk.Flush() != DiskIoResult.Success) return false;
            fixed (byte* p=actual)
                if (disk.ReadBlocks(Lba,1,p,512) != DiskIoResult.Success) return false;
            return Gpt.Equal(expected,actual);
        }

        internal static bool Begin(Disk disk,byte[] diskId,byte[] espId,byte[] rootId) {
            if (disk == null || disk.BlockSize != 512 || !disk.IsAvailable ||
                (disk.Capabilities & (DiskCapabilities.Writable|DiskCapabilities.FlushSupported)) !=
                (DiskCapabilities.Writable|DiskCapabilities.FlushSupported) ||
                !ValidIds(disk.BlockCount,diskId,espId,rootId)) return false;
            InstallJournalReadResult state=Read(disk,out InstallJournalRecord old);
            if (state == InstallJournalReadResult.InProgress) {
                if (!Matches(old,diskId,espId,rootId)) return false;
            } else if (state == InstallJournalReadResult.Invalid) {
                // A torn first journal write is retryable only while both GPT
                // metadata areas remain blank. Never overwrite an existing map.
                if (!GptAreasBlank(disk)) return false;
            } else if (state != InstallJournalReadResult.Empty) return false;
            return Persist(disk,new InstallJournalRecord(disk.BlockCount,false,diskId,espId,rootId));
        }

        internal static bool Complete(Disk disk,byte[] diskId,byte[] espId,byte[] rootId) {
            if (disk == null || !disk.IsAvailable ||
                (disk.Capabilities & (DiskCapabilities.Writable|DiskCapabilities.FlushSupported)) !=
                (DiskCapabilities.Writable|DiskCapabilities.FlushSupported) ||
                Read(disk,out InstallJournalRecord old) != InstallJournalReadResult.InProgress ||
                !Matches(old,diskId,espId,rootId)) return false;
            return Persist(disk,new InstallJournalRecord(disk.BlockCount,true,diskId,espId,rootId));
        }

        internal static bool Matches(InstallJournalRecord record,byte[] diskId,byte[] espId,byte[] rootId) =>
            record != null && Same(record.DiskId,diskId) && Same(record.EspId,espId) &&
            Same(record.RootId,rootId);

        internal static bool SameRecord(InstallJournalRecord a,InstallJournalRecord b) =>
            a != null && b != null && a.Blocks == b.Blocks && a.Complete == b.Complete &&
            Matches(a,b.DiskId,b.EspId,b.RootId);

        internal static bool ValidForBoot(Disk disk,byte[] espMarker,byte[] rootMarker,
                byte[] diskId,byte[] espId,byte[] rootId) {
            if (Read(disk,out InstallJournalRecord record) != InstallJournalReadResult.Complete ||
                !Matches(record,diskId,espId,rootId) ||
                !InstallMarker.Valid(espMarker,diskId,espId,out byte[] espRoot) ||
                !InstallMarker.Valid(rootMarker,diskId,espId,out byte[] markerRoot)) return false;
            return Same(espRoot,rootId) && Same(markerRoot,rootId);
        }
    }
}
