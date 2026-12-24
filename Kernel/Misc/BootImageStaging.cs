using System.Runtime.InteropServices;

namespace guideXOS.Misc {
    internal static unsafe class BootImageStaging {
        internal const uint Flag = 1U << 6;
        internal const ulong Offset = 0x4200;
        internal const ushort DescriptorSize = 848;
        internal const ushort MaxSegments = 24;
        private const ulong Page = 4096;
        private const ulong LowLimit = 1UL << 47;
        private const ulong MaxMappedBytes = 2048UL * 512 * Page;
        private const uint Read = 4, Write = 2, Execute = 1;
        private const uint LoaderData = 2;
        private const ulong Nx = 1UL << 63;
        private const ulong PhysicalMask = 0x000F_FFFF_FFFF_F000UL;

        internal enum Result {
            Absent, InvalidDescriptor, OwnershipDisagrees, MappingDisagrees,
            PermissionsDisagree, MappingsMatchForStaging
        }

        [StructLayout(LayoutKind.Sequential, Pack = 8)]
        internal struct Header {
            internal uint Magic;
            internal ushort Version, Size;
            internal uint Format, Lifetime, MemoryType;
            internal ushort SegmentCount, MetadataCount;
            internal ulong PhysicalBase, AllocationPages, VirtualBase, ImageBytes,
                MappedBytes, EntryAddress, PageTableRoot;
        }

        [StructLayout(LayoutKind.Sequential, Pack = 8)]
        internal struct Segment {
            internal ulong VirtualAddress, MemoryBytes, FileBytes;
            internal uint Permissions, Reserved;
        }

        internal static Result Validate(UefiBootInfo* boot, UefiBootMemoryHandoff* handoff,
                ulong cr3, ulong cr4, ulong cr0, ulong efer, ulong mapBytes,
                out ulong reservedBytes) {
            reservedBytes = 0;
            if ((boot->Flags & Flag) == 0) return Result.Absent;

            ulong handoffBase = (ulong)handoff;
            ulong appendixBytes = Offset + DescriptorSize;
            ulong root = cr3 & PhysicalMask;
            if (!boot->HasMemoryMap || !PageRange(handoffBase, 5 * Page) ||
                    !PageRange(boot->MemoryMap, mapBytes) ||
                    sizeof(Header) != 80 || sizeof(Segment) != 32 ||
                    sizeof(UefiBootMemoryHandoff) > (int)Offset ||
                    appendixBytes > 5 * Page || (cr4 & (1UL << 12)) != 0 ||
                    !PageRange(root, Page))
                return Result.InvalidDescriptor;
            if (!CoveredByLoaderData(boot, handoffBase, 5 * Page))
                return Result.OwnershipDisagrees;

            Header* image = (Header*)(handoffBase + Offset);
            if (image->Magic != 0x4D495847 || image->Version != 1 ||
                    image->Size != DescriptorSize || image->Format != 1 ||
                    image->Lifetime != 1 || image->MemoryType != LoaderData ||
                    image->MetadataCount != 0 || image->SegmentCount == 0 ||
                    image->SegmentCount > MaxSegments || image->PageTableRoot != root ||
                    image->PhysicalBase != boot->Reserved[0] ||
                    image->VirtualBase != boot->Reserved[1] ||
                    image->ImageBytes != handoff->KernelSpanBytes ||
                    image->ImageBytes == 0 || image->ImageBytes > MaxMappedBytes ||
                    image->MappedBytes != RoundPage(image->ImageBytes) ||
                    image->AllocationPages != image->MappedBytes / Page ||
                    !PageRange(image->PhysicalBase, image->MappedBytes) ||
                    !PageRange(image->VirtualBase, image->MappedBytes) ||
                    (image->PhysicalBase != image->VirtualBase &&
                        Overlaps(image->PhysicalBase, image->MappedBytes,
                            image->VirtualBase, image->MappedBytes)))
                return Result.InvalidDescriptor;

            ulong imageEnd = image->VirtualBase + image->ImageBytes;
            ulong previousEnd = image->VirtualBase;
            bool entryFound = false;
            Segment* segments = (Segment*)(image + 1);
            if (segments[0].VirtualAddress != previousEnd) return Result.InvalidDescriptor;
            for (int i = 0; i < image->SegmentCount; ++i) {
                Segment* segment = segments + i;
                ulong start = segment->VirtualAddress;
                if ((start & (Page - 1)) != 0 || start < previousEnd || start >= imageEnd ||
                        segment->MemoryBytes == 0 || segment->MemoryBytes > imageEnd - start ||
                        segment->FileBytes > segment->MemoryBytes || segment->Reserved != 0 ||
                        (segment->Permissions != Read && segment->Permissions != (Read | Write) &&
                            segment->Permissions != (Read | Execute)))
                    return Result.InvalidDescriptor;
                previousEnd = start + segment->MemoryBytes;
                entryFound |= (segment->Permissions & Execute) != 0 &&
                    image->EntryAddress >= start && image->EntryAddress - start < segment->FileBytes;
            }
            if (!entryFound || previousEnd != imageEnd) return Result.InvalidDescriptor;

            ulong backing = image->PhysicalBase;
            ulong bytes = image->MappedBytes;
            if (!CoveredByLoaderData(boot, backing, bytes) ||
                    Overlaps(backing, bytes, handoffBase, 5 * Page) ||
                    Overlaps(backing, bytes, (ulong)boot, Page) ||
                    Overlaps(backing, bytes, boot->MemoryMap, mapBytes) ||
                    (boot->HasRamdisk && Overlaps(backing, bytes, boot->RamdiskBase, boot->RamdiskSize)) ||
                    Overlaps(backing, bytes, handoff->BootstrapStack.AllocationLow,
                        handoff->BootstrapStack.AllocationHigh - handoff->BootstrapStack.AllocationLow))
                return Result.OwnershipDisagrees;

            ulong* tables = handoff->PageTablePages;
            int tableCount = 0;
            for (; tableCount < 2048 && tables[tableCount] != 0; ++tableCount) {
                ulong table = tables[tableCount];
                if (!PageRange(table, Page) || Overlaps(backing, bytes, table, Page) ||
                        !CoveredByLoaderData(boot, table, Page))
                    return Result.OwnershipDisagrees;
            }
            if (tableCount == 0 || tables[tableCount] != 0 || tables[0] != root)
                return Result.OwnershipDisagrees;

            bool permissionsMatch = (cr0 & (1UL << 16)) != 0 && (efer & (1UL << 11)) != 0;
            ulong virtualEnd = image->VirtualBase + bytes;
            int current = 0;
            for (ulong va = image->VirtualBase; va < virtualEnd; va += Page) {
                Segment* segment = segments + current;
                uint permissions = 0;
                if (va >= segment->VirtualAddress && va - segment->VirtualAddress < segment->MemoryBytes)
                    permissions = segment->Permissions;
                if (current + 1 < image->SegmentCount &&
                        va + Page == segments[current + 1].VirtualAddress)
                    ++current;

                ulong pa = backing + (va - image->VirtualBase);
                if (!CheckMapping(root, tables, tableCount, va, pa, permissions, ref permissionsMatch) ||
                        (va != pa && !CheckMapping(root, tables, tableCount, pa, pa,
                            permissions & ~Execute, ref permissionsMatch)))
                    return Result.MappingDisagrees;
            }
            reservedBytes = bytes;
            return permissionsMatch ? Result.MappingsMatchForStaging : Result.PermissionsDisagree;
        }

        private static bool CheckMapping(ulong table, ulong* tables, int count, ulong va,
                ulong pa, uint permissions, ref bool permissionsMatch) {
            bool writable = true, user = true, nx = false;
            ulong entry = 0;
            for (int shift = 39; shift >= 12; shift -= 9) {
                int i = 0;
                while (i < count && tables[i] != table) ++i;
                if (i == count) return false;
                entry = ((ulong*)table)[(va >> shift) & 511];
                if ((entry & 1) == 0 || (shift != 12 && (entry & (1UL << 7)) != 0))
                    return false;
                writable &= (entry & 2) != 0;
                user &= (entry & 4) != 0;
                nx |= (entry & Nx) != 0;
                table = entry & PhysicalMask;
            }
            if (table != pa || user) return false;
            permissionsMatch &= writable == ((permissions & Write) != 0) &&
                nx == ((permissions & Execute) == 0);
            return true;
        }

        // A sorted EFI map is unnecessary. Each cursor must have exactly one
        // covering record; stop at the next record's start to detect overlaps.
        private static bool CoveredByLoaderData(UefiBootInfo* boot, ulong start, ulong bytes) {
            ulong end = start + bytes;
            for (ulong cursor = start; cursor < end;) {
                ulong next = end;
                bool covered = false;
                for (ulong i = 0; i < boot->MemoryMapEntryCount; ++i) {
                    byte* item = (byte*)(boot->MemoryMap + i * boot->MemoryMapDescriptorSize);
                    ulong low = *(ulong*)(item + 8);
                    ulong pages = *(ulong*)(item + 24);
                    if ((low & (Page - 1)) != 0 || pages == 0 ||
                            pages > (ulong.MaxValue - low) / Page)
                        return false;
                    ulong high = low + pages * Page;
                    if (low <= cursor && high > cursor) {
                        if (covered || *(uint*)item != LoaderData) return false;
                        covered = true;
                        if (high < next) next = high;
                    } else if (low > cursor && low < next) {
                        next = low;
                    }
                }
                if (!covered) return false;
                cursor = next;
            }
            return true;
        }

        private static ulong RoundPage(ulong size) => (size + Page - 1) & ~(Page - 1);

        private static bool PageRange(ulong start, ulong bytes) =>
            start != 0 && start < LowLimit && (start & (Page - 1)) == 0 &&
            bytes != 0 && bytes <= LowLimit - start;

        private static bool Overlaps(ulong a, ulong aBytes, ulong b, ulong bBytes) =>
            aBytes != 0 && bBytes != 0 && (a >= b ? a - b < bBytes : b - a < aBytes);
    }
}
