"""Compare every staged source file with its RDSK v1 payload."""
import argparse
import json
from pathlib import Path
from qualify_package import inventory, read_ramdisk, sha, tree_hash

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("image", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
source = inventory(args.source)
entries = {name: sha(data) for name, data in read_ramdisk(args.image).items()}
if source != entries:
    raise SystemExit("RDSK inventory differs from staged source")
record = {"schema": "APP_MODEL_RDSK_INVENTORY/v1", "files": entries, "treeSha256": tree_hash(entries)}
args.output.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"RDSK_INVENTORY_MATCH={len(entries)}; TREE_SHA256={record['treeSha256']}")
