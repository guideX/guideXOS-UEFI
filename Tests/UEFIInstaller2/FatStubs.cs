using System.Collections.Generic;

namespace guideXOS.Misc {
    public static class Panic {
        public static void Error(string message) { throw new System.Exception(message); }
    }
    public static unsafe class Native {
        public static void Movsb(byte* dst,byte* src,ulong count) {
            for (ulong i=0;i<count;i++) dst[i]=src[i];
        }
    }
    public static class HostedDispose {
        public static void Dispose(this object value) { }
    }
}
namespace guideXOS.FS {
    [System.Flags] public enum FileAttribute : byte { Directory=0x10 }
    public class FileInfo {
        public string Name;
        public FileAttribute Attribute;
        public ulong Param0,Param1;
        public void Dispose() { }
    }
    public abstract class FileSystem {
        public const int SectorSize=512;
        protected FileSystem(bool registerAsDefault=true) { }
        public abstract List<FileInfo> GetFiles(string directory);
        public abstract void Delete(string name);
        public abstract byte[] ReadAllBytes(string name);
        public abstract void WriteAllBytes(string name,byte[] content);
        public abstract void Format();
        public virtual FatOperationResult TryWriteAllBytes(string name,byte[] content) => FatOperationResult.Unsupported;
        public virtual FatOperationResult TryReadAllBytes(string name,out byte[] content) {
            content=null; return FatOperationResult.Unsupported;
        }
        public virtual FatOperationResult TryReadRange(string name,long offset,byte[] destination,
                int destinationOffset,int maximumBytes,out int bytesRead,out bool endOfFile) {
            bytesRead=0; endOfFile=false; return FatOperationResult.Unsupported;
        }
        public virtual FatOperationResult TryDelete(string name) => FatOperationResult.Unsupported;
        public virtual FatOperationResult TrySync() => FatOperationResult.Unsupported;
        public virtual FatOperationResult TryFormat() => FatOperationResult.Unsupported;
    }
}
