using System;
using System.Runtime.InteropServices;
using guideXOS.Misc;
using Result = guideXOS.Misc.BootImageStaging.Result;

internal static unsafe class Program {
    private const ulong Page = 4096, Nx = 1UL << 63, Wp = 1UL << 16, Nxe = 1UL << 11;
    private const ulong VirtualBase = 0x140001000;
    private const int Stride = 48;
    private static int _checks;

    private static int Main() {
        byte* memory = (byte*)NativeMemory.AlignedAlloc(24 * (nuint)Page, (nuint)Page);
        if (memory == null) return 1;
        try {
            Run(memory);
            Console.WriteLine($"RESULT passed={_checks} (kernel validator with hosted EFI records and page-table bytes)");
            return 0;
        } finally {
            NativeMemory.AlignedFree(memory);
        }
    }

    private static void Run(byte* memory) {
        NativeMemory.Clear(memory, 24 * (nuint)Page);
        var handoff = (UefiBootMemoryHandoff*)memory;
        var boot = (UefiBootInfo*)(memory + 5 * Page);
        byte* map = memory + 6 * Page;
        ulong backing = (ulong)(memory + 7 * Page);
        ulong root = (ulong)(memory + 11 * Page);
        var image = (BootImageStaging.Header*)(memory + BootImageStaging.Offset);
        var segments = (BootImageStaging.Segment*)(image + 1);
        boot->Flags = 1 | BootImageStaging.Flag;
        boot->Reserved[0] = backing;
        boot->Reserved[1] = VirtualBase;
        boot->MemoryMap = (ulong)map;
        boot->MemoryMapEntryCount = 4;
        boot->MemoryMapDescriptorSize = Stride;
        handoff->KernelSpanBytes = 0x300d;
        *image = new BootImageStaging.Header {
            Magic = 0x4D495847, Version = 1, Size = BootImageStaging.DescriptorSize,
            Format = 1, Lifetime = 1, MemoryType = 2, SegmentCount = 3,
            PhysicalBase = backing, AllocationPages = 4, VirtualBase = VirtualBase,
            ImageBytes = 0x300d, MappedBytes = 4 * Page, EntryAddress = VirtualBase,
            PageTableRoot = root
        };
        segments[0] = new BootImageStaging.Segment {
            VirtualAddress = VirtualBase, MemoryBytes = 0x100, FileBytes = 0x100, Permissions = 5
        };
        segments[1] = new BootImageStaging.Segment {
            VirtualAddress = VirtualBase + 2 * Page, MemoryBytes = 0x101, FileBytes = 0x101, Permissions = 4
        };
        segments[2] = new BootImageStaging.Segment {
            VirtualAddress = VirtualBase + 3 * Page, MemoryBytes = 13, FileBytes = 4, Permissions = 6
        };
        // Deliberately unsorted. The image backing crosses a descriptor boundary.
        PutMap(map, 2, root, 12);
        PutMap(map + Stride, 2, backing + Page, 3);
        PutMap(map + 2 * Stride, 2, (ulong)memory, 7);
        PutMap(map + 3 * Stride, 2, backing, 1);

        int tableCount = 1;
        handoff->PageTablePages[0] = root;
        ulong* text = Map(root, handoff->PageTablePages, ref tableCount, VirtualBase, backing, 1);
        Map(root, handoff->PageTablePages, ref tableCount, VirtualBase + Page,
            backing + Page, 1 | Nx);
        ulong* ro = Map(root, handoff->PageTablePages, ref tableCount, VirtualBase + 2 * Page,
            backing + 2 * Page, 1 | Nx);
        ulong* rw = Map(root, handoff->PageTablePages, ref tableCount, VirtualBase + 3 * Page,
            backing + 3 * Page, 3 | Nx);
        ulong* alias = Map(root, handoff->PageTablePages, ref tableCount, backing, backing, 1 | Nx);
        Map(root, handoff->PageTablePages, ref tableCount, backing + Page, backing + Page, 1 | Nx);
        Map(root, handoff->PageTablePages, ref tableCount, backing + 2 * Page, backing + 2 * Page, 1 | Nx);
        Map(root, handoff->PageTablePages, ref tableCount, backing + 3 * Page, backing + 3 * Page, 3 | Nx);

        Check("image layout", sizeof(BootImageStaging.Header) == 80 &&
            sizeof(BootImageStaging.Segment) == 32 &&
            sizeof(UefiBootInfo) == 168 &&
            Marshal.OffsetOf<BootImageStaging.Header>("PhysicalBase").ToInt32() == 24 &&
            Marshal.OffsetOf<BootImageStaging.Header>("PageTableRoot").ToInt32() == 72 &&
            Marshal.OffsetOf<UefiBootMemoryHandoff>("BootstrapStack").ToInt32() == 16400);
#if UEFI_DIAGNOSTIC_BM1
        Check("BM1 handoff size", sizeof(UefiBootMemoryHandoff) == 16688);
#else
        Check("legacy handoff size", sizeof(UefiBootMemoryHandoff) == 16488);
#endif
        Expect("split map and correct RX/R/RW pages", Result.MappingsMatchForStaging);
        boot->Flags = 1;
        Expect("legacy loader without appendix", Result.Absent);
        boot->Flags |= BootImageStaging.Flag;
        image->Magic = 0;
        Expect("missing appendix under presence flag", Result.InvalidDescriptor);
        image->Magic = 0x4D495847;
        image->Size--;
        Expect("truncated ABI", Result.InvalidDescriptor);
        image->Size++;
        image->Version++;
        Expect("unknown ABI", Result.InvalidDescriptor);
        image->Version--;
        image->Lifetime = 0;
        Expect("untransferred or retired lifetime", Result.InvalidDescriptor);
        image->Lifetime = 1;
        image->PageTableRoot += Page;
        Expect("descriptor for another CR3", Result.InvalidDescriptor);
        image->PageTableRoot = root;
        image->MappedBytes = ulong.MaxValue;
        Expect("mapped size overflow", Result.InvalidDescriptor);
        image->MappedBytes = 4 * Page;
        image->AllocationPages = ulong.MaxValue;
        Expect("allocation size overflow", Result.InvalidDescriptor);
        image->AllocationPages = 4;
        image->MetadataCount = 1;
        Expect("ELF record claims a PE metadata locator", Result.InvalidDescriptor);
        image->MetadataCount = 0;
        image->SegmentCount = 25;
        Expect("segment table exceeds appendix", Result.InvalidDescriptor);
        image->SegmentCount = 3;
        segments[0].MemoryBytes = 3 * Page;
        Expect("overlapping segment ranges", Result.InvalidDescriptor);
        segments[0].MemoryBytes = ulong.MaxValue;
        Expect("segment end overflow", Result.InvalidDescriptor);
        segments[0].MemoryBytes = 0x100;
        image->EntryAddress = segments[1].VirtualAddress;
        Expect("entry in non-executable segment", Result.InvalidDescriptor);
        image->EntryAddress = VirtualBase;
        boot->Reserved[0] += Page;
        Expect("legacy handoff base disagreement", Result.InvalidDescriptor);
        boot->Reserved[0] = backing;
        Expect("unsupported five-level paging", Result.InvalidDescriptor, cr4: 1UL << 12);
        boot->MemoryMap = ulong.MaxValue & ~(Page - 1);
        Expect("memory map buffer address overflow", Result.InvalidDescriptor);
        boot->MemoryMap = (ulong)map;

        PutMap(map + Stride, 7, backing + Page, 3);
        Expect("reclaimed image memory", Result.OwnershipDisagrees);
        PutMap(map + Stride, 2, backing + 2 * Page, 2);
        Expect("memory map hole", Result.OwnershipDisagrees);
        PutMap(map + Stride, 2, backing, 4);
        Expect("overlapping memory map entries", Result.OwnershipDisagrees);
        PutMap(map + Stride, 2, backing + Page, ulong.MaxValue);
        Expect("memory map overflow", Result.OwnershipDisagrees);
        PutMap(map + Stride, 2, backing + Page, 3);
        PutMap(map, 7, root, 12);
        Expect("reclaimed page table", Result.OwnershipDisagrees);
        PutMap(map, 2, root, 12);
        handoff->BootstrapStack.AllocationLow = backing;
        handoff->BootstrapStack.AllocationHigh = backing + Page;
        Expect("stack overlaps image backing", Result.OwnershipDisagrees);
        handoff->BootstrapStack.AllocationLow = 0;
        handoff->BootstrapStack.AllocationHigh = 0;
        boot->Flags |= 4;
        boot->RamdiskBase = backing;
        boot->RamdiskSize = Page;
        Expect("ramdisk overlaps image backing", Result.OwnershipDisagrees);
        boot->Flags &= ~4U;

        *alias = backing + Page | 1 | Nx;
        Expect("alias maps different backing", Result.MappingDisagrees);
        *alias = 0;
        Expect("missing physical alias", Result.MappingDisagrees);
        *alias = backing | 1 | Nx;
        ulong* pml4e = (ulong*)root + ((VirtualBase >> 39) & 511);
        ulong saved = *pml4e;
        *pml4e = backing | 3;
        Expect("untracked child table", Result.MappingDisagrees);
        *pml4e = saved;
        for (int shift = 39; shift > 12; shift -= 9) {
            *pml4e |= 4;
            pml4e = (ulong*)(*pml4e & 0x000F_FFFF_FFFF_F000UL) + ((VirtualBase >> (shift - 9)) & 511);
        }
        *pml4e |= 4;
        Expect("effective user image mapping", Result.MappingDisagrees);
        ((ulong*)root)[(VirtualBase >> 39) & 511] = saved;

        *text |= 2;
        Expect("writable executable text page", Result.PermissionsDisagree);
        *text = backing | 1;
        *ro &= ~Nx;
        Expect("executable read-only page", Result.PermissionsDisagree);
        *ro |= Nx;
        *rw &= ~2UL;
        Expect("read-only writable data page", Result.PermissionsDisagree);
        *rw |= 2;
        *alias &= ~Nx;
        Expect("executable identity alias", Result.PermissionsDisagree);
        *alias |= Nx;
        ((ulong*)root)[(VirtualBase >> 39) & 511] = saved | Nx;
        Expect("NX inherited from upper level", Result.PermissionsDisagree);
        ((ulong*)root)[(VirtualBase >> 39) & 511] = saved;
        Expect("NX enforcement disabled", Result.PermissionsDisagree, efer: 0);
        Expect("supervisor write protection disabled", Result.PermissionsDisagree, cr0: 0);
        Expect("original staging evidence restored", Result.MappingsMatchForStaging);

        void Expect(string name, Result expected, ulong cr4 = 0, ulong cr0 = Wp, ulong efer = Nxe) {
            Result result = BootImageStaging.Validate(boot, handoff, root, cr4, cr0, efer,
                4 * Stride, out ulong reserved);
            Check($"{name} ({result})", result == expected &&
                reserved == (expected == Result.MappingsMatchForStaging ||
                    expected == Result.PermissionsDisagree ? 4 * Page : 0));
        }
    }

    private static void PutMap(byte* item, uint type, ulong start, ulong pages) {
        *(uint*)item = type;
        *(ulong*)(item + 8) = start;
        *(ulong*)(item + 24) = pages;
    }

    private static ulong* Map(ulong root, ulong* pages, ref int count, ulong va, ulong pa, ulong flags) {
        ulong* table = (ulong*)root;
        for (int shift = 39; shift >= 21; shift -= 9) {
            ulong* entry = table + ((va >> shift) & 511);
            if (*entry == 0) {
                ulong next = root + (ulong)count * Page;
                pages[count++] = next;
                *entry = next | 3;
            }
            table = (ulong*)(*entry & 0x000F_FFFF_FFFF_F000UL);
        }
        ulong* leaf = table + ((va >> 12) & 511);
        *leaf = pa | flags;
        return leaf;
    }

    private static void Check(string name, bool ok) {
        if (!ok) throw new InvalidOperationException(name);
        ++_checks;
        Console.WriteLine($"PASS {name}");
    }
}
