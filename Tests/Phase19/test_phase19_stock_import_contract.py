#!/usr/bin/env python3
"""Regression tests for the exact stock NativeAOT import inventory."""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Tools" / "Phase19"))

from phase19_runtime_audit import load_json, validate_stock_import_contract  # noqa: E402


def expect_rejected(stock: dict, contract: dict, required_detail: str) -> None:
    try:
        validate_stock_import_contract(stock, contract)
    except ValueError as error:
        if required_detail not in str(error):
            raise AssertionError(f"Expected rejection detail {required_detail!r}; got {error}") from error
    else:
        raise AssertionError(f"Import inventory unexpectedly accepted: {required_detail}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stock-manifest",
        type=Path,
        default=ROOT / "bin" / "UserManagedProof" / "managed-image-manifest.json",
    )
    args = parser.parse_args()

    contract = load_json(ROOT / "Tools" / "Phase19" / "stock-import-contract.json")
    stock = load_json(args.stock_manifest)
    result = validate_stock_import_contract(stock, contract)
    assert result["importCount"] == 132 and result["dllCount"] == 11
    print("PASS: stock import inventory matches exactly (132 imports across 11 DLLs)")

    initialize = contract["knownImportResolution"]["name"]
    assert contract["knownImportResolution"]["dll"].casefold() == "kernel32.dll"
    assert any(
        entry["dll"].casefold() == "kernel32.dll" and initialize in entry["names"]
        for entry in contract["imports"]
    )
    missing = copy.deepcopy(stock)
    kernel32 = next(entry for entry in missing["imports"] if entry["dll"].casefold() == "kernel32.dll")
    kernel32["names"].remove(initialize)
    expect_rejected(missing, contract, f"missing KERNEL32.dll!{initialize}")
    print("PASS: removing InitializeSListHead is rejected")

    replacement = copy.deepcopy(stock)
    kernel32 = next(entry for entry in replacement["imports"] if entry["dll"].casefold() == "kernel32.dll")
    kernel32["names"].remove(initialize)
    kernel32["names"].append("UnexpectedSameCountRegressionProbe")
    expect_rejected(replacement, contract, f"missing KERNEL32.dll!{initialize}")
    print("PASS: a same-count symbol replacement is rejected")

    unexpected = copy.deepcopy(stock)
    kernel32 = next(entry for entry in unexpected["imports"] if entry["dll"].casefold() == "kernel32.dll")
    kernel32["names"].append("UnexpectedPhase19RegressionProbe")
    expect_rejected(unexpected, contract, "unexpected KERNEL32.dll!UnexpectedPhase19RegressionProbe")
    print("PASS: an unreviewed extra import is rejected")

    pal = load_json(ROOT / "Tools" / "Phase19" / "pal-contract.json")
    pal_symbols = [
        symbol["name"]
        for category in pal["categories"]
        for symbol in category["symbols"]
    ]
    assert len(pal_symbols) == 20 and initialize not in pal_symbols
    print("PASS: Windows SList import remains outside the 20-symbol guideXOS PAL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
