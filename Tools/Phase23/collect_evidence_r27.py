"""Record R27 output identities and read-only checkout preservation evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


def sha(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest().upper()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *args],
                                   text=True).strip()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    for name in ("output", "evidence", "runtime", "clone", "compiler", "linker", "library"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--pack-manifest", required=True, type=Path)
    parser.add_argument("--pack-sdk", required=True, type=Path)
    parser.add_argument("--checkout", action="append", default=[], type=Path)
    a = parser.parse_args()
    if a.evidence.exists():
        raise SystemExit("Evidence directory already exists")
    a.evidence.mkdir(parents=True)
    files = [{"path": p.relative_to(a.output).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
             for p in sorted(a.output.rglob("*")) if p.is_file()
             and not p.name.startswith(("process-", "process_", "inspect_"))]
    write(a.evidence / "artifacts.json", files)
    overlay = json.loads(Path("docs/evidence/R26/runtime-overlay-files.json").read_text(encoding="utf-8-sig"))
    for entry in overlay:
        if sha(a.runtime / entry["path"]) != entry["sha256"] or sha(a.clone / entry["path"]) != entry["sha256"]:
            raise SystemExit("R26 overlay mismatch: " + entry["path"])
    status = git(a.runtime, "status", "--porcelain=v1")
    pack = json.loads(a.pack_manifest.read_text(encoding="utf-8-sig"))
    if sha(a.pack_manifest) != "13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D":
        raise SystemExit("Retained pack manifest identity mismatch")
    pack_assets = []
    for asset in pack["assets"]:
        if sha(a.pack_sdk / asset["name"]) != asset["sha256"]:
            raise SystemExit("Retained pack asset mismatch: " + asset["name"])
        pack_assets.append({"name": asset["name"], "sha256": asset["sha256"]})
    staged = {}
    base = Path("src/coreclr/nativeaot/Runtime")
    for name in ("RuntimeInstance.cpp", "RuntimeInstance.h", "guidexos/code_registration_r25.h",
                 "guidexos/bounded_eh_r25.h", "guidexos/gc_metadata_r27.h",
                 "guidexos/bounded_gc_bits_r27.h"):
        staged[name] = sha(a.clone / base / name)
    checkouts = []
    for root in a.checkout:
        if root.exists():
            checkouts.append({"path": str(root), "head": git(root, "rev-parse", "HEAD"),
                              "status": git(root, "status", "--porcelain=v1")})
    write(a.evidence / "identities.json", {
        "runtimeHead": git(a.runtime, "rev-parse", "HEAD"),
        "cloneHead": git(a.clone, "rev-parse", "HEAD"),
        "runtimeStatusEntries": len(status.splitlines()),
        "runtimeStatusSha256": hashlib.sha256(status.encode()).hexdigest().upper(),
        "verifiedOverlayFiles": len(overlay),
        "overlayManifestSha256": sha(Path("docs/evidence/R26/runtime-overlay-files.json")),
        "stagedRuntimeFiles": staged,
        "retainedPackManifestSha256": sha(a.pack_manifest), "verifiedRetainedPackAssets": pack_assets,
        "compiler": {"path": str(a.compiler), "sha256": sha(a.compiler)},
        "linker": {"path": str(a.linker), "sha256": sha(a.linker)},
        "runtimeLibrary": {"path": str(a.library), "sha256": sha(a.library)},
        "checkouts": checkouts,
    })
    for relative in ("clone-record.json", "isolated-build/build-results.json",
                     "isolated-build/native-build.log", "isolated-build/focused-build.log",
                     "isolated-build/ilc-build.log", "isolated-build/pack-build.log",
                     "isolated-build/final-pack-build.log",
                     "isolated-link/link-results.json", "isolated-link/fixed.log",
                     "isolated-link/relocatable.log", "isolated-pack-link-final/link-results.json",
                     "isolated-pack-link-final/fixed.log", "isolated-pack-link-final/relocatable.log",
                     "coff-prepared/probe.json",
                     "gc-consumer-final/run.log", "pe-debug.log", "pe-release.log",
                     "managed-regressions.log", "regressions/results.json",
                     "regression-retry/results.json", "regression-retry/r23-debug.log",
                     "regression-retry/r23-release.log", "regression-retry/r24-debug.log",
                     "regression-retry/r24-release.log", "regressions/r25.log",
                     "regressions/eh25.log", "regressions/r26.log", "regressions/r21.log",
                     "regressions/unwind.log", "regressions/parse.log"):
        src = a.output / relative
        if src.is_file():
            shutil.copyfile(src, a.evidence / relative.replace("/", "__"))


if __name__ == "__main__":
    main()
