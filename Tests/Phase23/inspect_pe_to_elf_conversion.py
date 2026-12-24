#!/usr/bin/env python3
"""Compare one PE and its v2 conversion; this is not target qualification."""
import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Tools'))
import pe_to_elf_v2 as converter

parser = argparse.ArgumentParser()
parser.add_argument('pe', type=Path)
parser.add_argument('elf_output', type=Path)
args = parser.parse_args()
if args.elf_output.exists():
    raise SystemExit('refusing to overwrite output')
pe = args.pe.read_bytes()
base, _, _, sections = converter.parse_pe_sections(pe)
with contextlib.redirect_stdout(io.StringIO()):
    elf = converter.to_elf(pe)
args.elf_output.write_bytes(elf)
raw = [section for section in sections if section.raw_size]
results = []
for i, section in enumerate(raw):
    ph = struct.unpack_from('<IIQQQQQQ', elf, 64 + i * 56)
    results.append({'name': section.name, 'rva': section.vaddr,
                    'raw_size': section.raw_size, 'virtual_size': section.vsize,
                    'elf_flags': ph[1],
                    'segment_virtual_address': ph[3],
                    'raw_bytes_equal': pe[section.raw_ptr:section.raw_ptr + section.raw_size] == elf[ph[2]:ph[2] + ph[5]],
                    'address_preserved': ph[3] == base + section.vaddr})
pe_offset = struct.unpack_from('<I', pe, 0x3c)[0]
optional = pe_offset + 24
directory_count = struct.unpack_from('<I', pe, optional + 108)[0]
optional_size = struct.unpack_from('<H', pe, pe_offset + 20)[0]
directories = {}
for name, index in (('imports', 1), ('exception', 3), ('base_relocations', 5),
                    ('tls', 9), ('iat', 12), ('delay_imports', 13), ('clr', 14)):
    offset = 112 + index * 8
    rva, size = (struct.unpack_from('<II', pe, optional + offset)
                 if index < directory_count and offset + 8 <= optional_size else (0, 0))
    # The converter copies section bytes, including directory payloads when
    # file-backed. It never emits the PE optional header that locates them.
    raw_section = next((s.name for s in raw
                        if size and s.vaddr <= rva and rva + size <= s.vaddr + s.raw_size), None)
    directories[name] = {'rva': rva, 'size': size, 'copied_in_raw_section': raw_section}
result = {'scope': 'hosted PE conversion only; not a target or loader qualification',
          'pe_sha256': hashlib.sha256(pe).hexdigest().upper(),
          'elf_sha256': hashlib.sha256(elf).hexdigest().upper(),
          'pe_image_base': base,
          'pe_exception_directory_rva_size': [directories['exception']['rva'], directories['exception']['size']],
          'pe_relocation_directory_rva_size': [directories['base_relocations']['rva'], directories['base_relocations']['size']],
          'pe_size_of_headers': struct.unpack_from('<I', pe, optional + 60)[0],
          'pe_directories': directories,
          'elf_section_header_offset': struct.unpack_from('<Q', elf, 40)[0],
          'elf_section_header_count': struct.unpack_from('<H', elf, 60)[0],
          'raw_sections': results,
          'omitted_zero_raw_sections': [s.name for s in sections if not s.raw_size]}
print(json.dumps(result, indent=2))
if not all(r['raw_bytes_equal'] and r['address_preserved'] for r in results):
    raise SystemExit('section mismatch')
