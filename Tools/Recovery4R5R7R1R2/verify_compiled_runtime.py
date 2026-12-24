"""Verify the newly linked handler and context corrections in the PE."""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2'
IMAGE_PATH = OUT / 'final-image-2/guideXOS.ExperimentalResolver.exe'
IMAGE = IMAGE_PATH.read_bytes()
MAP = OUT / 'workload-2/guidexos.map'
OBJDUMP = r'C:\mingw64\bin\objdump.exe'
rows = []
for line in MAP.read_text(encoding='utf-8-sig').splitlines():
    fields = line.split()
    if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]) and \
            re.fullmatch(r'[0-9a-fA-F]{16}', fields[2]):
        rows.append((fields[1], int(fields[2], 16)))


def address(name):
    values = [value for symbol, value in rows if symbol == name]
    if len(values) != 1:
        raise ValueError('Missing or ambiguous linked symbol ' + name)
    return values[0]


def body(name):
    start = address(name)
    end = min(value for _, value in rows if value > start)
    return subprocess.check_output([OBJDUMP, '-d', '-M', 'intel', '--no-show-raw-insn',
        f'--start-address={start:#x}', f'--stop-address={end:#x}', str(IMAGE_PATH)],
        text=True).lower()


pe = struct.unpack_from('<I', IMAGE, 0x3C)[0]
opt = pe + 24
directories = opt + 112
if any(struct.unpack_from('<II', IMAGE, directories + 8 * index) != (0, 0)
       for index in (1, 13)):
    raise SystemExit('Unexpected PE import or delay-import directory')

entry = address('ExperimentalEntry')
entry_rva = struct.unpack_from('<I', IMAGE, opt + 16)[0]
base = struct.unpack_from('<Q', IMAGE, opt + 24)[0]
if entry != base + entry_rva:
    raise SystemExit('Cookie initializer is not the PE entry')
entry_body = body('ExperimentalEntry')
check = body('__security_check_cookie')
range_failure = body('__report_rangecheckfailure')
if 'rdrand' not in entry_body or 'cpuid' not in entry_body:
    raise SystemExit('Cookie initialization is missing')
if 'cmp    rcx,rax' not in check or 'test   rax,rax' not in check or '0xc003' not in check:
    raise SystemExit('Cookie comparison/failure path is missing')
for name, code in (('__security_check_cookie', '0xc003'),
                   ('__report_rangecheckfailure', '0xc005')):
    code_body = check if name == '__security_check_cookie' else range_failure
    if code not in code_body:
        raise SystemExit(name + ' failure reason is missing')
    if name == '__security_check_cookie' and not re.search(r'\bcall\s+0x', code_body):
        raise SystemExit('Cookie mismatch does not enter the fail-fast path')
    if name == '__report_rangecheckfailure' and re.search(r'\bret\b', code_body):
        raise SystemExit('Range failure can return normally')

gs = body('__GSHandlerCheck')
common = body('__GSHandlerCheckCommon')
common_address = address('__GSHandlerCheckCommon')
if f'call   {common_address:#x}' not in gs or 'mov    eax,0x1' not in gs:
    raise SystemExit('MSVC GS handler implementation is missing')
fatal = body('?HandleFatalError@GCToEEInterface@@SAXI@Z')
if 'guidexos_pal_fail_fast' not in fatal and 'call' not in fatal:
    raise SystemExit('GC fatal handler does not call the PAL')
debug_break = body('?DebugBreak@GCToOSInterface@@SAXXZ')
if 'guidexos_pal_fail_fast' not in debug_break and 'call' not in debug_break:
    raise SystemExit('GC DebugBreak fail-fast call is missing')
if re.search(r'\bret\b', debug_break):
    raise SystemExit('GC DebugBreak can return normally')

populate = body('PopulateControlSegmentRegisters')
for offset, selector in (('0x38', '0x1b'), ('0x42', '0x23')):
    if not re.search(r'mov\s+eax,' + selector + r'.*?mov\s+word ptr \[rcx\+' +
                     offset + r'\],ax', populate, re.S):
        raise SystemExit('Context segment selector store missing at ' + offset)
if '0xc006' not in populate:
    raise SystemExit('Null context does not fail closed')

sites_record = json.loads((OUT / 'final-image-2/sites.json').read_text())
if hashlib.sha256(IMAGE).hexdigest().upper() != sites_record['imageSha256']:
    raise SystemExit('Final image differs from site record')
record = {'schema': 'APP_MODEL_R1R2_COMPILED_RUNTIME_VERIFICATION/v1',
          'imageSha256': hashlib.sha256(IMAGE).hexdigest().upper(),
          'cookieCheck': True, 'rangeFailureNonReturning': True,
          'gsHandler': True, 'gcFatalNonReturning': True,
          'gcDebugBreakNonReturning': True,
          'contextSelectors': {'SegCs': '0x1B', 'SegSs': '0x23'},
          'importsAbsent': True}
(OUT / 'compiled-runtime-verification.json').write_text(
    json.dumps(record, indent=2) + '\n')
print(json.dumps(record, indent=2))
