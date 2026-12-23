"""Prepare new file-backed media for QAC qualification. Never opens a device."""
import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "UEFIInstaller1"))
import create_candidate as candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--esp-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.output_dir.resolve(strict=True)
    if root != args.output_dir.absolute() or not root.is_dir():
        raise SystemExit("Use an existing canonical output directory.")
    media = root / "installer-media.img"
    target = root / "install-target.img"
    if media.exists() or target.exists():
        raise SystemExit("Refusing to replace existing images.")
    candidate._require_esp_sources(args.esp_dir)
    sectors = candidate.IMAGE_BYTES // candidate.SECTOR_SIZE
    layout = candidate.plan_layout(sectors)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        esp = Path(tmp) / "esp.img"
        candidate._release_iso_module().create_fat16_image(
            args.esp_dir.resolve(strict=True), esp, candidate.FAT_LABEL)
        if esp.stat().st_size != candidate.ESP_BYTES:
            raise SystemExit("Unexpected ESP size.")
        with media.open("xb+") as dest:
            dest.truncate(candidate.IMAGE_BYTES)
            candidate._write_gpt(dest, layout, sectors)
            dest.seek(layout["esp_first_lba"] * candidate.SECTOR_SIZE)
            with esp.open("rb") as src:
                shutil.copyfileobj(src, dest, 1024 * 1024)
            dest.flush()
            os.fsync(dest.fileno())
    with target.open("xb") as dest:
        dest.truncate(candidate.IMAGE_BYTES)
        dest.flush()
        os.fsync(dest.fileno())
    print("Created new installer media and blank disposable target.")


if __name__ == "__main__":
    main()
