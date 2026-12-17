"""Offline contract checks for future resolver traces. No guest execution."""
import hashlib
import json
from pathlib import Path

EVENTS = ("image_admitted", "process_started", "runtime_initialized",
          "resolver_entered", "pal_lookup_attempted", "pal_result_returned",
          "resolver_returned", "positive_lookup", "cached_lookup",
          "missing_symbol_returned_null", "missing_symbol_exception",
          "error_state_restored", "process_terminated", "resources_released")


def validate_trace(trace, admission):
    """Require observed events from reviewed instrumentation and one clean lifetime.

    The caller must independently authenticate the trace and its instrumentation.
    This function checks trace content only.
    """
    if trace.get("diagnostic") != "experimental-resolver-v1":
        raise ValueError("wrong diagnostic")
    if trace.get("imageSha256") != admission["imageSha256"]:
        raise ValueError("wrong image")
    if trace.get("launches") != 1 or trace.get("fault") or trace.get("timeout"):
        raise ValueError("invalid lifecycle")
    if trace.get("returnCode") != 0 or trace.get("exitCode") != 0:
        raise ValueError("unexpected result")
    if trace.get("events") != list(EVENTS):
        raise ValueError("missing, extra or unordered observations")
    return True


def verify_identity(root):
    directory = root / "Tools/Recovery4R5R5"
    record = json.loads((directory / "admission.json").read_text())
    image = root / record["sourceImage"]
    if hashlib.sha256(image.read_bytes()).hexdigest().upper() != record["imageSha256"]:
        raise ValueError("image mismatch")
    if hashlib.sha256(image.with_suffix(".gxmi").read_bytes()).hexdigest().upper() != record["descriptorSha256"]:
        raise ValueError("descriptor mismatch")
    source = (directory / "ExperimentalResolverIdentity.g.cs").read_text()
    for i in range(8):
        word = int.from_bytes(bytes.fromhex(record["imageSha256"])[4*i:4*i+4], "little")
        if f"Read(hash, {4*i}) == 0x{word:08X}U" not in source:
            raise ValueError("compiled identity source mismatch")
    return record
