using System;
using System.Collections.Generic;
using guideXOS.FS;
using guideXOS.OS;

internal unsafe sealed class SparseDisk : Disk {
    private readonly Dictionary<ulong,byte[]> sectors=new Dictionary<ulong,byte[]>();
    internal int FailRead=-1, FailWrite=-1, ShortWrite=-1, FailFlush=-1, Reads, Writes, Flushes;
    internal bool Present=true;
    public override ulong BlockCount => 1048576;
    public override bool IsAvailable => Present;
    public override DiskCapabilities Capabilities => DiskCapabilities.Readable |
        DiskCapabilities.Writable | DiskCapabilities.FlushSupported;
    protected override DiskIoResult ReadCore(ulong lba,uint count,byte* data) {
        if (Reads++==FailRead) return DiskIoResult.TransportFailure;
        for (uint s=0;s<count;s++) {
            sectors.TryGetValue(lba+s,out byte[] b);
            for (int i=0;i<512;i++) data[s*512+i]=b==null ? (byte)0 : b[i];
        }
        return DiskIoResult.Success;
    }
    protected override DiskIoResult WriteCore(ulong lba,uint count,byte* data) {
        int operation=Writes++;
        if (operation==FailWrite) return DiskIoResult.WriteFailure;
        for (uint s=0;s<count;s++) {
            sectors.TryGetValue(lba+s,out byte[] old);
            byte[] b=old == null ? new byte[512] : (byte[])old.Clone();
            int length=operation==ShortWrite ? 1 : 512;
            for (int i=0;i<length;i++) b[i]=data[s*512+i];
            sectors[lba+s]=b;
        }
        return DiskIoResult.Success;
    }
    protected override DiskIoResult FlushCore() =>
        Flushes++==FailFlush ? DiskIoResult.FlushFailure : DiskIoResult.Success;
    internal byte[] Sector(ulong lba) {
        byte[] b=new byte[512];
        fixed(byte* p=b) if (ReadBlocks(lba,1,p,512)!=DiskIoResult.Success) throw new Exception();
        return b;
    }
    internal void Set(ulong lba,byte[] b) {
        fixed(byte* p=b) if (WriteBlocks(lba,1,p,512)!=DiskIoResult.Success) throw new Exception();
    }
}

internal struct SyntheticTransaction : IInstallTransactionOperations {
    internal int FailStage;
    internal bool IdentityValid;
    internal int IdentityChangeAfter, IdentityChecks;
    internal bool ExistingComplete;
    internal bool JournalStarted, Gpt, Filesystems, Directories, Configuration, Markers, FinalVerified, Committed;
    internal readonly byte[] DiskId;
    internal readonly byte[] EspId;
    internal readonly byte[] RootId;
    internal readonly bool[] Copied;

    public SyntheticTransaction() {
        FailStage=-1; IdentityValid=true; IdentityChangeAfter=-1; IdentityChecks=0;
        ExistingComplete=false; JournalStarted=false; Gpt=false; Filesystems=false;
        Directories=false; Configuration=false; Markers=false; FinalVerified=false; Committed=false;
        DiskId=new byte[] {1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
        EspId=new byte[] {2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
        RootId=new byte[] {3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
        Copied=new bool[3];
    }

    public bool TargetCurrent() {
        IdentityChecks++;
        return IdentityValid && (IdentityChangeAfter<0 || IdentityChecks<=IdentityChangeAfter);
    }
    private bool Pass(int stage) => FailStage != stage;
    public bool BeginOrResume() {
        if (ExistingComplete || !Pass(0)) return false;
        JournalStarted=true; return true;
    }
    public bool CreatePartitions() { if (!Pass(1)) return false; Gpt=true; return true; }
    public bool FormatFilesystems() { if (!Pass(2)) return false; Filesystems=true; return true; }
    public bool CreateDirectories() { if (!Pass(3)) return false; Directories=true; return true; }
    public bool CopyAsset(int index) {
        if (index<0 || index>=3 || !Pass(4+index)) return false;
        Copied[index]=true; return true;
    }
    public bool WriteConfiguration() { if (!Pass(7)) return false; Configuration=true; return true; }
    public bool WriteCompletionMarkers() { if (!Pass(8)) return false; Markers=true; return true; }
    public bool VerifyFinalState() { if (!Pass(9)) return false; FinalVerified=true; return true; }
    public bool Commit() { if (!Pass(10)) return false; Committed=true; return true; }
    internal bool BootAccepts => Committed && JournalStarted && Gpt && Filesystems && Directories &&
        Copied[0] && Copied[1] && Copied[2] && Configuration && Markers && FinalVerified;
}

internal unsafe sealed class ReadOnlyDisk : Disk {
    private readonly Disk inner;
    internal ReadOnlyDisk(Disk disk) { inner=disk; }
    public override ulong BlockCount => inner.BlockCount;
    public override DiskCapabilities Capabilities => DiskCapabilities.Readable | DiskCapabilities.FlushSupported;
    protected override DiskIoResult ReadCore(ulong lba,uint count,byte* data) =>
        inner.ReadBlocks(lba,count,data,(ulong)count*BlockSize);
    protected override DiskIoResult FlushCore() => inner.Flush();
}

internal static unsafe class Program {
    private static int checks;
    private static void Check(bool condition,string name) {
        if (!condition) throw new Exception(name);
        checks++;
    }
    private static byte[] Id(byte value) { byte[] b=new byte[16]; b[0]=value; return b; }
    private static void Put32(byte[] b,int p,uint v) {
        for(int i=0;i<4;i++) b[p+i]=(byte)(v>>(8*i));
    }
    private static void Put64(byte[] b,int p,ulong v) {
        for(int i=0;i<8;i++) b[p+i]=(byte)(v>>(8*i));
    }
    private static void UpdateHeader(SparseDisk d,ulong lba,uint tableCrc) {
        byte[] h=d.Sector(lba);
        Put32(h,88,tableCrc); Put32(h,16,0); Put32(h,16,Gpt.Crc(h,92)); d.Set(lba,h);
    }
    private static void CorruptLayout(SparseDisk d,bool overlap) {
        byte[] first=d.Sector(2);
        if (overlap) Put64(first,128+32,2048);
        else Put64(first,128+40,ulong.MaxValue);
        d.Set(2,first); d.Set(d.BlockCount-33,first);
        byte[] all=new byte[16384];
        for(int i=0;i<32;i++) {
            byte[] s=d.Sector(2+(ulong)i);
            Array.Copy(s,0,all,i*512,512);
        }
        uint crc=Gpt.Crc(all,all.Length);
        UpdateHeader(d,1,crc); UpdateHeader(d,d.BlockCount-1,crc);
    }
    private static SparseDisk Create() {
        SparseDisk d=new SparseDisk();
        Check(Gpt.Create(d,Id(1),Id(2),Id(3),out Gpt.Table t),"create");
        Check(t.Partitions.Length==2 && t.Partitions[0].First==2048 &&
            t.Partitions[1].First==264192 && t.Partitions[1].Last==d.BlockCount-34,"layout");
        return d;
    }
    private static void TestFat(bool efi) {
        SparseDisk d=new SparseDisk();
        PartitionDisk volume=new PartitionDisk(d,2048,efi ? 262144UL : 65536UL);
        FAT fat=new FAT(volume,false);
        Check(fat.TryFormat(efi)==FatOperationResult.Success,"format "+efi);
        Check(fat.FileSystemVariant==(efi ? "FAT32" : "FAT16"),"variant "+efi);
        Check(fat.CreateDirectory("/etc/guidexos")==FatOperationResult.Success,"directories");
        // More than 256 clusters exercises the kernel's fixed-capacity List.
        byte[] data=new byte[1100001];
        for (int i=0;i<data.Length;i++) data[i]=(byte)(i*13);
        Check(fat.TryWriteAllBytes("/etc/guidexos/config.ini",data)==FatOperationResult.Success,"write file");
        Check(fat.TrySync()==FatOperationResult.Success,"sync file");
        FAT mounted=new FAT(volume,false);
        Check(mounted.IsMounted && mounted.TryReadAllBytes("/etc/guidexos/config.ini",out byte[] read)==
            FatOperationResult.Success && Gpt.Equal(data,read),"remount and compare");
        Check(mounted.TryWriteAllBytes("/etc/guidexos/second.bin",data)==FatOperationResult.Success &&
            mounted.TrySync()==FatOperationResult.Success &&
            mounted.TryReadAllBytes("/etc/guidexos/second.bin",out read)==FatOperationResult.Success &&
            Gpt.Equal(data,read),"large second allocation");
        FAT readOnly=new FAT(new PartitionDisk(new ReadOnlyDisk(d),2048,volume.BlockCount),false);
        Check(readOnly.IsMounted &&
            readOnly.TryWriteAllBytes("/FAIL.TMP",new byte[]{1})!=FatOperationResult.Success &&
            readOnly.TryFormat(efi)==FatOperationResult.ReadOnly,"read-only root rejected");
        Check(mounted.TryWriteAllBytes("/GXWRITE.TMP",new byte[]{1,2,3})==FatOperationResult.Success &&
            mounted.TrySync()==FatOperationResult.Success &&
            mounted.TryDelete("/GXWRITE.TMP")==FatOperationResult.Success &&
            mounted.TrySync()==FatOperationResult.Success,"writable probe");
        d.FailFlush=d.Flushes;
        Check(mounted.TrySync()==FatOperationResult.FlushFailure,"flush failure");
        d.FailWrite=d.Writes;
        Check(mounted.TryWriteAllBytes("/FAIL.TMP",new byte[]{1})!=FatOperationResult.Success,
            "write failure");
    }
    private static void TestSha() {
        byte[] data={0x61,0x62,0x63};
        byte[] expected={0xba,0x78,0x16,0xbf,0x8f,0x01,0xcf,0xea,0x41,0x41,0x40,0xde,0x5d,0xae,0x22,0x23,
            0xb0,0x03,0x61,0xa3,0x96,0x17,0x7a,0x9c,0xb4,0x10,0xff,0x61,0xf2,0x00,0x15,0xad};
        byte[] actual=new byte[32];
        fixed(byte* p=data) fixed(byte* q=actual) guideXOS.Misc.SHA256.Compute(p,data.Length,q);
        Check(Gpt.Equal(expected,actual),"kernel SHA-256 known vector");
    }
    private static void TestReadWriteFaults() {
        foreach(int fail in new int[]{0,1,2,3,34,35,66}) {
            SparseDisk d=Create(); d.Reads=0; d.FailRead=fail;
            Check(!Gpt.TryRead(d,out _),"GPT read failure "+fail);
        }
        foreach(int fail in new int[]{0,1,2,32,33,34,65,66}) {
            SparseDisk d=new SparseDisk(); d.FailWrite=fail;
            Check(!Gpt.Create(d,Id(1),Id(2),Id(3),out _),"GPT write failure boundary "+fail);
        }
        SparseDisk shortDisk=new SparseDisk(); shortDisk.ShortWrite=0;
        Check(!Gpt.Create(shortDisk,Id(1),Id(2),Id(3),out _),"GPT short write detected by validation");
        SparseDisk badMount=new SparseDisk(); badMount.FailRead=0;
        FAT unavailable=new FAT(new PartitionDisk(badMount,2048,262144),false);
        Check(!unavailable.IsMounted && unavailable.MountResult!=DiskIoResult.Success,"FAT mount read failure");
        SparseDisk formatFailure=new SparseDisk(); formatFailure.FailWrite=0;
        FAT failedFormat=new FAT(new PartitionDisk(formatFailure,2048,262144),false);
        Check(failedFormat.TryFormat(true)!=FatOperationResult.Success,"FAT format write failure");
        SparseDisk shortFat=new SparseDisk();
        FAT shortFormat=new FAT(new PartitionDisk(shortFat,2048,262144),false);
        shortFat.ShortWrite=shortFat.Writes;
        Check(shortFormat.TryFormat(true)!=FatOperationResult.Success,"FAT format short write failure");
        SparseDisk readbackDisk=new SparseDisk();
        PartitionDisk root=new PartitionDisk(readbackDisk,264192,655360);
        FAT rootFs=new FAT(root,false);
        Check(rootFs.TryFormat()==FatOperationResult.Success,"copy fault fixture format");
        Check(rootFs.CreateDirectory("/etc/guidexos")==FatOperationResult.Success,"copy fault fixture directory");
        byte[] file=new byte[8193]; for(int i=0;i<file.Length;i++) file[i]=(byte)(i*7);
        readbackDisk.ShortWrite=readbackDisk.Writes;
        Check(rootFs.TryWriteAllBytes("/etc/guidexos/short.bin",file)!=FatOperationResult.Success,
            "short file write reported");
        readbackDisk.ShortWrite=-1;
        Check(rootFs.TryWriteAllBytes("/etc/guidexos/good.bin",file)==FatOperationResult.Success,
            "copy retry write");
        readbackDisk.FailFlush=readbackDisk.Flushes;
        Check(rootFs.TrySync()==FatOperationResult.FlushFailure,"copy sync error reported");
    }
    private static void TestJournal() {
        SparseDisk d=new SparseDisk();
        byte[] disk=Id(11),esp=Id(12),root=Id(13);
        Check(InstallJournal.Read(d,out _) == InstallJournalReadResult.Empty,"empty transaction journal");
        Check(InstallJournal.Begin(d,disk,esp,root),"durable transaction begin");
        Check(InstallJournal.Read(d,out InstallJournalRecord record)==InstallJournalReadResult.InProgress &&
            InstallJournal.Matches(record,disk,esp,root),"started journal binds identities");
        Check(InstallJournal.Begin(d,disk,esp,root),"repeat begin is deterministic");
        Check(!InstallJournal.Begin(d,disk,Id(99),root),"different identity cannot hijack recovery");
        Check(InstallJournal.Complete(d,disk,esp,root),"commit transaction journal");
        Check(InstallJournal.Read(d,out record)==InstallJournalReadResult.Complete &&
            InstallJournal.Matches(record,disk,esp,root),"complete journal readback");
        Check(!InstallJournal.Begin(d,disk,esp,root),"completed installation is never retry target");
        byte[] marker=InstallMarker.Create(disk,esp,root);
        Check(InstallJournal.ValidForBoot(d,marker,marker,disk,esp,root),"matching complete install accepted by boot gate");
        Check(!InstallJournal.ValidForBoot(d,marker,new byte[60],disk,esp,root),"missing root marker rejected by boot gate");
        SparseDisk interrupted=new SparseDisk();
        Check(InstallJournal.Begin(interrupted,disk,esp,root) &&
            !InstallJournal.ValidForBoot(interrupted,marker,marker,disk,esp,root),
            "interrupted install rejected by boot gate");
        byte[] corrupted=d.Sector(InstallJournal.Lba); corrupted[16]^=0x80; d.Set(InstallJournal.Lba,corrupted);
        Check(InstallJournal.Read(d,out _) == InstallJournalReadResult.Invalid,"corrupt journal rejected");
        SparseDisk failWrite=new SparseDisk(); failWrite.FailWrite=0;
        Check(!InstallJournal.Begin(failWrite,Id(21),Id(22),Id(23)),"journal write error surfaced");
        SparseDisk failFlush=new SparseDisk(); failFlush.FailFlush=0;
        Check(!InstallJournal.Begin(failFlush,Id(21),Id(22),Id(23)),"journal sync error surfaced");
        SparseDisk shortWrite=new SparseDisk(); shortWrite.ShortWrite=0;
        Check(!InstallJournal.Begin(shortWrite,Id(21),Id(22),Id(23)),"journal short write rejected");
        Check(InstallJournal.Read(shortWrite,out _) == InstallJournalReadResult.Invalid,
            "torn initial journal is not bootable");
        shortWrite.ShortWrite=-1;
        Check(InstallJournal.Begin(shortWrite,Id(21),Id(22),Id(23)),
            "torn initial journal retries while GPT areas are blank");
        SparseDisk existingGpt=new SparseDisk();
        Check(Gpt.Create(existingGpt,Id(31),Id(32),Id(33),out _),"existing GPT preservation fixture");
        byte[] torn=new byte[512]; torn[0]=0x47;
        fixed(byte* p=torn) existingGpt.WriteBlocks(InstallJournal.Lba,1,p,512);
        Check(InstallJournal.Read(existingGpt,out _) == InstallJournalReadResult.Invalid &&
            !InstallJournal.Begin(existingGpt,Id(31),Id(32),Id(33)),
            "torn journal does not permit overwriting nonblank GPT areas");
    }
    private static void TestTransactionRecovery() {
        SyntheticTransaction identityInvalid=new SyntheticTransaction { IdentityValid=false };
        Check(InstallTransaction.Run(ref identityInvalid)==
            InstallTransactionResult.IdentityChanged,"identity change after confirmation stops before writes");
        SyntheticTransaction changed=new SyntheticTransaction { IdentityChangeAfter=1 };
        Check(InstallTransaction.Run(ref changed)==InstallTransactionResult.IdentityChanged &&
            changed.JournalStarted && !changed.Gpt,"identity change after confirmation stops at journal");
        for(int failure=0;failure<=10;failure++) {
            SyntheticTransaction target=new SyntheticTransaction { FailStage=failure };
            InstallTransactionResult result=InstallTransaction.Run(ref target);
            Check(result!=InstallTransactionResult.Success,"interruption phase reports failure "+failure);
            Check(!target.BootAccepts,"incomplete phase rejected at boot "+failure);
            byte[] disk=(byte[])target.DiskId.Clone(), esp=(byte[])target.EspId.Clone(), root=(byte[])target.RootId.Clone();
            target.FailStage=-1;
            Check(InstallTransaction.Run(ref target)==InstallTransactionResult.Success && target.BootAccepts,
                "retry resumes deterministically "+failure);
            Check(Gpt.Equal(disk,target.DiskId) && Gpt.Equal(esp,target.EspId) && Gpt.Equal(root,target.RootId),
                "retry preserves transaction identity "+failure);
        }
        SyntheticTransaction preserved=new SyntheticTransaction { ExistingComplete=true };
        Check(InstallTransaction.Run(ref preserved)==InstallTransactionResult.JournalFailure &&
            !preserved.Gpt && !preserved.Filesystems && !preserved.Markers,
            "valid existing installation preserved from a retry");
        Check(InstallTransaction.Describe(InstallTransactionResult.CopyFailure).Contains("copy"),
            "copy failure reported specifically");
    }
    private static int Main() {
        Check(Gpt.Equal(Gpt.EspType,new Guid("c12a7328-f81f-11d2-ba4b-00a0c93ec93b").ToByteArray()),
            "UEFI ESP type byte order");
        Check(Gpt.Equal(Gpt.RootType,new Guid("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7").ToByteArray()),
            "basic data type byte order");
        SparseDisk d=Create();
        Check(Gpt.TryRead(d,out _),"readback");
        byte[] h=d.Sector(1); h[16]^=1; d.Set(1,h);
        Check(!Gpt.TryRead(d,out _),"primary CRC");
        d=Create(); h=d.Sector(d.BlockCount-1); h[16]^=1; d.Set(d.BlockCount-1,h);
        Check(!Gpt.TryRead(d,out _),"backup CRC");
        d=Create(); h=d.Sector(2); h[0]^=1; d.Set(2,h);
        Check(!Gpt.TryRead(d,out _),"table mismatch");
        d=Create(); CorruptLayout(d,true); Check(!Gpt.TryRead(d,out _),"overlap with valid CRCs");
        d=Create(); CorruptLayout(d,false); Check(!Gpt.TryRead(d,out _),"bounds with valid CRCs");
        d=Create(); PartitionDisk part=new PartitionDisk(d,100,10);
        byte[] buf=new byte[512]; buf[0]=42;
        fixed(byte* p=buf) {
            Check(part.WriteBlocks(9,1,p,512)==DiskIoResult.Success && d.Sector(109)[0]==42,"partition offset");
            Check(part.WriteBlocks(10,1,p,512)==DiskIoResult.InvalidRange,"partition bound");
        }
        d.Present=false;
        Check(part.Flush()==DiskIoResult.MediaUnavailable,"removed media");
        PartitionDisk invalid=new PartitionDisk(d,ulong.MaxValue,2);
        Check(!invalid.IsAvailable && invalid.BlockSize==0 &&
            invalid.Flush()==DiskIoResult.FlushUnsupported,"invalid partition rejected");
        foreach(int fail in new int[]{0,31,32,33,64,65,66}) {
            d=new SparseDisk(); d.FailWrite=fail;
            Check(!Gpt.Create(d,Id(1),Id(2),Id(3),out _),"write failure "+fail);
        }
        foreach(int fail in new int[]{0,1}) {
            d=new SparseDisk(); d.FailFlush=fail;
            Check(!Gpt.Create(d,Id(1),Id(2),Id(3),out _),"flush failure "+fail);
        }
        Check(InstallationPolicy.Eligible("GXIN2DISPOSABLE","QEMU HARDDISK",1048576,512,1,false),"eligible");
        Check(!InstallationPolicy.Eligible("GXIN2DISPOSABLE","QEMU HARDDISK",1048576,512,2,false),"ambiguous");
        Check(!InstallationPolicy.Eligible("GXIN2DISPOSABLE","QEMU HARDDISK",1048576,512,1,true),"boot protected");
        Check(!InstallationPolicy.Eligible("GXIN2DISPOSABLE","physical",1048576,512,1,false),"unsupported");
        Check(!InstallationPolicy.Same("a","b",10,512,"c","b",10,512) &&
            !InstallationPolicy.Same("a","b",10,512,"a","b",11,512),"stale identity");
        byte[] marker=InstallMarker.Create(Id(1),Id(2),Id(3));
        Check(InstallMarker.Valid(marker,Id(1),Id(2),out byte[] root) && Gpt.Equal(root,Id(3)),"marker");
        Check(!InstallMarker.Valid(marker,Id(4),Id(2),out _),"wrong disk");
        Check(!InstallMarker.Valid(marker,Id(1),Id(4),out _),"wrong ESP");
        Check(!InstallMarker.Valid(null,Id(1),Id(2),out _) &&
            !InstallMarker.Valid(new byte[16],Id(1),Id(2),out _),"interrupted installation rejected");
        marker[40]^=1;
        Check(!InstallMarker.Valid(marker,Id(1),Id(2),out _),"interrupted/corrupt marker");
        TestFat(false); TestFat(true); TestSha(); TestReadWriteFaults(); TestJournal(); TestTransactionRecovery();
        Console.WriteLine("PASS: "+checks+" installer failure-recovery checks");
        return 0;
    }
}
