"""Check the fail-closed marker and mode separation in the built PEs.

This is static inspection; it does not execute the kernel or authenticate
resolver events. Run after the two isolated kernel builds.
"""
import hashlib
import re
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r1'
experimental = out / 'kernel-fail-closed'
production = out / 'production-phase26'
pe_relative = 'bin/Release/net7.0/win-x64/native/guideXOS.exe'
binary = (experimental / pe_relative).read_bytes()
mapping = (experimental / 'Kernel.map').read_text(errors='replace')
prod_mapping = (production / 'Kernel.map').read_text(errors='replace')

for name in ('Ring3Proof__RunExperimentalResolver',
             'ResolverEvidenceContract__Matches',
             'ExperimentalResolverIdentity__Matches'):
    if not re.search(re.escape(name) + r'\s', mapping):
        raise SystemExit('Missing experimental symbol: ' + name)
    if re.search(re.escape(name) + r'\s', prod_mapping):
        raise SystemExit('Experimental symbol present in production: ' + name)

for value in ('RESOLVER_EVIDENCE_QUALIFIED=0',
              'RESOLVER_EVIDENCE_EVENTS=0',
              'RESOLVER_REPORTED_SEQUENCE_MATCH=1'):
    if value.encode('utf-16le') not in binary:
        raise SystemExit('Missing experimental marker: ' + value)
for value in ('RESOLVER_EVIDENCE_QUALIFIED=1', 'RESOLVER_EVIDENCE_EVENTS=1'):
    if value.encode('utf-16le') in binary:
        raise SystemExit('Unsafe experimental marker present: ' + value)
for mode in (experimental, production):
    rsp = (mode / 'obj/native/link.rsp').read_text(encoding='utf-8-sig')
    if re.search(r'(?i)(?:^|\s)[/-]force(?:[:\s]|$)', rsp):
        raise SystemExit('Forced unresolved linking found: ' + str(mode))
    data = (mode / pe_relative).read_bytes()
    print(mode.name, hashlib.sha256(data).hexdigest().upper())
print('Compiled marker and mode checks passed; target execution not performed.')
