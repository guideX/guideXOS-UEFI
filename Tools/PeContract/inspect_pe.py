#!/usr/bin/env python3
"""Inspect an image with the hosted build of pe_contract.h. Never executes it."""
import argparse
import ctypes as c
import hashlib
import json
from pathlib import Path
from pe_contract import ERRORS, Image

def main():
    p = argparse.ArgumentParser()
    p.add_argument("image", type=Path)
    p.add_argument("--bridge", required=True, type=Path)
    p.add_argument("--policy", choices=("fixed", "relocatable"), default="relocatable")
    p.add_argument("--base", type=lambda x: int(x, 0), help="Simulated staging address")
    args = p.parse_args()
    if args.image.stat().st_size > 1024**3:
        p.error("source exceeds the 1 GiB inspection limit")
    data = args.image.read_bytes()
    lib = c.CDLL(str(args.bridge.resolve()))
    lib.pe_inspect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint32, c.POINTER(Image)]
    lib.pe_stage.argtypes = [c.c_void_p, c.c_size_t, c.c_uint32, c.c_uint64, c.c_void_p, c.c_size_t]
    policy = int(args.policy == "relocatable")
    image = Image()
    status = lib.pe_inspect(data, len(data), policy, c.byref(image))
    report = {"sha256": hashlib.sha256(data).hexdigest().upper(), "fileBytes": len(data),
              "policy": args.policy, "firstFailure": ERRORS[status]}
    if status == 0:
        report.update(machine=hex(image.machine), subsystem=image.subsystem,
                      preferredBase=hex(image.base), imageBytes=image.size,
                      requiredPages=(image.size+4095)//4096, headersBytes=image.headers,
                      sectionAlignment=image.sa, fileAlignment=image.fa, entryRva=hex(image.entry),
                      characteristics=hex(image.characteristics), dllCharacteristics=hex(image.dllchars),
                      runtimeFunctions=image.functions, relocationBlocks=image.blocks,
                      dir64=image.dir64, absolute=image.absolute,
                      sections=[{"name": bytes(s.name).rstrip(bytes(1)).decode("ascii", "replace"),
                                 "rva": s.rva, "virtualSize": s.virtual, "rawOffset": s.raw,
                                 "rawSize": s.rawsize, "flags": hex(s.flags)}
                                for s in image.sections[:image.count]],
                      directories=[{"index": i, "rva": d.rva, "size": d.size}
                                   for i, d in enumerate(image.dirs) if d.size])
        if args.base is not None:
            if not 0 <= args.base <= 2**64-1:
                p.error("base must fit in 64 bits")
            dest = (c.c_uint8 * image.size)()
            result = lib.pe_stage(data, len(data), policy, args.base, dest, image.size)
            report["staging"] = {"base": hex(args.base), "firstFailure": ERRORS[result]}
            if result == 0:
                report["staging"]["sha256"] = hashlib.sha256(dest).hexdigest().upper()
    print(json.dumps(report, indent=2))
    return int(status != 0 or (args.base is not None and report.get("staging", {}).get("firstFailure") != "Ok"))

if __name__ == "__main__":
    raise SystemExit(main())
