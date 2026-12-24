"""Exercise the linked GC DebugBreak bytes with a hosted PAL replacement."""
import ctypes
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / 'out/recovery4r5r7r1r2/final-image-2/guideXOS.ExperimentalResolver.exe'
MAP = ROOT / 'out/recovery4r5r7r1r2/workload-2/guidexos.map'
REASON = 0x47584442

if len(sys.argv) == 1:
    checks = []
    for mode in ('exit', 'return'):
        try:
            process = subprocess.run([sys.executable, '-B', __file__, mode],
                                     timeout=2)
            passed = mode == 'exit' and process.returncode == REASON
        except subprocess.TimeoutExpired:
            passed = mode == 'return'
        checks.append(passed)
        print(mode, 'PASS' if passed else 'FAIL')
    if not all(checks):
        raise SystemExit(1)
    print('compiled GC DebugBreak: 2/2 hosted checks passed')
    raise SystemExit(0)

symbols = []
for line in MAP.read_text(encoding='utf-8-sig').splitlines():
    fields = line.split()
    if len(fields) >= 3 and fields[1] == '?DebugBreak@GCToOSInterface@@SAXXZ':
        symbols.append(int(fields[2], 16))
if len(symbols) != 1:
    raise SystemExit('Missing or ambiguous compiled DebugBreak')
start = symbols[0]
data = IMAGE.read_bytes()
pe = struct.unpack_from('<I', data, 0x3C)[0]
optional = pe + 24
base = struct.unpack_from('<Q', data, optional + 24)[0]
table = optional + struct.unpack_from('<H', data, pe + 20)[0]
file_offset = None
for index in range(struct.unpack_from('<H', data, pe + 6)[0]):
    _, rva, raw_size, raw = struct.unpack_from('<IIII', data, table + index * 40 + 8)
    delta = start - base - rva
    if 0 <= delta and delta + 20 <= raw_size:
        file_offset = raw + delta
        break
if file_offset is None:
    raise SystemExit('DebugBreak is not file backed')
code = bytearray(data[file_offset:file_offset + 20])
if code[:11] != bytes.fromhex('4883ec2833d2b942445847') or \
        code[11] != 0xE8 or code[16:] != bytes.fromhex('f390ebfc'):
    raise SystemExit('Unexpected DebugBreak failure/loop bytes')

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.VirtualAlloc.restype = ctypes.c_void_p
kernel.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                ctypes.c_ulong, ctypes.c_ulong]
kernel.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
kernel.ExitProcess.argtypes = [ctypes.c_uint]

@ctypes.WINFUNCTYPE(None, ctypes.c_uint, ctypes.c_void_p)
def hosted_fail_fast(reason, context):
    if reason != REASON or context:
        kernel.ExitProcess(2)
    if sys.argv[1] == 'exit':
        kernel.ExitProcess(reason)


memory = kernel.VirtualAlloc(None, 128, 0x3000, 4)
if not memory:
    raise ctypes.WinError(ctypes.get_last_error())
struct.pack_into('<i', code, 12, 64 - 16)
trampoline = b'\x48\xb8' + struct.pack(
    '<Q', ctypes.cast(hosted_fail_fast, ctypes.c_void_p).value) + b'\xff\xe0'
ctypes.memmove(memory, bytes(code), len(code))
ctypes.memmove(memory + 64, trampoline, len(trampoline))
old = ctypes.c_ulong()
if not kernel.VirtualProtect(memory, 128, 0x20, ctypes.byref(old)):
    raise ctypes.WinError(ctypes.get_last_error())
ctypes.WINFUNCTYPE(None)(memory)()
raise SystemExit(3)
