"""Hosted interface to pe_contract.h through the test bridge. No image is executed."""
import ctypes as c

ERRORS = ("Ok Argument Dos Nt Machine Optional Alignment ImageSize SectionTable "
          "SectionOverlap Permissions Entry Directory Imports Tls LoadConfig "
          "Feature Exception RuntimeFunction Unwind RelocationsRequired "
          "RelocationsContradict RelocationBlock RelocationType RelocationTarget "
          "Base Arithmetic Buffer Aliasing").split()

class Section(c.Structure):
    _fields_ = [("name", c.c_uint8 * 8), ("rva", c.c_uint32),
                ("virtual", c.c_uint32), ("raw", c.c_uint32),
                ("rawsize", c.c_uint32), ("flags", c.c_uint32)]

class Directory(c.Structure):
    _fields_ = [("rva", c.c_uint32), ("size", c.c_uint32)]

class Image(c.Structure):
    _fields_ = [("base", c.c_uint64), ("size", c.c_uint32),
                ("headers", c.c_uint32), ("sa", c.c_uint32), ("fa", c.c_uint32),
                ("entry", c.c_uint32), ("machine", c.c_uint16),
                ("subsystem", c.c_uint16), ("characteristics", c.c_uint16),
                ("dllchars", c.c_uint16), ("count", c.c_uint32),
                ("functions", c.c_uint32), ("blocks", c.c_uint32),
                ("dir64", c.c_uint32), ("absolute", c.c_uint32),
                ("sections", Section * 96), ("dirs", Directory * 16)]
