using guideXOS.Kernel.Drivers;
using System;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace guideXOS.Misc {
    /// <summary>
    /// USB Device descriptor and request structures
    /// </summary>
    public class USBDevice {
        public byte USBVersion;

        public int Speed;

        public byte Address;

        public uint Ring;
        public uint RingOffset;

        public int AssignedSloth;

        public byte Class;
        public byte SubClass;
        public byte Protocol;

        public uint EndpointIn;
        public uint EndpointOut;

        public uint Localoutringoffset;
        internal int Port;
        internal USBDevice Parent;
        public ushort Interface;
    }

    [StructLayout(LayoutKind.Sequential, Pack = 1)]
    public unsafe struct USBRequest {
        public byte RequestType;
        public byte Request;

        public ushort Value;
        public ushort Index;
        public ushort Length;

        public void Clean() {
            fixed (void* p = &this)
                Native.Stosb(p, 0, (ulong)sizeof(USBRequest));
        }
    }

    /// <summary>
    /// USB Core - Handles USB device communication and polling
    /// 
    /// ============================================================================
    /// UEFI COMPATIBILITY AUDIT
    /// ============================================================================
    /// 
    /// CLASSIFICATION SUMMARY:
    /// -----------------------
    /// 1. POTENTIALLY UEFI-COMPATIBLE:
    ///    - OnInterrupt(): Polls HID devices for input
    ///    - LoopPoll(): Background thread for continuous polling
    ///    - SendAndReceive(): Generic USB transfer wrapper
    ///    - DriveDevice(): Device class dispatch
    ///    
    ///    These DO NOT use legacy ports (0x60/0x64) or PIC IRQs.
    /// 
    /// 2. DEPENDENCIES (must work for USB to work in UEFI):
    ///    - EHCI.cs: USB 2.0 host controller (PCI-based)
    ///    - Hub.cs: USB hub enumeration
    ///    - HID.cs: Human Interface Device parsing
    ///    - PCI.cs: Must detect USB controllers
    ///    - ThreadPool.cs: For background polling thread
    /// 
    /// 3. ENTRY POINTS:
    ///    - Program.KMain() -> USB.StartPolling() (Legacy only currently)
    ///    - USB.LoopPoll() runs in background thread
    /// 
    /// 4. UEFI CONSIDERATIONS:
    ///    - EHCI registers must be properly mapped (MMIO)
    ///    - UEFI may have already claimed USB controllers
    ///    - May need to take over from UEFI USB driver
    ///    - Alternative: Let UEFI handle USB, poll via runtime service
    /// 
    /// RECOMMENDED UEFI APPROACH:
    /// --------------------------
    /// Option A (Take over USB): Enable USB stack in UEFI mode
    ///   - Initialize EHCI/XHCI from scratch
    ///   - Works if UEFI hasn't locked the controller
    /// 
    /// Option B (Use UEFI USB): Store pointers in bootInfo
    ///   - Bootloader keeps USB driver active
    ///   - Kernel polls via shared memory
    ///   - Complex but avoids re-implementing USB
    /// 
    /// ============================================================================
    /// </summary>
    public static unsafe class USB {
        public static byte NumDevice;
        public static byte DeviceAddr;

        public static bool SendAndReceive(USBDevice device, USBRequest* cmd, void* buffer, USBDevice parent) {
            if (device.USBVersion == 2) {
                return EHCI.SendAndReceive(device.Address, cmd, buffer, parent, device.Speed);
            } else {
                return false;
            }
        }

        /// <summary>
        /// Poll USB HID devices for input
        /// 
        /// POTENTIALLY UEFI-COMPATIBLE: Uses USB transfers, not legacy ports.
        /// Updates Control.MousePosition/MouseButtons from HID data.
        /// 
        /// NOTE: Consider applying PS2Mouse filtering logic here:
        /// - TouchpadSensitivity
        /// - NoiseThreshold
        /// - MaxDeltaPerPacket
        /// - Button debouncing
        /// </summary>
        public static void OnInterrupt() {
            if (HID.Keyboard != null) {
                HID.GetKeyboard(HID.Keyboard, out byte ScanCode, out ConsoleKey Key);
                Keyboard.KeyInfo.KeyState = Key != ConsoleKey.None ? ConsoleKeyState.Pressed : ConsoleKeyState.Released;

                if (Key != ConsoleKey.None) {
                    Keyboard.KeyInfo.ScanCode = ScanCode;
                    Keyboard.KeyInfo.Key = Key;
                }

                Keyboard.InvokeOnKeyChanged(Keyboard.KeyInfo);
            }

            if (!VMwareTools.Available && HID.Mouse != null) {
                HID.GetMouse(HID.Mouse, out sbyte AxisX, out sbyte AxisY, out MouseButtons buttons);

                Control.MousePosition.X = Math.Clamp(Control.MousePosition.X + AxisX, 0, Framebuffer.Width);
                Control.MousePosition.Y = Math.Clamp(Control.MousePosition.Y + AxisY, 0, Framebuffer.Height);

                Control.MouseButtons = buttons;
            }
        }

        public static bool InitPort(int port, USBDevice parent, int version, int speed) {
            if (version == 2) {
                return EHCI.InitPort(port, parent, speed);
            }
            return false;
        }

        public static void DriveDevice(USBDevice device) {
            switch (device.Class) {
                case 3:
                    HID.Initialize(device);
                    break;
                case 9:
                    Hub.Initialize(device);
                    break;
                case 8:
                    USBMSC.Initialize(device);
                    break;
                default:
                    BootConsole.WriteLine($"[USB] Unrecognized device class:{device.Class} subClass:{device.SubClass}");
                    break;

            }
        }

        public static void Reset() {
            USB.NumDevice = 0;
            USB.DeviceAddr = 0;
        }

        /// <summary>
        /// Match the firmware's copied BAR resource against the kernel PCI
        /// scan, map only the capability header as UC read-only memory, and
        /// parse its fixed capability registers. This path has no MMIO writes.
        /// </summary>
        internal static void ReportXhciInitializationFrontier(
                UefiBootInfo* bootInfo, UefiPciResourceHandoff* handoff) {
            XhciDiscovery.DiagnosticFailureStage firstFailureStage =
                XhciDiscovery.DiagnosticFailureStage.None;
            bool anyCapabilityReadSucceeded = false;
            BootConsole.WriteLine(
                $"[USB][XHCI] diagnostic-phase={XhciDiscovery.KernelDiagnosticPhase} opt-in=enabled");
            if (PCI.Devices == null) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.PciDiscovery);
                BootConsole.WriteLine("[USB][XHCI] stop=pci-not-initialized");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }
            if (handoff == null) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.HandoffValidation);
                BootConsole.WriteLine(
                    "[USB][XHCI] stop=resource-handoff-unavailable " +
                    "reason=legacy-loader-or-invalid-extension; capability-read=not-attempted");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }

            if (sizeof(UefiPciResourceHandoff) != 528) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.HandoffValidation);
                BootConsole.WriteLine(
                    "[USB][XHCI] stop=resource-handoff-invalid reason=kernel-layout");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }
            if (handoff->EntryCount > XhciDiscovery.MaximumFirmwareResources) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.HandoffValidation);
                BootConsole.WriteLine(
                    "[USB][XHCI] stop=resource-handoff-invalid reason=entry-count");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }

            XhciDiscovery.FirmwareResourceEntry[] entries =
                new XhciDiscovery.FirmwareResourceEntry[(int)handoff->EntryCount];
            byte* storage = handoff->EntryStorage;
            XhciDiscovery.FirmwareResourceEntry* source =
                (XhciDiscovery.FirmwareResourceEntry*)storage;
            for (int i = 0; i < entries.Length; i++) entries[i] = source[i];

            if (!XhciDiscovery.TryValidateResourceContract(handoff->Magic,
                    handoff->Version, handoff->EntrySize, handoff->EntryCount,
                    handoff->DiscoveryStatus, entries,
                    out XhciDiscovery.ResourceFailure contractFailure)) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.HandoffValidation);
                BootConsole.WriteLine(
                    $"[USB][XHCI] stop=resource-handoff-rejected reason={contractFailure} " +
                    $"firmware-status={handoff->DiscoveryStatus}; capability-read=not-attempted");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }

            if (!FirmwareResourcesMatchKernelDiscovery(entries)) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.ControllerIdentity);
                BootConsole.WriteLine(
                    "[USB][XHCI] stop=resource-handoff-rejected " +
                    "reason=firmware-kernel-discovery-mismatch; capability-read=not-attempted");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }

            if (entries.Length == 0) {
                firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                    firstFailureStage, XhciDiscovery.DiagnosticFailureStage.PciDiscovery);
                BootConsole.WriteLine(
                    "[USB][XHCI] stop=no-controller-found source=efi-pci-io; " +
                    "capability-read=not-attempted");
                ReportXhciDiagnosticResult(firstFailureStage,
                    anyCapabilityReadSucceeded);
                return;
            }

            for (int i = 0; i < entries.Length; i++) {
                XhciDiscovery.FirmwareResourceEntry entry = entries[i];
                string address = $"pci={entry.Segment:x4}:{entry.Bus:x2}:" +
                    $"{entry.Device:x2}.{entry.Function:x1} " +
                    $"id={entry.VendorId:x4}:{entry.DeviceId:x4}";
                if (!TryFindPciDevice(entry, out PCIDevice device,
                        out bool identityValid)) {
                    firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                        firstFailureStage, XhciDiscovery.DiagnosticFailureStage.ControllerIdentity);
                    BootConsole.WriteLine(
                        $"[USB][XHCI] resource-rejected reason=" +
                        $"{(identityValid ? "pci-function-missing" : "pci-identity-mismatch")} {address}");
                    continue;
                }

                if (!XhciDiscovery.TryValidateFirmwareResource(entry,
                        device.Segment, (byte)device.Bus, (byte)device.Slot,
                        (byte)device.Function, device.VendorID, device.DeviceID,
                        device.ClassID, device.SubClassID, device.ProgIF,
                        device.Bar0, device.Bar1,
                        out XhciDiscovery.ResourceFailure resourceFailure)) {
                    firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                        firstFailureStage,
                        XhciDiscovery.DiagnosticFailureStage.FirmwareResourceValidation);
                    BootConsole.WriteLine(
                        $"[USB][XHCI] resource-rejected reason={resourceFailure} {address}");
                    continue;
                }

                BootConsole.WriteLine(
                    $"[USB][XHCI] controller=matched bar0=validated " +
                    $"base=0x{entry.MmioBase:x} aperture=0x{entry.ApertureLength:x} {address}");

                if (!MmioMappingIsCoveredByFirmwareMemoryMap(bootInfo, entry,
                        out XhciDiscovery.MmioMemoryMapFailure memoryMapFailure)) {
                    firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                        firstFailureStage, XhciDiscovery.DiagnosticFailureStage.MemoryMapCoverage);
                    BootConsole.WriteLine(
                        $"[USB][XHCI] mmio-map=blocked reason={memoryMapFailure} " +
                        $"base=0x{entry.MmioBase:x} {address}");
                    BootConsole.WriteLine(
                        $"[USB][XHCI] capability-read=not-attempted {address}");
                    continue;
                }

                if (!PageTable.TryMapMmioAccess(entry.MmioBase,
                        entry.ApertureLength, 0,
                        XhciDiscovery.CapabilityHeaderLength,
                        out byte* registers)) {
                    firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                        firstFailureStage, XhciDiscovery.DiagnosticFailureStage.MmioMapping);
                    BootConsole.WriteLine(
                        $"[USB][XHCI] mmio-map=failed reason=range-pat-or-page-table " +
                        $"base=0x{entry.MmioBase:x} length=0x{entry.ApertureLength:x} {address}");
                    BootConsole.WriteLine(
                        $"[USB][XHCI] capability-read=not-attempted {address}");
                    continue;
                }

                BootConsole.WriteLine(
                    $"[USB][XHCI] mmio-map=success attributes=uc,read-only,nx " +
                    $"access=0x{XhciDiscovery.CapabilityHeaderLength:x} {address}");

                MappedXhciMmioReader reader = new(registers, entry.ApertureLength,
                    XhciDiscovery.CapabilityHeaderLength);
                if (!XhciDiscovery.TryReadCapabilities(reader,
                        entry.ApertureLength,
                        out XhciDiscovery.Capabilities capabilities,
                        out XhciDiscovery.CapabilityFailure capabilityFailure)) {
                    firstFailureStage = XhciDiscovery.RecordFirstDiagnosticFailure(
                        firstFailureStage,
                        XhciDiscovery.ClassifyCapabilityFailure(capabilityFailure));
                    BootConsole.WriteLine(
                        $"[USB][XHCI] capability-read=failed source=hardware-mmio " +
                        $"reason={capabilityFailure} {address}");
                    continue;
                }

                anyCapabilityReadSucceeded = true;
                BootConsole.WriteLine(
                    $"[USB][XHCI] capability-read=hardware-mmio source=kernel-mmio " +
                    $"resource-source=efi-pci-io " +
                    $"base=0x{entry.MmioBase:x} aperture=0x{entry.ApertureLength:x} {address}");
                BootConsole.WriteLine(
                    $"[USB][XHCI] capabilities raw-cap=0x{capabilities.CapabilityHeader:x8} " +
                    $"version=0x{capabilities.ControllerVersion:x4} " +
                    $"caplength=0x{capabilities.CapabilityLength:x2} " +
                    $"raw-hcs1=0x{capabilities.HcsParams1:x8} " +
                    $"slots={capabilities.MaximumDeviceSlots} " +
                    $"interrupters={capabilities.AdvertisedInterruptResources} " +
                    $"ports={capabilities.RootPortCount}");
                BootConsole.WriteLine(
                    $"[USB][XHCI] hcs2=0x{capabilities.HcsParams2:x8} " +
                    $"scratchpad-hi={capabilities.ScratchpadBuffersHigh} " +
                    $"scratchpad-lo={capabilities.ScratchpadBuffersLow} " +
                    $"scratchpads={capabilities.ScratchpadBufferCount} " +
                    $"spr={capabilities.SupportsScratchpadRestore}");
                BootConsole.WriteLine(
                    $"[USB][XHCI] hcs3=0x{capabilities.HcsParams3:x8} " +
                    $"u1-exit={capabilities.U1DeviceExitLatency} " +
                    $"u2-exit={capabilities.U2DeviceExitLatency} " +
                    $"ctx64={capabilities.Uses64ByteContexts} " +
                    $"addr64={capabilities.Supports64BitAddresses} " +
                    $"hcc1=0x{capabilities.HccParams1:x8} " +
                    $"xecp=0x{capabilities.ExtendedCapabilitiesOffset:x}");
                BootConsole.WriteLine(
                    $"[USB][XHCI] dboff raw=0x{capabilities.RawDoorbellOffset:x8} " +
                    $"decoded=0x{capabilities.DoorbellOffset:x} bounds=PASS " +
                    $"rtsoff raw=0x{capabilities.RawRuntimeRegisterOffset:x8} " +
                    $"decoded=0x{capabilities.RuntimeRegisterOffset:x} bounds=PASS");
            }
            ReportXhciDiagnosticResult(firstFailureStage,
                anyCapabilityReadSucceeded);
        }

        private static void ReportXhciDiagnosticResult(
                XhciDiscovery.DiagnosticFailureStage firstFailureStage,
                bool anyCapabilityReadSucceeded) {
            BootConsole.WriteLine(
                $"[USB][XHCI] diagnostic-result phase={XhciDiscovery.KernelDiagnosticPhase} " +
                $"outcome={XhciDiscovery.DiagnosticOutcomeName(firstFailureStage, anyCapabilityReadSucceeded)} " +
                $"first-failure-stage={XhciDiscovery.DiagnosticFailureStageName(firstFailureStage)}");
        }

        private static bool TryFindPciDevice(
                XhciDiscovery.FirmwareResourceEntry entry,
                out PCIDevice result, out bool identityValid) {
            result = null;
            identityValid = true;
            bool foundBdf = false;
            for (int i = 0; i < PCI.Devices.Count; i++) {
                PCIDevice candidate = PCI.Devices[i];
                if (candidate == null || candidate.Segment != entry.Segment ||
                    candidate.Bus != entry.Bus || candidate.Slot != entry.Device ||
                    candidate.Function != entry.Function) continue;
                if (candidate.VendorID != entry.VendorId ||
                    candidate.DeviceID != entry.DeviceId ||
                    !XhciDiscovery.IsXhciFunction(candidate.ClassID,
                        candidate.SubClassID, candidate.ProgIF)) {
                    identityValid = false;
                    return false;
                }
                if (!foundBdf) {
                    result = candidate;
                    foundBdf = true;
                } else if (result.Bar0 != candidate.Bar0 ||
                           result.Bar1 != candidate.Bar1) {
                    identityValid = false;
                    return false;
                }
            }
            return foundBdf;
        }

        private sealed class UefiFirmwareMemoryMapReader :
                XhciDiscovery.IReadOnlyFirmwareMemoryMapReader {
            private readonly byte* _map;

            public UefiFirmwareMemoryMapReader(byte* map, ulong entryCount,
                    ulong descriptorSize) {
                _map = map;
                EntryCount = entryCount;
                DescriptorSize = descriptorSize;
            }

            public bool IsAvailable => _map != null;
            public ulong EntryCount { get; }
            public ulong DescriptorSize { get; }

            public bool TryReadDescriptor(ulong index,
                    out XhciDiscovery.FirmwareMemoryDescriptor descriptor) {
                descriptor = new XhciDiscovery.FirmwareMemoryDescriptor();
                if (!IsAvailable || index >= EntryCount || DescriptorSize < 40 ||
                    index > 0xFFFF_FFFF_FFFF_FFFFUL / DescriptorSize) return false;

                ulong offset = index * DescriptorSize;
                ulong address = (ulong)_map;
                if (offset > 0xFFFF_FFFF_FFFF_FFFFUL - 40 ||
                    address > 0xFFFF_FFFF_FFFF_FFFFUL - (offset + 40)) return false;
                byte* source = _map + offset;
                descriptor.Type = *(uint*)source;
                descriptor.PhysicalStart = *(ulong*)(source + 8);
                descriptor.NumberOfPages = *(ulong*)(source + 24);
                return true;
            }
        }

        private static bool MmioMappingIsCoveredByFirmwareMemoryMap(
                UefiBootInfo* bootInfo,
                XhciDiscovery.FirmwareResourceEntry entry,
                out XhciDiscovery.MmioMemoryMapFailure failure) {
            failure = XhciDiscovery.MmioMemoryMapFailure.InvalidMetadata;
            if (bootInfo == null || !bootInfo->HasMemoryMap ||
                bootInfo->MemoryMap == 0 || bootInfo->MemoryMapEntryCount == 0 ||
                bootInfo->MemoryMapEntryCount >
                    XhciDiscovery.MaximumFirmwareMemoryMapEntries ||
                bootInfo->MemoryMapDescriptorSize <
                    XhciDiscovery.MinimumFirmwareMemoryDescriptorSize ||
                bootInfo->MemoryMapDescriptorSize >
                    XhciDiscovery.MaximumFirmwareMemoryDescriptorSize ||
                bootInfo->MemoryMapEntryCount >
                    0xFFFF_FFFF_FFFF_FFFFUL / bootInfo->MemoryMapDescriptorSize)
                return false;

            ulong mapBytes = bootInfo->MemoryMapEntryCount *
                bootInfo->MemoryMapDescriptorSize;
            if (bootInfo->MemoryMap > 0xFFFF_FFFF_FFFF_FFFFUL - mapBytes)
                return false;
            UefiFirmwareMemoryMapReader reader = new(
                (byte*)bootInfo->MemoryMap, bootInfo->MemoryMapEntryCount,
                bootInfo->MemoryMapDescriptorSize);
            return XhciDiscovery.TryValidateMmioMemoryMap(entry.MmioBase,
                entry.ApertureLength, 0, XhciDiscovery.CapabilityHeaderLength,
                XhciDiscovery.PageSize, reader, out failure);
        }

        private static bool FirmwareResourcesMatchKernelDiscovery(
                XhciDiscovery.FirmwareResourceEntry[] entries) {
            if (entries == null || PCI.Devices == null) return false;
            XhciDiscovery.ControllerIdentity[] controllers =
                new XhciDiscovery.ControllerIdentity[entries.Length];
            int uniqueControllers = 0;
            for (int i = 0; i < PCI.Devices.Count; i++) {
                PCIDevice device = PCI.Devices[i];
                if (device == null || !XhciDiscovery.IsXhciFunction(
                        device.ClassID, device.SubClassID, device.ProgIF) ||
                    WasXhciFunctionReported(i, device)) continue;
                if (uniqueControllers >= controllers.Length) return false;
                controllers[uniqueControllers++] = new XhciDiscovery.ControllerIdentity {
                    Segment = device.Segment,
                    Bus = (byte)device.Bus,
                    Device = (byte)device.Slot,
                    Function = (byte)device.Function,
                    VendorId = device.VendorID,
                    DeviceId = device.DeviceID,
                    ClassCode = device.ClassID,
                    Subclass = device.SubClassID,
                    ProgrammingInterface = device.ProgIF
                };
            }
            return uniqueControllers == entries.Length &&
                XhciDiscovery.MatchFirmwareResourcesToControllers(entries, controllers);
        }

        private sealed class MappedXhciMmioReader : XhciDiscovery.IReadOnlyMmioReader {
            private readonly byte* _registers;
            private readonly ulong _resourceLength;
            private readonly ulong _mappedAccessLength;

            public MappedXhciMmioReader(byte* registers, ulong resourceLength,
                    ulong mappedAccessLength) {
                _registers = registers;
                _resourceLength = resourceLength;
                _mappedAccessLength = mappedAccessLength;
            }

            public bool IsMapped => _registers != null;

            public bool TryRead32(ulong offset, out uint value) {
                value = 0;
                if (!IsMapped || (offset & 3UL) != 0 ||
                    !XhciDiscovery.IsSubrangeWithinResource(
                        _resourceLength, offset, sizeof(uint)) ||
                    !XhciDiscovery.IsSubrangeWithinResource(
                        _mappedAccessLength, offset, sizeof(uint))) return false;
                value = Native.ReadMmio32((ulong)(_registers + offset));
                return true;
            }
        }

        private static bool WasXhciFunctionReported(int index, PCIDevice device) {
            for (int i = 0; i < index; i++) {
                PCIDevice previous = PCI.Devices[i];
                if (previous != null && XhciDiscovery.IsXhciFunction(
                    previous.ClassID, previous.SubClassID, previous.ProgIF) &&
                    previous.Segment == device.Segment &&
                    previous.Bus == device.Bus && previous.Slot == device.Slot &&
                    previous.Function == device.Function) return true;
            }
            return false;
        }

        public static void StartPolling() {
            new Thread(&LoopPoll).Start();
        }

        /// <summary>
        /// Background polling thread for USB devices
        /// 
        /// POTENTIALLY UEFI-COMPATIBLE: Continuously polls USB HID devices.
        /// For UEFI: Can run from main loop without ThreadPool:
        ///   while (true) {
        ///       if (USB.NumDevice != 0) USB.OnInterrupt();
        ///       // ... render frame ...
        ///   }
        /// </summary>
        static void LoopPoll() {
            for (; ; )
            {
                if (USB.NumDevice != 0) {
                    USB.OnInterrupt();
                } else {
                    ThreadPool.Schedule_Next();
                }
            }
        }
    }
}
