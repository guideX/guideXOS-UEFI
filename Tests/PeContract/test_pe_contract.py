"""Exercise the same allocation-free C++ validator used for staging. No PE execution."""
import ctypes as c
import os
import struct
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Tools" / "PeContract"))
from pe_contract import ERRORS, Image

def get(data, offset, fmt):
    return struct.unpack_from("<" + fmt, data, offset)[0]

def put(data, offset, fmt, value):
    struct.pack_into("<" + fmt, data, offset, value)

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dll = c.CDLL(str(Path(os.environ["PE_CONTRACT_DLL"]).resolve()))
        cls.dll.pe_inspect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint32, c.POINTER(Image)]
        cls.dll.pe_stage.argtypes = [c.c_void_p, c.c_size_t, c.c_uint32, c.c_uint64,
                                     c.c_void_p, c.c_size_t]
        cls.original = Path(os.environ["PE_CONTRACT_FIXTURE"]).read_bytes()
        cls.nt = get(cls.original, 0x3c, "I")
        cls.opt = cls.nt + 24
        cls.table = cls.opt + get(cls.original, cls.nt + 20, "H")
        cls.dirs = cls.opt + 112
        cls.image = cls.inspect(cls.original)[1]
        cls.reloc = cls.file_offset(cls.image.dirs[5].rva)
        cls.exception = cls.file_offset(cls.image.dirs[3].rva)
        cls.unwind = cls.file_offset(get(cls.original, cls.exception + 8, "I"))
        cls.fix = cls.image.dirs[5].rva
        page = get(cls.original, cls.reloc, "I")
        item = get(cls.original, cls.reloc + 8, "H")
        assert item >> 12 == 10
        cls.target = page + (item & 4095)
        cls.target_file = cls.file_offset(cls.target)

    @classmethod
    def file_offset(cls, rva):
        for s in cls.image.sections[:cls.image.count]:
            if s.rva <= rva < s.rva + s.rawsize:
                return s.raw + rva - s.rva
        raise AssertionError("fixture RVA lacks file backing")

    @classmethod
    def inspect(cls, data, policy=1):
        data = bytes(data)
        image = Image()
        result = cls.dll.pe_inspect(data, len(data), policy, c.byref(image))
        return ERRORS[result], image

    def mutated(self, changes):
        data = bytearray(self.original)
        for offset, fmt, value in changes:
            put(data, offset, fmt, value)
        return data

    def test_native_identity(self):
        error, i = self.inspect(self.original)
        self.assertEqual(error, "Ok")
        self.assertEqual((i.machine, i.subsystem, i.base), (0x8664, 1, 0x180000000))
        self.assertEqual((i.blocks, i.dir64, i.absolute), (1, 1, 1))
        self.assertGreater(i.functions, 0)
        self.assertEqual(i.dirs[1].size, 0)
        self.assertEqual(i.dirs[9].size, 0)

    def test_two_bases_and_complete_copy(self):
        i = self.image
        for base in (i.base + 0x100000, i.base - 0x200000):
            with self.subTest(base=hex(base)):
                dst = (c.c_uint8 * i.size)()
                self.assertEqual(self.dll.pe_stage(self.original, len(self.original), 1,
                                 base, dst, i.size), 0)
                expected = bytearray(i.size)
                expected[:i.headers] = self.original[:i.headers]
                for s in i.sections[:i.count]:
                    expected[s.rva:s.rva+s.rawsize] = self.original[s.raw:s.raw+s.rawsize]
                old = get(self.original, self.target_file, "Q")
                self.assertEqual(old, i.base + 0x3000)
                put(expected, self.target, "Q", old + base - i.base)
                self.assertEqual(bytes(dst), bytes(expected))

    def test_fixed_policy_and_conflict(self):
        # Synthetic fixed image derived from the native fixture.
        data = self.mutated([(self.nt+22, "H", get(self.original, self.nt+22, "H") | 1),
                             (self.dirs+40, "I", 0), (self.dirs+44, "I", 0),
                             (self.opt+70, "H", self.image.dllchars & ~0x40)])
        self.assertEqual(self.inspect(data, 0)[0], "Ok")
        self.assertEqual(self.inspect(data, 1)[0], "RelocationsRequired")
        dst = (c.c_uint8 * self.image.size)(*([0x5a] * self.image.size))
        self.assertEqual(ERRORS[self.dll.pe_stage(bytes(data), len(data), 0,
                         self.image.base+65536, dst, len(dst))], "Base")
        self.assertEqual(bytes(dst), b"\x5a" * len(dst))
        self.assertEqual(self.dll.pe_stage(bytes(data), len(data), 0,
                         self.image.base, dst, len(dst)), 0)

    def test_stage_bounds_and_alias(self):
        i = self.image
        dst = (c.c_uint8 * 16)(*([0x5a] * 16))
        self.assertEqual(ERRORS[self.dll.pe_stage(self.original, len(self.original), 1,
                         i.base, dst, len(dst))], "Buffer")
        self.assertEqual(bytes(dst), b"\x5a" * 16)
        self.assertEqual(ERRORS[self.dll.pe_stage(self.original, len(self.original), 1,
                         i.base+1, dst, len(dst))], "Base")
        buf = (c.c_uint8 * i.size)()
        c.memmove(buf, self.original, len(self.original))
        self.assertEqual(ERRORS[self.dll.pe_stage(buf, len(self.original), 1,
                         i.base, buf, len(buf))], "Aliasing")

    def test_arithmetic_failure_is_atomic(self):
        for value, base in ((2**64-1, self.image.base+65536),
                            (0, self.image.base-65536)):
            with self.subTest(value=value):
                data = self.mutated([(self.target_file, "Q", value)])
                dst = (c.c_uint8 * self.image.size)(*([0x5a] * self.image.size))
                result = self.dll.pe_stage(bytes(data), len(data), 1, base, dst, len(dst))
                self.assertEqual(ERRORS[result], "Arithmetic")
                self.assertEqual(bytes(dst), b"\x5a" * len(dst))

    def test_hosted_nativeaot_rejected(self):
        hosted = Path(os.environ["PE_CONTRACT_HOSTED"]).read_bytes()
        self.assertEqual(self.inspect(hosted, 0)[0], "Imports")
        self.assertEqual(self.inspect(hosted, 1)[0], "Imports")

    def test_truncation(self):
        for length in (0, 1, 63, self.nt, self.nt+23, self.opt+239,
                       self.table+39, len(self.original)-1):
            with self.subTest(length=length):
                self.assertNotEqual(self.inspect(self.original[:length])[0], "Ok")

def negative_cases():
    # Each mutation starts from the genuine native fixture and is never executed.
    return {
        "dos": (lambda t: [(0, "H", 0)], "Dos"),
        "nt": (lambda t: [(t.nt, "I", 0)], "Nt"),
        "nt_overflow": (lambda t: [(0x3c, "I", 0xfffffff0)], "Nt"),
        "machine": (lambda t: [(t.nt+4, "H", 0x14c)], "Machine"),
        "optional_size": (lambda t: [(t.nt+20, "H", 239)], "Optional"),
        "optional_magic": (lambda t: [(t.opt, "H", 0x10b)], "Optional"),
        "directory_count": (lambda t: [(t.opt+108, "I", 17)], "Optional"),
        "section_count": (lambda t: [(t.nt+6, "H", 97)], "SectionTable"),
        "file_alignment": (lambda t: [(t.opt+36, "I", 3)], "Alignment"),
        "section_alignment": (lambda t: [(t.opt+32, "I", 512)], "Alignment"),
        "base_alignment": (lambda t: [(t.opt+24, "Q", 1)], "Alignment"),
        "image_size": (lambda t: [(t.opt+56, "I", 4097)], "ImageSize"),
        "image_excess": (lambda t: [(t.opt+56, "I", 0x7000)], "ImageSize"),
        "dll_image": (lambda t: [(t.nt+22, "H", get(t.original,t.nt+22,"H") | 0x2000)], "Feature"),
        "subsystem": (lambda t: [(t.opt+68, "H", 10)], "Feature"),
        "image_limit": (lambda t: [(t.opt+56, "I", 0x40000000)], "ImageSize"),
        "header_size": (lambda t: [(t.opt+60, "I", 0x200)], "ImageSize"),
        "section_overflow": (lambda t: [(t.table+12, "I", 0xfffff000)], "SectionTable"),
        "raw_overflow": (lambda t: [(t.table+20, "I", 0xfffffe00)], "SectionTable"),
        "virtual_overlap": (lambda t: [(t.table+40+12, "I", 0x1000)], "SectionOverlap"),
        "raw_overlap": (lambda t: [(t.table+40+20, "I", get(t.original,t.table+20,"I"))], "SectionOverlap"),
        "rwx": (lambda t: [(t.table+36, "I", 0xe0000020)], "Permissions"),
        "entry_zero": (lambda t: [(t.opt+16, "I", 0)], "Entry"),
        "entry_data": (lambda t: [(t.opt+16, "I", 0x3000)], "Entry"),
        "import": (lambda t: [(t.dirs+8, "I", 0x3000),(t.dirs+12, "I", 20)], "Imports"),
        "delay_import": (lambda t: [(t.dirs+104, "I", 0x3000),(t.dirs+108, "I", 32)], "Imports"),
        "tls": (lambda t: [(t.dirs+72, "I", 0x3000),(t.dirs+76, "I", 40)], "Tls"),
        "load_config": (lambda t: [(t.dirs+80, "I", 0x3000),(t.dirs+84, "I", 64)], "LoadConfig"),
        "unknown_feature": (lambda t: [(t.dirs, "I", 0x3000),(t.dirs+4, "I", 8)], "Feature"),
        "half_directory": (lambda t: [(t.dirs+4, "I", 8)], "Directory"),
        "missing_exception": (lambda t: [(t.dirs+24, "I", 0),(t.dirs+28, "I", 0)], "Exception"),
        "exception_size": (lambda t: [(t.dirs+28, "I", 11)], "Exception"),
        "exception_unbacked": (lambda t: [(t.dirs+24, "I", 0x3200)], "Directory"),
        "function_end": (lambda t: [(t.exception+4, "I", 0)], "RuntimeFunction"),
        "function_noncode": (lambda t: [(t.exception, "I", 0x3000),
                                         (t.exception+4, "I", 0x3010)], "RuntimeFunction"),
        "unwind_alignment": (lambda t: [(t.exception+8, "I", 0x2001)], "Unwind"),
        "unwind_chain": (lambda t: [(t.unwind, "B", 0x21)], "Unwind"),
        "unwind_opcode": (lambda t: [(t.unwind+1, "B", 8), (t.unwind+2, "B", 1),
                                         (t.unwind+4, "B", 1), (t.unwind+5, "B", 0x0f)], "Unwind"),
        "unwind_slot_overrun": (lambda t: [(t.unwind+1, "B", 8), (t.unwind+2, "B", 1),
                                              (t.unwind+4, "B", 1), (t.unwind+5, "B", 0x01)], "Unwind"),
        "unwind_version": (lambda t: [(t.unwind, "B", 0)], "Unwind"),
        "unwind_truncated": (lambda t: [(t.exception+8, "I", 0x51fc)], "Unwind"),
        "missing_reloc": (lambda t: [(t.dirs+40, "I", 0),(t.dirs+44, "I", 0)], "RelocationsRequired"),
        "stripped": (lambda t: [(t.nt+22, "H", get(t.original,t.nt+22,"H") | 1)], "RelocationsContradict"),
        "block_small": (lambda t: [(t.reloc+4, "I", 4)], "RelocationBlock"),
        "block_odd": (lambda t: [(t.reloc+4, "I", 10)], "RelocationBlock"),
        "block_truncated": (lambda t: [(t.reloc+4, "I", 16)], "RelocationBlock"),
        "page_alignment": (lambda t: [(t.reloc, "I", 0x3001)], "RelocationBlock"),
        "unsupported_type": (lambda t: [(t.reloc+8, "H", 0x3000)], "RelocationType"),
        "target_outside": (lambda t: [(t.reloc+8, "H", 0xafff)], "RelocationTarget"),
        "target_in_relocations": (lambda t: [(t.reloc, "I", 0x5000),
                                              (t.reloc+8, "H", 0xa000)], "RelocationTarget"),
        "no_dir64": (lambda t: [(t.reloc+8, "H", 0)], "RelocationsRequired"),
    }

def make_test(change, expected):
    def test(self):
        self.assertEqual(self.inspect(self.mutated(change(self)))[0], expected)
    return test

for name, (change, expected) in negative_cases().items():
    setattr(ContractTests, "test_reject_" + name, make_test(change, expected))

if __name__ == "__main__":
    unittest.main(verbosity=2)
