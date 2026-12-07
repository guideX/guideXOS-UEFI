# UEFI xHCI Diagnostic ISO1 v1.2

ISO1 v1.2 packages the standalone xHCI probe from source branch
`codex/mi8-xhci-source`, commit `ff9b29bd42f50221c80157e914236e1dd22f4004`.
This source commit is pinned in an isolated worktree so later documentation
commits do not change artifact provenance.
It is a hardware diagnostic distribution, not a guideXOS UEFI operating
system release. v1.2 fixes the HCSPARAMS2 scratchpad Hi/Lo field order,
validates BCD HCIVERSION, the 1024-interrupter limit, and the xECP pointer
against the trusted BAR aperture, and reports raw and decoded capabilities.
The PCI BAR base and width mismatch failures remain separately reported.
Hardware access remains read-only.

## Inputs and build dependencies

The verified input is `out/iso1/input-v1.2/guideXOS-XhciProbe.efi`, SHA-256
`D5A3CA47FB250F4839B80CC01A559E7B29378082A3F058BC270C3863600D92E0`.
The launcher embeds the exact bytes and starts the probe from memory. Its
source is Tools/XhciIso1/launcher.c.

Build the launcher on Windows with Python 3 and MinGW-w64 GCC:

    .\Tools\XhciIso1\build_launcher.ps1

The default compiler path is C:\mingw64\bin\x86_64-w64-mingw32-gcc.exe.
The script checks the source checkout, branch, commit, probe hash, compiler,
and generated EFI PE structure. It records compiler provenance and the
empty-import-table check in the launcher sidecar.

Build the ISO under Linux or WSL2 with Python 3, Git, dpkg-deb, xorriso,
dosfstools, and mtools. On Ubuntu 24.04, dpkg-deb is included with the base
dpkg tools:

    sudo apt-get update
    sudo apt-get install xorriso dosfstools mtools

Example from WSL, after building the launcher:

    python3 Tools/XhciIso1/build_iso1.py \
      --source-checkout /mnt/d/dev/guideXOSUEFI_OPUS_XHCI_ISO1_MI8_SOURCE \
      --probe-efi out/iso1/input-v1.2/guideXOS-XhciProbe.efi \
      --boot-efi out/iso1/input-v1.2/BOOTX64-ISO1-v1.2.EFI \
      --boot-metadata out/iso1/input-v1.2/BOOTX64-ISO1-v1.2.EFI.build.json \
      --version-tag 1.2

The script fails if a required tool, source artifact, launcher, or sidecar is
missing or has a different recorded hash. It refuses to overwrite a versioned
ISO, USB package, manifest, README, or build directory. Use a new
--version-tag for each new output. The manifest records source commit,
artifact and output hashes, third-party versions, FAT boot-image settings,
and structural verification.

## Boot design

The ISO has an El Torito EFI platform entry (0xEF) with no emulation. Its
FAT16 boot image is 31 MiB, within the El Torito 16-bit load-sector limit. The
image contains EFI/BOOT/BOOTX64.EFI and EFI/BOOT/PROBE.EFI; the latter is the
original verified executable. The boot launcher carries and starts the same
probe from memory, so it does not need to read a filesystem or storage device
after firmware starts it.

After the diagnostic exits, the launcher waits indefinitely for a key. The
result remains visible for inspection and photography until that key is
pressed, after which the launcher returns to firmware. The launcher does not
access or modify internal storage, PCI configuration, controller registers,
or firmware variables. The v1.2 diagnostic retains the read-only hardware
access contract while showing raw and decoded capability fields.

The USB preparation package is a directory tree for an already FAT32-formatted
removable volume. Copy its EFI directory to the root of a dedicated blank
volume. The ISO is optical media only: it has no MBR/GPT hybrid layout and
must not be raw-written to USB. Do not format media, overwrite a bootloader,
change boot order, or add a firmware boot entry.

## Boot instructions

### QEMU/OVMF

Use split OVMF code and a disposable copy of its variable store. Keep the ISO
read-only and enable QEMU snapshot mode. Example:

    .\Tools\XhciIso1\qemu_smoke.ps1

The v1.2 run passed with QEMU 11.0.0 and OVMF. The script starts QEMU with a
virtual qemu-xhci controller, read-only ISO CD-ROM, read-only OVMF code, and
a copied variable-store file in its own qualification directory. It captures
the display without sending keyboard input and records firmware, QEMU, and
image hashes. Manual inspection confirmed the corrected output remained on
screen at the launcher's key prompt. The report and captures are in
`out/iso1/qualification-v1.2/`.

The script's default paths use the QEMU 11 package layout on this development
machine. Override QemuPath, FirmwarePath, and VarsTemplatePath for other
installations. QEMU/OVMF boot success verifies the emulated boot path only.
It does not establish compatibility with SARAH_DT, SPARE_CAR_PC, or an ASUS
VivoBook.

### Optical media

Burn the ISO as an image to CD/DVD and select its UEFI optical-media entry
from the firmware's one-time boot menu. Do not use file-copy mode.

### USB removable media

Use a dedicated removable drive that is already FAT32 formatted and contains
no files to preserve. Copy the package's EFI directory to the volume root,
then select that device's UEFI removable-media entry. The package is not an
image to flash, and ISO-to-USB conversion is not required.

## Safety and qualification

The diagnostic preserves the existing no-write restrictions: it does not
write PCI configuration, size BARs by writing, reset or take over xHCI, enable
bus mastering, perform DMA, change ports, alter firmware boot variables, or
access internal storage. BAR base and width failures remain separately
reported. No QAC is run by this workstream.

The launcher and diagnostic are unsigned. Firmware with Secure Boot enabled
may refuse them. ISO1 does not make a Secure Boot compatibility claim.
The v1.1 package completed read-only capability discovery on SPARE_CAR_PC;
see `docs/modern-input/MI8_PHYSICAL_CAPABILITY_DECODER_VALIDATION.md` for the
captured values and limits. The v1.2 ISO SHA-256 is
`24DCC93A345B42D94D857EBD252A6DBF38386F1F452BA21AE67032593F208AE7`.
Physical boot qualification of v1.2 is pending.
The next test is a one-time boot from
optical media or a dedicated prepared FAT32 removable volume on each target
machine, recording firmware mode, Secure Boot state, visible diagnostic
result, and returned key behavior. Do not automatically write or flash any
physical USB device.
