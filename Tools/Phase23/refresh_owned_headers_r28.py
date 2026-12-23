"""Refresh the two verified headers in the existing isolated R28 clone."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('clone', 'stage-record', 'output-record'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    stage = json.loads(args.stage_record.read_text(encoding='utf-8-sig'))
    clone = args.clone.resolve()
    if clone != Path(stage['clone']).resolve() or args.output_record.exists():
        raise SystemExit('Unexpected clone or existing record')
    result = {}
    for name in ('code_registration_r25.h', 'bounded_gc_bits_r27.h'):
        relative = 'src/coreclr/nativeaot/Runtime/guidexos/' + name
        target = clone / relative
        source = Path(__file__).with_name(name)
        expected = stage['files'][relative]
        if digest(target) != expected:
            raise SystemExit('Original header mismatch: ' + name)
        shutil.copyfile(source, target)
        result[relative] = {'previous': expected, 'sha256': digest(target)}
    args.output_record.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
