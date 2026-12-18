"""Check the already-correct native bootstrap of this experimental image.

Reject any layout requiring an unreviewed binary patch.
"""
import re
import struct
import sys
from pathlib import Path

image = Path(sys.argv[1]).read_bytes()
link_map = Path(sys.argv[2]).read_text(encoding='utf-8-sig', errors='replace')
header = struct.unpack_from('<I', image, 60)[0]
assert image[header:header + 4] == b'PE\0\0'
optional = header + 24
assert struct.unpack_from('<H', image, optional)[0] == 0x20b
base = struct.unpack_from('<Q', image, optional + 24)[0]
table = optional + struct.unpack_from('<H', image, header + 20)[0]
sections = {}
for i in range(struct.unpack_from('<H', image, header + 6)[0]):
    pos = table + 40 * i
    name = image[pos:pos + 8].rstrip(b'\0').decode('ascii')
    size, rva, rawsize, raw = struct.unpack_from('<IIII', image, pos + 8)
    sections[name] = (size, rva, rawsize, raw)

def symbol(name):
    matches = re.findall(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+' + re.escape(name) +
                         r'\s+([0-9a-fA-F]{16})\b', link_map, re.M)
    if len(set(matches)) != 1:
        raise ValueError('Missing or ambiguous symbol: ' + name)
    return int(matches[0], 16) - base

size, managed, _, _ = sections['.__manag']
_, text, textsize, raw = sections['.text']
wmain = symbol('wmain')
register = symbol('RhRegisterOSModule')
initialize = symbol('InitializeModules')
modules_start, modules_end = symbol('__modules_a'), symbol('__modules_z')
assert text <= wmain < text + textsize
code = image[raw + wmain - text:raw + min(wmain - text + 512, textsize)]
def targets(prefix):
    return [(i, wmain + i + 7 + struct.unpack_from('<i', code, i + 3)[0])
            for i in range(len(code) - 6) if code[i:i + 3] == prefix]
starts = [i for i, target in targets(bytes.fromhex('488d15')) if target == managed]
ends = [i for i, target in targets(bytes.fromhex('4c8d05')) if target == managed + size]
assert len(starts) == len(ends) == 1 and 0 < starts[0] - ends[0] < 40
after = starts[0] + 7
subtract = code.find(bytes.fromhex('442bc2'), after, after + 32)
assert subtract >= 0
def calls(target, begin, end):
    return [i for i in range(begin, min(end, len(code) - 4))
            if code[i] == 0xe8 and wmain + i + 5 + struct.unpack_from('<i', code, i + 1)[0] == target]
assert len(calls(register, subtract + 3, subtract + 48)) == 1
module_starts = [i for i, target in targets(bytes.fromhex('488d15')) if target == modules_start]
module_ends = [i for i, target in targets(bytes.fromhex('4c8d05')) if target == modules_end]
assert len(module_starts) == len(module_ends) == 1
assert len(calls(initialize, max(module_starts + module_ends) + 7, max(module_starts + module_ends) + 48)) == 1
tls = bytes.fromhex('65488b0425580000004889c29090909090')
assert image.count(tls) == 1 and image.count(bytes.fromhex('488b142500000000')) == 0
print('Managed range registration, module initialization and TLS vector adapter verified')
