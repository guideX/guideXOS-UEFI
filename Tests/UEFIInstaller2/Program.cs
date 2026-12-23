using System;
using System.Collections.Generic;
using guideXOS.FS;
using guideXOS.OS;

internal unsafe sealed class SparseDisk : Disk {
    private readonly Dictionary<ulong,byte[]> sectors=new Dictionary<ulong,byte[]>();
    internal int FailWrite=-1, FailFlush=-1, Writes, Flushes;
    internal bool Present=true;
    public override ulong BlockCount => 1048576;
    public override bool IsAvailable => Present;
    public override DiskCapabilities Capabilities => DiskCapabilities.Readable |
        DiskCapabilities.Writable | DiskCapabilities.FlushSupported;
    protected override DiskIoResult ReadCore(ulong lba,uint count,byte* data) {
        for (uint s=0;s<count;s++) {
            sectors.TryGetValue(lba+s,out byte[] b);
            for (int i=0;i<512;i++) data[s*512+i]=b==null ? (byte)0 : b[i];
        }
        return DiskIoResult.Success;
    }
    protected override DiskIoResult WriteCore(ulong lba,uint count,byte* data) {
        if (Writes++==FailWrite) return DiskIoResult.WriteFailure;
        for (uint s=0;s<count;s++) {
            byte[] b=new byte[512];
            for (int i=0;i<512;i++) b[i]=data[s*512+i];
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
        TestFat(false); TestFat(true); TestSha();
        Console.WriteLine("PASS: "+checks+" native storage checks");
        return 0;
    }
}
