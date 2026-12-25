using guideXOS.FS;
using guideXOS.Kernel.Drivers;
using guideXOS.Misc;
using System.Collections.Generic;

namespace guideXOS.OS {
    /// <summary>Boot provenance and the installed FAT root, established once per boot.</summary>
    internal static unsafe class InstalledStorage {
        private const uint HandoffMagic = 0x32495847;
        internal static byte[] BootPartitionId { get; private set; }
        private static byte[] _bootAssetHashes;
        internal static FAT Root { get; private set; }
        internal static string RootDevice { get; private set; } = "ramdisk";
        internal const string MarkerPath = "/GXINST.ID";

        internal static void Initialize(UefiBootInfo* info) {
            Root = null;
            RootDevice = "ramdisk";
            BootPartitionId = null;
            _bootAssetHashes = null;
            if (info == null || info->Magic != 0x49425847 || info->Version != 1 ||
                info->Size != sizeof(UefiBootInfo) || info->Reserved[2] == 0) return;
            UefiBootMemoryHandoff* handoff = (UefiBootMemoryHandoff*)info->Reserved[2];
            if (handoff->BootPartitionIdentityMagic != HandoffMagic ||
                handoff->BootPartitionReserved != 0) return;
            byte[] id = new byte[16];
            byte nonzero = 0;
            for (int i=0; i<16; i++) { id[i]=handoff->BootPartitionId[i]; nonzero |= id[i]; }
            if (nonzero == 0) return;
            byte[] hashes = new byte[96];
            for (int i=0; i<96; i++) hashes[i]=handoff->BootAssetHashes[i];
            _bootAssetHashes = hashes;
            BootPartitionId = id;
            if (!FindBootDisk(out SATA.SATADevice disk, out Gpt.Table table, out Gpt.Partition esp))
                return;
            FAT boot = new FAT(esp.Open(disk), false);
            if (!boot.IsMounted || boot.TryReadAllBytes(MarkerPath, out byte[] marker) != FatOperationResult.Success ||
                !InstallMarker.Valid(marker, table.Id, esp.Id, out byte[] rootId)) return;
            Gpt.Partition rootPart = null;
            for (int i=0; i<table.Partitions.Length; i++) {
                Gpt.Partition part = table.Partitions[i];
                if (Gpt.Equal(part.Id,rootId) && Gpt.Equal(part.Type,Gpt.RootType)) {
                    if (rootPart != null) return;
                    rootPart = part;
                }
            }
            if (rootPart == null || (disk.Capabilities &
                    (DiskCapabilities.Writable | DiskCapabilities.FlushSupported)) !=
                    (DiskCapabilities.Writable | DiskCapabilities.FlushSupported)) return;
            FAT root = new FAT(rootPart.Open(disk), false);
            if (!root.IsMounted || root.TryReadAllBytes(MarkerPath, out byte[] rootMarker) != FatOperationResult.Success ||
                !Gpt.Equal(marker,rootMarker) ||
                !InstallJournal.ValidForBoot(disk,marker,rootMarker,table.Id,esp.Id,rootId) ||
                !disk.MatchesIdentity(disk.Serial,disk.Model,disk.BlockCount,disk.BlockSize)) return;
            // Probe only after both partition identities and the completion marker match.
            const string probe = "/GXWRITE.TMP";
            if (root.TryReadAllBytes(probe, out _) != FatOperationResult.NotFound) return;
            byte[] test = new byte[] { 0x47,0x58,0x49,0x32,0x57,0x52,0x49,0x54,0x45 };
            if (root.TryWriteAllBytes(probe,test) != FatOperationResult.Success ||
                root.TrySync() != FatOperationResult.Success ||
                root.TryReadAllBytes(probe,out byte[] read) != FatOperationResult.Success ||
                !Gpt.Equal(test,read) || root.TryDelete(probe) != FatOperationResult.Success ||
                root.TrySync() != FatOperationResult.Success) return;
            FileSystem live = File.Instance;
            InstalledFileSystem mounted = new InstalledFileSystem(root,live);
            File.Instance = mounted;
            RootDevice = "gpt:" + disk.Serial;
            Root = root;
            BootConsole.WriteLine("[BOOT] Installed root identity and writable storage verified");
        }

        internal static bool MatchesBootAsset(int index,byte[] data) {
            if (_bootAssetHashes == null || data == null || data.Length == 0 ||
                index < 0 || index >= 3) return false;
            byte* digest = stackalloc byte[32];
            fixed (byte* p=data) SHA256.Compute(p,data.Length,digest);
            for (int i=0; i<32; i++) if (digest[i] != _bootAssetHashes[index*32+i]) return false;
            return true;
        }

        internal static bool FindBootDisk(out SATA.SATADevice disk, out Gpt.Table table,
                out Gpt.Partition esp) {
            disk = null; table = null; esp = null;
            if (BootPartitionId == null || SATA.Ports == null) return false;
            int matches = 0;
            for (int i=0; i<SATA.Ports.Count; i++) {
                SATA.SATADevice candidate = SATA.Ports[i];
                if (candidate == null || !Gpt.TryRead(candidate,out Gpt.Table t)) continue;
                for (int j=0; j<t.Partitions.Length; j++) {
                    Gpt.Partition p = t.Partitions[j];
                    if (!Gpt.Equal(p.Id,BootPartitionId) || !Gpt.Equal(p.Type,Gpt.EspType)) continue;
                    matches++;
                    disk=candidate; table=t; esp=p;
                }
            }
            if (matches == 1) return true;
            disk=null; table=null; esp=null;
            return false;
        }
    }

    /// <summary>Writable root with the boot RAMDISK available for system resources.</summary>
    internal sealed class InstalledFileSystem : FileSystem {
        private readonly FAT _root;
        private readonly FileSystem _resources;
        internal InstalledFileSystem(FAT root, FileSystem resources) : base(false) {
            _root=root; _resources=resources; FileSystemType=FS_TYPE_FAT;
        }
        public override List<FileInfo> GetFiles(string directory) {
            List<FileInfo> result=_root.GetFiles(directory);
            if (_resources == null) return result;
            List<FileInfo> extra=_resources.GetFiles(directory);
            for (int i=0; i<extra.Count; i++) {
                bool found=false;
                for (int j=0; j<result.Count; j++)
                    if (result[j].Name == extra[i].Name) { found=true; break; }
                if (!found) result.Add(extra[i]);
            }
            return result;
        }
        public override FatOperationResult TryReadAllBytes(string name,out byte[] content) {
            FatOperationResult r=_root.TryReadAllBytes(name,out content);
            if (r != FatOperationResult.NotFound || _resources == null) return r;
            content=_resources.ReadAllBytes(name);
            return content == null ? FatOperationResult.NotFound : FatOperationResult.Success;
        }
        public override byte[] ReadAllBytes(string name) {
            return TryReadAllBytes(name,out byte[] content) == FatOperationResult.Success ? content : null;
        }
        public override FatOperationResult TryWriteAllBytes(string name,byte[] content) =>
            _root.TryWriteAllBytes(name,content);
        public override void WriteAllBytes(string name,byte[] content) { TryWriteAllBytes(name,content); }
        public override FatOperationResult TryDelete(string name) => _root.TryDelete(name);
        public override void Delete(string name) { TryDelete(name); }
        public override FatOperationResult TrySync() => _root.TrySync();
        public override void Format() { } // Formatting the active root is never exposed here.
    }

}
