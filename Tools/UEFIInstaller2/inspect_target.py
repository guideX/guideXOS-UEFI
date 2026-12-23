"""Read a file-backed installation image and verify its boot files and settings."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("image",type=Path)
    p.add_argument("--esp-dir",type=Path,required=True)
    args=p.parse_args()
    if not args.image.is_file():
        raise SystemExit("A regular image file is required")
    with args.image.open("rb") as f:
        sectors=args.image.stat().st_size//512
        def read(lba,count):
            if lba<0 or count<0 or lba+count>sectors:
                raise ValueError("outside image")
            f.seek(lba*512)
            data=f.read(count*512)
            if len(data)!=count*512: raise ValueError("short read")
            return data
        def header(lba,other):
            h=bytearray(read(lba,1))
            if h[:8]!=b"EFI PART": raise ValueError("GPT signature")
            size,crc=struct.unpack_from("<II",h,12)
            if not 92<=size<=512: raise ValueError("GPT header size")
            struct.pack_into("<I",h,16,0)
            if zlib.crc32(h[:size])!=crc: raise ValueError("GPT CRC")
            current,backup,first,last=struct.unpack_from("<QQQQ",h,24)
            table,n,entry,table_crc=struct.unpack_from("<QIII",h,72)
            if current!=lba or backup!=other or n!=128 or entry!=128:
                raise ValueError("GPT geometry")
            data=read(table,32)
            if zlib.crc32(data)!=table_crc: raise ValueError("GPT table CRC")
            return first,last,bytes(h[56:72]),data
        primary=header(1,sectors-1)
        backup=header(sectors-1,1)
        if primary!=backup: raise ValueError("GPT copies differ")
        parts=[]
        for i in range(128):
            e=primary[3][i*128:(i+1)*128]
            if not any(e[:16]): continue
            first,last=struct.unpack_from("<QQ",e,32)
            if not primary[0]<=first<=last<=primary[1] or first%2048:
                raise ValueError("partition bounds")
            if any(first<=b and a<=last for a,b,_ in parts):
                raise ValueError("partition overlap")
            parts.append((first,last,e[:16].hex()))
        if len(parts)!=2: raise ValueError("expected two partitions")
        def file(part,path):
            start,end,_=part
            b=read(start,1)
            bps,spc,res,nf,root_entries=struct.unpack_from("<HBHBH",b,11)
            total16=struct.unpack_from("<H",b,19)[0]
            fat16=struct.unpack_from("<H",b,22)[0]
            total=total16 or struct.unpack_from("<I",b,32)[0]
            fat=fat16 or struct.unpack_from("<I",b,36)[0]
            if bps!=512 or not spc or total>end-start+1: raise ValueError("FAT geometry")
            rootsecs=(root_entries*32+511)//512
            data_start=start+res+nf*fat+rootsecs
            kind=16 if fat16 else 32
            root=0 if fat16 else struct.unpack_from("<I",b,44)[0]
            def chain(cluster):
                seen=set()
                while cluster>=2 and cluster<(0xfff8 if kind==16 else 0x0ffffff8):
                    if cluster in seen or len(seen)>total//spc: raise ValueError("FAT cycle")
                    seen.add(cluster)
                    sector=data_start+(cluster-2)*spc
                    if sector+spc>start+total: raise ValueError("FAT cluster bounds")
                    yield read(sector,spc)
                    pos=cluster*(kind//8)
                    raw=read(start+res+pos//512,1)
                    cluster=int.from_bytes(raw[pos%512:pos%512+kind//8],"little")
                    if kind==32: cluster &= 0x0fffffff
            for component in path.strip("/").upper().split("/"):
                blocks=[read(start+res+nf*fat,rootsecs)] if root==0 else chain(root)
                found=None
                for block in blocks:
                    for pos in range(0,len(block),32):
                        e=block[pos:pos+32]
                        if e[0]==0: break
                        if e[0]==0xe5 or e[11]==15: continue
                        name=e[:8].decode("ascii").rstrip()
                        ext=e[8:11].decode("ascii").rstrip()
                        if ext: name+="."+ext
                        if name==component:
                            found=e
                            break
                    if found: break
                if not found: raise ValueError("missing "+path)
                root=(struct.unpack_from("<H",found,20)[0]<<16)|struct.unpack_from("<H",found,26)[0]
            size=struct.unpack_from("<I",found,28)[0]
            data=b"".join(chain(root))[:size]
            if len(data)!=size: raise ValueError("short FAT file")
            return data
        result={"partitions":parts,"bootFiles":{}}
        for name in ("EFI/BOOT/BOOTX64.EFI","kernel.elf","ramdisk.img"):
            data=file(parts[0],name)
            expected=(args.esp_dir/name).read_bytes()
            if data!=expected: raise ValueError("boot file differs: "+name)
            result["bootFiles"][name]={"length":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        config=file(parts[1],"etc/guidexos/config.ini")
        result["config"]=config.decode("ascii")
        result["markerSha256"]=[hashlib.sha256(file(part,"GXINST.ID")).hexdigest() for part in parts]
        if result["markerSha256"][0]!=result["markerSha256"][1]:
            raise ValueError("completion markers differ")
        print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
