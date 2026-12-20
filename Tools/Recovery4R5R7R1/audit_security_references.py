"""Audit retained R7 security-handler references without running the target.

The linker folds two handlers to the same address. Direct calls to that
address therefore cannot be assigned to either handler from the PE alone.
Library relocations retain the original names but may include discarded code.
"""
import argparse
import collections
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R7 = ROOT / 'out/recovery4r5r7'
NAMES = ('__security_cookie', '__security_check_cookie', '__GSHandlerCheck',
         '__report_rangecheckfailure')
EXPECTED_IMAGE = 'F697FEA7E7093950F088F12F95657BE2C423E827372CE6E9897770D687D330E7'


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def run_objdump(tool, *args):
    return subprocess.check_output([str(tool), *map(str, args)],
                                   text=True, errors='replace')


def pe_reader(data):
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    if data[pe:pe + 4] != b'PE\0\0':
        raise ValueError('Not a PE image')
    count = struct.unpack_from('<H', data, pe + 6)[0]
    optional_size = struct.unpack_from('<H', data, pe + 20)[0]
    optional = pe + 24
    if struct.unpack_from('<H', data, optional)[0] != 0x20b:
        raise ValueError('Expected PE32+')
    base = struct.unpack_from('<Q', data, optional + 24)[0]
    sections = []
    for i in range(count):
        offset = optional + optional_size + 40 * i
        virtual_size, rva, size, raw = struct.unpack_from('<IIII', data, offset + 8)
        sections.append((rva, max(virtual_size, size), size, raw))

    def read(rva, size):
        for start, length, file_size, raw in sections:
            if start <= rva and rva + size <= start + length:
                delta = rva - start
                backed = max(0, min(size, file_size - delta))
                offset = raw + delta
                result = data[offset:offset + backed]
                if len(result) != backed:
                    raise ValueError('Truncated PE section')
                return result + bytes(size - backed)
        raise ValueError('RVA outside mapped sections')

    exception_rva, exception_size = struct.unpack_from('<II', data, optional + 112 + 3 * 8)
    return base, read, exception_rva, exception_size


def audit(tool):
    image = R7 / 'qualified-image/guideXOS.ExperimentalResolver.exe'
    link_map = R7 / 'managed-proof-6/guidexos.map'
    sdk = (R7 / 'managed-proof-6/packages-cache/runtime.guidexos-x64.'
           'microsoft.dotnet.ilcompiler/9.0.0/sdk')
    obj = (R7 / 'managed-proof-6/obj/Release/net9.0/guidexos-x64/native/'
           'guideXOS.ExperimentalResolver.obj')
    data = image.read_bytes()
    if sha(data) != EXPECTED_IMAGE:
        raise ValueError('Retained R7 image identity mismatch')
    base, read, unwind_rva, unwind_size = pe_reader(data)
    mapping = link_map.read_text(encoding='utf-8-sig')
    symbols = {}
    for name in NAMES:
        found = re.findall(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+' +
                           re.escape(name) + r'\s+([0-9a-fA-F]{16})\b', mapping, re.M)
        if len(set(found)) != 1:
            raise ValueError('Missing or ambiguous symbol: ' + name)
        symbols[name] = int(found[0], 16)

    references = {}
    for path in (obj, sdk / 'Runtime.WorkstationGC.lib', sdk / 'bootstrapper.obj'):
        relocations = run_objdump(tool, '-r', path)
        counts = collections.Counter(re.findall(
            r'\b(' + '|'.join(map(re.escape, NAMES)) + r')\s*$', relocations, re.M))
        references[path.name] = {'sha256': sha(path.read_bytes()),
                                 'relocations': {n: counts[n] for n in NAMES}}

    disassembly = run_objdump(tool, '-d', '-M', 'intel', image)
    calls = collections.Counter()
    for target in re.findall(r'\bcall\s+(?:0x)?([0-9a-fA-F]+)\b', disassembly):
        calls[int(target, 16)] += 1
    alias = symbols['__security_check_cookie']
    if alias != symbols['__report_rangecheckfailure']:
        raise ValueError('Expected retained linker folding changed')
    if read(alias - base, 3) != b'\xc2\x00\x00':
        raise ValueError('Expected folded handler return changed')
    cookie_bytes = read(symbols['__security_cookie'] - base, 8)

    if unwind_size % 12:
        raise ValueError('Invalid x64 exception directory size')
    unwind_handlers = 0
    for begin, end, info in struct.iter_unpack('<III', read(unwind_rva, unwind_size)):
        header = read(info, 4)
        flags, slots = header[0] >> 3, header[2]
        if flags & 3:
            handler = struct.unpack('<I', read(info + 4 + ((slots + 1) & ~1) * 2, 4))[0]
            if base + handler == symbols['__GSHandlerCheck']:
                unwind_handlers += 1

    return {'imageSha256': sha(data), 'mapSha256': sha(link_map.read_bytes()),
            'symbols': {k: hex(v) for k, v in symbols.items()},
            'initialCookieBytes': cookie_bytes.hex(), 'foldedHandlerBytes': 'c20000',
            'directCallsToFoldedAddress': calls[alias],
            'directCallsToGsHandler': calls[symbols['__GSHandlerCheck']],
            'exceptionEntriesUsingGsHandler': unwind_handlers,
            'inputReferences': references,
            'limits': ['Relocations include unselected library members.',
                       'Folded direct calls cannot distinguish cookie checks from range failures.',
                       'Static references do not establish execution or resolver reachability.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--objdump', type=Path, default=Path(r'C:\mingw64\bin\objdump.exe'))
    args = parser.parse_args()
    result = audit(args.objdump)
    output = ROOT / 'out/recovery4r5r7r1/security-reference-audit-v2.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(result, indent=2) + '\n').encode()
    if output.exists() and output.read_bytes() != encoded:
        raise SystemExit('Refusing to replace different audit evidence')
    output.write_bytes(encoded)
    print(encoded.decode(), end='')
