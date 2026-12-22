"""Copy the verified R26 overlay into a clean, independent runtime clone."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

COMMIT = "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3"
MANIFEST_SHA256 = "ADD700C218342D55CCC14B80850AC9311BF247FFA4498CA315609E2B6C61E64D"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "clone", "manifest", "record"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    source, clone = args.source.resolve(), args.clone.resolve()
    if source == clone or source in clone.parents or clone in source.parents:
        raise SystemExit("Source and clone must be independent directories")
    if args.record.exists() or digest(args.manifest) != MANIFEST_SHA256:
        raise SystemExit("Existing record or unexpected manifest")
    if git(source, "rev-parse", "HEAD") != COMMIT or git(clone, "rev-parse", "HEAD") != COMMIT:
        raise SystemExit("Runtime commit mismatch")
    if git(clone, "status", "--porcelain", "--untracked-files=all"):
        raise SystemExit("Clone must be clean")
    entries = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    paths = []
    for entry in entries:
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise SystemExit("Invalid overlay path")
        src, dst = (source / relative).resolve(), (clone / relative).resolve()
        if source not in src.parents or clone not in dst.parents or digest(src) != entry["sha256"]:
            raise SystemExit("Overlay identity mismatch: " + str(relative))
        paths.append((src, dst))
    for src, dst in paths:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if digest(dst) != digest(src):
            raise SystemExit("Copy verification failed: " + str(dst))
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(json.dumps({"commit": COMMIT, "manifestSha256": MANIFEST_SHA256,
        "source": str(source), "clone": str(clone), "files": len(paths)}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
