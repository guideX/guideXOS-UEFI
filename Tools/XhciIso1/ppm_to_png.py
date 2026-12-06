#!/usr/bin/env python3
"""Convert the uncompressed P6 PPM frames emitted by QEMU screendump to PNG."""

from __future__ import annotations

import argparse
import struct
import zlib
from pathlib import Path


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def convert(source: Path, destination: Path) -> tuple[int, int]:
    data = source.read_bytes()
    parts = data.split(b"\n", 3)
    if len(parts) != 4 or parts[0] != b"P6" or parts[2].strip() != b"255":
        raise ValueError(f"Not a supported QEMU P6 PPM file: {source}")
    try:
        width, height = map(int, parts[1].split())
    except (ValueError, TypeError) as error:
        raise ValueError(f"Invalid PPM dimensions: {source}") from error
    pixels = parts[3]
    expected = width * height * 3
    if width < 1 or height < 1 or len(pixels) != expected:
        raise ValueError(f"PPM pixel data length mismatch: expected {expected}, got {len(pixels)}")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite PNG: {destination}")

    row_bytes = width * 3
    raw = b"".join(b"\x00" + pixels[offset : offset + row_bytes]
                   for offset in range(0, expected, row_bytes))
    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png += png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += png_chunk(b"IDAT", zlib.compress(raw, level=9))
    png += png_chunk(b"IEND", b"")
    with destination.open("xb") as stream:
        stream.write(png)
    return width, height


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ppm", type=Path)
    parser.add_argument("png", type=Path)
    args = parser.parse_args()
    width, height = convert(args.ppm, args.png)
    print(f"{width}x{height} {args.png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
