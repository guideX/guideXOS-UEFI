"""Check compiled experimental and production isolation without booting either."""
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r1r1/gs-protected'
symbols = ('ResolverSites__TryTrap', 'ResolverSites__RecordFrequency',
           'ResolverSiteContract__Advance')
marker = 'RESOLVER_EVIDENCE_QUALIFIED=0'.encode('utf-16le')

for name, experimental in [('kernel-sites-3', True), ('production-phase26', False)]:
    directory = out / name
    mapping = (directory / 'Kernel.map').read_text(encoding='utf-8-sig')
    image = (directory / 'bin/Release/net7.0/win-x64/native/guideXOS.exe').read_bytes()
    for symbol in symbols:
        if (symbol in mapping) != experimental:
            raise SystemExit(f'{name}: unexpected presence of {symbol}')
    if (marker in image) != experimental:
        raise SystemExit(f'{name}: unexpected qualification marker')
    print(f'{name}: compiled isolation PASS; PE SHA256 '
          f'{hashlib.sha256(image).hexdigest().upper()}')
