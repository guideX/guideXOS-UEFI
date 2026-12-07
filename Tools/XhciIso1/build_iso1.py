#!/usr/bin/env python3
"""Build a reproducible standalone guideXOS xHCI diagnostic ISO1."""

from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE_COMMIT = "ff9b29bd42f50221c80157e914236e1dd22f4004"
SOURCE_BRANCH = "codex/mi8-xhci-source"
PROBE_SHA256 = "D5A3CA47FB250F4839B80CC01A559E7B29378082A3F058BC270C3863600D92E0"
BOOT_IMAGE_BYTES = 31 * 1024 * 1024


def fail(message: str) -> "NoReturn":
    raise SystemExit(message)


def run(command: list[str], *, env: dict[str, str] | None = None) -> str:
    try:
        result = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env=env)
    except FileNotFoundError as error:
        fail(f"Required build tool is missing: {command[0]} ({error})")
    except subprocess.CalledProcessError as error:
        fail(f"Command failed ({error.returncode}): {' '.join(command)}\n{error.stdout or ''}")
    return result.stdout or ""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def require_tools(names: list[str]) -> dict[str, str]:
    missing = [name for name in names if shutil.which(name) is None]
    if missing:
        fail("Missing packaging tool(s): " + ", ".join(missing) +
             ". On Ubuntu/WSL install the documented dependencies with: "
             "sudo apt-get update && sudo apt-get install xorriso dosfstools mtools")
    return {name: shutil.which(name) or name for name in names}


def git_value(repo: Path, *args: str) -> str:
    marker = repo / ".git"
    if marker.is_file():
        match = re.fullmatch(r"gitdir:\s*(.+)", marker.read_text(encoding="utf-8").strip())
        if not match:
            fail(f"Unrecognized worktree .git file: {marker}")
        git_dir_text = match.group(1).replace("\\", "/")
        drive_path = re.match(r"^([A-Za-z]):/(.*)$", git_dir_text)
        git_dir = (Path("/mnt") / drive_path.group(1).lower() / drive_path.group(2)
                   if drive_path else Path(git_dir_text))
        if not git_dir.is_dir():
            fail(f"Worktree Git metadata is not accessible: {git_dir}")
        command = ["git", "--git-dir", str(git_dir), "--work-tree", str(repo), *args]
    else:
        command = ["git", "-C", str(repo), *args]
    return run(command).strip()


def set_mtime(path: Path, epoch: int) -> None:
    os.utime(path, (epoch, epoch))


def package_versions(out_dir: Path) -> list[dict[str, str]]:
    names = {"xorriso", "dosfstools", "mtools", "libisoburn1t64",
             "libburn4t64", "libisofs6t64", "libreadline8t64"}
    versions: dict[str, str] = {}
    for deb in sorted((out_dir / ".toolcache" / "debs").glob("*.deb")):
        fields = run(["dpkg-deb", "-f", str(deb), "Package", "Version"]).splitlines()
        metadata = dict(line.split(":", 1) for line in fields if ":" in line)
        package, version = metadata.get("Package", "").strip(), metadata.get("Version", "").strip()
        if package in names and version:
            versions[package] = version
    return [{"package": name, "version": value} for name, value in sorted(versions.items())]


def readme_text(version: str) -> str:
    decoder_note = """Version 1.2 reports both raw and decoded capability words. It fixes the
HCSPARAMS2 scratchpad Hi/Lo field order, and rejects invalid BCD versions,
interrupter counts above 1024, invalid zero-count SPR, and out-of-range xECP.
The capability inspection remains read-only.

""" if version == "1.2" else ""
    return f"""guideXOS UEFI xHCI Hardware Diagnostic ISO1 v{version}

This is a standalone hardware diagnostic distribution, not a guideXOS UEFI
operating system release. It boots the verified guideXOS xHCI diagnostic from
the source commit recorded in BUILD-MANIFEST-ISO1-v{version}.json.

{decoder_note}The UEFI fallback launcher embeds the exact verified diagnostic and starts it from
memory, then waits indefinitely for a key after the diagnostic returns. This
keeps the result screen visible for inspection and photography. The USB
package also includes PROBE.EFI so the original diagnostic can be audited by
hash. The launcher does not open a filesystem, block device, or internal disk.

The diagnostic's existing contract is preserved: it performs read-only PCI
and bounded xHCI capability inspection, with no PCI configuration writes,
BAR sizing writes, controller reset, DMA, bus-master enablement, USB
controller takeover, port changes, or firmware boot-variable changes. PCI
BAR base and width mismatch failures remain separately reported.

Optical boot uses an El Torito EFI platform (0xEF) no-emulation entry backed by
a FAT16 EFI image. Burn this ISO as an image to CD/DVD and choose its UEFI
optical entry from the one-time firmware boot menu.

USB preparation: use a dedicated removable drive that is already FAT32
formatted and has no files to preserve. Copy the package's EFI directory to
the volume root. Firmware should start EFI/BOOT/BOOTX64.EFI through its
removable-media fallback. This ISO is not a hybrid USB disk image and must not
be raw-written to a USB device. Do not format a disk, overwrite an existing
bootloader, alter boot order, or create a firmware boot entry.

QEMU/OVMF: attach the ISO read-only as a CD-ROM and use x86-64 UEFI firmware.
Prefer split OVMF code and a disposable variable-store copy, with the ISO
attached read-only and -snapshot enabled. See docs/UEFI_XHCI_ISO1.md for the
repeatable QEMU command and firmware provenance. QEMU success proves only the
emulated boot path; physical hardware qualification is pending.

The launcher and diagnostic are unsigned. Secure Boot may reject them. Do not
disable Secure Boot or alter physical machine trust settings for ISO1.
"""


def main() -> int:
    if sys.platform != "linux":
        fail("Run this build script under Linux or WSL2; native Windows PowerShell is not supported.")
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    default_source_checkout = repo_root.parent / (repo_root.name + "_MI8_SOURCE")
    parser.add_argument("--source-checkout", type=Path,
                        default=Path(os.environ.get(
                            "GUIDEXOS_XHCI_SOURCE_CHECKOUT", default_source_checkout)))
    parser.add_argument("--source-commit", default=SOURCE_COMMIT)
    parser.add_argument("--source-branch", default=SOURCE_BRANCH)
    parser.add_argument("--probe-efi", type=Path,
                        default=repo_root / "out" / "iso1" / "input-v1.2" /
                        "guideXOS-XhciProbe.efi")
    parser.add_argument("--boot-efi", type=Path,
                        default=repo_root / "out" / "iso1" / "input-v1.2" /
                        "BOOTX64-ISO1-v1.2.EFI")
    parser.add_argument("--boot-metadata", type=Path,
                        default=repo_root / "out" / "iso1" / "input-v1.2" /
                        "BOOTX64-ISO1-v1.2.EFI.build.json")
    parser.add_argument("--out-dir", type=Path, default=repo_root / "out" / "iso1")
    parser.add_argument("--version-tag", default="1.2",
                        help="new output version, for example 1.2")
    parser.add_argument("--expected-sha256", default=PROBE_SHA256)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+\.[0-9]+", args.version_tag):
        fail("--version-tag must have the form MAJOR.MINOR (for example 1.2)")

    source_checkout, probe = args.source_checkout.resolve(), args.probe_efi.resolve()
    boot_efi, boot_metadata = args.boot_efi.resolve(), args.boot_metadata.resolve()
    out_dir = args.out_dir.resolve()
    if not source_checkout.is_dir():
        fail(f"Source checkout is missing: {source_checkout}")
    if not probe.is_file():
        fail(f"Verified source executable is missing: {probe}")
    if not boot_efi.is_file() or not boot_metadata.is_file():
        fail(f"UEFI launcher or its provenance sidecar is missing: {boot_efi}, {boot_metadata}")
    if not out_dir.is_dir():
        fail(f"Output directory must already exist: {out_dir}")

    source_head = git_value(source_checkout, "rev-parse", "HEAD")
    source_branch = git_value(source_checkout, "branch", "--show-current")
    if source_head != args.source_commit:
        fail(f"Source HEAD mismatch: expected {args.source_commit}, got {source_head}")
    if source_branch != args.source_branch:
        fail(f"Source branch mismatch: expected {args.source_branch}, got {source_branch}")
    actual_probe_hash = sha256_file(probe)
    if actual_probe_hash != args.expected_sha256.upper():
        fail(f"EFI SHA-256 mismatch: expected {args.expected_sha256.upper()}, got {actual_probe_hash}")

    launcher_meta = json.loads(boot_metadata.read_text(encoding="utf-8-sig"))
    if launcher_meta.get("source_commit") != source_head or \
            launcher_meta.get("embedded_probe_sha256") != actual_probe_hash:
        fail("UEFI launcher sidecar does not match the selected source commit and diagnostic hash")
    actual_boot_hash = sha256_file(boot_efi)
    if launcher_meta.get("launcher_sha256") != actual_boot_hash:
        fail("UEFI launcher sidecar hash does not match the selected launcher")
    if launcher_meta.get("output_pe_validation", {}).get("result") != "PASS":
        fail("UEFI launcher sidecar has no successful PE validation")

    tools = require_tools(["xorriso", "mkfs.fat", "mmd", "mcopy", "dpkg-deb"])
    verify_dir = Path(__file__).resolve().parent
    verify_script = verify_dir / "verify_iso1.py"
    efi_verifier = repo_root / "Tools" / "XhciProbe" / "verify_efi.py"
    if not verify_script.is_file() or not efi_verifier.is_file():
        fail("EFI/ISO verifier source is missing from this checkout")

    version = args.version_tag
    iso_name = f"guideXOS-UEFI-XHCI-Diagnostic-ISO1-v{version}.iso"
    usb_name = f"guideXOS-UEFI-XHCI-Diagnostic-USB-ISO1-v{version}"
    manifest_name = f"BUILD-MANIFEST-ISO1-v{version}.json"
    build_dir_name = f"build-v{version}"
    iso_path, usb_dir = out_dir / iso_name, out_dir / usb_name
    manifest_path, build_dir = out_dir / manifest_name, out_dir / build_dir_name
    readme_path = out_dir / f"README-ISO1-v{version}.txt"
    collisions = [path for path in (iso_path, usb_dir, manifest_path, build_dir, readme_path)
                  if path.exists()]
    if collisions:
        fail("Refusing to overwrite existing ISO1 output(s): " + ", ".join(map(str, collisions)))

    source_epoch = int(git_value(source_checkout, "show", "-s", "--format=%ct", args.source_commit))
    source_date_iso = dt.datetime.fromtimestamp(
        source_epoch, tz=dt.timezone.utc).isoformat().replace("+00:00", "Z")
    sys.path.insert(0, str(verify_dir.parent / "XhciProbe"))
    from verify_efi import verify as verify_efi  # noqa: E402
    boot_pe, probe_pe = verify_efi(boot_efi), verify_efi(probe)
    if boot_pe["result"] != "PASS" or probe_pe["result"] != "PASS":
        fail("EFI executable structural verification failed")

    xorriso_version = run([tools["xorriso"], "-version"]).splitlines()
    mkfs_help = run([tools["mkfs.fat"], "--help"]).splitlines()
    mkfs_version = [line.strip() for line in mkfs_help if line.strip().startswith("mkfs.fat ")]
    if not mkfs_version:
        mkfs_version = ["dosfstools version is recorded in package_versions"]
    mtools_version = run([tools["mcopy"], "-V"]).splitlines()
    build_dir.mkdir()
    iso_root = build_dir / "iso-root"
    (iso_root / "boot").mkdir(parents=True)
    boot_image = build_dir / "efiboot-fat16.img"
    with boot_image.open("xb") as stream:
        stream.truncate(BOOT_IMAGE_BYTES)
    run([tools["mkfs.fat"], "--invariant", "-F", "16", "-s", "1", "-n",
         "GUIDEXHCI", "-i", "58434831", str(boot_image)])
    run(["mmd", "-i", str(boot_image), "::/EFI"])
    run(["mmd", "-i", str(boot_image), "::/EFI/BOOT"])
    run(["mcopy", "-m", "-i", str(boot_image), str(boot_efi), "::/EFI/BOOT/BOOTX64.EFI"])
    run(["mcopy", "-m", "-i", str(boot_image), str(probe), "::/EFI/BOOT/PROBE.EFI"])
    from verify_iso1 import normalize_fat_timestamps  # noqa: E402
    normalize_fat_timestamps(boot_image, source_epoch)
    set_mtime(boot_image, source_epoch)
    shutil.copyfile(boot_image, iso_root / "boot" / "efiboot.img")
    iso_readme = iso_root / f"README-ISO1-v{version}.txt"
    iso_readme.write_text(readme_text(version), encoding="utf-8", newline="\n")
    for path in (iso_root / "boot" / "efiboot.img", iso_readme, iso_root / "boot", iso_root):
        set_mtime(path, source_epoch)

    iso_env = os.environ.copy()
    iso_env["SOURCE_DATE_EPOCH"] = str(source_epoch)
    run([tools["xorriso"], "-as", "mkisofs", "-iso-level", "3", "-r", "-J",
         "-V", "GUIDEXOS_XHCI1", "-A", f"guideXOS UEFI xHCI ISO1 v{version}",
         "-e", "boot/efiboot.img", "-no-emul-boot", "-o", str(iso_path), str(iso_root)],
        env=iso_env)

    usb_dir.mkdir()
    usb_boot = usb_dir / "EFI" / "BOOT"
    usb_boot.mkdir(parents=True)
    shutil.copyfile(boot_efi, usb_boot / "BOOTX64.EFI")
    shutil.copyfile(probe, usb_boot / "PROBE.EFI")
    usb_readme = usb_dir / f"README-ISO1-v{version}.txt"
    usb_readme.write_text(readme_text(version), encoding="utf-8", newline="\n")
    readme_path.write_text(readme_text(version), encoding="utf-8", newline="\n")
    for path in (usb_boot / "BOOTX64.EFI", usb_boot / "PROBE.EFI", usb_readme,
                 usb_boot, usb_boot.parent, usb_dir, readme_path):
        set_mtime(path, source_epoch)

    verification = json.loads(run([
        sys.executable, str(verify_script), "--iso", str(iso_path),
        "--boot-image", str(boot_image), "--efi", str(boot_efi),
        "--probe-efi", str(probe), "--usb-root", str(usb_dir),
    ]))
    tool_deb_versions = package_versions(out_dir)
    manifest = {
        "format": "guideXOS-UEFI-XHCI-Diagnostic-ISO1-v1", "version": version,
        "distribution": "Standalone UEFI hardware diagnostic; not a guideXOS UEFI OS release",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "reproducible_source_date_utc": source_date_iso,
        "source": {"checkout": str(source_checkout), "branch": source_branch,
                   "commit": source_head, "source_file": "Tools/XhciProbe/main.cpp",
                   "artifact_origin": "out/opus-xhci-1/guideXOS-XhciProbe.efi in verified source checkout"},
        "probe": {"file": "input/guideXOS-XhciProbe.efi", "bytes": probe.stat().st_size,
                  "sha256": actual_probe_hash, "pe_validation": probe_pe, "signed": False},
        "launcher": {
            "file": "input/" + boot_efi.name, "bytes": boot_efi.stat().st_size,
            "sha256": actual_boot_hash, "pe_validation": boot_pe, "build_metadata": launcher_meta,
            "signed": False,
            "behavior": "Loads the exact embedded probe from memory, starts it, then waits for a key indefinitely.",
            "storage_access": "No filesystem, block-device, or internal-storage protocol is opened by the launcher.",
        },
        "outputs": {
            "iso": {"file": iso_name, "bytes": iso_path.stat().st_size, "sha256": sha256_file(iso_path)},
            "readme": {"file": readme_path.name, "sha256": sha256_file(readme_path)},
            "usb_package": {"directory": usb_name, "fallback_path": "EFI/BOOT/BOOTX64.EFI",
                            "launcher_sha256": sha256_file(usb_boot / "BOOTX64.EFI"),
                            "probe_path": "EFI/BOOT/PROBE.EFI",
                            "probe_sha256": sha256_file(usb_boot / "PROBE.EFI")},
            "efi_boot_image": {
                "file": f"{build_dir_name}/efiboot-fat16.img", "bytes": boot_image.stat().st_size,
                "sha256": sha256_file(boot_image),
                "format": "FAT16, 31 MiB, 512-byte sectors, 1 sector per cluster",
                "iso_path": "/BOOT/EFIBOOT.IMG", "entrypoint": "/EFI/BOOT/BOOTX64.EFI",
                "probe_copy": "/EFI/BOOT/PROBE.EFI"},
            "verification": verification,
        },
        "boot_behavior": {
            "entry": "El Torito EFI platform 0xEF, no-emulation, backed by FAT16",
            "application": "UEFI fallback launcher starts the unchanged embedded diagnostic",
            "result_hold": "Indefinite until a key is pressed; then returns to firmware",
            "hybrid_usb_image": False},
        "third_party_provenance": {
            "iso_builder": {"tool": "xorriso", "version_output": xorriso_version,
                            "package_versions": tool_deb_versions},
            "fat_tools": {"mkfs.fat_version_output": mkfs_version,
                          "mtools_version_output": mtools_version},
            "launcher_compiler": {"compiler": launcher_meta["compiler"],
                                  "sha256": launcher_meta["compiler_sha256"],
                                  "version_output": launcher_meta["compiler_version"]},
            "package_source": "Ubuntu 24.04 Noble main packages from archive.ubuntu.com; exact versions listed above when available",
            "uefi_shell": "Not included; no Shell binary or startup script is required",
            "ovmf_for_smoke_test": "Recorded separately in qualification report"},
        "secure_boot": {
            "launcher_signed": False, "probe_signed": False,
            "compatibility": "Firmware configured for Secure Boot may reject these unsigned EFI applications."},
        "physical_qualification": "Pending; QEMU smoke testing does not establish hardware compatibility.",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": "PASS", "iso": str(iso_path),
                      "iso_sha256": manifest["outputs"]["iso"]["sha256"],
                      "usb_package": str(usb_dir), "manifest": str(manifest_path),
                      "verification": verification}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
