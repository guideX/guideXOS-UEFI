"""Static registration preflight tests using a mutated native PE fixture."""
import ctypes as c
import os
import struct
import unittest
from pathlib import Path

class Range(c.Structure):
    _fields_ = [("rva", c.c_uint32), ("size", c.c_uint32)]
class Descriptor(c.Structure):
    _fields_ = [("version", c.c_uint32), ("managed", Range), ("unbox", Range),
                ("table", c.c_uint32), ("count", c.c_uint32)]
class Plan(c.Structure):
    _fields_ = [("base", c.c_uint64), ("size", c.c_uint32), ("exception", c.c_uint32),
                ("functions", c.c_uint32), ("managed", Range), ("unbox", Range),
                ("table", c.c_uint32), ("count", c.c_uint32),
                ("managed_functions", c.c_uint32), ("unbox_functions", c.c_uint32)]
def get(b, p, fmt):
    return struct.unpack_from("<" + fmt, b, p)[0]
def put(b, p, fmt, v):
    struct.pack_into("<" + fmt, b, p, v)

class RegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dll = c.CDLL(os.environ["REGISTRATION_DLL"])
        cls.dll.registration_prepare.argtypes = [c.c_void_p, c.c_size_t, c.c_uint,
            c.POINTER(Descriptor), c.POINTER(Plan)]
        cls.original = Path(os.environ["PE_CONTRACT_FIXTURE"]).read_bytes()
    def setUp(self):
        self.b = bytearray(self.original)
        nt = get(self.b, 0x3c, "I")
        opt = nt + 24
        self.base = get(self.b, opt+24, "Q")
        table = opt + get(self.b, nt+20, "H")
        self.dirs = opt+112
        self.sections = []
        for j in range(get(self.b, nt+6, "H")):
            p = table+j*40
            self.sections.append((get(self.b,p+12,"I"), get(self.b,p+16,"I"), get(self.b,p+20,"I")))
        self.table = 0x2120
        self.slots = self.offset(self.table)
        exception = self.offset(get(self.b,self.dirs+24,"I"))
        begin, end = get(self.b,exception,"I"), get(self.b,exception+4,"I")
        self.desc = Descriptor(1, Range(begin, end-begin), Range(0x1000, 16), self.table, 14)
        self.required = [0,1,3,5,6,7,8,9]
        for j in range(14):
            put(self.b, self.slots+j*8, "Q", self.base+0x1030 if j in self.required else 0)
        # Replace the native relocation block with one for callback slots and
        # retain the fixture's original data-pointer relocation.
        rr = get(self.b,self.dirs+40,"I")
        rp = self.offset(rr)
        put(self.b,rp,"I",0x2000)
        put(self.b,rp+4,"I",24)
        for k,j in enumerate(self.required):
            put(self.b,rp+8+k*2,"H",0xa000 | ((self.table+j*8)&4095))
        put(self.b,rp+24,"I",0x3000)
        put(self.b,rp+28,"I",12)
        put(self.b,rp+32,"H",0xa000)
        put(self.b,rp+34,"H",0)
        put(self.b,self.dirs+44,"I",36)
    def offset(self, rva):
        for start,size,raw in self.sections:
            if start <= rva < start+size:
                return raw+rva-start
        raise ValueError(rva)
    def run_prepare(self, policy=1):
        plan = Plan()
        c.memset(c.byref(plan), 0x5a, c.sizeof(plan))
        before = bytes(plan)
        data = bytes(self.b)
        status = self.dll.registration_prepare(data,len(data),policy,c.byref(self.desc),c.byref(plan))
        if status:
            self.assertEqual(bytes(plan),before)
        return status, plan
    def test_valid_relocatable(self):
        status,p = self.run_prepare()
        self.assertEqual(status,0)
        self.assertEqual((p.base,p.table,p.count),(self.base,self.table,14))
        self.assertGreater(p.functions,0)
        self.assertEqual(p.managed_functions,1)
    def test_fixed(self):
        nt=get(self.b,0x3c,"I")
        put(self.b,nt+22,"H",get(self.b,nt+22,"H")|1)
        put(self.b,nt+24+70,"H",get(self.b,nt+24+70,"H") & ~0x40)
        put(self.b,self.dirs+40,"I",0)
        put(self.b,self.dirs+44,"I",0)
        self.assertEqual(self.run_prepare(0)[0],0)
    def test_version_and_count(self):
        self.desc.version=2
        self.assertEqual(self.run_prepare()[0],2)
        self.desc.version=1
        self.desc.count=13
        self.assertEqual(self.run_prepare()[0],2)
    def test_invalid_ranges(self):
        self.desc.managed=Range(0xfffffff0,64)
        self.assertEqual(self.run_prepare()[0],3)
        self.desc.managed=Range(0x1000,16)
        self.assertEqual(self.run_prepare()[0],4)
    def test_partial_function_range(self):
        self.desc.managed.size -= 1
        self.assertEqual(self.run_prepare()[0],9)
    def test_no_managed_function(self):
        self.desc.managed=Range(0x1010,8)
        self.assertEqual(self.run_prepare()[0],9)
    def test_table_bounds(self):
        self.desc.table=0xfffffff8
        self.assertEqual(self.run_prepare()[0],5)
        self.desc.table=0x3000
        self.assertEqual(self.run_prepare()[0],5)
    def test_required_null(self):
        put(self.b,self.slots,"Q",0)
        self.assertEqual(self.run_prepare()[0],7)
    def test_reserved_slot(self):
        put(self.b,self.slots+16,"Q",self.base+0x1030)
        self.assertEqual(self.run_prepare()[0],6)
    def test_target_outside_code(self):
        put(self.b,self.slots,"Q",self.base+0x3000)
        self.assertEqual(self.run_prepare()[0],7)
    def test_missing_fixup(self):
        rp=self.offset(get(self.b,self.dirs+40,"I"))
        put(self.b,rp+8,"H",0)
        self.assertEqual(self.run_prepare()[0],8)
    def test_reserved_fixup(self):
        rp=self.offset(get(self.b,self.dirs+40,"I"))
        put(self.b,rp+8,"H",0xa000|((self.table+16)&4095))
        # Keep relocation targets ordered so the PE validator accepts the block.
        put(self.b,rp+10,"H",0)
        self.assertEqual(self.run_prepare()[0],8)
    def test_truncated(self):
        del self.b[100:]
        self.assertEqual(self.run_prepare()[0],1)

if __name__ == "__main__":
    unittest.main()
