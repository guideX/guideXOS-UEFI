#!/usr/bin/env python3
"""Replay the proposed, source-pinned Phase 26 GUIDEXOS resolver correction."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import subprocess
import sys
from pathlib import Path


PINNED_COMMIT = "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3"
SOURCE_PATH = "src/coreclr/nativeaot/System.Private.CoreLib/src/Internal/Runtime/CompilerHelpers/InteropHelpers.cs"
PINNED_BLOB_SHA1 = "6b246e4ee4567e2ff813bf26de6fbaa89ac2b34e"
PINNED_SOURCE_SHA256 = "6C1BEB27D5BEB17A97A5A2B39F149C8131E0A254F7A845EFE7C6E059E0EDED50"
PHASE23_SOURCE_SHA256 = "0B904E6C5720985A21DE7155D6DDB3DC84D6C8592A0FEDCCC2728395AE9B7274"
TRANSFORM_SHA256 = "2644DD4080365786ACA2F3E4F3970CB074C0D8BE6F317909366F2B9540BBE304"


class ReplayError(RuntimeError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def verify_transform(instructions: bytes) -> dict:
    actual = sha256(instructions)
    if actual != TRANSFORM_SHA256:
        raise ReplayError(f"Transform instructions hash mismatch: {actual}")
    try:
        spec = json.loads(instructions.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReplayError(f"Transform instructions are invalid JSON: {exc}") from exc
    if spec.get("schema") != "APP_MODEL_PHASE26_RESOLVER_TRANSFORM/v2":
        raise ReplayError("Unexpected transform schema.")
    if spec.get("version") != "phase26-resolver-correction-v2":
        raise ReplayError("Unexpected transform version.")
    if spec.get("inputSha256") != PHASE23_SOURCE_SHA256:
        raise ReplayError("Transform input identity does not match the pinned Phase 23 input.")
    return spec


def apply_transform(source: bytes, instructions: bytes) -> bytes:
    spec = verify_transform(instructions)
    actual_source_hash = sha256(source)
    if actual_source_hash != PHASE23_SOURCE_SHA256:
        raise ReplayError(f"Phase 23 source hash mismatch: {actual_source_hash}")
    if b"\r\n" not in source or source.replace(b"\r\n", b"").find(b"\n") != -1:
        raise ReplayError("Phase 23 source must use the authenticated CRLF representation.")
    text = source.decode("utf-8")
    normalized = text.replace("\r\n", "\n")
    for rule in spec.get("replacements", []):
        before = rule.get("find")
        after = rule.get("replace")
        if not isinstance(before, str) or not isinstance(after, str) or not before:
            raise ReplayError(f"Invalid replacement instruction: {rule.get('id', '<unnamed>')}")
        count = normalized.count(before)
        if count != 1:
            raise ReplayError(
                f"Replacement {rule.get('id', '<unnamed>')} expected one exact anchor; found {count}."
            )
        normalized = normalized.replace(before, after, 1)
    validate_corrected_source(normalized)
    return normalized.replace("\n", "\r\n").encode("utf-8")


def validate_corrected_source(source: str) -> None:
    source = source.replace("\r\n", "\n")
    required = (
        "[RuntimeImport(\"*\", \"PalGetProcAddress\")]",
        "private const int MaxGuidexosProcNameBytes = 255;",
        "if (hModule != new IntPtr(1))",
        "pTarget = ResolveGuidexosProcAddress(hModule, methodName);",
        "Marshal.SetLastPInvokeError(lastSystemError);",
        "finally",
    )
    missing = [item for item in required if item not in source]
    if missing:
        raise ReplayError(f"Corrected source is missing required contract text: {missing}")
    dispatch = source.index("pTarget = ResolveGuidexosProcAddress(hModule, methodName);")
    windows = source.index("#elif TARGET_WINDOWS\n            CharSet charSetMangling")
    if dispatch > windows:
        raise ReplayError("GUIDEXOS dispatch is not selected before the Windows resolver.")
    if "#if FEATURE_OBJCMARSHAL\n\n#if TARGET_GUIDEXOS" in source:
        raise ReplayError("GUIDEXOS dispatch is nested below FEATURE_OBJCMARSHAL.")
    if "#if TARGET_GUIDEXOS\n            int methodNameLength" not in source:
        raise ReplayError("GUIDEXOS resolver does not validate the name before PAL dispatch.")
    if "#elif TARGET_WINDOWS" not in source:
        raise ReplayError("Host Windows resolver branch is absent.")
    if "pTarget = Interop.Sys.GetProcAddress(hModule, methodName);" not in source:
        raise ReplayError("Host Unix resolver branch is absent.")


def git_source(runtime_root: Path) -> bytes:
    head = subprocess.run(
        ["git", "-C", str(runtime_root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != PINNED_COMMIT:
        raise ReplayError(f"Runtime HEAD mismatch: expected {PINNED_COMMIT}, got {head}")
    blob = subprocess.run(
        ["git", "-C", str(runtime_root), "rev-parse", f"{PINNED_COMMIT}:{SOURCE_PATH}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if blob != PINNED_BLOB_SHA1:
        raise ReplayError(f"Pinned Git blob mismatch: {blob}")
    raw = subprocess.run(
        ["git", "-C", str(runtime_root), "cat-file", "blob", blob],
        check=True,
        capture_output=True,
    ).stdout
    actual = sha256(raw)
    if actual != PINNED_SOURCE_SHA256:
        raise ReplayError(f"Pinned source hash mismatch: {actual}")
    if b"\r" in raw:
        raise ReplayError("Pinned Git source unexpectedly contains carriage returns.")
    phase23 = raw.replace(b"\n", b"\r\n")
    actual_phase23 = sha256(phase23)
    if actual_phase23 != PHASE23_SOURCE_SHA256:
        raise ReplayError(f"Phase 23 CRLF source hash mismatch: {actual_phase23}")
    return phase23


def write_stable(path: Path, data: bytes) -> None:
    if path.exists():
        existing = path.read_bytes()
        if existing != data:
            raise ReplayError(f"Refusing to overwrite non-identical existing artifact: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def replay(runtime_root: Path, output_dir: Path, instructions_path: Path) -> dict:
    instructions = instructions_path.read_bytes()
    spec = verify_transform(instructions)
    phase23 = git_source(runtime_root)
    corrected = apply_transform(phase23, instructions)
    patch = "".join(
        difflib.unified_diff(
            phase23.decode("utf-8").replace("\r\n", "\n").splitlines(keepends=True),
            corrected.decode("utf-8").replace("\r\n", "\n").splitlines(keepends=True),
            fromfile="a/" + SOURCE_PATH,
            tofile="b/" + SOURCE_PATH,
        )
    ).encode("utf-8")
    report = {
        "schema": "APP_MODEL_RECOVERY4R5_PHASE26_RESOLVER_REPLAY/v1",
        "transformVersion": spec["version"],
        "runtimeCommit": PINNED_COMMIT,
        "sourcePath": SOURCE_PATH,
        "pinnedGitBlobSha1": PINNED_BLOB_SHA1,
        "pinnedSourceSha256": PINNED_SOURCE_SHA256,
        "phase23InputSha256": sha256(phase23),
        "phase23InputBytes": len(phase23),
        "transformInstructionsSha256": sha256(instructions),
        "correctedSourceSha256": sha256(corrected),
        "correctedSourceBytes": len(corrected),
        "correctionPatchSha256": sha256(patch),
        "correctionPatchBytes": len(patch),
        "stableOutputInventory": [
            "InteropHelpers.phase23-input.cs",
            "InteropHelpers.phase26-resolver-v2.cs",
            "InteropHelpers.phase26-resolver-v2.patch",
            "replay.json",
        ],
        "sourceVerified": True,
    }
    write_stable(output_dir / "InteropHelpers.phase23-input.cs", phase23)
    write_stable(output_dir / "InteropHelpers.phase26-resolver-v2.cs", corrected)
    write_stable(output_dir / "InteropHelpers.phase26-resolver-v2.patch", patch)
    write_stable(
        output_dir / "replay.json",
        (json.dumps(report, indent=2) + "\n").encode("utf-8"),
    )
    return report


def main(argv: list[str] | None = None) -> int:
    repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-source-root", type=Path, default=repo / "out" / "rt")
    parser.add_argument(
        "--output-dir", type=Path, default=repo / "out" / "recovery4r5" / "replay"
    )
    parser.add_argument(
        "--instructions",
        type=Path,
        default=Path(__file__).with_name("phase26_resolver_v2.transform.json"),
    )
    args = parser.parse_args(argv)
    try:
        print(json.dumps(replay(args.runtime_source_root, args.output_dir, args.instructions), indent=2))
    except (OSError, subprocess.CalledProcessError, ReplayError) as exc:
        print(f"phase26 resolver replay failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
