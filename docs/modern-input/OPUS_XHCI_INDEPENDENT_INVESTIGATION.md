# OPUS-XHCI-1 — Independent xHCI BAR Investigation

**Outcome:** `OPUS_XHCI_DIAGNOSTIC_READY`

**Investigation date:** 2026-12-05 (America/Los_Angeles)

**Starting source branch:** `MODERN_INPUT`

**Starting HEAD:** `f41a59f3ee3f84d361cd25910398579ab91463d7`
**Investigation branch:** `OPUS_XHCI_DIAGNOSTIC`

## 1. Repository and source provenance

The recovered checkout at `D:\dev\guideXOSUEFI_MODERN_INPUT` was independently
checked before source changes. It was clean, on `MODERN_INPUT`, and at the
verified `origin/MODERN_INPUT` HEAD shown above. `git fsck --full --no-reflogs`
passed. The ten historical Modern Input commits and the complete 290-commit
ancestry were present. No prior Opus branch or worktree existed. The historical
MI7-R3 EFI executable was not tracked and was not reconstructed from Git.

Work was done in the isolated worktree
`D:\dev\guideXOSUEFI_OPUS_XHCI_DIAGNOSTIC`, created at that exact HEAD on
`OPUS_XHCI_DIAGNOSTIC`. The recovered checkout was not switched or edited.
Generated output is isolated under `out\opus-xhci-1\`.

## 2. Existing evidence reviewed

Reviewed the complete standalone probe in `Tools/XhciProbe/`, kernel discovery
in `Kernel/Drivers/XhciDiscovery.cs`, initialization and handoff use in
`Kernel/Misc/USB.cs`, the shared parser in
`guideXOSBootLoader/pci_resource_parser.h`, firmware collection and handoff in
the bootloader, the ABI fixture, and all four hosted regression suites. Also
reviewed `MI6_STANDALONE_UEFI_XHCI_PROBE.md`,
`MI6_PHYSICAL_TEST_PROCEDURE.md`, `MI7_HARDWARE_CAPABILITY_RESULTS.md`, and
`MI7_SARAH_DT_BAR0_INVESTIGATION.md`.

Recorded SARAH_DT evidence is Intel `8086:06ED` at `0000:00:14.0`. The
successful `GetBarAttributes()` QWORD descriptor was reported as type `0x8A`,
length `0x002B`, memory, granularity `32`, minimum `0xE1020000`, maximum
`0xFFFF`, translation `0`, and length `0x10000`. MI7-R2 parsed the descriptor
after the alignment-mask correction, then failed the resource gate. MI7-R3
reported that its remaining checks were BAR base and width equality, but its
physical capture omitted BAR0/BAR1 configuration values. No SARAH_DT raw PCI
BAR value or exact failure comparison has been supplied.

## 3. Independent architectural findings

The pipeline is: enumerate `EFI_PCI_IO_PROTOCOL` handles; read BDF and PCI
identity/class; select class `0C/03/30`; read command, header type, BAR0 and
BAR1 when BAR0 says 64-bit; query BAR0 with `GetBarAttributes()`; parse and
validate the returned resource; compare decoded PCI base and width to the
firmware resource; require PCI memory decoding enabled; then read only the
bounded xHCI capability registers through `EFI_PCI_IO_PROTOCOL.Mem.Read`.
Failures before the final step prevent all capability reads.

The common PCI BAR decode is sound: bit 0 separates I/O from memory; memory
type bits `00b` mean 32-bit and `10b` mean 64-bit; the address is formed from
`BAR0 & 0xFFFFFFF0`, with BAR1 appended as the high DWORD only for a 64-bit
BAR. A 64-bit BAR whose assigned address is below 4 GiB still has 64-bit
encoding. Its high DWORD may be zero; that does not turn it into a 32-bit BAR.
The low address mask correctly removes the BAR type and prefetch bits. I/O and
reserved memory encodings are rejected.

UEFI 2.11 §14.2 and Table 14.2 define `GetBarAttributes()` QWORD descriptor
granularity `32` and `64` as the memory request width. The same table says
this protocol interpretation differs from ACPI's ordinary address-space
granularity meaning. Therefore the suspected error—treating ACPI granularity
as the BAR's native width—is not present in the current validator when the
descriptor came from `EFI_PCI_IO_PROTOCOL.GetBarAttributes()`. Comparing that
UEFI granularity with BAR0's 32/64-bit encoding is correct. See the [UEFI PCI
Bus Support specification](https://uefi.org/specs/UEFI/2.11/14_Protocols_PCI_Bus_Support.html#qword-address-space-descriptor)
and [ACPI 6.5, QWord Address Space Descriptor](https://uefi.org/specs/ACPI/6.5/06_Device_Configuration.html#qword-address-space-descriptor).

`GetBarAttributes()` returns a resource list for the caller to release.
EDK II's `PciIoGetBarAttributes` places `PciBar[BarIndex].BaseAddress` in
`AddrRangeMin`, `PciBar[BarIndex].Length` in `AddrLen`, and
`PciBar[BarIndex].Alignment` in `AddrRangeMax`; it reports granularity from
the BAR encoding. Thus SARAH_DT's `0xFFFF` is consistent with EDK II's
alignment-mask convention for a 64 KiB BAR. The parser validates either a
checked inclusive end or a power-of-two alignment mask consistent with base
and length; it does not accept an arbitrary maximum. See [EDK II PciIo.c,
PciIoGetBarAttributes](https://github.com/tianocore/edk2/blob/master/MdeModulePkg/Bus/Pci/PciBusDxe/PciIo.c#L1882-L1930)
and [UEFI GetBarAttributes](https://uefi.org/specs/UEFI/2.11/14_Protocols_PCI_Bus_Support.html#efi-pci-io-protocol-getbarattributes).

The `Mem.Read` call uses BAR index zero, a DWORD access, a bounded offset and
count one, as required by the [UEFI PCI I/O Mem.Read interface](https://uefi.org/specs/UEFI/2.11/14_Protocols_PCI_Bus_Support.html#efi-pci-io-protocol-mem-read).
It reads xHCI capability offsets `0x00` through `0x18`, plus `HCCPARAMS2`
at `0x1C` for controller interface version 1.1 or later. It checks the
reported aperture before each read and validates `CAPLENGTH`, register
alignment and decoded doorbell/runtime ranges. It does not read operational
registers.

The xHCI specification requires a Type 0 PCI header and describes BAR0/BAR1
as the MMIO base-address pair used to enable 64-bit addressing (§5.2.1). The
probe rejects other PCI header types and reports the observed BAR encoding.
The available capture is not enough to determine whether SARAH_DT's BAR0 is
32-bit or 64-bit. The exact specification wording is in the [Intel xHCI
specification, §5.2.1](https://www.intel.com/content/dam/www/public/us/en/documents/technical-specifications/extensible-host-controler-interface-usb-xhci.pdf#page=371).

## 4. Confirmed defects

No defect was demonstrated in the production resource parser, kernel BAR
decoder, or base/width agreement rule. In particular, there is no evidence
that the validator should equate an ACPI-form granularity field with PCI BAR
width; the UEFI protocol explicitly assigns this granularity its width
meaning. There is also no evidence justifying relaxation of strict base,
width, translation, aperture, flag, or address-range checks. No shared
bootloader or kernel code was changed.

The confirmed MI7-R3 limitation was diagnostic: a failed BAR gate did not
include raw PCI BAR0/BAR1 values, config-read statuses, the complete raw
firmware resource, and separately reported base and width comparisons in the
same capture. That omission left the physical cause unresolved. This change
closes that observability gap.

## 5. Hypotheses requiring physical verification

The likely remaining causes are:

1. **Width mismatch:** raw BAR0 identifies a 64-bit memory BAR (BAR1 supplies
   its upper DWORD), while the firmware descriptor reports `UEFI-width=32`;
   or the reverse. A below-4-GiB base does not distinguish these cases.
2. **Base mismatch:** the correctly decoded PCI BAR base differs from the
   firmware descriptor minimum.
3. **Another post-parser check:** the new output also exposes prefetchability,
   command memory-decode state, raw descriptor fields, range interpretation,
   translation, and the exact first failure stage, so an assumption in the
   old report can be disproved by the next capture.

None is established from the current evidence. The physical test has not been
run for this build.

## 6. PCI BAR agreement analysis

The descriptor itself is internally consistent as reported: a 64 KiB
aperture at `0xE1020000`, zero translation, and alignment mask `0xFFFF`.
That establishes the firmware range but says nothing about the raw BAR
encoding or the independently decoded PCI BAR base. The crucial additional
observations are the full BAR0 raw DWORD and, if BAR0's memory type is 64-bit,
the full BAR1 raw DWORD. Together they provide the BAR type bits, prefetch
bit, decoded base, and encoded width. The firmware granularity is printed
beside those values. Separate comparisons make a same-base/width-failure
capture unambiguous from a base-failure capture.

The strict agreement rule remains. A malformed or unavailable config read,
unsupported BAR type, mismatch, invalid descriptor, or disabled memory
decode blocks capability access. The probe does not infer success from a
matching base alone.

## 7. Diagnostic changes

The standalone probe now reports, per controller:

- BDF, IDs and class; header type, command value and their read statuses.
- Raw BAR0 and BAR1 when BAR1 is relevant, per-read EFI status, encoding kind,
  decoded base, encoded width and prefetch bit.
- Raw `GetBarAttributes()` status separately from local descriptor-query /
  cleanup outcome; supported attributes when returned; descriptor type,
  length, flags, raw granularity, min/max/length/translation, checked range
  end, and whether maximum is interpreted as an inclusive end or EDK II mask.
- Separate PCI-versus-firmware width and base `PASS`/`FAIL` values, summary
  gates, the first failure stage/status, and whether capability reads were
  attempted.
- Capability values only after all BAR and memory-decode gates pass.

Unavailable values are labeled as such and read failures retain their EFI
status; failed reads are not displayed as meaningful zero values. The
diagnostic continues to collect the independent firmware resource after
config-read failures, where possible, but does not read MMIO unless every
required validation passes. The output header notes optional UEFI Shell
`StdOut` redirection. The shell parameter protocol is specified to provide a
standard-output file handle that can differ from console output ([UEFI Shell
Specification, EFI_SHELL_PARAMETERS_PROTOCOL](https://uefi.org/sites/default/files/resources/UEFI_Shell_Spec_2_0.pdf#page=62)).
Launch normally for a screen/photo; shell `>` redirection is optional for a
text file.

The core now keeps the protocol's `GetBarAttributes()` EFI status distinct
from parser, descriptor-release and other local query outcomes. It also
records each PCI config read independently, classifies the BAR encoding,
and stores width/base comparisons before deciding whether MMIO is permitted.
Hosted coverage includes configuration failures, matching and mismatching
bases and widths, 64-bit BARs below 4 GiB, invalid BAR types, prefetch policy,
memory-decode state, descriptor failures, query status, failed capability
reads, range bounds, and read-only behavior.

## 8. Shared-code changes

None. In particular, the shared parser and kernel's production validation
rules were not relaxed or modified. The standalone probe now mirrors the
kernel's existing rejection of a prefetchable BAR0, so its resource gate does
not report a BAR usable when the current kernel contract would reject it.
This is a project compatibility policy, not a newly asserted xHCI-specific
prefetchability rule. Firmware/controller combinations using prefetchable
BAR0 remain unsupported by the current kernel path and are reported safely.

## 9. Hosted regression results

All four requested regression suites passed on the isolated branch after the
final source edit:

| Suite | Result |
| --- | ---: |
| Standalone UEFI probe | PASS — 24 cases, 148 assertions |
| PCI resource descriptor parser | PASS — 39 assertions |
| Firmware/kernel handoff ABI | PASS — 149 assertions |
| C# xHCI discovery | PASS — 141 assertions |
| **Total** | **PASS — 477 assertions** |

No assertion was removed or weakened. The new tests preserve the historical
453-assertion baseline and add 24 assertions across standalone BAR-read and
validation paths plus the below-4-GiB 64-bit BAR discovery case.

## 10. EFI executable and identity

Built from this isolated source tree with Visual Studio 18 Community MSBuild
18.11.1, Release x64, and the checkout's EDK II headers. Build passed with
zero errors and one EDK II header warning (`C4162`, `_ReturnAddress`).

| Check | Result |
| --- | --- |
| Path | `out\opus-xhci-1\guideXOS-XhciProbe.efi` |
| Size | 40,960 bytes |
| SHA-256 | `199075FEF7B2154DA985D1C1750474AD3D29556B2379CA86D7F2C72DFDE10AB6` |
| Machine / architecture | `0x8664`, AMD64 PE32+ |
| Subsystem | `10`, EFI Application |
| Entry point | RVA `0x00007970`, executable `.text` |
| Imports / COM descriptor | Empty / empty |
| Certificate table | Empty; unsigned |
| Structural verifier | PASS |

This is a new artifact identity. It is not claimed to be byte-identical to
the absent historical MI7-R3 EFI file.

## 11. Remaining hardware safety concerns

The image is strictly read-only with respect to PCI and xHCI controller
state. Source inspection found only PCI configuration reads, one
`GetBarAttributes()` query with its returned pool buffer released, and fixed
BAR0 `Mem.Read` calls after validation. There are no PCI configuration or
controller MMIO writes, BAR sizing writes, resets, ownership changes, bus
master enablement, DMA setup, operational-register writes, ring setup, port
power manipulation, USB enumeration, or boot-variable operations. Console
and optional shell stdout writes carry diagnostic text only. No QEMU or QAC
was run, and no physical hardware was accessed.

UEFI `GetBarAttributes()` does not return a byte count with its resource-list
pointer. The parser accepts only one fixed-size QWORD descriptor plus End
Tag, checks its advertised shape, parses it while allocated, and frees it.
As with any consumer of this interface, it cannot independently prove the
allocation's byte length before reading the protocol-provided list. This
interface limitation remains; unsupported list shapes fail closed.

## 12. Expected next physical output

For the known SARAH_DT descriptor, a width-mismatch result should look like
this (raw BAR values below are placeholders, not observed values):

```text
PCI 0000:00:14.0 id=8086:06ED class=0C/03/30
  BAR0 raw=<full DWORD> kind=Memory64 read=EFI_SUCCESS
  BAR1 raw=<full DWORD> read=EFI_SUCCESS
  BAR0 decode=<decoded base> width=64 prefetch=no
  GetBarAttributes=EFI_SUCCESS
  Descriptor=0x8A len=0x002B type=0x00 flags=0x00/0x00 gran=0x0000000000000020 UEFI-width=32
  FW min=0x00000000E1020000 max=0x000000000000FFFF len=0x0000000000010000
  FW translation=0x0000000000000000 range-end=0x00000000E102FFFF
  Max interpretation=EDK II alignment mask
  BAR width agreement=FAIL PCI=64 FW=32
  BAR base agreement=PASS PCI=0x00000000E1020000 FW=0x00000000E1020000
  Gates: PCI-MEM=PASS BAR-config=PASS BAR-agree=FAIL FW-resource=FAIL
  Capability reads=NOT ATTEMPTED
  First failure=BAR0 resource width disagrees with PCI BAR0
```

If instead the width line passes and the base line fails, the output will
show both base values and `First failure=BAR resource base mismatch`. In both
cases no capability read occurs. If BAR0 or BAR1 config access fails, its raw
value is `unavailable`, the full EFI status is shown, the firmware descriptor
is still reported when available, and capability reads remain unattempted.
If every gate passes, the probe prints the bounded capability-register
summary. The exact physical base, raw BAR values and success/failure outcome
must come from the next capture.

## 13. Recommended next implementation step

Verify the SHA-256 above against the EFI file copied to test media. On
SARAH_DT, run the image once from the UEFI Shell while recording the display.
For a text record instead, run `fsN:\guideXOS-XhciProbe.efi > xhci.txt` from
the mapped USB volume, replacing `fsN` with the actual shell mapping. Capture
the entire controller block, especially raw BAR0/BAR1, config-read statuses,
decoded width/base, descriptor granularity/minimum, the two agreement lines,
and first failure. Do not proceed to kernel changes until that observation
identifies which predicate fails. If width is the mismatch, compare the raw
BAR encoding with firmware's UEFI granularity; if base is the mismatch,
trace firmware BAR assignment / translation; if the probe reaches capability
reads, preserve those values and review later mapping behavior separately.

The same generic image may then be run on the ASUS VivoBook and AIDA_LPT
through their existing one-time safe launch procedures. No machine-specific
exceptions were added. Their firmware behavior remains untested; the probe
retains fail-closed handling for unsupported headers, BAR encodings,
descriptor shapes, translations, attributes, ranges and capability bounds.
