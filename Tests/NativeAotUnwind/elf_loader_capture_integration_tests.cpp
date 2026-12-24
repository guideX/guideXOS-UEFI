// Exercises the production LoadElf with simulated UEFI file and page services.
// These callbacks are a hosted fixture, not firmware or guest qualification.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <malloc.h>
#include <vector>
#include "../../guideXOSBootLoader/elf.h"
#include "../../guideXOSBootLoader/paging.h"

namespace image_abi = guidexos::boot_image;
namespace paging = guideXOS::paging;

EFI_SYSTEM_TABLE* gST = nullptr;
static std::vector<unsigned char> fileBytes;
static UINT64 cursor;
static unsigned calls, failAt;
static EFI_PHYSICAL_ADDRESS imageAddress;
static UINTN imagePages;
static bool imageReleased;
static EFI_ALLOCATE_TYPE imageAllocateType;
static EFI_MEMORY_TYPE imageMemoryType;
static EFI_STATUS EFIAPI allocate(EFI_ALLOCATE_TYPE t, EFI_MEMORY_TYPE m, UINTN p, EFI_PHYSICAL_ADDRESS* out) {
    ++calls;
    if (calls == failAt) return EFI_OUT_OF_RESOURCES;
    void* ptr = _aligned_malloc(p * 4096, 4096);
    if (!ptr) return EFI_OUT_OF_RESOURCES;
    *out = reinterpret_cast<EFI_PHYSICAL_ADDRESS>(ptr);
    if (calls == 2) { imageAddress = *out; imagePages = p; imageAllocateType = t; imageMemoryType = m; }
    return EFI_SUCCESS;
}
static EFI_STATUS EFIAPI release(EFI_PHYSICAL_ADDRESS p, UINTN) { if (p == imageAddress) imageReleased = true; _aligned_free(reinterpret_cast<void*>(p)); return EFI_SUCCESS; }
static EFI_STATUS EFIAPI position(EFI_FILE_PROTOCOL*, UINT64 p) { cursor = p; return EFI_SUCCESS; }
static EFI_STATUS EFIAPI read(EFI_FILE_PROTOCOL*, UINTN* count, VOID* out) {
    size_t available = cursor <= fileBytes.size() ? fileBytes.size() - static_cast<size_t>(cursor) : 0;
    if (*count > available) *count = available;
    if (*count) std::memcpy(out, fileBytes.data() + static_cast<size_t>(cursor), *count);
    cursor += *count;
    return EFI_SUCCESS;
}
static void fixture() {
    fileBytes.assign(0x110, 0);
    Elf64_Ehdr h{};
    h.e_ident[0]=0x7f; h.e_ident[1]='E'; h.e_ident[2]='L'; h.e_ident[3]='F'; h.e_ident[4]=2;
    h.e_phoff=sizeof(h); h.e_phnum=1; h.e_phentsize=sizeof(Elf64_Phdr); h.e_entry=0x100000;
    Elf64_Phdr ph{}; ph.p_type=PT_LOAD; ph.p_vaddr=0x100000; ph.p_offset=0x100; ph.p_filesz=16; ph.p_memsz=0x1800;
    std::memcpy(fileBytes.data(), &h, sizeof(h)); std::memcpy(fileBytes.data()+sizeof(h), &ph, sizeof(ph));
    for (unsigned i=0;i<16;++i) fileBytes[0x100+i]=static_cast<unsigned char>(i+1);
    calls=failAt=0; cursor=0; imageAddress=0; imagePages=0; imageReleased=false;
}

static void stagingFixture(UINT64 dataVa = 0x102000, UINT32 dataPermissions = 6) {
    fixture();
    Elf64_Ehdr h;
    std::memcpy(&h, fileBytes.data(), sizeof(h));
    h.e_ident[5] = h.e_ident[6] = 1;
    h.e_type = 2;
    h.e_machine = 0x3E;
    h.e_version = 1;
    h.e_ehsize = sizeof(h);
    h.e_phnum = 2;
    std::memcpy(fileBytes.data(), &h, sizeof(h));
    Elf64_Phdr code{PT_LOAD, 5, 0x100, 0x100000, 0, 16, 0x1800, 4096};
    Elf64_Phdr data{PT_LOAD, dataPermissions, 0, dataVa, 0, 0, 13, 4096};
    std::memcpy(fileBytes.data() + sizeof(h), &code, sizeof(code));
    std::memcpy(fileBytes.data() + sizeof(h) + sizeof(code), &data, sizeof(data));
}

static UINT64 leaf(UINT64 table, UINT64 va) {
    for (int shift = 39; shift >= 12; shift -= 9) {
        const UINT64 entry = reinterpret_cast<const UINT64*>(table)[(va >> shift) & 511];
        if (!(entry & 1)) return 0;
        if (shift == 12) return entry;
        table = entry & 0x000FFFFFFFFFF000ull;
    }
    return 0;
}

int main() {
    EFI_BOOT_SERVICES services{}; services.AllocatePages=allocate; services.FreePages=release;
    EFI_SYSTEM_TABLE system{}; system.BootServices=&services;
    EFI_FILE_PROTOCOL file{}; file.Read=read; file.SetPosition=position;
    UINT64 base=0, entry=0, size=0, va=0;
    guidexos::loader_capture::Allocation allocation{};
    int passed=0, failed=0;
    auto check=[&](const char* name, bool ok) { if(ok) ++passed; else { ++failed; std::printf("FAIL %s\n", name); } };
    fixture();
    EFI_STATUS status=LoadElf(&system,&file,&base,&entry,&size,&va,&allocation);
    check("production loader succeeds", status==EFI_SUCCESS);
    check("two firmware allocations", calls==2);
    check("firmware allocation arguments", imageAllocateType==AllocateAnyPages && imageMemoryType==EfiLoaderData && imagePages==2);
    check("record from returned allocation", allocation.Base==imageAddress && allocation.Pages==imagePages && allocation.MemoryType==imageMemoryType && allocation.Purpose==guidexos::loader_capture::KernelElfBacking);
    check("image bounds", base==imageAddress && size==0x1800 && va==0x100000 && allocation.ImageBytes==size && allocation.ImageVirtualBase==va && entry==0);
    if (status==EFI_SUCCESS) {
        const unsigned char* data=reinterpret_cast<const unsigned char*>(base);
        check("file-backed bytes", data[0]==1 && data[15]==16);
        check("zero-filled bytes", data[16]==0 && data[0x17ff]==0);
        release(base, imagePages);
    }
    fixture(); fileBytes[0]=0; allocation.Base=0x1234;
    check("reject invalid magic and clear stale record", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==0 && allocation.Base==0);
    fixture(); fileBytes.resize(sizeof(Elf64_Ehdr)+3); allocation={};
    check("reject truncated program headers", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==1 && allocation.Base==0);
    fixture(); fileBytes.resize(0x105); allocation={};
    check("truncated segment releases image", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==2 && imageReleased && allocation.Base==0);
    fixture(); failAt=2; allocation={};
    check("failed image allocation not published", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==2 && allocation.Base==0);
    fixture();
    { Elf64_Ehdr h; std::memcpy(&h,fileBytes.data(),sizeof(h)); h.e_phentsize=1; std::memcpy(fileBytes.data(),&h,sizeof(h)); }
    check("reject undersized header stride", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==0);
    fixture();
    { Elf64_Phdr ph; std::memcpy(&ph,fileBytes.data()+sizeof(Elf64_Ehdr),sizeof(ph)); ph.p_filesz=ph.p_memsz+1; std::memcpy(fileBytes.data()+sizeof(Elf64_Ehdr),&ph,sizeof(ph)); }
    check("reject file exceeding memory", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==1);
    fixture();
    { Elf64_Phdr ph; std::memcpy(&ph,fileBytes.data()+sizeof(Elf64_Ehdr),sizeof(ph)); ph.p_vaddr=UINT64_MAX-1; std::memcpy(fileBytes.data()+sizeof(Elf64_Ehdr),&ph,sizeof(ph)); }
    check("reject segment address overflow", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==1);
    fixture();
    { Elf64_Phdr ph; std::memcpy(&ph,fileBytes.data()+sizeof(Elf64_Ehdr),sizeof(ph)); ph.p_offset=UINT64_MAX-1; std::memcpy(fileBytes.data()+sizeof(Elf64_Ehdr),&ph,sizeof(ph)); }
    check("reject file offset overflow", EFI_ERROR(LoadElf(&system,&file,&base,&entry,&size,&va,&allocation)) && calls==1);

    image_abi::Descriptor image{};
    stagingFixture();
    status = LoadElf(&system, &file, &base, &entry, &size, &va, &allocation, &image);
    check("staging ELF load", status == EFI_SUCCESS && image.Magic == image_abi::Magic &&
        image.Version == 1 && image.Size == 848);
    check("descriptor derives actual allocation and mapped span",
        image.PhysicalBase == imageAddress && image.AllocationPages == imagePages &&
        image.MemoryType == imageMemoryType && image.MappedBytes == 0x3000 &&
        image.ImageBytes == 0x200d && image.VirtualBase == 0x100000);
    check("segment addresses, byte ranges and ELF permission flags",
        image.SegmentCount == 2 && image.Segments[0].Permissions == 5 &&
        image.Segments[0].FileBytes == 16 && image.Segments[0].MemoryBytes == 0x1800 &&
        image.Segments[1].VirtualAddress == 0x102000 && image.Segments[1].Permissions == 6 &&
        image.Segments[1].FileBytes == 0 && image.Segments[1].MemoryBytes == 13);
    check("no PE metadata, root or lifetime claimed at load", image.MetadataCount == 0 &&
        image.EntryAddress == va + entry && image.PageTableRoot == 0 && image.Lifetime == 0);
    if (status == EFI_SUCCESS) {
        check("page-rounded tail zeroed", reinterpret_cast<const UINT8*>(base)[0x2fff] == 0);
        auto* handoff = static_cast<paging::BootMemoryHandoff*>(_aligned_malloc(5 * 4096, 4096));
        paging::PageTables tables{};
        const UINTN bytes = static_cast<UINTN>(image.ImageBytes);
        const EFI_PHYSICAL_ADDRESS physical = base;
        bool mapped = handoff &&
            paging::InitializeBootMemoryHandoff(handoff, 5 * 4096) == EFI_SUCCESS &&
            paging::BuildIdentityPageTables(&system, &physical, &physical + 1, &bytes, &tables) == EFI_SUCCESS &&
            paging::MapRange(&system, tables.Pml4Phys, va, physical, bytes) == EFI_SUCCESS &&
            paging::IdentityMapPageTablePages(&system, tables.Pml4Phys) == EFI_SUCCESS;
        check("production paging constructs both aliases", mapped);
        if (mapped) {
            const UINT64 rwx = 3;
            check("code and data are supervisor RWX at both aliases in production paging",
                leaf(tables.Pml4Phys, va) == (physical | rwx) &&
                leaf(tables.Pml4Phys, physical) == (physical | rwx) &&
                leaf(tables.Pml4Phys, va + 0x2000) == ((physical + 0x2000) | rwx) &&
                leaf(tables.Pml4Phys, physical + 0x2000) == ((physical + 0x2000) | rwx));
        }
        if (handoff) {
            for (auto page : handoff->PageTablePages) {
                if (!page) break;
                release(page, 1);
            }
            _aligned_free(handoff);
        }
        release(base, imagePages);
    }
    stagingFixture(0x101000);
    status = LoadElf(&system, &file, &base, &entry, &size, &va, &allocation, &image);
    check("overlap excludes staging", status == EFI_SUCCESS && image.Magic == 0);
    if (status == EFI_SUCCESS) release(base, imagePages);
    stagingFixture(0x102000, 7);
    status = LoadElf(&system, &file, &base, &entry, &size, &va, &allocation, &image);
    check("writable executable segment excludes staging", status == EFI_SUCCESS && image.Magic == 0);
    if (status == EFI_SUCCESS) release(base, imagePages);
    stagingFixture();
    fileBytes.resize(0x104);
    image.Magic = image_abi::Magic;
    check("failed segment copy clears staged record and frees backing",
        EFI_ERROR(LoadElf(&system, &file, &base, &entry, &size, &va, &allocation, &image)) &&
        imageReleased && image.Magic == 0);
    std::printf("RESULT passed=%d failed=%d (production LoadElf with simulated firmware)\n",passed,failed);
    return failed ? 1 : 0;
}
