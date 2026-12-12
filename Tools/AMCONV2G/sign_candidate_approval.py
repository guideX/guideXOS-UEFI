#!/usr/bin/env python3
"""Sign a proposed AMCONV3B candidate approval after owner authorization."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import validate_candidate_packages as trust


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True, help="approved record JSON")
    parser.add_argument("--private-key", type=Path, required=True, help="Ed25519 PEM private key")
    parser.add_argument("--key-id", required=True, help="owner-enrolled key ID")
    parser.add_argument("--output", type=Path, required=True, help="new detached approval envelope")
    args = parser.parse_args()

    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:
        raise SystemExit(
            "Install the pinned dependency with: python -m pip install -r "
            "Tools/AMCONV2G/requirements-candidate-approval.txt"
        ) from exc

    trusted = trust._load_trusted_approval_keys()
    if args.key_id not in trusted:
        raise SystemExit(f"key is not enrolled in the owner-authorized keyring: {args.key_id}")
    record, _ = trust._read_json_object(args.record)
    trust._validate_approval_record(record, args.key_id)

    private_key = serialization.load_pem_private_key(args.private_key.read_bytes(), password=None)
    if not isinstance(private_key, Ed25519PrivateKey):
        raise SystemExit("private key must be Ed25519")
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    if public_bytes != trusted[args.key_id]:
        raise SystemExit("private key does not match the enrolled owner key")

    signature = private_key.sign(trust.canonical_json(record))
    envelope = {
        "schema": trust.APPROVAL_ENVELOPE_SCHEMA,
        "record": record,
        "signature": {
            "algorithm": "Ed25519",
            "key_id": args.key_id,
            "value_base64": base64.b64encode(signature).decode("ascii"),
        },
    }
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite existing approval: {args.output}")
    args.output.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Signed approval envelope created: {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
