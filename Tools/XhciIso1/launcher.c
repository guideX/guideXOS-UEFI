/*
 * ISO1 removable-media launcher.
 *
 * The build embeds the verified diagnostic image in this EFI application.
 * The launcher loads that image from memory, starts it, and waits for a key
 * after the diagnostic returns so its console results remain available for
 * a photograph. It does not enumerate or open any storage device.
 */

#include <stddef.h>
#include <stdint.h>

typedef uint64_t EFI_STATUS;
typedef uint64_t UINTN;
typedef uint64_t UINT64;
typedef uint32_t UINT32;
typedef uint16_t UINT16;
typedef uint8_t UINT8;
typedef uint8_t BOOLEAN;
typedef void *EFI_HANDLE;
typedef void *EFI_EVENT;
typedef UINT16 CHAR16;

#define EFI_SUCCESS 0ULL
#define EFI_ERROR_BIT (1ULL << 63)
#define EFI_INVALID_PARAMETER (EFI_ERROR_BIT | 2ULL)
#define EFI_ERROR(status) (((EFI_STATUS)(status) & EFI_ERROR_BIT) != 0)

typedef struct {
    UINT32 Data1;
    UINT16 Data2;
    UINT16 Data3;
    UINT8 Data4[8];
} EFI_GUID;

typedef struct {
    UINT64 Signature;
    UINT32 Revision;
    UINT32 HeaderSize;
    UINT32 CRC32;
    UINT32 Reserved;
} EFI_TABLE_HEADER;

typedef struct _EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL;
typedef EFI_STATUS (*EFI_OUTPUT_STRING)(
    EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *This, CHAR16 *String);

struct _EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL {
    void *Reset;
    EFI_OUTPUT_STRING OutputString;
};

typedef struct {
    UINT16 ScanCode;
    UINT16 UnicodeChar;
} EFI_INPUT_KEY;

typedef struct _EFI_SIMPLE_TEXT_INPUT_PROTOCOL EFI_SIMPLE_TEXT_INPUT_PROTOCOL;
typedef EFI_STATUS (*EFI_READ_KEY_STROKE)(
    EFI_SIMPLE_TEXT_INPUT_PROTOCOL *This, EFI_INPUT_KEY *Key);

struct _EFI_SIMPLE_TEXT_INPUT_PROTOCOL {
    void *Reset;
    EFI_READ_KEY_STROKE ReadKeyStroke;
    EFI_EVENT WaitForKey;
};

typedef EFI_STATUS (*EFI_LOAD_IMAGE)(
    BOOLEAN BootPolicy,
    EFI_HANDLE ParentImageHandle,
    void *DevicePath,
    void *SourceBuffer,
    UINTN SourceSize,
    EFI_HANDLE *ImageHandle);
typedef EFI_STATUS (*EFI_START_IMAGE)(
    EFI_HANDLE ImageHandle, UINTN *ExitDataSize, CHAR16 **ExitData);
typedef EFI_STATUS (*EFI_WAIT_FOR_EVENT)(
    UINTN NumberOfEvents, EFI_EVENT *Event, UINTN *Index);
typedef EFI_STATUS (*EFI_STALL)(UINTN Microseconds);
typedef EFI_STATUS (*EFI_FREE_POOL)(void *Buffer);

typedef struct {
    EFI_TABLE_HEADER Hdr;
    void *RaiseTPL;
    void *RestoreTPL;
    void *AllocatePages;
    void *FreePages;
    void *GetMemoryMap;
    void *AllocatePool;
    EFI_FREE_POOL FreePool;
    void *CreateEvent;
    void *SetTimer;
    EFI_WAIT_FOR_EVENT WaitForEvent;
    void *SignalEvent;
    void *CloseEvent;
    void *CheckEvent;
    void *InstallProtocolInterface;
    void *ReinstallProtocolInterface;
    void *UninstallProtocolInterface;
    void *HandleProtocol;
    void *Reserved;
    void *RegisterProtocolNotify;
    void *LocateHandle;
    void *LocateDevicePath;
    void *InstallConfigurationTable;
    EFI_LOAD_IMAGE LoadImage;
    EFI_START_IMAGE StartImage;
    void *Exit;
    void *UnloadImage;
    void *ExitBootServices;
    void *GetNextMonotonicCount;
    EFI_STALL Stall;
} EFI_BOOT_SERVICES;

typedef struct {
    EFI_TABLE_HEADER Hdr;
    CHAR16 *FirmwareVendor;
    UINT32 FirmwareRevision;
    EFI_HANDLE ConsoleInHandle;
    EFI_SIMPLE_TEXT_INPUT_PROTOCOL *ConIn;
    EFI_HANDLE ConsoleOutHandle;
    EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *ConOut;
    EFI_HANDLE StandardErrorHandle;
    EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *StdErr;
    void *RuntimeServices;
    EFI_BOOT_SERVICES *BootServices;
    UINTN NumberOfTableEntries;
    void *ConfigurationTable;
} EFI_SYSTEM_TABLE;

extern const UINT8 gEmbeddedProbe[];
extern const UINTN gEmbeddedProbeSize;

_Static_assert(sizeof(void *) == 8, "ISO1 launcher requires x86-64");
_Static_assert(offsetof(EFI_BOOT_SERVICES, WaitForEvent) == 0x60,
               "UEFI Boot Services WaitForEvent offset mismatch");
_Static_assert(offsetof(EFI_BOOT_SERVICES, LoadImage) == 0xC8,
               "UEFI Boot Services LoadImage offset mismatch");
_Static_assert(offsetof(EFI_BOOT_SERVICES, StartImage) == 0xD0,
               "UEFI Boot Services StartImage offset mismatch");
_Static_assert(offsetof(EFI_SYSTEM_TABLE, ConIn) == 0x30,
               "UEFI System Table ConIn offset mismatch");
_Static_assert(offsetof(EFI_SYSTEM_TABLE, ConOut) == 0x40,
               "UEFI System Table ConOut offset mismatch");
_Static_assert(offsetof(EFI_SYSTEM_TABLE, BootServices) == 0x60,
               "UEFI System Table BootServices offset mismatch");

static void output(EFI_SYSTEM_TABLE *SystemTable, const CHAR16 *Text) {
    if (SystemTable != NULL && SystemTable->ConOut != NULL &&
        SystemTable->ConOut->OutputString != NULL)
        (void)SystemTable->ConOut->OutputString(
            SystemTable->ConOut, (CHAR16 *)Text);
}

static void output_status(EFI_SYSTEM_TABLE *SystemTable, EFI_STATUS Status) {
    static const CHAR16 Hex[] = L"0123456789ABCDEF";
    CHAR16 Text[] = L"EFI_STATUS=0x0000000000000000\r\n";
    UINTN Index;
    for (Index = 0; Index < 16; ++Index) {
        UINTN Shift = (15 - Index) * 4;
        Text[13 + Index] = Hex[(Status >> Shift) & 0xFULL];
    }
    output(SystemTable, Text);
}

static void retain_console(EFI_SYSTEM_TABLE *SystemTable) {
    EFI_BOOT_SERVICES *BootServices = SystemTable->BootServices;
    EFI_SIMPLE_TEXT_INPUT_PROTOCOL *ConIn = SystemTable->ConIn;
    EFI_INPUT_KEY Key;
    UINTN Index = 0;

    output(SystemTable,
        L"\r\nISO1 launcher: diagnostic output is retained.\r\n"
        L"Press any key to return to UEFI firmware.\r\n");

    if (ConIn != NULL && ConIn->ReadKeyStroke != NULL) {
        while (ConIn->ReadKeyStroke(ConIn, &Key) == EFI_SUCCESS) { }
    }
    if (ConIn != NULL && ConIn->WaitForKey != NULL &&
        BootServices->WaitForEvent != NULL) {
        EFI_EVENT Event = ConIn->WaitForKey;
        while (BootServices->WaitForEvent(1, &Event, &Index) != EFI_SUCCESS) { }
        if (ConIn->ReadKeyStroke != NULL)
            (void)ConIn->ReadKeyStroke(ConIn, &Key);
        return;
    }

    if (BootServices->Stall != NULL) {
        for (;;) (void)BootServices->Stall(1000000);
    }
    for (;;) { }
}

EFI_STATUS efi_main(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable) {
    EFI_BOOT_SERVICES *BootServices;
    EFI_HANDLE ProbeImage = NULL;
    EFI_STATUS Status;
    UINTN ExitDataSize = 0;
    CHAR16 *ExitData = NULL;

    if (SystemTable == NULL || SystemTable->BootServices == NULL ||
        SystemTable->ConOut == NULL)
        return EFI_INVALID_PARAMETER;
    BootServices = SystemTable->BootServices;

    if (BootServices->LoadImage == NULL || BootServices->StartImage == NULL) {
        output(SystemTable, L"ISO1 launcher: required UEFI services are unavailable.\r\n");
        retain_console(SystemTable);
        return EFI_INVALID_PARAMETER;
    }

    Status = BootServices->LoadImage(
        0, ImageHandle, NULL, (void *)gEmbeddedProbe, gEmbeddedProbeSize,
        &ProbeImage);
    if (EFI_ERROR(Status) || ProbeImage == NULL) {
        output(SystemTable, L"ISO1 launcher: embedded xHCI diagnostic could not be loaded.\r\n");
        output_status(SystemTable, Status);
        retain_console(SystemTable);
        return Status;
    }

    Status = BootServices->StartImage(ProbeImage, &ExitDataSize, &ExitData);
    if (ExitData != NULL && BootServices->FreePool != NULL)
        (void)BootServices->FreePool(ExitData);

    if (EFI_ERROR(Status)) {
        output(SystemTable, L"ISO1 launcher: xHCI diagnostic returned an EFI error.\r\n");
        output_status(SystemTable, Status);
    } else {
        output(SystemTable, L"\r\nISO1 launcher: xHCI diagnostic returned to the launcher.\r\n");
    }

    retain_console(SystemTable);
    return EFI_SUCCESS;
}
