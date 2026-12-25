using guideXOS.FS;
using guideXOS.Kernel.Drivers;
using guideXOS.Misc;

namespace guideXOS.OS {
    /// <summary>Installs from the verified boot ESP to an explicitly selected disposable QEMU disk.</summary>
    internal static class NativeInstaller {
        private static int _sequence;

        internal sealed class Target {
            internal readonly SATA.SATADevice Device;
            internal readonly string Serial, Model;
            internal readonly ulong Blocks;
            internal readonly uint BlockSize;
            internal readonly InstallJournalRecord Recovery;
            internal Target(SATA.SATADevice d,InstallJournalRecord recovery) {
                Device=d; Serial=d.Serial; Model=d.Model; Blocks=d.BlockCount; BlockSize=d.BlockSize;
                Recovery=recovery;
            }
            internal bool Current() {
                if (SATA.Ports == null || Device == null ||
                    (Device.Capabilities & (DiskCapabilities.Writable | DiskCapabilities.FlushSupported)) !=
                    (DiskCapabilities.Writable | DiskCapabilities.FlushSupported)) return false;
                int matches=0;
                for (int i=0; i<SATA.Ports.Count; i++)
                    if (SATA.Ports[i] != null && SATA.Ports[i].Serial == Serial) matches++;
                return InstallationPolicy.Eligible(Serial,Model,Blocks,BlockSize,matches,false) &&
                    InstallationPolicy.Same(Serial,Model,Blocks,BlockSize,
                        Device.Serial,Device.Model,Device.BlockCount,Device.BlockSize) &&
                    Device.MatchesIdentity(Serial,Model,Blocks,BlockSize);
            }
            internal bool StateCurrent() {
                if (!Current() || !TryResolveState(Device,out InstallJournalRecord current)) return false;
                if (Recovery == null) return current == null;
                return InstallJournal.SameRecord(Recovery,current);
            }
        }

        internal static Target Discover() {
            if (!SystemMode.IsLiveMode || !InstalledStorage.FindBootDisk(out SATA.SATADevice boot,
                    out _,out _) || SATA.Ports == null) return null;
            Target found=null;
            for (int i=0; i<SATA.Ports.Count; i++) {
                SATA.SATADevice d=SATA.Ports[i];
                if (d == null || d == boot || d.Serial != InstallationPolicy.DisposableSerial) continue;
                if (!d.MatchesIdentity(d.Serial,d.Model,d.BlockCount,d.BlockSize) ||
                    !TryResolveState(d,out InstallJournalRecord recovery)) return null;
                Target candidate=new Target(d,recovery);
                if (!candidate.Current()) return null;
                if (found != null) return null;
                found=candidate;
            }
            return found;
        }

        private static bool TryResolveState(Disk disk,out InstallJournalRecord recovery) {
            recovery=null;
            InstallJournalReadResult state=InstallJournal.Read(disk,out InstallJournalRecord record);
            if (state == InstallJournalReadResult.Empty) return InstallJournal.GptAreasBlank(disk);
            if (state == InstallJournalReadResult.Invalid) return InstallJournal.GptAreasBlank(disk);
            if (state != InstallJournalReadResult.InProgress || record == null) return false;
            if (record.Blocks != disk.BlockCount) return false;
            if (Gpt.TryRead(disk,out Gpt.Table table)) {
                if (!Gpt.Equal(table.Id,record.DiskId) || table.Partitions.Length != 2) return false;
                bool esp=false, root=false;
                for (int i=0; i<table.Partitions.Length; i++) {
                    Gpt.Partition p=table.Partitions[i];
                    if (Gpt.Equal(p.Type,Gpt.EspType) && Gpt.Equal(p.Id,record.EspId)) esp=true;
                    else if (Gpt.Equal(p.Type,Gpt.RootType) && Gpt.Equal(p.Id,record.RootId)) root=true;
                    else return false;
                }
                if (!esp || !root) return false;
            }
            recovery=record;
            return true;
        }

        // Every write reissues IDENTIFY. The selected device, serial, model and
        // geometry are captured before the user confirms the warning.
        private sealed class GuardedDisk : Disk {
            private readonly Target _target;
            internal GuardedDisk(Target target) { _target=target; }
            public override uint BlockSize => _target.BlockSize;
            public override ulong BlockCount => _target.Blocks;
            public override DiskCapabilities Capabilities => _target.Device.Capabilities;
            public override bool IsAvailable => _target.Device.IsAvailable;
            protected override unsafe DiskIoResult ReadCore(ulong lba,uint count,byte* data) =>
                _target.Device.ReadBlocks(lba,count,data,(ulong)count*BlockSize);
            protected override unsafe DiskIoResult WriteCore(ulong lba,uint count,byte* data) =>
                !_target.Current() ? DiskIoResult.MediaUnavailable :
                _target.Device.WriteBlocks(lba,count,data,(ulong)count*BlockSize);
            protected override DiskIoResult FlushCore() =>
                !_target.Current() ? DiskIoResult.MediaUnavailable : _target.Device.Flush();
        }

        private static byte[] NewId(byte[] boot,ulong seed) {
            byte[] id=new byte[16];
            ulong state=seed ^ 0x9E3779B97F4A7C15UL;
            for (int i=0; i<16; i++) {
                state ^= (ulong)boot[i] << ((i%8)*8);
                state ^= state << 13; state ^= state >> 7; state ^= state << 17;
                id[i]=(byte)(state >> 24);
            }
            id[7]=(byte)((id[7]&15)|0x40); id[8]=(byte)((id[8]&63)|0x80);
            return id;
        }
        private static bool AssetValid(string path,byte[] b) {
            if (b == null || b.Length < 64) return false;
            if (path == "/kernel.elf")
                return b[0]==0x7F && b[1]==0x45 && b[2]==0x4C && b[3]==0x46 &&
                    b[4]==2 && b[5]==1 && b[18]==0x3E && b[19]==0;
            if (path == "/ramdisk.img")
                return b[0]==0x52 && b[1]==0x44 && b[2]==0x53 && b[3]==0x4B &&
                    b[4]==1 && b[5]==0 && b[6]==0 && b[7]==0;
            if (b[0]!=0x4D || b[1]!=0x5A) return false;
            uint pe=(uint)(b[60] | b[61]<<8 | b[62]<<16 | b[63]<<24);
            return pe <= (uint)b.Length-26 && b[pe]==0x50 && b[pe+1]==0x45 &&
                b[pe+2]==0 && b[pe+3]==0 && b[pe+4]==0x64 && b[pe+5]==0x86 &&
                b[pe+24]==0x0B && b[pe+25]==0x02;
        }
        private static bool CopyAsset(FAT source,FAT dest,string path,int index) {
            byte[] data=null, readback=null;
            try {
                return source.TryReadAllBytes(path,out data) == FatOperationResult.Success &&
                    AssetValid(path,data) && InstalledStorage.MatchesBootAsset(index,data) &&
                    dest.TryWriteAllBytes(path,data) == FatOperationResult.Success &&
                    dest.TrySync() == FatOperationResult.Success &&
                    dest.TryReadAllBytes(path,out readback) == FatOperationResult.Success &&
                    Gpt.Equal(data,readback);
            } finally {
                if (data != null) data.Dispose();
                if (readback != null) readback.Dispose();
            }
        }
        private static bool VerifyAsset(FAT source,string path,int index) {
            byte[] data=null;
            try {
                return source.TryReadAllBytes(path,out data) == FatOperationResult.Success &&
                    AssetValid(path,data) && InstalledStorage.MatchesBootAsset(index,data);
            } finally {
                if (data != null) data.Dispose();
            }
        }

        /// <summary>Called only from the explicit confirmation action in the installer UI.</summary>
        internal static string InstallConfirmed(Target target) {
            if (!SystemMode.IsLiveMode || target == null || !target.StateCurrent() ||
                !InstalledStorage.FindBootDisk(out SATA.SATADevice boot,out Gpt.Table bootTable,
                    out Gpt.Partition bootEsp) || boot == target.Device ||
                !boot.MatchesIdentity(boot.Serial,boot.Model,boot.BlockCount,boot.BlockSize) ||
                target.Recovery == null && !InstallJournal.GptAreasBlank(target.Device))
                return "Target changed or is not a blank disposable disk.";
            FAT source=new FAT(bootEsp.Open(boot),false);
            if (!source.IsMounted) return "Boot ESP could not be mounted.";
            string[] paths={"/EFI/BOOT/BOOTX64.EFI","/kernel.elf","/ramdisk.img"};
            // Validate every source before the first destructive operation.
            for (int i=0; i<paths.Length; i++)
                if (!VerifyAsset(source,paths[i],i))
                    return "A required boot file is missing or differs from the boot image.";
            if (!target.StateCurrent() ||
                !InstalledStorage.FindBootDisk(out SATA.SATADevice currentBoot,out Gpt.Table currentTable,
                    out Gpt.Partition currentEsp) || currentBoot != boot ||
                !Gpt.Equal(currentTable.Id,bootTable.Id) || !Gpt.Equal(currentEsp.Id,bootEsp.Id))
                return "Device identity changed after confirmation.";
            GuardedDisk disk=new GuardedDisk(target);
            byte[] diskId,espId,rootId;
            if (target.Recovery != null) {
                diskId=target.Recovery.DiskId; espId=target.Recovery.EspId; rootId=target.Recovery.RootId;
            } else {
                ulong seed=Timer.Ticks ^ ((ulong)++_sequence << 32) ^ target.Blocks;
                diskId=NewId(InstalledStorage.BootPartitionId,seed);
                espId=NewId(diskId,seed ^ 0x455350UL);
                rootId=NewId(diskId,seed ^ 0x524F4F54UL);
            }
            BootConsole.WriteLine(target.Recovery == null
                ? "[INSTALL] Starting installation on confirmed disposable disk"
                : "[INSTALL] Resuming interrupted installation on confirmed disposable disk");
            TransactionOperations operations=new TransactionOperations(target,disk,source,diskId,espId,rootId);
            InstallTransactionResult result=InstallTransaction.Run(ref operations);
            if (result == InstallTransactionResult.Success) {
                BootConsole.WriteLine("[INSTALL] Installation verified and flushed");
                return null;
            }
            return InstallTransaction.Describe(result);
        }

        private struct TransactionOperations : IInstallTransactionOperations {
            private readonly Target _target;
            private readonly GuardedDisk _disk;
            private readonly FAT _source;
            private readonly byte[] _diskId,_espId,_rootId;
            private Gpt.Partition _esp,_root;
            private FAT _espFs,_rootFs;
            private static readonly string[] AssetPaths={"/EFI/BOOT/BOOTX64.EFI","/kernel.elf","/ramdisk.img"};

            internal TransactionOperations(Target target,GuardedDisk disk,FAT source,
                    byte[] diskId,byte[] espId,byte[] rootId) {
                _target=target; _disk=disk; _source=source;
                _diskId=diskId; _espId=espId; _rootId=rootId;
            }
            public bool TargetCurrent() => _target.Current();
            public bool BeginOrResume() => InstallJournal.Begin(_disk,_diskId,_espId,_rootId);
            public bool CreatePartitions() {
                if (!Gpt.Create(_disk,_diskId,_espId,_rootId,out Gpt.Table table)) return false;
                for (int i=0; i<table.Partitions.Length; i++) {
                    if (Gpt.Equal(table.Partitions[i].Id,_espId)) _esp=table.Partitions[i];
                    if (Gpt.Equal(table.Partitions[i].Id,_rootId)) _root=table.Partitions[i];
                }
                return _esp != null && _root != null;
            }
            public bool FormatFilesystems() {
                if (_esp == null || _root == null) return false;
                BootConsole.WriteLine("[INSTALL] Formatting ESP and root");
                _espFs=new FAT(_esp.Open(_disk),false);
                _rootFs=new FAT(_root.Open(_disk),false);
                return _espFs.TryFormat(true) == FatOperationResult.Success &&
                    _rootFs.TryFormat() == FatOperationResult.Success &&
                    _espFs.IsMounted && _rootFs.IsMounted;
            }
            public bool CreateDirectories() => _espFs != null && _rootFs != null &&
                _espFs.CreateDirectory("/EFI/BOOT") == FatOperationResult.Success &&
                _rootFs.CreateDirectory("/etc/guidexos") == FatOperationResult.Success;
            public bool CopyAsset(int index) {
                if (index < 0 || index >= AssetPaths.Length) return false;
                if (index == 0) BootConsole.WriteLine("[INSTALL] Copying and verifying boot files");
                return NativeInstaller.CopyAsset(_source,_espFs,AssetPaths[index],index);
            }
            public bool WriteConfiguration() {
                byte[] config={0x23,0x20,0x67,0x75,0x69,0x64,0x65,0x58,0x4F,0x53,0x0A};
                if (_rootFs.TryWriteAllBytes("/etc/guidexos/config.ini",config) != FatOperationResult.Success ||
                    _rootFs.TrySync() != FatOperationResult.Success ||
                    _rootFs.TryReadAllBytes("/etc/guidexos/config.ini",out byte[] check) != FatOperationResult.Success)
                    return false;
                bool same=Gpt.Equal(config,check); check.Dispose();
                return same;
            }
            public bool WriteCompletionMarkers() {
                byte[] marker=InstallMarker.Create(_diskId,_espId,_rootId);
                if (_rootFs.TryWriteAllBytes(InstalledStorage.MarkerPath,marker) != FatOperationResult.Success ||
                    _rootFs.TrySync() != FatOperationResult.Success ||
                    _rootFs.TryReadAllBytes(InstalledStorage.MarkerPath,out byte[] rootMarker) != FatOperationResult.Success)
                    return false;
                bool rootSame=Gpt.Equal(marker,rootMarker); rootMarker.Dispose();
                if (!rootSame || _espFs.TryWriteAllBytes(InstalledStorage.MarkerPath,marker) != FatOperationResult.Success ||
                    _espFs.TrySync() != FatOperationResult.Success ||
                    _espFs.TryReadAllBytes(InstalledStorage.MarkerPath,out byte[] espMarker) != FatOperationResult.Success)
                    return false;
                bool espSame=Gpt.Equal(marker,espMarker); espMarker.Dispose();
                return espSame;
            }
            public bool VerifyFinalState() => _disk.Flush() == DiskIoResult.Success &&
                Gpt.TryRead(_disk,out Gpt.Table final) && Gpt.Equal(final.Id,_diskId);
            public bool Commit() => InstallJournal.Complete(_disk,_diskId,_espId,_rootId);
        }
    }
}
