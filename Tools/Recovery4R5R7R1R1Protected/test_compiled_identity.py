"""Exercise the compiled, pure identity predicate on Windows x64.

Copies the locally built predicate and its relative helper into a private RX
allocation. This checks the compiled predicate with a synthetic byte-array ABI.
It does not execute the kernel, descriptor validation, or target runtime.
"""
import ctypes
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / "out/recovery4r5r7r1r1/gs-protected/kernel-sites-3"
production = "--production" in sys.argv
if production:
    pe_path = root / "out/recovery4r5r7r1r1/gs-protected/production-phase26/bin/Release/net7.0/win-x64/native/guideXOS.exe"
    map_path = root / "out/recovery4r5r7r1r1/gs-protected/production-phase26/Kernel.map"
else:
    pe_path = out / "bin/Release/net7.0/win-x64/native/guideXOS.exe"
    map_path = out / "Kernel.map"
map_text = map_path.read_text(errors="replace")
symbols = []
for line in map_text.splitlines():
    f = line.split()
    if len(f) >= 3 and re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{8}", f[0]) and re.fullmatch(r"[0-9a-fA-F]{16}", f[2]):
        symbols.append((f[1], int(f[2], 16)))


def address(suffix):
    return next(a for n, a in symbols if n.endswith(suffix))


start = address("ManagedImageDescriptorReader__MatchesExpectedSha256" if production else "ExperimentalResolverIdentity__Matches")
helper = address("ManagedImageDescriptorReader__U32" if production else "ExperimentalResolverIdentity__Read")
end = min(a for _, a in symbols if a > helper)
pe = pe_path.read_bytes()
header = struct.unpack_from("<I", pe, 60)[0]
optional = header + 24
base = struct.unpack_from("<Q", pe, optional + 24)[0]
sections = struct.unpack_from("<H", pe, header + 6)[0]
table = optional + struct.unpack_from("<H", pe, header + 20)[0]
code = None
for i in range(sections):
    pos = table + 40 * i
    rva, raw_size, raw = struct.unpack_from("<III", pe, pos + 12)
    if base + rva <= start < helper < end <= base + rva + raw_size:
        code = pe[raw + start - base - rva:raw + end - base - rva]
        break
if code is None or len(code) != end - start:
    raise SystemExit("Predicate and helper must share a file-backed section")
# Verify that all eight calls in Matches point to the identified helper.
prefix = code[:(helper if production else address("ExperimentalResolverIdentity__MatchesDescriptor")) - start]
calls = []
for match in re.finditer(b"\xe8", prefix):
    i = match.start()
    if i + 5 <= len(prefix):
        target = start + i + 5 + struct.unpack_from("<i", prefix, i + 1)[0]
        if target == helper:
            calls.append(i)
if (production and len(calls) < 8) or (not production and len(calls) != 8):
    raise SystemExit("Unexpected compiled predicate call shape")

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.VirtualAlloc.restype = ctypes.c_void_p
kernel32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong, ctypes.c_ulong]
kernel32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
kernel32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong]
memory = kernel32.VirtualAlloc(None, len(code), 0x3000, 0x04)
if not memory:
    raise ctypes.WinError(ctypes.get_last_error())
try:
    ctypes.memmove(memory, code, len(code))
    old = ctypes.c_ulong()
    if not kernel32.VirtualProtect(memory, len(code), 0x20, ctypes.byref(old)):
        raise ctypes.WinError(ctypes.get_last_error())
    predicate = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_uint32)(memory)
    record = json.loads((root / "Tools/Recovery4R5R7R1R1Protected/admission.json").read_text(encoding="utf-8-sig"))
    digest = bytes.fromhex(record["imageSha256"])

    def check(value, flags=31):
        # NativeAOT byte array layout contains the length at +8 and data at +16.
        array = ctypes.create_string_buffer(16 + len(value))
        struct.pack_into("<I", array, 8, len(value))
        array[16:16 + len(value)] = value
        return predicate(ctypes.addressof(array), flags)

    assert predicate(None, 31) is False
    if production:
        historical = bytes.fromhex("B9E1A4E1B90A95953703F06B064FE9DBF01E10DCA59906B7981C63F008371589")
        assert check(historical) is True
        assert check(digest) is False
        digest = historical
    else:
        assert check(digest) is True
        assert check(digest, 30) is False
    assert check(digest[:-1]) is False
    for i in range(32):
        changed = bytearray(digest)
        changed[i] ^= 1
        assert check(bytes(changed)) is False
    print("COMPILED_" + ("PRODUCTION" if production else "EXPERIMENTAL") +
          "_PREDICATE=PASS; cases=36; PE_SHA256=" + hashlib.sha256(pe).hexdigest().upper())
finally:
    kernel32.VirtualFree(memory, 0, 0x8000)
