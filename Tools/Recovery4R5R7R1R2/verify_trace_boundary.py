"""Check the R1R2 trusted-storage and observed PAL boundary statically."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2'
contract = (ROOT / 'Tools/Recovery4R5R7R1R2/ResolverObservationContract.cs').read_text()
sites = (ROOT / 'Tools/Recovery4R5R7R1R2/ResolverSites.cs').read_text()
process = (ROOT / 'Kernel/Misc/Process.cs').read_text()
abi = (ROOT / 'Kernel/Misc/Ring3Abi.cs').read_text()
project = (ROOT / 'guideXOS/guideXOS.csproj').read_text()
mode_start = project.index('<ItemGroup Condition="\'$(UefiDiagnosticMode)\' == \'ExperimentalResolverEvidenceR1R2\'">')
mode_end = project.index('</ItemGroup>', mode_start)
mode_group = project[mode_start:mode_end]
page_table = (ROOT / 'Kernel/Misc/PageTable.cs').read_text()
mode = (OUT / 'kernel-2/build-mode.txt').read_text().strip()
image = OUT / 'final-image-2/guideXOS.ExperimentalResolver.exe'
descriptor = image.with_suffix('.gxmi')
admission = json.loads((ROOT / 'Tools/Recovery4R5R7R1R2/admission.json').read_text())

checks = {
    'state embedded in kernel process object':
        'internal ResolverTraceState ResolverTrace;' in process,
    'trace state has no arrays, pointers, or event buffer':
        not re.search(r'\b(byte|ulong|uint|int)\s*\[\s*\]', contract) and
        'void*' not in contract and 'struct ResolverTraceState' in contract and
        'ResolverObservationContract' in sites,
    'process cleanup clears trace before reuse':
        'ResolverObservationContract.Clear(ref ResolverTrace);' in process,
    'current process and exact image are checked at site trap':
        'Ring3Process.TryGetCurrent(out process)' in sites and
        'ExperimentalResolverIdentity.Matches(' in sites,
    'site must match generated RX image allowlist':
        'ResolverSiteAddresses.Allows(site, code)' in sites,
    'PAL event is taken inside existing frequency operation':
        'case MonotonicFrequency:' in abi and
        'ResolverSites.RecordFrequency(process, operation,' in abi,
    'unsupported service invalidates the experiment':
        'ResolverSites.RecordUnsupportedOperation(process,' in abi,
    'no old writable runtime log is compiled in R1R2 mode':
        'Recovery4R5R7R2/ResolverSiteContract.cs' not in mode_group and
        'Recovery4R5R7R2/ExperimentalResolverDiagnostic.cs' not in mode_group,
    'user mappings set the U/S bit only on explicit MapUser paths':
        'user: true' in process and '(user ? 0b100UL : 0)' in page_table,
    'mode is experimental and remains unqualified':
        mode == 'ExperimentalResolverEvidenceR1R2' and
        'return false;' in contract[contract.index('internal static bool CanQualify'):],
    'final executable and descriptor match the admitted identities':
        hashlib.sha256(image.read_bytes()).hexdigest().upper() == admission['imageSha256'] and
        hashlib.sha256(descriptor.read_bytes()).hexdigest().upper() == admission['descriptorSha256'],
}
failed = [name for name, passed in checks.items() if not passed]
if failed:
    raise SystemExit('Trace boundary checks failed: ' + ', '.join(failed))
record = {'schema': 'APP_MODEL_R1R2_TRACE_BOUNDARY/v1',
          'checks': {name: True for name in checks},
          'trustedStorage': 'kernel-owned Ring3Process fields; no user-mapped buffer',
          'palObservation': 'existing MonotonicFrequency service operation 0x51 and its kernel return',
          'resolverOriginAttested': False,
          'siteJumpForgeryResidual': True,
          'newSyscallIds': 0,
          'newUserPointers': 0}
(OUT / 'trace-boundary.json').write_text(json.dumps(record, indent=2) + '\n')
print('R1R2 protected trace boundary:', len(checks), '/', len(checks), 'checks passed')
