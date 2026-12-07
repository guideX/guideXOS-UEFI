#include <Uefi.h>
#include <Protocol/PciIo.h>
#include <Protocol/SimpleFileSystem.h>

#include "xhci_probe_core.h"

static EFI_GUID gEfiPciIoGuid = EFI_PCI_IO_PROTOCOL_GUID;

struct UefiPlatformContext {
    EFI_BOOT_SERVICES* BootServices;
    EFI_HANDLE* Handles;
};

struct UefiBarQueryContext {
    EFI_BOOT_SERVICES* BootServices;
    EFI_PCI_IO_PROTOCOL* Pci;
};

struct ShellParametersProtocol {
    CHAR16** Argv;
    UINTN Argc;
    EFI_FILE_HANDLE StdIn;
    EFI_FILE_HANDLE StdOut;
    EFI_FILE_HANDLE StdErr;
};
static_assert(offsetof(ShellParametersProtocol, StdOut) == 24,
              "UEFI x64 shell parameter protocol layout must match the spec");

static EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL* gConsole = nullptr;
static EFI_BOOT_SERVICES* gBootServices = nullptr;
static EFI_FILE_HANDLE gShellStdOut = nullptr;
static bool gShellStdOutFailureReported = false;
static EFI_GUID gShellParametersProtocolGuid = {
    0x752F3136, 0x4E16, 0x4FDC,
    { 0xA2, 0x2A, 0xE5, 0xF4, 0x68, 0x12, 0xF4, 0xCA }
};

static_assert(sizeof(wchar_t) == sizeof(CHAR16),
              "UEFI console string literals must use 16-bit Windows wchar_t");

static UINTN TextLength(const CHAR16* text) {
    UINTN length = 0;
    if (text == nullptr) return 0;
    while (text[length] != 0) ++length;
    return length;
}

static void ConsoleOnlyWrite(const CHAR16* text) {
    if (gConsole != nullptr && gConsole->OutputString != nullptr && text != nullptr)
        (void)gConsole->OutputString(gConsole, (CHAR16*)text);
}

static void ConsoleOnlyWrite(const wchar_t* text) {
    ConsoleOnlyWrite((const CHAR16*)text);
}

static void ConsoleWrite(const CHAR16* text) {
    if (text == nullptr) return;
    if (gShellStdOut != nullptr && gShellStdOut->Write != nullptr) {
        UINTN byteCount = TextLength(text) * sizeof(CHAR16);
        UINTN written = byteCount;
        EFI_STATUS status = gShellStdOut->Write(
            gShellStdOut, &written, (VOID*)text);
        if (!EFI_ERROR(status) && written == byteCount) return;
        gShellStdOut = nullptr;
        if (!gShellStdOutFailureReported) {
            gShellStdOutFailureReported = true;
            ConsoleOnlyWrite(L"Shell stdout capture failed; using firmware console.\r\n");
        }
    }
    ConsoleOnlyWrite(text);
}

static void ConsoleWrite(const wchar_t* text) {
    ConsoleWrite((const CHAR16*)text);
}

static void ConsoleWriteHex(uint64_t value, uint32_t digits) {
    static const wchar_t hexDigits[] = L"0123456789ABCDEF";
    CHAR16 text[19];
    if (digits > 16) digits = 16;
    text[0] = (CHAR16)L'0';
    text[1] = (CHAR16)L'x';
    for (uint32_t index = 0; index < digits; ++index) {
        uint32_t shift = (digits - index - 1) * 4;
        text[index + 2] = (CHAR16)hexDigits[(value >> shift) & 0xFULL];
    }
    text[digits + 2] = 0;
    ConsoleWrite(text);
}

static void ConsoleWriteDecimal(uint32_t value) {
    CHAR16 digits[11];
    uint32_t count = 0;
    do {
        digits[count++] = (CHAR16)(L'0' + (value % 10));
        value /= 10;
    } while (value != 0 && count < sizeof(digits) / sizeof(digits[0]));
    CHAR16 text[12];
    for (uint32_t index = 0; index < count; ++index)
        text[index] = digits[count - index - 1];
    text[count] = 0;
    ConsoleWrite(text);
}

static void ConsoleWriteStatus(uint64_t status) {
    ConsoleWrite(L" EFI_STATUS=");
    ConsoleWriteHex(status, 16);
}

static const wchar_t* FailureStageName(guideXOS::xhci_probe::FailureStage stage) {
    using guideXOS::xhci_probe::FailureStage;
    switch (stage) {
    case FailureStage::None: return L"success";
    case FailureStage::OpenProtocol: return L"OpenProtocol";
    case FailureStage::GetLocation: return L"GetLocation";
    case FailureStage::ReadIdentity: return L"PCI identity read";
    case FailureStage::ReadClass: return L"PCI class read";
    case FailureStage::InvalidBdf: return L"invalid PCI location";
    case FailureStage::ReadPciCommand: return L"PCI command-register read";
    case FailureStage::ReadPciHeaderType: return L"PCI header-type read";
    case FailureStage::UnsupportedHeaderType: return L"unsupported PCI header type";
    case FailureStage::PciMemoryDecodingDisabled: return L"PCI memory decoding disabled";
    case FailureStage::ReadBarConfiguration: return L"BAR0 configuration read";
    case FailureStage::InvalidBarConfiguration: return L"unsupported BAR0 configuration";
    case FailureStage::GetBarAttributes: return L"GetBarAttributes";
    case FailureStage::MalformedBarDescriptor: return L"malformed BAR0 resource descriptor";
    case FailureStage::UnsupportedBarResourceList: return L"unsupported multi-range BAR0 resource list";
    case FailureStage::BarResourceNotMemory: return L"BAR0 resource is not memory";
    case FailureStage::InvalidBarResourceWidth: return L"invalid BAR0 resource address width";
    case FailureStage::ReservedBarGeneralFlags: return L"reserved BAR0 general flags";
    case FailureStage::ReservedBarSpecificFlags: return L"reserved BAR0 specific flags";
    case FailureStage::BarResourceWidthMismatch: return L"BAR0 resource width disagrees with PCI BAR0";
    case FailureStage::MissingBarResourceBase: return L"BAR0 resource base is zero";
    case FailureStage::BarResourceBaseMismatch: return L"BAR0 resource base disagrees with PCI BAR0";
    case FailureStage::BarResourcePrefetchable: return L"prefetchable BAR0 is outside the kernel contract";
    case FailureStage::BarResourceBaseBelowMmio: return L"BAR0 resource base is below MMIO range";
    case FailureStage::InvalidBarResourceRange: return L"invalid BAR0 maximum or aperture range";
    case FailureStage::BarResourceMaximumEncodingMismatch: return L"BAR0 maximum encoding changed after parsing";
    case FailureStage::BarResourceTranslationNonzero: return L"BAR0 resource translation is nonzero";
    case FailureStage::BarResourceRangeNonCanonical: return L"BAR0 resource range is non-canonical";
    case FailureStage::BarResourceRangeExceeds32Bit: return L"32-bit BAR0 resource range exceeds 4 GiB";
    case FailureStage::UndersizedBarResource: return L"BAR0 resource is smaller than capability header";
    case FailureStage::ReadCapabilities: return L"EFI_PCI_IO_PROTOCOL.Mem.Read";
    case FailureStage::CapabilityRegisterOutOfBounds: return L"capability register offset is outside BAR0";
    case FailureStage::MalformedCapabilityHeader: return L"malformed capability header";
    case FailureStage::InvalidCapabilities: return L"invalid capability values or offsets";
    default: return L"unknown";
    }
}

static void PrintReadStatus(bool attempted, uint64_t status) {
    if (!attempted) ConsoleWrite(L"not attempted");
    else if (status == 0) ConsoleWrite(L"EFI_SUCCESS");
    else ConsoleWriteHex(status, 16);
}

static const wchar_t* BarEncodingName(
        guideXOS::xhci_probe::PciBarEncoding encoding) {
    using guideXOS::xhci_probe::PciBarEncoding;
    switch (encoding) {
    case PciBarEncoding::Io: return L"I/O";
    case PciBarEncoding::Memory32: return L"MEM32";
    case PciBarEncoding::Memory64: return L"MEM64";
    case PciBarEncoding::ReservedMemory1: return L"reserved-mem-type-1";
    case PciBarEncoding::ReservedMemory3: return L"reserved-mem-type-3";
    default: return L"unknown";
    }
}

static void PrintComparedValue(bool checked, bool equal,
        const wchar_t* name, uint64_t pciValue, uint64_t firmwareValue,
        uint32_t digits) {
    ConsoleWrite(L"  BAR ");
    ConsoleWrite(name);
    ConsoleWrite(L" agreement=");
    if (!checked) {
        ConsoleWrite(L"NOT CHECKED\r\n");
        return;
    }
    ConsoleWrite(equal ? L"PASS" : L"FAIL");
    ConsoleWrite(L" PCI=");
    if (digits == 0) ConsoleWriteDecimal((uint32_t)pciValue);
    else ConsoleWriteHex(pciValue, digits);
    ConsoleWrite(L" FW=");
    if (digits == 0) ConsoleWriteDecimal((uint32_t)firmwareValue);
    else ConsoleWriteHex(firmwareValue, digits);
    ConsoleWrite(L"\r\n");
}

static void PrintController(const guideXOS::xhci_probe::ProbeResult* result) {
    using namespace guideXOS::xhci_probe;
    ConsoleWrite(L"\r\nPCI ");
    ConsoleWriteHex(result->PciLocation.Segment, 4);
    ConsoleWrite(L":");
    ConsoleWriteHex(result->PciLocation.Bus, 2);
    ConsoleWrite(L":");
    ConsoleWriteHex(result->PciLocation.Device, 2);
    ConsoleWrite(L".");
    ConsoleWriteHex(result->PciLocation.Function, 1);
    ConsoleWrite(L" id=");
    ConsoleWriteHex(result->VendorId, 4);
    ConsoleWrite(L":");
    ConsoleWriteHex(result->DeviceId, 4);
    ConsoleWrite(L" class=");
    ConsoleWriteHex(result->ClassCode, 2);
    ConsoleWrite(L"/");
    ConsoleWriteHex(result->Subclass, 2);
    ConsoleWrite(L"/");
    ConsoleWriteHex(result->ProgrammingInterface, 2);
    ConsoleWrite(L"\r\n");

    ConsoleWrite(L"  Header=");
    if (result->HasPciHeaderType) ConsoleWriteHex(result->PciHeaderType, 2);
    else ConsoleWrite(L"unavailable");
    ConsoleWrite(L" read=");
    PrintReadStatus(result->PciHeaderTypeReadAttempted,
                    result->PciHeaderTypeReadStatus);
    ConsoleWrite(L"\r\n  Command=");
    if (result->HasPciCommand) {
        ConsoleWriteHex(result->PciCommand, 4);
        ConsoleWrite(result->PciCommand & (1U << 1) ?
            L" MEM-decode=ON" : L" MEM-decode=OFF");
    } else {
        ConsoleWrite(L"unavailable");
    }
    ConsoleWrite(L" read=");
    PrintReadStatus(result->PciCommandReadAttempted,
                    result->PciCommandReadStatus);
    ConsoleWrite(L"\r\n");

    ConsoleWrite(L"  BAR0 raw=");
    if (result->HasRawBar0) ConsoleWriteHex(result->RawBar0, 8);
    else ConsoleWrite(L"unavailable");
    ConsoleWrite(L" kind=");
    ConsoleWrite(BarEncodingName(result->BarEncoding));
    ConsoleWrite(L" read=");
    PrintReadStatus(result->Bar0ConfigurationReadAttempted,
                    result->Bar0ConfigurationReadStatus);
    ConsoleWrite(L"\r\n");
    if (result->Bar1ConfigurationReadAttempted) {
        ConsoleWrite(L"  BAR1 raw=");
        if (result->HasRawBar1) ConsoleWriteHex(result->RawBar1, 8);
        else ConsoleWrite(L"unavailable");
        ConsoleWrite(L" read=");
        PrintReadStatus(true, result->Bar1ConfigurationReadStatus);
        ConsoleWrite(L"\r\n");
    }
    ConsoleWrite(L"  BAR0 decode=");
    if (result->HasDecodedBarConfiguration) {
        ConsoleWriteHex(result->BarConfigurationBase, 16);
        ConsoleWrite(L" width=");
        ConsoleWriteDecimal(result->BarConfigurationWidth);
        ConsoleWrite(result->BarPrefetchable ? L" prefetch=yes" : L" prefetch=no");
    } else {
        ConsoleWrite(L"unavailable");
    }
    ConsoleWrite(L"\r\n");

    ConsoleWrite(L"  GetBarAttributes=");
    PrintReadStatus(result->Bar.HasGetBarAttributesStatus,
                    result->Bar.GetBarAttributesStatus);
    if (result->HasResourceQueryOutcomeStatus &&
        result->ResourceQueryOutcomeStatus != result->Bar.GetBarAttributesStatus) {
        ConsoleWrite(L" query-result=");
        PrintReadStatus(true, result->ResourceQueryOutcomeStatus);
    }
    if (result->Bar.HasSupportedAttributes)
        ConsoleWrite(L" supported=");
    if (result->Bar.HasSupportedAttributes)
        ConsoleWriteHex(result->Bar.SupportedAttributes, 16);
    ConsoleWrite(L"\r\n");

    if (result->Bar.HasDescriptorHeader) {
        ConsoleWrite(L"  Descriptor=");
        ConsoleWriteHex(result->Bar.DescriptorType, 2);
        ConsoleWrite(L" len=");
        ConsoleWriteHex(result->Bar.DescriptorLength, 4);
    } else {
        ConsoleWrite(L"  Descriptor=unavailable");
    }
    if (result->Bar.HasQwordFields) {
        ConsoleWrite(L" type=");
        ConsoleWriteHex(result->Bar.ResourceType, 2);
        ConsoleWrite(L" flags=");
        ConsoleWriteHex(result->Bar.GeneralFlags, 2);
        ConsoleWrite(L"/");
        ConsoleWriteHex(result->Bar.SpecificFlags, 2);
        ConsoleWrite(L" gran=");
        ConsoleWriteHex(result->Bar.RawGranularity, 16);
        if (result->Bar.DescriptorValid) {
            ConsoleWrite(L" UEFI-width=");
            ConsoleWriteDecimal(result->Bar.AddressWidth);
        } else {
            ConsoleWrite(L" UEFI-width=invalid");
        }
        ConsoleWrite(L"\r\n  FW min=");
        ConsoleWriteHex(result->Bar.RawBase, 16);
        ConsoleWrite(L" max=");
        ConsoleWriteHex(result->Bar.RawMaximum, 16);
        ConsoleWrite(L" len=");
        ConsoleWriteHex(result->Bar.RawLength, 16);
        ConsoleWrite(L"\r\n  FW translation=");
        ConsoleWriteHex(result->Bar.RawTranslationOffset, 16);
        if (result->Bar.RawLength != 0 && result->Bar.RawBase <=
                UINT64_MAX - (result->Bar.RawLength - 1)) {
            ConsoleWrite(L" range-end=");
            ConsoleWriteHex(result->Bar.RawBase + result->Bar.RawLength - 1, 16);
        } else {
            ConsoleWrite(L" range-end=unavailable");
        }
        ConsoleWrite(L"\r\n  Max interpretation=");
        if (!result->Bar.DescriptorValid) ConsoleWrite(L"invalid/unavailable");
        else if (result->Bar.MaximumEncoding ==
                guideXOS::pci_resource::ResourceMaximumEncoding::EDK2AlignmentMask)
            ConsoleWrite(L"EDK II alignment mask");
        else ConsoleWrite(L"inclusive end");
        ConsoleWrite(L"\r\n");
    } else if (result->Bar.HasDescriptorHeader) {
        ConsoleWrite(L"\r\n  Firmware resource fields=unavailable\r\n");
    } else {
        ConsoleWrite(L"\r\n");
    }

    PrintComparedValue(result->HasBarWidthAgreement, result->BarWidthAgreement,
        L"width", result->BarConfigurationWidth,
        result->Bar.AddressWidth, 0);
    PrintComparedValue(result->HasBarBaseAgreement, result->BarBaseAgreement,
        L"base", result->BarConfigurationBase, result->Bar.Base, 16);
    ConsoleWrite(L"  Gates: PCI-MEM=");
    if (!result->HasPciCommand) ConsoleWrite(L"NOT CHECKED");
    else ConsoleWrite(result->PciCommand & (1U << 1) ? L"PASS" : L"FAIL");
    ConsoleWrite(L" BAR-config=");
    ConsoleWrite(result->HasDecodedBarConfiguration ? L"PASS" : L"FAIL");
    ConsoleWrite(L" BAR-agree=");
    if (!result->HasBarAgreementResult) ConsoleWrite(L"NOT CHECKED");
    else ConsoleWrite(result->BarAgreementResult ? L"PASS" : L"FAIL");
    ConsoleWrite(L" FW-resource=");
    if (!result->HasResourceValidationResult) ConsoleWrite(L"NOT CHECKED");
    else ConsoleWrite(result->BarUsable ? L"PASS" : L"FAIL");
    ConsoleWrite(L"\r\n");

    if (result->Stage == FailureStage::None) {
        ConsoleWrite(L"  Capability reads=PASS\r\n");
    } else if (result->CapabilityReadAttempted) {
        ConsoleWrite(L"  Capability reads=FAIL stage=");
        ConsoleWrite(FailureStageName(result->Stage));
        ConsoleWrite(L"\r\n");
    } else {
        ConsoleWrite(L"  Capability reads=NOT ATTEMPTED\r\n");
    }
    if (result->Stage != FailureStage::None) {
        ConsoleWrite(L"  First failure=");
        ConsoleWrite(FailureStageName(result->Stage));
        if (IsErrorStatus(result->FirmwareStatus)) {
            ConsoleWrite(L" status=");
            ConsoleWriteHex(result->FirmwareStatus, 16);
        }
        ConsoleWrite(L"\r\n");
    }

    if (result->HasCapabilities) {
        const Capabilities& caps = result->Capability;
        ConsoleWrite(L"  xHCI version=");
        ConsoleWriteHex(caps.ControllerVersion, 4);
        ConsoleWrite(L" CAPLENGTH=");
        ConsoleWriteHex(caps.CapabilityLength, 2);
        ConsoleWrite(L" raw=");
        ConsoleWriteHex(caps.CapabilityHeader, 8);
        ConsoleWrite(L"\r\n  HCSPARAMS1=");
        ConsoleWriteHex(caps.HcsParams1, 8);
        ConsoleWrite(L" slots=");
        ConsoleWriteDecimal(caps.MaximumDeviceSlots);
        ConsoleWrite(L" ports=");
        ConsoleWriteDecimal(caps.RootPortCount);
        ConsoleWrite(L" interrupters=");
        ConsoleWriteDecimal(caps.AdvertisedInterrupters);
        ConsoleWrite(L"\r\n  HCSPARAMS2=");
        ConsoleWriteHex(caps.HcsParams2, 8);
        ConsoleWrite(L" scratchpad hi=");
        ConsoleWriteDecimal(caps.ScratchpadBuffersHigh);
        ConsoleWrite(L" lo=");
        ConsoleWriteDecimal(caps.ScratchpadBuffersLow);
        ConsoleWrite(L" count=");
        ConsoleWriteDecimal(caps.ScratchpadBufferCount);
        ConsoleWrite(caps.SupportsScratchpadRestore ? L" SPR=yes" : L" SPR=no");
        ConsoleWrite(L"\r\n  HCSPARAMS3=");
        ConsoleWriteHex(caps.HcsParams3, 8);
        ConsoleWrite(L" U1=");
        ConsoleWriteDecimal(caps.U1DeviceExitLatency);
        ConsoleWrite(L" U2=");
        ConsoleWriteDecimal(caps.U2DeviceExitLatency);
        ConsoleWrite(L"\r\n  HCCPARAMS1=");
        ConsoleWriteHex(caps.HccParams1, 8);
        ConsoleWrite(caps.Uses64ByteContexts ? L" context=64B" : L" context=32B");
        ConsoleWrite(caps.Supports64BitAddresses ? L" AC64=yes" : L" AC64=no");
        ConsoleWrite(L" xECP=");
        if (caps.ExtendedCapabilitiesOffset == 0) ConsoleWrite(L"none");
        else ConsoleWriteHex(caps.ExtendedCapabilitiesOffset, 8);
        ConsoleWrite(L"\r\n  DBOFF raw=");
        ConsoleWriteHex(caps.RawDoorbellOffset, 8);
        ConsoleWrite(L" decoded=");
        ConsoleWriteHex(caps.DoorbellOffset, 8);
        ConsoleWrite(L" bounds=PASS\r\n  RTSOFF raw=");
        ConsoleWriteHex(caps.RawRuntimeRegisterOffset, 8);
        ConsoleWrite(L" decoded=");
        ConsoleWriteHex(caps.RuntimeRegisterOffset, 8);
        ConsoleWrite(L" bounds=PASS\r\n");
        if (caps.HasHccParams2) {
            ConsoleWrite(L" HCCPARAMS2=");
            ConsoleWriteHex(caps.HccParams2, 8);
        }
        ConsoleWrite(L"\r\n");
    }
}

static void PrintSummary(const guideXOS::xhci_probe::ProbeSummary* summary) {
    ConsoleWrite(L"\r\nScan summary: handles=");
    ConsoleWriteDecimal(summary->HandlesScanned);
    ConsoleWrite(L" xHCI controllers=");
    ConsoleWriteDecimal(summary->ControllersFound);
    ConsoleWrite(L"\r\n");
    if (summary->ControllersFound == 0)
        ConsoleWrite(L"No xHCI controller was found in the scanned PCI handles.\r\n");
    if (summary->EnumerationErrors != 0) {
        ConsoleWrite(L"PCI enumeration errors: ");
        ConsoleWriteDecimal(summary->EnumerationErrors);
        ConsoleWrite(L"  first stage: ");
        ConsoleWrite(FailureStageName(summary->FirstEnumerationErrorStage));
        if (guideXOS::xhci_probe::IsErrorStatus(
                summary->FirstEnumerationErrorStatus))
            ConsoleWriteStatus(summary->FirstEnumerationErrorStatus);
        ConsoleWrite(L"\r\n");
    }
    if (summary->Truncated)
        ConsoleWrite(L"Scan bounded: additional PCI handles/controllers may remain.\r\n");
    ConsoleWrite(L"No PCI configuration or xHCI controller registers were written.\r\n");
    ConsoleWrite(L"Returning to UEFI firmware in 5 seconds.\r\n");
}

static void HoldConsoleBriefly() {
    if (gBootServices != nullptr && gBootServices->Stall != nullptr)
        (void)gBootServices->Stall(5000000);
}

static uint64_t UefiGetLocation(void* context,
                                guideXOS::xhci_probe::Location* location) {
    EFI_PCI_IO_PROTOCOL* pci = (EFI_PCI_IO_PROTOCOL*)context;
    if (pci == nullptr || pci->GetLocation == nullptr || location == nullptr)
        return EFI_INVALID_PARAMETER;
    UINTN segment = 0, bus = 0, device = 0, function = 0;
    EFI_STATUS status = pci->GetLocation(pci, &segment, &bus, &device, &function);
    if (EFI_ERROR(status)) return status;
    location->Segment = segment;
    location->Bus = bus;
    location->Device = device;
    location->Function = function;
    return status;
}

static uint64_t UefiReadConfig32(void* context, uint32_t offset,
                                uint32_t* value) {
    EFI_PCI_IO_PROTOCOL* pci = (EFI_PCI_IO_PROTOCOL*)context;
    if (pci == nullptr || pci->Pci.Read == nullptr || value == nullptr)
        return EFI_INVALID_PARAMETER;
    return pci->Pci.Read(pci, EfiPciIoWidthUint32, offset, 1, value);
}

static uint64_t UefiReadMem32(void* context, uint64_t offset,
                              uint32_t* value) {
    EFI_PCI_IO_PROTOCOL* pci = (EFI_PCI_IO_PROTOCOL*)context;
    if (pci == nullptr || pci->Mem.Read == nullptr || value == nullptr)
        return EFI_INVALID_PARAMETER;
    return pci->Mem.Read(pci, EfiPciIoWidthUint32, 0, offset, 1, value);
}

static uint64_t UefiGetBarDescriptor(void* context,
        uint64_t* supportedAttributes, const uint8_t** descriptorBytes) {
    UefiBarQueryContext* query = (UefiBarQueryContext*)context;
    if (query == nullptr || query->Pci == nullptr ||
        query->Pci->GetBarAttributes == nullptr ||
        query->BootServices == nullptr || supportedAttributes == nullptr ||
        descriptorBytes == nullptr) return EFI_INVALID_PARAMETER;
    VOID* resources = nullptr;
    UINT64 attributes = 0;
    EFI_STATUS status = query->Pci->GetBarAttributes(
        query->Pci, 0, &attributes, &resources);
    *supportedAttributes = attributes;
    *descriptorBytes = (const uint8_t*)resources;
    return status;
}

static uint64_t UefiReleaseDescriptor(void* context,
                                      const uint8_t* descriptorBytes) {
    UefiBarQueryContext* query = (UefiBarQueryContext*)context;
    if (query == nullptr || query->BootServices == nullptr ||
        descriptorBytes == nullptr) return EFI_INVALID_PARAMETER;
    return query->BootServices->FreePool((VOID*)descriptorBytes);
}

static uint64_t UefiGetBar0(void* context,
                            guideXOS::xhci_probe::BarResource* resource) {
    EFI_PCI_IO_PROTOCOL* pci = (EFI_PCI_IO_PROTOCOL*)context;
    if (pci == nullptr || gBootServices == nullptr)
        return EFI_INVALID_PARAMETER;
    UefiBarQueryContext query = { gBootServices, pci };
    return guideXOS::xhci_probe::TryGetBarResource(
        &query, UefiGetBarDescriptor, UefiReleaseDescriptor, resource);
}

static uint64_t UefiOpenController(void* context, uint32_t index,
                                   guideXOS::xhci_probe::ControllerOps* controller) {
    UefiPlatformContext* platform = (UefiPlatformContext*)context;
    if (platform == nullptr || platform->BootServices == nullptr ||
        platform->Handles == nullptr || controller == nullptr)
        return EFI_INVALID_PARAMETER;
    EFI_PCI_IO_PROTOCOL* pci = nullptr;
    EFI_STATUS status = platform->BootServices->HandleProtocol(
        platform->Handles[index], &gEfiPciIoGuid, (VOID**)&pci);
    if (EFI_ERROR(status)) return status;
    if (pci == nullptr) return EFI_DEVICE_ERROR;
    controller->Context = pci;
    controller->GetLocation = UefiGetLocation;
    controller->ReadConfig32 = UefiReadConfig32;
    controller->GetBar0 = UefiGetBar0;
    controller->ReadMem32 = UefiReadMem32;
    return EFI_SUCCESS;
}

static void UefiReportController(void*,
        const guideXOS::xhci_probe::ProbeResult* result) {
    PrintController(result);
}

static void UefiReportSummary(void*,
        const guideXOS::xhci_probe::ProbeSummary* summary) {
    PrintSummary(summary);
}

extern "C" EFI_STATUS EFIAPI efi_main(EFI_HANDLE imageHandle,
                                       EFI_SYSTEM_TABLE* systemTable) {
    if (systemTable == nullptr || systemTable->BootServices == nullptr ||
        systemTable->ConOut == nullptr) return EFI_INVALID_PARAMETER;

    gConsole = systemTable->ConOut;
    gBootServices = systemTable->BootServices;
    if (gBootServices->HandleProtocol != nullptr) {
        ShellParametersProtocol* shellParameters = nullptr;
        EFI_STATUS shellStatus = gBootServices->HandleProtocol(
            imageHandle, &gShellParametersProtocolGuid,
            (VOID**)&shellParameters);
        if (!EFI_ERROR(shellStatus) && shellParameters != nullptr &&
            shellParameters->StdOut != nullptr &&
            shellParameters->StdOut->Write != nullptr) {
            gShellStdOut = shellParameters->StdOut;
        }
    }
    if (gConsole->SetAttribute != nullptr)
        (void)gConsole->SetAttribute(gConsole, 0x07);
    if (gConsole->ClearScreen != nullptr)
        (void)gConsole->ClearScreen(gConsole);

    ConsoleWrite(L"guideXOS xHCI Diagnostic\r\n");
    ConsoleWrite(L"Read-only UEFI PCI probe; no controller initialization.\r\n");
    ConsoleWrite(L"Optional UEFI Shell StdOut redirection is supported.\r\n");
    ConsoleWrite(L"Maximum scan: 256 PCI handles, 8 xHCI controllers.\r\n");

    EFI_HANDLE* handles = nullptr;
    UINTN handleCount = 0;
    EFI_STATUS status = gBootServices->LocateHandleBuffer(
        ByProtocol, &gEfiPciIoGuid, nullptr, &handleCount, &handles);
    if (status == EFI_NOT_FOUND) {
        ConsoleWrite(L"No EFI_PCI_IO_PROTOCOL handles are available.\r\n");
        ConsoleWrite(L"Returning to UEFI firmware in 5 seconds.\r\n");
        if (handles != nullptr) (void)gBootServices->FreePool(handles);
        HoldConsoleBriefly();
        return EFI_SUCCESS;
    }
    if (EFI_ERROR(status) || (handleCount != 0 && handles == nullptr)) {
        ConsoleWrite(L"PCI handle enumeration failed");
        ConsoleWriteStatus(status);
        ConsoleWrite(L"\r\nReturning to UEFI firmware in 5 seconds.\r\n");
        if (handles != nullptr) (void)gBootServices->FreePool(handles);
        HoldConsoleBriefly();
        return status;
    }

    UefiPlatformContext platformContext = { gBootServices, handles };
    guideXOS::xhci_probe::PlatformOps platform = {
        &platformContext, (uint64_t)handleCount, UefiOpenController
    };
    guideXOS::xhci_probe::ReporterOps reporter = {
        nullptr, UefiReportController, UefiReportSummary
    };
    (void)guideXOS::xhci_probe::RunProbe(platform, reporter);

    EFI_STATUS freeStatus = EFI_SUCCESS;
    if (handles != nullptr) freeStatus = gBootServices->FreePool(handles);
    if (EFI_ERROR(freeStatus)) {
        ConsoleWrite(L"Failed to release PCI handle array");
        ConsoleWriteStatus(freeStatus);
        ConsoleWrite(L"\r\n");
    }
    HoldConsoleBriefly();
    return EFI_SUCCESS;
}
