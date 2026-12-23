using guideXOS.FS;

namespace guideXOS.OS {
    /// <summary>Completion record shared by the root and its boot ESP.</summary>
    internal static class InstallMarker {
        internal static byte[] Create(byte[] disk,byte[] esp,byte[] root) {
            byte[] b=new byte[60];
            b[0]=0x47; b[1]=0x58; b[2]=0x49; b[3]=0x32; b[4]=1;
            for (int i=0; i<16; i++) { b[8+i]=disk[i]; b[24+i]=esp[i]; b[40+i]=root[i]; }
            uint crc=Gpt.Crc(b,56);
            for (int i=0; i<4; i++) b[56+i]=(byte)(crc >> (8*i));
            return b;
        }
        internal static bool Valid(byte[] b,byte[] disk,byte[] esp,out byte[] root) {
            root=null;
            if (b == null || b.Length != 60 || b[0]!=0x47 || b[1]!=0x58 ||
                b[2]!=0x49 || b[3]!=0x32 || b[4]!=1 || b[5]!=0 || b[6]!=0 || b[7]!=0 ||
                disk == null || esp == null || disk.Length!=16 || esp.Length!=16) return false;
            uint crc=Gpt.Crc(b,56);
            for (int i=0; i<4; i++) if (b[56+i] != (byte)(crc >> (8*i))) return false;
            for (int i=0; i<16; i++) if (b[8+i]!=disk[i] || b[24+i]!=esp[i]) return false;
            root=new byte[16];
            byte any=0;
            for (int i=0; i<16; i++) { root[i]=b[40+i]; any |= root[i]; }
            return any != 0;
        }
    }
}
