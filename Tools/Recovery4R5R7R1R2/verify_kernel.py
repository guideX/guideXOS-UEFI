"""Verify diagnostic selection and experimental/production kernel isolation."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2'
MARKER = 'RESOLVER_EVIDENCE_QUALIFIED=0'.encode('utf-16le')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def symbols(map_path):
    result = set()
    for line in map_path.read_text(encoding='utf-8-sig').splitlines():
        fields = line.split()
        if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]):
            result.add(fields[1])
    return result


exp = OUT / 'kernel-2'
prod = OUT / 'production-kernel-2'
exp_pe = exp / 'bin/Release/net7.0/win-x64/native/guideXOS.exe'
prod_pe = prod / 'bin/Release/net7.0/win-x64/native/guideXOS.exe'
exp_symbols = symbols(exp / 'Kernel.map')
prod_symbols = symbols(prod / 'Kernel.map')
required = ('ResolverObservationContract__RecordSite',
            'ResolverObservationContract__RecordPalFrequency',
            'ResolverSites__TryTrap', 'ExperimentalResolverIdentity__Matches')
if not all(any(item in symbol for symbol in exp_symbols) for item in required):
    raise SystemExit('Experimental observation implementation is absent from the linked kernel')
if any('ResolverObservationContract' in symbol or
       'ExperimentalResolverIdentity' in symbol or
       'ResolverSites__TryTrap' in symbol for symbol in prod_symbols):
    raise SystemExit('Production-policy kernel contains experimental observer symbols')
if MARKER not in exp_pe.read_bytes():
    raise SystemExit('Experimental kernel does not retain unqualified evidence marker')
if (exp / 'build-mode.txt').read_text(encoding='utf-8').strip() != \
        'ExperimentalResolverEvidenceR1R2':
    raise SystemExit('Experimental diagnostic mode is not recorded by build')
if not prod_pe.is_file():
    raise SystemExit('Production-policy kernel missing')
record = {'schema': 'APP_MODEL_R1R2_KERNEL_ISOLATION/v1',
          'experimentalMode': 'ExperimentalResolverEvidenceR1R2',
          'productionMode': 'Ring3Phase26',
          'experimentalPeSha256': digest(exp_pe),
          'productionPeSha256': digest(prod_pe),
          'productionObserverSymbolsAbsent': True,
          'qualifiedMarker': '0'}
(OUT / 'kernel-isolation.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record, indent=2))
