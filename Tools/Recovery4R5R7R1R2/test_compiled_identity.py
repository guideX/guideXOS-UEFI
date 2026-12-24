"""Run compiled experimental and production identity predicates on the host."""
import ctypes
import hashlib
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2'
production = '--production' in sys.argv
directory = OUT / ('production-kernel-2' if production else 'kernel-2')
pe_path = directory / 'bin/Release/net7.0/win-x64/native/guideXOS.exe'
map_path = directory / 'Kernel.map'
symbols = []
for line in map_path.read_text(errors='replace').splitlines():
    fields = line.split()
    if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]) and \
            re.fullmatch(r'[0-9a-fA-F]{16}', fields[2]) and \
            not fields[1].startswith('_unwind'):
        symbols.append((fields[1], int(fields[2], 16)))


def address(suffix):
    matches = [value for name, value in symbols if name.endswith(suffix)]
    if len(matches) != 1:
        raise SystemExit('Missing or ambiguous compiled predicate ' + suffix)
    return matches[0]


start = address('ManagedImageDescriptorReader__MatchesExpectedSha256' if production
                else 'ExperimentalResolverIdentity__Matches')
helper = address('ManagedImageDescriptorReader__U32' if production
                 else 'ExperimentalResolverIdentity__Read')
end = min(value for _, value in symbols if value > helper)
pe = pe_path.read_bytes()
header = struct.unpack_from('<I', pe, 60)[0]
optional = header + 24
base = struct.unpack_from('<Q', pe, optional + 24)[0]
section_count = struct.unpack_from('<H', pe, header + 6)[0]
table = optional + struct.unpack_from('<H', pe, header + 20)[0]
code = None
for index in range(section_count):
    position = table + 40 * index
    rva, raw_size, raw = struct.unpack_from('<III', pe, position + 12)
    if base + rva <= start < helper < end <= base + rva + raw_size:
        code = pe[raw + start - base - rva:raw + end - base - rva]
        break
if code is None or len(code) != end - start:
    raise SystemExit('Predicate/helper are not in one file-backed section')
prefix_end = address('ManagedImageDescriptorReader__U32' if production
                     else 'ExperimentalResolverIdentity__MatchesDescriptor')
prefix = code[:prefix_end - start]
calls = []
for match in re.finditer(b'\xE8', prefix):
    offset = match.start()
    if offset + 5 <= len(prefix) and \
            start + offset + 5 + struct.unpack_from('<i', prefix, offset + 1)[0] == helper:
        calls.append(offset)
if (production and len(calls) < 8) or (not production and len(calls) != 8):
    raise SystemExit('Unexpected compiled predicate call shape')

kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
kernel32.VirtualAlloc.restype = ctypes.c_void_p
kernel32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.c_ulong, ctypes.c_ulong]
kernel32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
kernel32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong]
memory = kernel32.VirtualAlloc(None, len(code), 0x3000, 0x04)
if not memory:
    raise ctypes.WinError(ctypes.get_last_error())
try:
    ctypes.memmove(memory, code, len(code))
    old = ctypes.c_ulong()
    if not kernel32.VirtualProtect(memory, len(code), 0x20, ctypes.byref(old)):
        raise ctypes.WinError(ctypes.get_last_error())
    predicate = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p,
                                   ctypes.c_uint32)(memory)
    admission = __import__('json').loads(
    (ROOT / 'Tools/Recovery4R5R7R1R2/admission.json').read_text())
    experimental = bytes.fromhex(admission['imageSha256'])
    historical = bytes.fromhex(
        'B9E1A4E1B90A95953703F06B064FE9DBF01E10DCA59906B7981C63F008371589')

    def check(value, flags=31):
        array = ctypes.create_string_buffer(16 + len(value))
        struct.pack_into('<I', array, 8, len(value))
        array[16:16 + len(value)] = value
        return bool(predicate(ctypes.addressof(array), flags))

    count = 0
    assert predicate(None, 31) is False
    count += 1
    if production:
        assert check(historical)
        assert not check(experimental)
        count += 2
        for length in (31, 33):
            assert not check(historical[:length] if length < 32 else historical + b'\0')
            count += 1
        for index in range(32):
            changed = bytearray(historical)
            changed[index] ^= 1
            assert not check(bytes(changed))
            count += 1
    else:
        assert check(experimental)
        assert not check(historical)
        count += 2
        assert not check(experimental, 30)
        count += 1
        for index in range(32):
            changed = bytearray(experimental)
            changed[index] ^= 1
            assert not check(bytes(changed))
            count += 1
    print(('production' if production else 'experimental') +
          f' compiled identity: {count}/{count} cases passed')
finally:
    kernel32.VirtualFree(memory, 0, 0x8000)
