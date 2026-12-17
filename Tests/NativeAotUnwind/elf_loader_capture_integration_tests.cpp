// Exercises the production LoadElf with simulated UEFI file and page services.
// These callbacks are a hosted fixture, not firmware or guest qualification.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <malloc.h>
#include <vector>
#include "../../guideXOSBootLoader/elf.h"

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
    std::printf("RESULT passed=%d failed=%d (production LoadElf with simulated firmware)\n",passed,failed);
    return failed ? 1 : 0;
}
