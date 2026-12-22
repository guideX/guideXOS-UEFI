"""Summarize original symbol contracts alongside linked call-site evidence."""
import collections
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'docs/evidence/recovery4r5r7r1r1'
inventory = json.loads((E / 'r7-handler-inventory-v4.json').read_text())
mapping = {}
for line in (ROOT / 'out/recovery4r5r7/managed-proof-6/guidexos.map').read_text(encoding='utf-8-sig').splitlines():
    f = line.split()
    if len(f) >= 4 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]):
        mapping[f[1]] = ' '.join(f[4:])

counts = collections.defaultdict(set)
for row in inventory['calls']:
    for candidate in row['candidates']:
        counts[candidate['symbol']].add(row['address'])


def contract(name):
    if name == '__security_check_cookie':
        return ('Compare RCX with initialized image cookie; fail on mismatch', 'Unsafe no-op',
                'Experimental check and entry initialization', 'Valid, invalid and zero cookie tests',
                'Guest initialization and PAL termination untested')
    if name == '__report_rangecheckfailure':
        return ('Terminate on range violation', 'Unsafe no-op', 'Experimental fail-fast',
                'Failure must not return', 'Guest termination untested')
    if name.startswith('?HandleFatalError'):
        return ('Terminate on fatal GC error', 'Unsafe no-op in release assertion policy',
                'Private GC translation unit calls PAL fail-fast then loops',
                'Compiled fatal policy hosted exit and return tests', 'Guest PAL termination untested')
    if name.startswith('?DebugBreak'):
        return ('Request debugger break', 'Unresolved empty target adapter',
                'Provide debugger break or explicit unsupported policy', 'Debug break delivery test',
                'Debugger and exception support absent')
    if name in ('PalAttachThread', 'PalSleep', 'PopulateControlSegmentRegisters'):
        return ('Perform platform operation specified by runtime caller', 'Unresolved',
                'Implement platform contract or reject unsupported use', 'Platform-specific negative tests',
                'Thread, wait or context semantics unqualified')
    if name.startswith('?do_vxsort') or name.startswith('?InitSupportedInstructionSet'):
        return ('Disabled vector sort support', 'Unresolved feature selection',
                'Verify disabled feature cannot be selected', 'Feature selection and fallback test',
                'Disabled archive selection alone does not prove reachability')
    if name.startswith('??1Iterator'):
        return ('Destroy ThreadStore iterator', 'Implemented correctly for empty destructor',
                'Retain empty destructor', 'Confirm original COFF body', 'Caller execution untested')
    if name.startswith('?HndLog') or name.startswith('NativeRuntimeEvent') or 'EventLock' in name or 'fire_alloc_wait_event' in name or 'LogErrorToHost' in name:
        return ('Record runtime diagnostics or initialize event support', 'Unresolved feature contract',
                'Verify feature configuration and required side effects', 'Feature enabled and disabled tests',
                'Diagnostic and synchronization requirements not fully established')
    return ('GC diagnostic, verification or scan hook', 'Unresolved feature contract',
            'Verify build flags and caller requirements', 'GC feature and failure-path tests',
            'Release no-op may be intentional for disabled diagnostics; not proven for every caller')

fields = ['symbol', 'originalLinkInput', 'foldedDestination', 'callerCount', 'requiredBehavior',
          'originalDisposition', 'currentBehavior', 'requiredTest', 'residualUncertainty', 'reachability']
with (E / 'symbol-contracts-v2.csv').open('w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(fields)
    for name, sites in sorted(counts.items()):
        writer.writerow([name, mapping.get(name, 'unresolved'), '0x4010000018b0', len(sites),
                         *contract(name), 'Static linked sites; execution not established'])
    writer.writerow(['__GSHandlerCheck', 'guidexos_link_shim.obj', '0x401000001f1c', 22,
                     'Language handler during exception search or unwind', 'Unsafe no-op and ABI mismatch',
                     'MSVC x64 GS object checks cookie and returns ContinueSearch', 'Hosted valid and corrupt unwind tests',
                     'Guest exception dispatch and termination remain untested',
                     '22 runtime function records; exception execution untested'])
