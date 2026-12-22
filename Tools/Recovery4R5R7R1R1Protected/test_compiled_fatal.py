"""Exercise the linked GC fatal policy with a hosted PAL exit replacement.

Only the verified position-independent function is copied. Its one relative
call is redirected to a local trampoline. This does not test the target PAL.
"""
import ctypes
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/evidence/recovery4r5r7r1r1/protected/compiled-handlers.json'
IMAGE = ROOT / 'out/recovery4r5r7r1r1/gs-protected/final-image-4/guideXOS.ExperimentalResolver.exe'

if len(sys.argv) == 1:
    for mode in ('exit', 'return'):
        try:
            p = subprocess.run([sys.executable, '-B', __file__, mode], timeout=4)
            ok = mode == 'exit' and p.returncode == 0xc006
        except subprocess.TimeoutExpired:
            ok = mode == 'return'
        print(mode, 'PASS' if ok else 'FAIL')
        if not ok:
            raise SystemExit(1)
    raise SystemExit(0)

data = IMAGE.read_bytes()
pe = struct.unpack_from('<I', data, 60)[0]
opt = pe + 24
base = struct.unpack_from('<Q', data, opt + 24)[0]
table = opt + struct.unpack_from('<H', data, pe + 20)[0]
record = json.loads(EVIDENCE.read_text())
start = int(record['handlers']['?HandleFatalError@GCToEEInterface@@SAXI@Z']['address'], 16)
for i in range(struct.unpack_from('<H', data, pe + 6)[0]):
    _, rva, size, raw = struct.unpack_from('<IIII', data, table + i * 40 + 8)
    if 0 <= start - base - rva < size - 32:
        pos = raw + start - base - rva
        break
else:
    raise ValueError('Missing function bytes')
code = bytearray(data[pos:pos + 18])
if code[:7] != bytes.fromhex('4883ec2833d2e8') or code[16:18] != bytes.fromhex('ebfe'):
    raise ValueError('Unexpected fatal policy instruction sequence')
kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.VirtualAlloc.restype = ctypes.c_void_p
kernel.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong, ctypes.c_ulong]
kernel.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
kernel.ExitProcess.argtypes = [ctypes.c_uint]

@ctypes.WINFUNCTYPE(None, ctypes.c_uint, ctypes.c_void_p)
def hosted_fail_fast(reason, context):
    if context or reason != 0xc006:
        kernel.ExitProcess(2)
    if sys.argv[1] == 'exit':
        kernel.ExitProcess(reason)

memory = kernel.VirtualAlloc(None, 64, 0x3000, 4)
if not memory:
    raise ctypes.WinError(ctypes.get_last_error())
struct.pack_into('<i', code, 7, 32 - 11)
trampoline = b'\x48\xb8' + struct.pack('<Q', ctypes.cast(hosted_fail_fast, ctypes.c_void_p).value) + b'\xff\xe0'
ctypes.memmove(memory, bytes(code), len(code))
ctypes.memmove(memory + 32, trampoline, len(trampoline))
old = ctypes.c_ulong()
if not kernel.VirtualProtect(memory, 64, 0x20, ctypes.byref(old)):
    raise ctypes.WinError(ctypes.get_last_error())
ctypes.WINFUNCTYPE(None, ctypes.c_uint)(memory)(0xc006)
raise SystemExit(3)
