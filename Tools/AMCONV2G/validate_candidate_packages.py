#!/usr/bin/env python3
"""Validate and identify two isolated offline AMCONV2G ESP candidates."""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
from datetime import datetime
import hashlib
import json
import re
import stat
import struct
from pathlib import Path


FILES = {"EFI/BOOT/BOOTX64.EFI", "kernel.elf", "ramdisk.img"}
BASELINE_KERNEL = "55F7952552A9F0E97B3072E60A824ABD4A3DB18C1EF0B71EA71B8EC65950C33E"
ACCEPTED_LOADER = "C185B725E46D5D2E0E6F441D69B3578AD987FEC238152F60FD59657069DE78C9"
RDSK_SHA256 = {
    "candidate-a": "B11822A04AE5BE3A0C858851ECD3BC3C2C8EDCA7C9A4157A1753E0E8C080785E",
    "candidate-b": "18AC75ABEA193CD2F80E08D13A0558646303580131EC6847000E9CEAD7D15BD4",
}
APPROVAL_ENVELOPE_SCHEMA = "guidexos-amconv3b-candidate-approval-envelope/v1"
APPROVAL_RECORD_SCHEMA = "guidexos-amconv3b-candidate-approval/v1"
APPROVAL_KEYRING_SCHEMA = "guidexos-amconv3b-approval-keyring/v1"
TRUSTED_APPROVAL_KEYS_PATH = Path(__file__).with_name("candidate_approval_keys.json")
AUDIT_FIELDS = {
    "phase",
    "variant",
    "build_equals_staged",
    "descriptor_equals_executable",
    "allowlist_equals_executable",
    "ramdisk_equals_source",
    "classification",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def validate_efi_loader(data: bytes) -> None:
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError("EFI loader is not a PE image")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset + 24 > len(data) or data[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise ValueError("EFI loader has no PE signature")
    machine, _, _, _, _, optional_size, _ = struct.unpack_from(
        "<HHIIIHH", data, pe_offset + 4
    )
    optional_offset = pe_offset + 24
    if optional_offset + optional_size > len(data) or optional_size < 70:
        raise ValueError("EFI loader has a truncated optional header")
    magic = struct.unpack_from("<H", data, optional_offset)[0]
    subsystem = struct.unpack_from("<H", data, optional_offset + 68)[0]
    if (machine, magic, subsystem) != (0x8664, 0x20B, 10):
        raise ValueError(
            "EFI loader must be AMD64 PE32+ with EFI application subsystem"
        )


def validate_kernel(data: bytes) -> tuple[int, int]:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("kernel is not an ELF image")
    if data[4:7] != bytes((2, 1, 1)):
        raise ValueError("kernel must be ELF64 little-endian version 1")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data, 0)
    _, kind, machine, version, entry, phoff, _, _, ehsize, phentsize, phnum, *_ = header
    if (kind, machine, version, ehsize, phentsize) != (2, 62, 1, 64, 56):
        raise ValueError("kernel must be ELF64 ET_EXEC EM_X86_64")
    if phoff + phentsize * phnum > len(data):
        raise ValueError("kernel program header table is out of bounds")

    loads: list[tuple[int, int, int]] = []
    for index in range(phnum):
        segment = struct.unpack_from("<IIQQQQQQ", data, phoff + index * phentsize)
        kind, flags, offset, address, _, file_bytes, memory_bytes, alignment = segment
        if kind == 1:
            if offset + file_bytes > len(data) or memory_bytes < file_bytes:
                raise ValueError(f"kernel PT_LOAD {index} is out of bounds")
            if alignment != 0x1000 or offset % alignment != address % alignment:
                raise ValueError(f"kernel PT_LOAD {index} has invalid alignment")
            loads.append((flags, address, memory_bytes))
        elif kind in (2, 3):
            raise ValueError("kernel must not require dynamic or interpreter segments")
    if not loads or not any(
        flags & 1 and address <= entry < address + memory_bytes
        for flags, address, memory_bytes in loads
    ):
        raise ValueError("kernel entry must lie inside an executable PT_LOAD")
    return entry, len(loads)


def tree_hash(esp: Path) -> tuple[str, list[dict[str, object]]]:
    items = []
    tree = hashlib.sha256()
    for relative in sorted(FILES):
        path = esp.joinpath(*relative.split("/"))
        item = {
            "path": relative,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        items.append(item)
        tree.update(
            relative.encode("utf-8")
            + b"\0"
            + str(item["bytes"]).encode("ascii")
            + b"\0"
            + str(item["sha256"]).encode("ascii")
            + b"\n"
        )
    return tree.hexdigest().upper(), items


def build_manifest(name: str, root: Path, kernel_sha: str,
                   audit_csv: Path) -> dict[str, object]:
    version = 1 if name == "candidate-a" else 2
    esp = root / name / "ESP"
    if not esp.is_dir():
        raise ValueError(f"{name}: missing ESP directory: {esp}")
    actual = {path.relative_to(esp).as_posix() for path in esp.rglob("*") if path.is_file()}
    if actual != FILES:
        raise ValueError(f"{name}: ESP file set is {sorted(actual)}")

    loader = esp / "EFI" / "BOOT" / "BOOTX64.EFI"
    kernel = esp / "kernel.elf"
    ramdisk = esp / "ramdisk.img"
    validate_efi_loader(loader.read_bytes())
    validate_kernel(kernel.read_bytes())
    if sha256(loader) != ACCEPTED_LOADER:
        raise ValueError(f"{name}: EFI loader differs from accepted loader")
    actual_kernel_sha = sha256(kernel)
    if actual_kernel_sha != kernel_sha:
        raise ValueError(f"{name}: staged kernel hash does not match fresh kernel")
    if actual_kernel_sha == BASELINE_KERNEL:
        raise ValueError(f"{name}: stale baseline kernel was staged")
    if sha256(ramdisk) != RDSK_SHA256[name]:
        raise ValueError(f"{name}: RDSK image differs from the accepted versioned image")
    header = ramdisk.read_bytes()[:64]
    if len(header) < 8 or header[:4] != b"RDSK":
        raise ValueError(f"{name}: ramdisk is not an RDSK image")
    if struct.unpack_from("<I", header, 4)[0] != version:
        raise ValueError(f"{name}: expected RDSK v{version}")
    entry, load_count = validate_kernel(kernel.read_bytes())
    esp_hash, file_rows = tree_hash(esp)
    if not audit_csv.is_file():
        raise ValueError(f"{name}: managed artifact audit CSV is missing")

    return {
        "candidate": name,
        "status": "offline package ready for guest testing",
        "guest_boot_claimed": False,
        "diagnostic_mode": "AppRuntime",
        "rdsk_version": version,
        "elf": {
            "class": 64,
            "endianness": "little",
            "type": "ET_EXEC",
            "machine": "EM_X86_64",
            "entry": f"0x{entry:016X}",
            "load_segments": load_count,
            "entry_in_executable_load_segment": True,
            "dynamic_or_interpreter_segments": 0,
            "sha256": actual_kernel_sha,
        },
        "loader_sha256": sha256(loader),
        "ramdisk_sha256": sha256(ramdisk),
        "esp_tree_sha256": esp_hash,
        "files": file_rows,
        "validation": {
            "production_pipeline": "fresh NativeAOT kernel built in an isolated copy of build.ps1; Candidate A assembled with the retained RDSK v1 image, then Candidate B assembled with kernel/conversion/ramdisk steps skipped using the same fresh kernel and retained RDSK v2 image",
            "managed_artifact_audit": "41/41 descriptor, build/staging, ramdisk/staging, and compiled allowlist",
            "candidate_audit_csv": str(audit_csv.resolve()),
        },
    }


def _json_no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def _read_json_object(path: Path) -> tuple[dict[str, object], bytes]:
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_no_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid UTF-8 JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"expected a JSON object in {path}")
    return value, raw


def _is_reparse_point(path: Path) -> bool:
    if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
        return True
    try:
        details = path.lstat()
    except OSError:
        return False
    attributes = getattr(details, "st_file_attributes", 0)
    return bool(attributes & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT on Windows.


def _require_regular_unlinked_file(path: Path, description: str) -> None:
    try:
        details = path.lstat()
    except OSError as exc:
        raise ValueError(f"{description} is missing or unreadable: {path}") from exc
    if _is_reparse_point(path) or not stat.S_ISREG(details.st_mode):
        raise ValueError(f"{description} must be a regular, non-reparse file: {path}")
    if getattr(details, "st_nlink", 1) != 1:
        raise ValueError(f"{description} must not be a hard-linked file: {path}")


def _validate_esp_contents(esp: Path, candidate: str) -> None:
    if _is_reparse_point(esp) or not esp.is_dir():
        raise ValueError(f"{candidate}: ESP root must be a regular directory")
    files: set[str] = set()
    directories: set[str] = set()
    for path in esp.rglob("*"):
        relative = path.relative_to(esp).as_posix()
        if _is_reparse_point(path):
            raise ValueError(f"{candidate}: ESP contains a symlink or reparse point: {relative}")
        if path.is_dir():
            directories.add(relative)
        elif path.is_file():
            _require_regular_unlinked_file(path, f"{candidate} ESP file {relative}")
            files.add(relative)
        else:
            raise ValueError(f"{candidate}: ESP contains a non-file entry: {relative}")
    if files != FILES:
        raise ValueError(f"{candidate}: ESP file set is {sorted(files)}")
    if directories != {"EFI", "EFI/BOOT"}:
        raise ValueError(f"{candidate}: ESP directory set is {sorted(directories)}")


def _require_sha256(value: object, field: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9A-F]{64}", value):
        raise ValueError(f"{field} must be an uppercase 64-character SHA-256")
    return value


def _validate_approval_record(record: object, key_id: str) -> dict[str, object]:
    if not isinstance(record, dict):
        raise ValueError("approval record must be a JSON object")
    expected = {
        "schema",
        "version",
        "approval_id",
        "status",
        "approved_at_utc",
        "approver_key_id",
        "source",
        "runtime_provenance",
        "build",
        "managed_artifact_audit",
        "candidates",
    }
    if set(record) != expected:
        raise ValueError("approval record has an unexpected or missing field")
    if (
        record["schema"] != APPROVAL_RECORD_SCHEMA
        or type(record["version"]) is not int
        or record["version"] != 1
    ):
        raise ValueError("unsupported candidate approval record schema")
    if record["status"] != "approved":
        raise ValueError("candidate approval record is not approved")
    if not isinstance(record["approval_id"], str) or not record["approval_id"].strip():
        raise ValueError("approval_id must be a non-empty string")
    if record["approver_key_id"] != key_id:
        raise ValueError("approval record approver does not match the signing key")
    timestamp = record["approved_at_utc"]
    if not isinstance(timestamp, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp
    ):
        raise ValueError("approved_at_utc must use YYYY-MM-DDTHH:MM:SSZ")
    try:
        datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ValueError("approved_at_utc is not a valid UTC timestamp") from exc

    source = record["source"]
    if not isinstance(source, dict) or set(source) != {"app_model_commit"}:
        raise ValueError("source must identify the exact APP_MODEL commit")
    commit = source["app_model_commit"]
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("source.app_model_commit must be a 40-character Git commit")

    runtime = record["runtime_provenance"]
    if not isinstance(runtime, dict) or set(runtime) != {
        "kernel_nativeaot_packages", "managed_artifact_packages", "managed_artifact_source",
    }:
        raise ValueError("runtime_provenance must bind kernel and managed-artifact runtimes")
    for group_name in ("kernel_nativeaot_packages", "managed_artifact_packages"):
        packages = runtime[group_name]
        if not isinstance(packages, list) or not packages:
            raise ValueError(f"runtime_provenance.{group_name} must be non-empty")
        package_names: set[str] = set()
        for package in packages:
            if not isinstance(package, dict) or set(package) != {"id", "version", "sha256"}:
                raise ValueError(f"each {group_name} entry must bind id, version, and SHA-256")
            package_id = package["id"]
            version = package["version"]
            if not isinstance(package_id, str) or not package_id.strip():
                raise ValueError(f"{group_name} package id must be non-empty")
            if package_id in package_names:
                raise ValueError(f"duplicate {group_name} package id: {package_id}")
            package_names.add(package_id)
            if not isinstance(version, str) or not version.strip():
                raise ValueError(f"{group_name} package {package_id} must have a version")
            _require_sha256(package["sha256"], f"{group_name} package {package_id} SHA-256")
    managed_source = runtime["managed_artifact_source"]
    if not isinstance(managed_source, dict) or set(managed_source) != {
        "status", "source_commit", "expected_modified_files", "matched_modified_files",
        "mismatch", "evidence_sha256",
    }:
        raise ValueError("managed_artifact_source must bind the source-lock audit result")
    source_commit = managed_source["source_commit"]
    if not isinstance(source_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("managed_artifact_source.source_commit must be a Git commit")
    expected_files = managed_source["expected_modified_files"]
    matched_files = managed_source["matched_modified_files"]
    if (
        type(expected_files) is not int
        or type(matched_files) is not int
        or expected_files < 1
        or matched_files != expected_files
        or managed_source["status"] != "verified"
        or managed_source["mismatch"] is not None
    ):
        raise ValueError("managed-artifact runtime source provenance is unresolved")
    _require_sha256(managed_source["evidence_sha256"], "managed artifact source audit SHA-256")

    build = record["build"]
    if not isinstance(build, dict) or set(build) != {"configuration", "toolchain", "evidence_sha256"}:
        raise ValueError("build must bind configuration, toolchain, and evidence identities")
    if not isinstance(build["configuration"], str) or not build["configuration"].strip():
        raise ValueError("build.configuration must be non-empty")
    toolchain = build["toolchain"]
    if not isinstance(toolchain, dict) or not toolchain:
        raise ValueError("build.toolchain must be a non-empty object")
    if any(not isinstance(value, str) or not value.strip() for value in toolchain.values()):
        raise ValueError("build.toolchain values must be non-empty strings")
    evidence = build["evidence_sha256"]
    if not isinstance(evidence, dict) or not evidence:
        raise ValueError("build.evidence_sha256 must be a non-empty object")
    for name, digest in evidence.items():
        _require_sha256(digest, f"build evidence {name} SHA-256")

    audit = record["managed_artifact_audit"]
    if not isinstance(audit, dict) or set(audit) != {"candidate-a", "candidate-b"}:
        raise ValueError("managed_artifact_audit must identify both candidate audit files")
    for candidate, details in audit.items():
        if not isinstance(details, dict) or set(details) != {
            "csv_sha256", "row_count", "descriptor_agreement", "build_staging_agreement",
            "ramdisk_staging_agreement", "compiled_allowlist_agreement",
        }:
            raise ValueError(f"{candidate}: managed audit has an unexpected or missing field")
        _require_sha256(details["csv_sha256"], f"{candidate} audit CSV SHA-256")
        if any(type(details[key]) is not int or details[key] != 41 for key in (
            "row_count", "descriptor_agreement", "build_staging_agreement",
            "ramdisk_staging_agreement", "compiled_allowlist_agreement",
        )):
            raise ValueError(f"{candidate}: managed artifact audit is not 41/41")

    candidates = record["candidates"]
    if not isinstance(candidates, dict) or set(candidates) != {"candidate-a", "candidate-b"}:
        raise ValueError("approval must bind Candidate A and Candidate B")
    for candidate, identity in candidates.items():
        if not isinstance(identity, dict) or set(identity) != {
            "rdsk_version", "loader_sha256", "kernel_sha256", "rdsk_sha256",
            "esp_tree_sha256", "managed_audit_sha256",
        }:
            raise ValueError(f"{candidate}: candidate identity has an unexpected or missing field")
        expected_version = 1 if candidate == "candidate-a" else 2
        if type(identity["rdsk_version"]) is not int or identity["rdsk_version"] != expected_version:
            raise ValueError(f"{candidate}: approval has the wrong RDSK version")
        for field in ("loader_sha256", "kernel_sha256", "rdsk_sha256", "esp_tree_sha256"):
            _require_sha256(identity[field], f"{candidate} {field}")
        _require_sha256(identity["managed_audit_sha256"], f"{candidate} managed audit SHA-256")
        if identity["managed_audit_sha256"] != audit[candidate]["csv_sha256"]:
            raise ValueError(f"{candidate}: audit identity differs from the signed audit record")
    if candidates["candidate-a"]["kernel_sha256"] != candidates["candidate-b"]["kernel_sha256"]:
        raise ValueError("Candidate A and B must bind the same kernel identity")
    return record


def _load_trusted_approval_keys() -> dict[str, bytes]:
    _require_regular_unlinked_file(TRUSTED_APPROVAL_KEYS_PATH, "candidate approval keyring")
    keyring, _ = _read_json_object(TRUSTED_APPROVAL_KEYS_PATH)
    if keyring.get("schema") != APPROVAL_KEYRING_SCHEMA or set(keyring) != {"schema", "keys"}:
        raise ValueError("unsupported candidate approval keyring schema")
    rows = keyring["keys"]
    if not isinstance(rows, list):
        raise ValueError("candidate approval keyring keys must be an array")
    if not rows:
        raise ValueError("no owner-authorized candidate approval keys are enrolled")
    result: dict[str, bytes] = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"key_id", "public_key_base64", "sha256"}:
            raise ValueError("candidate approval key entry has an unexpected or missing field")
        key_id = row["key_id"]
        if not isinstance(key_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", key_id):
            raise ValueError("candidate approval key_id has an invalid format")
        if key_id in result:
            raise ValueError(f"duplicate candidate approval key_id: {key_id}")
        try:
            public_key = base64.b64decode(row["public_key_base64"], validate=True)
        except (binascii.Error, TypeError) as exc:
            raise ValueError(f"{key_id}: invalid Ed25519 public key encoding") from exc
        if len(public_key) != 32:
            raise ValueError(f"{key_id}: Ed25519 public key must be 32 bytes")
        if hashlib.sha256(public_key).hexdigest().upper() != _require_sha256(
            row["sha256"], f"{key_id} public key SHA-256"
        ):
            raise ValueError(f"{key_id}: public key SHA-256 does not match its keyring entry")
        result[key_id] = public_key
    return result


def load_signed_approval(approval_path: Path, output_root: Path) -> tuple[dict[str, object], str, str, str]:
    approval_path = approval_path.resolve()
    output_root = output_root.resolve()
    try:
        approval_path.relative_to(output_root)
    except ValueError:
        pass
    else:
        raise ValueError("approval record must be stored outside the candidate package root")
    if not approval_path.is_file():
        raise ValueError(f"candidate approval file is missing: {approval_path}")
    _require_regular_unlinked_file(approval_path, "candidate approval file")
    envelope, raw = _read_json_object(approval_path)
    if set(envelope) != {"schema", "record", "signature"} or envelope["schema"] != APPROVAL_ENVELOPE_SCHEMA:
        raise ValueError("unsupported candidate approval envelope")
    signature = envelope["signature"]
    if not isinstance(signature, dict) or set(signature) != {"algorithm", "key_id", "value_base64"}:
        raise ValueError("candidate approval signature has an unexpected or missing field")
    if signature["algorithm"] != "Ed25519":
        raise ValueError("candidate approval signature must use Ed25519")
    key_id = signature["key_id"]
    if not isinstance(key_id, str):
        raise ValueError("candidate approval signature key_id must be a string")
    if not isinstance(envelope["record"], dict) or envelope["record"].get("approver_key_id") != key_id:
        raise ValueError("candidate approval record and signature key IDs differ")
    trusted_keys = _load_trusted_approval_keys()
    if key_id not in trusted_keys:
        raise ValueError(f"candidate approval key is not owner-authorized: {key_id}")
    try:
        signature_bytes = base64.b64decode(signature["value_base64"], validate=True)
    except (binascii.Error, TypeError) as exc:
        raise ValueError("candidate approval signature has invalid Base64") from exc
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise ValueError(
            "candidate approval verification requires cryptography; install the pinned "
            "Tools/AMCONV2G/requirements-candidate-approval.txt dependency"
        ) from exc
    try:
        Ed25519PublicKey.from_public_bytes(trusted_keys[key_id]).verify(
            signature_bytes, canonical_json(envelope["record"])
        )
    except (InvalidSignature, ValueError) as exc:
        raise ValueError("candidate approval signature verification failed") from exc
    record = _validate_approval_record(envelope["record"], key_id)
    return (
        record,
        hashlib.sha256(canonical_json(record)).hexdigest().upper(),
        hashlib.sha256(signature_bytes).hexdigest().upper(),
        hashlib.sha256(raw).hexdigest().upper(),
    )


def validate_managed_audit(path: Path, approved_sha256: str) -> None:
    if not path.is_file():
        raise ValueError(f"managed artifact audit CSV is missing: {path}")
    if sha256(path) != approved_sha256:
        raise ValueError(f"managed artifact audit CSV differs from approved identity: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not AUDIT_FIELDS.issubset(reader.fieldnames):
            raise ValueError(f"managed artifact audit CSV has incomplete columns: {path}")
        rows = list(reader)
    if len(rows) != 41:
        raise ValueError(f"managed artifact audit CSV has {len(rows)} rows; expected 41")
    identities: set[tuple[str, str]] = set()
    for row in rows:
        identity = (row["phase"], row["variant"])
        if identity in identities:
            raise ValueError(f"managed artifact audit CSV repeats {identity}")
        identities.add(identity)
        if row["classification"].casefold() != "match" or any(
            row[column].casefold() != "true"
            for column in (
                "build_equals_staged",
                "descriptor_equals_executable",
                "allowlist_equals_executable",
                "ramdisk_equals_source",
            )
        ):
            raise ValueError(f"managed artifact audit CSV contains a failed row: {identity}")


def build_approved_manifest(
    name: str,
    root: Path,
    audit_csv: Path,
    record: dict[str, object],
    approval_record_sha256: str,
    approval_signature_sha256: str,
    approval_envelope_sha256: str,
) -> dict[str, object]:
    version = 1 if name == "candidate-a" else 2
    esp = root / name / "ESP"
    _validate_esp_contents(esp, name)

    identity = record["candidates"][name]
    audit_identity = record["managed_artifact_audit"][name]
    validate_managed_audit(audit_csv, audit_identity["csv_sha256"])
    _require_regular_unlinked_file(root / "kernel.elf", f"{name} fresh kernel")
    _require_regular_unlinked_file(audit_csv, f"{name} managed artifact audit CSV")
    loader = esp / "EFI" / "BOOT" / "BOOTX64.EFI"
    kernel = esp / "kernel.elf"
    ramdisk = esp / "ramdisk.img"
    validate_efi_loader(loader.read_bytes())
    validate_kernel(kernel.read_bytes())
    if sha256(loader) != identity["loader_sha256"]:
        raise ValueError(f"{name}: EFI loader differs from signed candidate approval")
    actual_kernel_sha = sha256(kernel)
    if actual_kernel_sha != sha256(root / "kernel.elf"):
        raise ValueError(f"{name}: staged kernel hash does not match fresh kernel")
    if actual_kernel_sha == BASELINE_KERNEL:
        raise ValueError(f"{name}: stale baseline kernel was staged")
    if actual_kernel_sha != identity["kernel_sha256"]:
        raise ValueError(f"{name}: kernel differs from signed candidate approval")
    if sha256(ramdisk) != identity["rdsk_sha256"]:
        raise ValueError(f"{name}: RDSK image differs from signed candidate approval")
    with ramdisk.open("rb") as stream:
        header = stream.read(64)
    if len(header) < 8 or header[:4] != b"RDSK":
        raise ValueError(f"{name}: ramdisk is not an RDSK image")
    if struct.unpack_from("<I", header, 4)[0] != version:
        raise ValueError(f"{name}: expected RDSK v{version}")
    entry, load_count = validate_kernel(kernel.read_bytes())
    esp_hash, file_rows = tree_hash(esp)
    if esp_hash != identity["esp_tree_sha256"]:
        raise ValueError(f"{name}: ESP tree differs from signed candidate approval")

    return {
        "candidate": name,
        "status": "offline package ready for guest testing",
        "guest_boot_claimed": False,
        "diagnostic_mode": "AppRuntime",
        "rdsk_version": version,
        "trust_generation": "new-generation/v1",
        "approval": {
            "status": "owner-approved",
            "approval_id": record["approval_id"],
            "approver_key_id": record["approver_key_id"],
            "app_model_commit": record["source"]["app_model_commit"],
            "approval_record_sha256": approval_record_sha256,
            "approval_signature_sha256": approval_signature_sha256,
            "approval_envelope_sha256": approval_envelope_sha256,
        },
        "elf": {
            "class": 64,
            "endianness": "little",
            "type": "ET_EXEC",
            "machine": "EM_X86_64",
            "entry": f"0x{entry:016X}",
            "load_segments": load_count,
            "entry_in_executable_load_segment": True,
            "dynamic_or_interpreter_segments": 0,
            "sha256": actual_kernel_sha,
        },
        "loader_sha256": sha256(loader),
        "ramdisk_sha256": sha256(ramdisk),
        "esp_tree_sha256": esp_hash,
        "files": file_rows,
        "validation": {
            "production_pipeline": "versioned candidate approval validated before manifest generation",
            "managed_artifact_audit": "41/41 descriptor, build/staging, ramdisk/staging, and compiled allowlist",
            "candidate_audit_csv_sha256": audit_identity["csv_sha256"],
            "source_commit": record["source"]["app_model_commit"],
            "build_identity": record["build"],
            "runtime_provenance": record["runtime_provenance"],
        },
    }


def validate_new_generation_packages(
    output_root: Path,
    audit_a: Path,
    audit_b: Path,
    approval_file: Path,
    check_only: bool,
) -> list[dict[str, object]]:
    root = output_root.resolve()
    record, record_sha, signature_sha, envelope_sha = load_signed_approval(approval_file, root)
    candidates = []
    for name, audit in (("candidate-a", audit_a), ("candidate-b", audit_b)):
        candidates.append((
            name,
            build_approved_manifest(
                name, root, audit, record, record_sha, signature_sha, envelope_sha
            ),
        ))
    rendered = {
        name: json.dumps(manifest, indent=2) + "\n"
        for name, manifest in candidates
    }
    manifest_paths = {name: root / name / "package-manifest.json" for name, _ in candidates}
    if check_only:
        for name, _ in candidates:
            path = manifest_paths[name]
            if not path.is_file() or path.read_text(encoding="utf-8") != rendered[name]:
                raise ValueError(f"{name}: package manifest differs from approved contents")
    else:
        existing = [str(path) for path in manifest_paths.values() if path.exists()]
        if existing:
            raise ValueError(f"refusing to overwrite existing package manifests: {existing}")
        for name, _ in candidates:
            manifest_paths[name].write_text(rendered[name], encoding="utf-8", newline="\n")
    return [manifest for _, manifest in candidates]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--audit-a", type=Path, required=True)
    parser.add_argument("--audit-b", type=Path, required=True)
    parser.add_argument(
        "--approval-file",
        type=Path,
        help="validate a separately signed new-generation approval instead of historical pins",
    )
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    root = args.output_root.resolve()
    if args.approval_file:
        manifests = validate_new_generation_packages(
            root, args.audit_a, args.audit_b, args.approval_file, args.check_only
        )
        for manifest in manifests:
            print(
                f"{manifest['candidate']}: PASS; trust={manifest['trust_generation']}; "
                f"approval={manifest['approval']['approval_id']}; "
                f"kernel={manifest['elf']['sha256']}; "
                f"ESP tree={manifest['esp_tree_sha256']}"
            )
        return 0
    kernel_sha = sha256(root / "kernel.elf")

    for name, audit in (("candidate-a", args.audit_a), ("candidate-b", args.audit_b)):
        manifest = build_manifest(name, root, kernel_sha, audit)
        manifest_path = root / name / "package-manifest.json"
        rendered = json.dumps(manifest, indent=2) + "\n"
        if args.check_only:
            if not manifest_path.is_file() or manifest_path.read_text(encoding="utf-8") != rendered:
                raise ValueError(f"{name}: package manifest differs from validated contents")
        else:
            if manifest_path.exists():
                raise ValueError(f"{name}: refusing to overwrite {manifest_path}")
            manifest_path.write_text(rendered, encoding="utf-8", newline="\n")
        print(
            f"{name}: PASS; RDSK v{manifest['rdsk_version']}; "
            f"kernel={kernel_sha}; ESP tree={manifest['esp_tree_sha256']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
