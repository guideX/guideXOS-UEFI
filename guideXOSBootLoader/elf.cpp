#include <Uefi.h>
#include <Library/UefiLib.h>
#include "elf.h"
#include "uefi_shim.h"

EFI_STATUS LoadElf(
    EFI_SYSTEM_TABLE* SystemTable,
    EFI_FILE_PROTOCOL* KernelFile,
    UINT64* kernelBase,
    UINT64* kernelEntryOffset,
    UINT64* outKernelTotalSizeBytes,
    UINT64* outMinLoadVaddr,
    guidexos::loader_capture::Allocation* outAllocation,
    guidexos::boot_image::Descriptor* outImage
)
{
    EFI_STATUS status;
    // Never leave a stale diagnostic allocation on any failed load.
    if (outAllocation) *outAllocation = {};
    if (outImage) *outImage = {};
    guidexos::boot_image::Descriptor image{};
    bool stageImage = false;

    // --- 1. Read ELF header ---
    Elf64_Ehdr ehdr;
    UINTN readSize = sizeof(ehdr);

    status = KernelFile->SetPosition(KernelFile, 0);
    if (EFI_ERROR(status)) {
        Print((CONST CHAR16*)L"ELF: Failed to seek to start: %r\n", status);
        return status;
    }

    status = KernelFile->Read(KernelFile, &readSize, &ehdr);
    if (EFI_ERROR(status) || readSize != sizeof(ehdr)) {
        Print((CONST CHAR16*)L"ELF: Failed to read ELF header\n");
        return EFI_LOAD_ERROR;
    }

    // Basic ELF sanity checks (64-bit, etc.)
    if (ehdr.e_ident[0] != 0x7F ||
        ehdr.e_ident[1] != 'E'  ||
        ehdr.e_ident[2] != 'L'  ||
        ehdr.e_ident[3] != 'F') {
        Print((CONST CHAR16*)L"ELF: Not an ELF file\n");
        return EFI_LOAD_ERROR;
    }

    if (ehdr.e_ident[4] != 2) { // EI_CLASS == ELFCLASS64
        Print((CONST CHAR16*)L"ELF: Not ELF64\n");
        return EFI_LOAD_ERROR;
    }

    if (ehdr.e_phoff == 0 || ehdr.e_phnum == 0 ||
        ehdr.e_phentsize < sizeof(Elf64_Phdr)) {
        Print((CONST CHAR16*)L"ELF: No program headers\n");
        return EFI_LOAD_ERROR;
    }
    stageImage = outImage && ehdr.e_ident[5] == 1 && ehdr.e_ident[6] == 1 &&
        ehdr.e_type == 2 && ehdr.e_machine == 0x3E && ehdr.e_version == 1 &&
        ehdr.e_ehsize == sizeof(Elf64_Ehdr) && ehdr.e_phentsize == sizeof(Elf64_Phdr);

    // --- 2. Read program headers ---
    UINTN phTableSize = (UINTN)ehdr.e_phnum * ehdr.e_phentsize;
    Elf64_Phdr* phdrs = (Elf64_Phdr*)LocalAllocatePool(SystemTable, phTableSize);
    if (!phdrs) {
        Print((CONST CHAR16*)L"ELF: Failed to allocate program header table\n");
        return EFI_OUT_OF_RESOURCES;
    }

    status = KernelFile->SetPosition(KernelFile, ehdr.e_phoff);
    if (EFI_ERROR(status)) {
        Print((CONST CHAR16*)L"ELF: Failed to seek to program headers: %r\n", status);
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return status;
    }

    readSize = phTableSize;
    status = KernelFile->Read(KernelFile, &readSize, phdrs);
    if (EFI_ERROR(status) || readSize != phTableSize) {
        Print((CONST CHAR16*)L"ELF: Failed to read program header\n");
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return EFI_LOAD_ERROR;
    }

    // --- 3. Find min/max vaddr to determine total image span ---
    UINT64 minLoadVaddr = (UINT64)-1;
    UINT64 maxLoadVaddr = 0;

    for (UINT16 i = 0; i < ehdr.e_phnum; ++i) {
        Elf64_Phdr* ph = (Elf64_Phdr*)((UINT8*)phdrs + i * ehdr.e_phentsize);

        if (ph->p_type != PT_LOAD) continue;
        // Reject arithmetic and file/memory contradictions before allocating or
        // copying. This does not qualify the rest of the ELF parser.
        if (ph->p_filesz > ph->p_memsz ||
            ph->p_vaddr > UINT64_MAX - ph->p_memsz ||
            ph->p_offset > UINT64_MAX - ph->p_filesz) {
            LocalFreePool(SystemTable, phdrs, phTableSize);
            return EFI_LOAD_ERROR;
        }
        if (ph->p_memsz == 0) continue;
        if (stageImage)
            stageImage = guidexos::boot_image::AppendSegment(
                image, ph->p_vaddr, ph->p_memsz, ph->p_filesz, ph->p_flags);

        if (ph->p_vaddr < minLoadVaddr) {
            minLoadVaddr = ph->p_vaddr;
        }

        UINT64 segEnd = ph->p_vaddr + ph->p_memsz;
        if (segEnd > maxLoadVaddr) {
            maxLoadVaddr = segEnd;
        }
    }

    if (minLoadVaddr == (UINT64)-1 || maxLoadVaddr == 0) {
        Print((CONST CHAR16*)L"ELF: No usable PT_LOAD segments\n");
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return EFI_LOAD_ERROR;
    }

    UINT64 totalSize = maxLoadVaddr - minLoadVaddr;

    Print((CONST CHAR16*)L"ELF: vaddr range 0x%lx - 0x%lx (size 0x%lx)\n", 
          minLoadVaddr, maxLoadVaddr, totalSize);

    // --- 4. Allocate contiguous physical memory ---
    uint64_t pageCount = 0;
    if (!guidexos::loader_capture::PagesForBytes(totalSize, &pageCount) ||
        pageCount > (UINTN)-1) {
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return EFI_LOAD_ERROR;
    }
    UINTN numPages = (UINTN)pageCount;
    EFI_PHYSICAL_ADDRESS physBase = 0;

    status = SystemTable->BootServices->AllocatePages(
        AllocateAnyPages,
        EfiLoaderData,
        numPages,
        &physBase
    );
    if (EFI_ERROR(status)) {
        Print((CONST CHAR16*)L"ELF: AllocatePages failed: %r\n", status);
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return status;
    }

    // Capture only the values of the allocation that actually just succeeded.
    // This local record does not assert that the ELF is a NativeAOT PE.
    static_assert(EFI_PAGE_SIZE == guidexos::loader_capture::PageSize, "page size mismatch");
    static_assert(EfiLoaderData == guidexos::loader_capture::LoaderData, "memory type mismatch");
    guidexos::loader_capture::Allocation allocation{};
    if (!guidexos::loader_capture::RecordKernelElfAllocation(&allocation,
            physBase, numPages, minLoadVaddr, totalSize, EfiLoaderData)) {
        SystemTable->BootServices->FreePages(physBase, numPages);
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return EFI_LOAD_ERROR;
    }
    UINT8* basePtr = (UINT8*)(UINTN)physBase;

    // Zero the entire region first (handles gaps and BSS)
    SetMem(basePtr, numPages * EFI_PAGE_SIZE, 0);

    Print((CONST CHAR16*)L"ELF: Allocated %u pages at 0x%lx\n", (UINT32)numPages, physBase);

    // --- 5. Load each PT_LOAD segment at its relative offset ---
    for (UINT16 i = 0; i < ehdr.e_phnum; ++i) {
        Elf64_Phdr* ph = (Elf64_Phdr*)((UINT8*)phdrs + i * ehdr.e_phentsize);

        if (ph->p_type != PT_LOAD || ph->p_memsz == 0) {
            continue;
        }

        UINT64 relativeOffset = ph->p_vaddr - minLoadVaddr;
        UINT8* segDest = basePtr + relativeOffset;

        Print((CONST CHAR16*)L"ELF: Loading seg %u: vaddr=0x%lx -> phys=0x%lx (filesz=0x%lx)\n",
              (UINT32)i, ph->p_vaddr, (UINT64)(UINTN)segDest, ph->p_filesz);

        if (ph->p_filesz > 0) {
            status = KernelFile->SetPosition(KernelFile, ph->p_offset);
            if (EFI_ERROR(status)) {
                Print((CONST CHAR16*)L"ELF: Failed to seek to segment %u: %r\n", i, status);
                SystemTable->BootServices->FreePages(physBase, numPages);
                LocalFreePool(SystemTable, phdrs, phTableSize);
                return status;
            }

            UINTN segRead = (UINTN)ph->p_filesz;
            status = KernelFile->Read(KernelFile, &segRead, segDest);
            if (EFI_ERROR(status) || segRead != ph->p_filesz) {
                Print((CONST CHAR16*)L"ELF: Failed to read segment %u\n", i);
                SystemTable->BootServices->FreePages(physBase, numPages);
                LocalFreePool(SystemTable, phdrs, phTableSize);
                return EFI_LOAD_ERROR;
            }
        }
    }

    // --- 6. Compute entry offset ---
    UINT64 entryOffset = ehdr.e_entry - minLoadVaddr;

    // Validate entry point
    bool entryValid = false;
    bool stagedEntry = false;
    for (UINT16 i = 0; i < ehdr.e_phnum; ++i) {
        Elf64_Phdr* ph = (Elf64_Phdr*)((UINT8*)phdrs + i * ehdr.e_phentsize);
        if (ph->p_type != PT_LOAD || ph->p_memsz == 0) continue;
        if (ehdr.e_entry >= ph->p_vaddr && ehdr.e_entry < ph->p_vaddr + ph->p_memsz) {
            entryValid = true;
            stagedEntry = (ph->p_flags & guidexos::boot_image::Execute) &&
                ehdr.e_entry - ph->p_vaddr < ph->p_filesz;
            Print((CONST CHAR16*)L"ELF: Entry point in segment %u (vaddr 0x%lx)\n", (UINT32)i, ph->p_vaddr);
            break;
        }
    }
    if (!entryValid) {
        Print((CONST CHAR16*)L"ELF: WARNING - Entry point 0x%lx not in any PT_LOAD segment!\n", ehdr.e_entry);
    }

    if (entryOffset >= totalSize) {
        Print((CONST CHAR16*)L"ELF: ERROR - Entry offset 0x%lx exceeds total size 0x%lx\n",
              entryOffset, totalSize);
        SystemTable->BootServices->FreePages(physBase, numPages);
        LocalFreePool(SystemTable, phdrs, phTableSize);
        return EFI_LOAD_ERROR;
    }

    Print((CONST CHAR16*)L"ELF: Entry vaddr=0x%lx, offset=0x%lx, physEntry=0x%lx\n",
          ehdr.e_entry, entryOffset, physBase + entryOffset);

    *kernelBase        = (UINT64)physBase;
    *kernelEntryOffset = entryOffset;
    if (outKernelTotalSizeBytes) {
        *outKernelTotalSizeBytes = totalSize;
    }
    if (outMinLoadVaddr) {
        *outMinLoadVaddr = minLoadVaddr;
    }

    if (outAllocation) *outAllocation = allocation;
    const UINT64 mappedBytes = numPages * EFI_PAGE_SIZE;
    if (stageImage && stagedEntry && minLoadVaddr && mappedBytes <=
            guidexos::boot_image::MaxMappedBytes &&
        physBase < guidexos::boot_image::LowCanonicalLimit &&
        mappedBytes <= guidexos::boot_image::LowCanonicalLimit - physBase) {
        image.Magic = guidexos::boot_image::Magic;
        image.Version = 1;
        image.Size = sizeof(image);
        image.Format = guidexos::boot_image::Elf64;
        image.MemoryType = allocation.MemoryType;
        image.PhysicalBase = allocation.Base;
        image.AllocationPages = allocation.Pages;
        image.VirtualBase = allocation.ImageVirtualBase;
        image.ImageBytes = allocation.ImageBytes;
        image.MappedBytes = mappedBytes;
        image.EntryAddress = ehdr.e_entry;
        *outImage = image;
    }
    LocalFreePool(SystemTable, phdrs, phTableSize);
    return EFI_SUCCESS;
}

