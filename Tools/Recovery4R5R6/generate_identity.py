"""Generate the experimental kernel identity from finalized EXE and GXMI bytes."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("descriptor", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    image, descriptor = args.image.read_bytes(), args.descriptor.read_bytes()
    digest = hashlib.sha256(image).digest()
    if (len(descriptor) < 116 or descriptor[:4] != b"GXMI" or
            struct.unpack_from("<I", descriptor, 16)[0] != 31 or
            struct.unpack_from("<I", descriptor, 20)[0] != len(image) or
            descriptor[84:116] != digest):
        raise SystemExit("Invalid or mismatched Phase 26 descriptor")
    descriptor_digest = hashlib.sha256(descriptor).digest()
    words = struct.unpack("<8I", digest)
    comparisons = " &&\n                ".join(
        f"Read(hash, {i * 4}) == 0x{word:08X}U" for i, word in enumerate(words))
    expected = ", ".join(f"0x{x:02X}" for x in descriptor_digest)
    source = f'''// Generated from finalized EXE and GXMI by generate_identity.py. Experimental only.
namespace guideXOS.Misc {{
    internal static unsafe class ExperimentalResolverIdentity {{
        internal static bool Matches(byte[] hash, uint flags) {{
            if (hash == null || hash.Length != 32 || flags != 0x1FU) return false;
            return {comparisons};
        }}
        internal static bool MatchesDescriptor(byte[] bytes) {{
            if (bytes == null || bytes.Length != {len(descriptor)}) return false;
            byte[] expected = new byte[] {{ {expected} }};
            byte* actual = stackalloc byte[32];
            fixed (byte* data = bytes) SHA256.Compute(data, bytes.Length, actual);
            for (int i = 0; i < 32; i++) if (actual[i] != expected[i]) return false;
            return true;
        }}
        private static uint Read(byte[] b, int i) {{
            return (uint)b[i] | ((uint)b[i+1] << 8) | ((uint)b[i+2] << 16) | ((uint)b[i+3] << 24);
        }}
    }}
}}
'''
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "ExperimentalResolverIdentity.g.cs").write_text(source, encoding="utf-8")
    record = {"schema": "APP_MODEL_EXPERIMENTAL_ADMISSION/v1", "status": "proposed-unapproved",
              "imageSha256": digest.hex().upper(), "descriptorSha256": descriptor_digest.hex().upper(),
              "flags": 31, "sourceImage": args.image.as_posix(), "sourceDescriptor": args.descriptor.as_posix()}
    (args.output / "admission.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
