"""Integrate the owned publication path in the isolated runtime only."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

RUNTIME = 'src/coreclr/nativeaot/Runtime'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected runtime seam: ' + old[:70])
    return text.replace(old, new, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--clone', type=Path, required=True)
    p.add_argument('--stage-record', type=Path, required=True)
    p.add_argument('--output-record', type=Path, required=True)
    a = p.parse_args()
    clone = a.clone.resolve()
    record = json.loads(a.stage_record.read_text(encoding='utf-8-sig'))
    if clone != Path(record['clone']).resolve() or a.output_record.exists():
        raise SystemExit('Unexpected clone or existing output record')
    root = clone / RUNTIME
    for name in ('RuntimeInstance.h', 'RuntimeInstance.cpp'):
        if digest(root / name) != record['files'][RUNTIME + '/' + name]:
            raise SystemExit('Unexpected staged runtime: ' + name)
    h = (root / 'RuntimeInstance.h').read_text(encoding='utf-8')
    c = (root / 'RuntimeInstance.cpp').read_text(encoding='utf-8')
    h = replace(h, '#include "guidexos/code_registration_r25.h"',
                '#include "guidexos/owned_registration_r28.h"')
    h = replace(h, 'guidexos::registration25::Registry m_GuidexosCodeRegistry;',
                'guidexos::registration28::Registry m_GuidexosCodeRegistry;')
    h = replace(h, 'bool RegisterPreparedCodeManager(const guidexos::registration25::Record* record);',
                'bool RegisterPreparedCodeManager(guidexos::registration28::Owned*& state);')
    h = replace(h, '// Success transfers ownership of the immutable record to this runtime.\n    // The caller retains ownership on failure and keeps the manager/image alive.',
                '// Success transfers the owned manager and callbacks to this runtime.\n    // The loader retains the immutable image through reader quiescence.')
    start = c.index('bool RuntimeInstance::RegisterPreparedCodeManager(')
    end = c.index('\n#endif', start)
    old = c[start:end]
    if 'm_GuidexosCodeRegistry.Publish(record)' not in old:
        raise SystemExit('Publication seam mismatch')
    c = c[:start] + '''bool RuntimeInstance::RegisterPreparedCodeManager(guidexos::registration28::Owned*& state)
{
    return m_GuidexosCodeRegistry.Publish(state);
}''' + c[end:]
    header = Path(__file__).with_name('owned_registration_r28.h')
    destination = root / 'guidexos' / header.name
    if destination.exists():
        raise SystemExit('Owned registration header already staged')
    shutil.copyfile(header, destination)
    # These two headers extend the verified R27 copies. Preserve the
    # original overlay identity check before replacing either file.
    extras = []
    for name in ('code_registration_r25.h', 'bounded_gc_bits_r27.h'):
        target = root / 'guidexos' / name
        if digest(target) != record['files'][RUNTIME + '/guidexos/' + name]:
            raise SystemExit('Unexpected original header: ' + name)
        shutil.copyfile(Path(__file__).with_name(name), target)
        extras.append(target)
    for name, text in (('RuntimeInstance.h', h), ('RuntimeInstance.cpp', c)):
        (root / name).write_text(text, encoding='utf-8', newline='\r\n')
    paths = [root / 'RuntimeInstance.h', root / 'RuntimeInstance.cpp', destination, *extras]
    a.output_record.write_text(json.dumps({str(p.relative_to(clone)).replace('\\', '/'): digest(p)
        for p in paths}, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
