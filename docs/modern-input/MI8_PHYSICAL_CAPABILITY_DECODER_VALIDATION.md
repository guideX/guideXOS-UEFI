# MI8 — Physical Capability Discovery and Decoder Correction

## Outcome and scope

Outcome: **MI8_CAPABILITY_DECODER_CORRECTED**. The SPARE_CAR_PC xHCI
capability read was a physical, read-only discovery pass. It did not establish
USB/HID initialization, controller ownership, or post-ExitBootServices
behavior. The decoder correction and v1.2 package are ready for the next
physical qualification run.

No PCI configuration, BAR sizing, xHCI operational-register, port, firmware
boot-variable, or storage writes were added. No controller reset, bus-master
enablement, DMA, or USB/HID initialization was added.

## SPARE_CAR_PC physical evidence

The successful v1.1 FAT32 USB-package run reported:

| Observation | Value |
| --- | --- |
| PCI handles scanned / xHCI controllers | 15 / 1 |
| PCI BAR0 | 0xF7C20000, 64-bit, 0x10000-byte aperture |
| PCI memory / firmware BAR / firmware resource checks | PASS / PASS / PASS |
| Capability-register reads | PASS |
| HCIVERSION / CAPLENGTH | 0x0100 / 0x80 |
| Device slots / root ports / interrupters | 32 / 21 / 8 |
| Context size / 64-bit addressing | 32 bytes / supported |
| HCSPARAMS2 | 0x84000054 |
| Scratchpad count shown by v1.1 | 512 (incorrect) |
| Scratchpad count from the specified field layout | 16 |
| Launcher result retention | PASS |

This is evidence that validated reads returned capability data on
SPARE_CAR_PC. The scratchpad count was misdecoded in that run; all other
physical observations above are retained as reported. The v1.1 observation
does not prove controller initialization or input-device operation.

## Root cause and reference check

Both production decoders reversed the HCSPARAMS2 scratchpad fields:

- Bits 25:21 are Scratchpad Buffers Hi.
- Bit 26 is Scratchpad Restore (SPR).
- Bits 31:27 are Scratchpad Buffers Lo.

The old code treated bits 31:27 as Hi and bits 25:21 as Lo. For
0x84000054, that makes the high value 16 and produces the erroneous count
512. The corrected calculation in both C++ and C# is:

    high = (hcsparams2 >> 21) & 0x1F
    low = (hcsparams2 >> 27) & 0x1F
    count = (high << 5) | low

The result for SPARE_CAR_PC is Hi=0, Lo=16, count=16. This matches the xHCI
specification and Linux's HCS_MAX_SCRATCHPAD macro. TianoCore EDK II's
HCSPARAMS2 bitfield independently confirms the Hi / SPR / Lo order.

## Capability audit

The audit covered CAPLENGTH and BCD HCIVERSION; HCSPARAMS1 slots, ports, and
interrupters; HCSPARAMS2 scratchpad Hi/Lo and SPR; HCSPARAMS3 U1/U2 fields;
HCCPARAMS1 context size, AC64, and xECP; and DBOFF / RTSOFF offsets.

Confirmed decoder and validation changes:

- Preserve raw header and capability words alongside decoded values.
- Reject malformed BCD HCIVERSION, zero CAPLENGTH, interrupter counts above
  1024, and SPR set with zero scratchpads.
- Convert xECP from dwords to a byte offset and require a nonzero pointer to
  fall within the trusted BAR aperture. The diagnostic does not traverse the
  extended-capability list.
- Validate DBOFF / RTSOFF alignment and bounds, while retaining the raw
  offsets for the report.
- Keep context-size, AC64, slot, port, and HCS3 U1/U2 decoding visible.

No speculative capability behavior was changed. Existing PCI BAR base and
width mismatch reporting remains distinct. The kernel C# decoder and its
diagnostic logging were updated with the same corrected scratchpad order and
the audited raw/decoded fields.

## Regression results

| Hosted suite | Result |
| --- | --- |
| Standalone probe | 26 cases, 160 assertions, 0 failures |
| PCI resource descriptor parser | 39 assertions passed |
| C++ firmware/kernel handoff ABI | 149 assertions passed |
| C# xHCI discovery | 166 assertions passed |
| Total | 514 assertions passed; prior baseline was 477 |

Scratchpad vectors include:

| HCSPARAMS2 input | Hi | Lo | Count |
| --- | ---: | ---: | ---: |
| 0x84000054 (SPARE_CAR_PC, SPR set) | 0 | 16 | 16 |
| 0x00000000 | 0 | 0 | 0 |
| 31 << 27 (Lo only) | 0 | 31 | 31 |
| 31 << 21 (Hi only) | 31 | 0 | 992 |
| 0x68A00000 (mixed) | 5 | 13 | 173 |
| 0xFBE00000 (maximum) | 31 | 31 | 1023 |

Tests also vary reserved bits, reject SPR with zero buffers, accept the
1024-interrupter limit and reject 1025, and check an xECP pointer at and
inside the BAR boundary.

## EFI and ISO1 v1.2 provenance

- Pinned source branch: codex/mi8-xhci-source
- Source commit: ff9b29bd42f50221c80157e914236e1dd22f4004
- Built EFI: out/mi8-efi-build-committed/guideXOS-XhciProbe.efi
- EFI SHA-256: D5A3CA47FB250F4839B80CC01A559E7B29378082A3F058BC270C3863600D92E0
- Packaged input: out/iso1/input-v1.2/guideXOS-XhciProbe.efi (same SHA-256)
- ISO1 v1.2: out/iso1/guideXOS-UEFI-XHCI-Diagnostic-ISO1-v1.2.iso
- ISO SHA-256: 24DCC93A345B42D94D857EBD252A6DBF38386F1F452BA21AE67032593F208AE7
- FAT32 USB preparation tree:
  out/iso1/guideXOS-UEFI-XHCI-Diagnostic-USB-ISO1-v1.2/
- Build manifest: out/iso1/BUILD-MANIFEST-ISO1-v1.2.json
- Manifest SHA-256: 308967B3E2E5743433EA173191FFF6A22968DF8B999E67F915EE2EF8890024EB
- README: out/iso1/README-ISO1-v1.2.txt
- README SHA-256: EE211D9FA3474977BE1029C5E0678EF4FCB796BD0B954821C2FD6E21AB7A8182

The EFI is AMD64 PE32+ EFI_APPLICATION with a valid executable entry point,
empty import directory, no COM descriptor, and no certificate table. The
manifest's structural verification passed for the launcher, embedded probe,
FAT16 El Torito EFI image, and ISO. The ISO is optical-media-only and is not
a raw-USB image.

## QEMU / OVMF

The isolated QEMU smoke run completed with
PASS_BOOT_AND_SCREEN_CAPTURE using QEMU 11.0.0, OVMF, q35, a virtual
qemu-xhci controller, a read-only ISO, a copied variable store, and snapshot
mode. Manual inspection of qemu-screen-12.png confirms the diagnostic output
and raw/decoded capability lines are visible and retained at the launcher's
key prompt. The report is
out/iso1/qualification-v1.2/QEMU-SMOKE-REPORT.json.

QEMU reported HCSPARAMS2=0x0000000F and zero scratchpads. This qualifies the
emulated boot and display path; the exact SPARE_CAR_PC word is covered by the
hosted regression suite. It does not replace physical v1.2 qualification.

## Preservation and remaining qualification

All 224 pre-existing regular files in the out/iso1 preservation snapshot
matched their recorded lengths and SHA-256 hashes after packaging. The v1.1
ISO, manifest, README, USB launcher, and USB probe each match their recorded
SHA-256 values. The preservation snapshot also contains 52 Linux symlink
entries whose targets Windows cannot hash directly.

The next physical test is a one-time UEFI boot of the v1.2 optical package or
the prepared EFI directory on a dedicated, already FAT32-formatted removable
volume. Record the displayed raw and decoded values and verify the result
screen remains available. Do not raw-write the ISO to USB or change boot
configuration. SARAH_DT's earlier PCI BAR qualification issue remains a
separate open hardware item.

## References

- [Intel xHCI Specification](https://www.intel.com/content/dam/www/public/us/en/documents/technical-specifications/extensible-host-controler-interface-usb-xhci.pdf), HCSPARAMS1/2/3, HCCPARAMS1, DBOFF, RTSOFF, and xECP fields (sections 5.3, 5.4 and 7.2).
- [Linux xhci-caps.h](https://github.com/torvalds/linux/blob/master/drivers/usb/host/xhci-caps.h), including HCS_MAX_SP_HI, HCS_MAX_SP_LO, and HCS_MAX_SCRATCHPAD.
- [TianoCore EDK II XhciReg.h](https://github.com/tianocore/edk2/blob/master/MdeModulePkg/Bus/Pci/XhciDxe/XhciReg.h), HCSPARAMS2 field order.
