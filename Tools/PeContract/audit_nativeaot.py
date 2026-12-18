#!/usr/bin/env python3
"""Summarize authentic COFF and hosted PE evidence without loading either image."""
import argparse
import collections
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inspect_managed_image import parse_pe

def sha(data):
    return hashlib.sha256(data).hexdigest().upper()

def coff_summary(data):
    machine, count, _, symbols, symbol_count, optional, _ = struct.unpack_from("<HHIIIHH", data)
    if machine != 0x8664 or optional or 20 + 40 * count > len(data):
        raise ValueError("Expected AMD64 COFF object")
    strings = symbols + symbol_count * 18
    if strings + 4 > len(data):
        raise ValueError("Invalid COFF symbol table")
    string_size = struct.unpack_from("<I", data, strings)[0]
    if string_size < 4 or strings + string_size > len(data):
        raise ValueError("Invalid COFF string table")
    def name(raw):
        if raw[:4] == bytes(4):
            offset = struct.unpack_from("<I", raw, 4)[0]
        elif raw.startswith(b"/"):
            offset = int(raw[1:].rstrip(bytes(1)))
        else:
            return raw.rstrip(bytes(1)).decode("ascii", "replace")
        if not 4 <= offset < string_size:
            raise ValueError("Invalid COFF string offset")
        end = data.index(0, strings + offset, strings + string_size)
        return data[strings + offset:end].decode("ascii", "replace")
    sections = {}
    for index in range(count):
        offset = 20 + index * 40
        n = name(data[offset:offset+8])
        size = struct.unpack_from("<I", data, offset+16)[0]
        reloc_count = struct.unpack_from("<H", data, offset+32)[0]
        item = sections.setdefault(n, {"count": 0, "bytes": 0, "relocations": 0})
        item["count"] += 1
        item["bytes"] += size
        item["relocations"] += reloc_count
    symbols_found = collections.Counter()
    index = 0
    while index < symbol_count:
        offset = symbols + index * 18
        n = name(data[offset:offset+8])
        aux = data[offset+17]
        for prefix in ("__ehinfo_", "__gcinfo_", "_unwind"):
            if n.startswith(prefix):
                symbols_found[prefix] += 1
        index += 1 + aux
    return {"machine": hex(machine), "sections": sections, "metadataSymbols": dict(symbols_found)}

def hosted_summary(data, map_text):
    pe = parse_pe(data)
    base = int(pe["imageBase"], 16)
    symbols = {}
    by_address = collections.defaultdict(list)
    pattern = re.compile(r"^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+(\S+)\s+([0-9a-fA-F]{16})\s+")
    for line in map_text.splitlines():
        match = pattern.match(line)
        if match:
            name, address = match.group(1), int(match.group(2), 16)
            symbols[name] = address
            by_address[address].append(name)
    def find(fragment):
        found = [(n, a) for n, a in symbols.items() if fragment in n]
        if len(found) != 1:
            raise ValueError("Ambiguous map symbol " + fragment)
        return found[0]
    def symbol(fragment):
        n, a = find(fragment)
        return {"symbol": n, "rva": a-base}
    ranges = {n: symbol(n) for n in ("__managedcode_a@@", "__managedcode_z@@",
                                       "__unbox_a@@", "__unbox_z@@",
                                       "c_classlibFunctions@@", "__modules_a", "__modules_z")}
    table_rva = ranges["c_classlibFunctions@@"]["rva"]
    def file_offset(rva, size):
        for s in pe["sections"]:
            delta = rva - s["virtualAddress"]
            if 0 <= delta and delta + size <= s["rawSize"]:
                return s["rawPointer"] + delta
        raise ValueError("Map range has no file backing")
    table = file_offset(table_rva, 14 * 8)
    callbacks = []
    for i in range(14):
        address = struct.unpack_from("<Q", data, table + 8*i)[0]
        callbacks.append({"slot": i, "rva": address-base if address else None,
                          "symbols": by_address.get(address, []) if address else []})
    return {"imageBase": pe["imageBase"], "entryRva": pe["entryPointRva"],
            "imageSize": pe["imageSize"], "sectionAlignment": pe["sectionAlignment"],
            "fileAlignment": pe["fileAlignment"], "sections": pe["sections"],
            "directories": pe["directories"], "relocations": pe["relocations"],
            "tls": pe["tls"], "imports": pe["imports"], "mapRanges": ranges,
            "classlibCallbacks": callbacks,
            "ehSymbolCount": sum(n.startswith("__ehinfo_") for n in symbols)}

def main():
    parser = argparse.ArgumentParser()
    for arg in ("object", "hosted", "map", "ilc-map", "output"):
        parser.add_argument("--" + arg, required=True, type=Path)
    a = parser.parse_args()
    obj, hosted, map_bytes, xml = (p.read_bytes() for p in (a.object, a.hosted, a.map, a.ilc_map))
    root = ElementTree.fromstring(xml)
    report = {"scope": "Target COFF object and separate Windows-hosted NativeAOT PE; no GUIDEXOS PE",
              "sha256": {"targetObject": sha(obj), "hostedImage": sha(hosted),
                         "hostedMap": sha(map_bytes), "targetIlcMap": sha(xml)},
              "targetCoff": coff_summary(obj),
              "targetIlcMapNodeCounts": dict(collections.Counter(n.tag for n in root)),
              "targetPInvokeFixups": {
                  tag: [n.attrib.get("Name", "") for n in root if n.tag == tag]
                  for tag in ("PInvokeModuleFixup", "PInvokeMethodFixup")
              },
              "hosted": hosted_summary(hosted, map_bytes.decode("utf-8-sig", "replace"))}
    a.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
