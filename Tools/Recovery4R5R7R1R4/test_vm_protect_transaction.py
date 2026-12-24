"""Check VM protection preflight, rollback, and fail-closed wiring."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
managed = (ROOT / 'Kernel/Misc/ManagedImage.cs').read_text(encoding='utf-8')
process = (ROOT / 'Kernel/Misc/Process.cs').read_text(encoding='utf-8')
abi = (ROOT / 'Kernel/Misc/Ring3Abi.cs').read_text(encoding='utf-8')


def method_body(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 0
    for index in range(opening, len(source)):
        depth += source[index] == '{'
        depth -= source[index] == '}'
        if depth == 0:
            return source[opening + 1:index]
    raise AssertionError('unterminated method: ' + signature)


protect = method_body(managed, 'internal int TryVmProtect(')
checks = {
    'all pages are preflighted before the first PTE update':
        protect.index('Space.CanProtectUser(pageAddress)') <
        protect.index('Space.ProtectUser(pageAddress, writable, executable)'),
    'rollback uses the prior per-page protection metadata':
        '_vmPages[rollbackSlot].Writable' in protect and
        '_vmPages[rollbackSlot].Executable' in protect,
    'page metadata updates only after all PTE changes succeed':
        protect.index('_vmPages[slot].Writable = writable') >
        protect.index('return restored ? -1 : -2;'),
    'rollback failure has a distinct fail-closed result':
        'return restored ? -1 : -2;' in protect and
        'if (protectResult == -2) process.Exit(-1);' in abi,
    'preflight checks a mapped user PTE':
        re.search(r'PageTable\.TryGetUserPageEntry\(Pml4,\s*virtualAddress,\s*out entry\)',
                  method_body(process, 'internal bool CanProtectUser(')) is not None,
}
for name, passed in checks.items():
    print(name, 'PASS' if passed else 'FAIL')
    if not passed:
        raise SystemExit(1)


def protect_model(old, requested, fail_at=None, rollback_fail_at=None):
    if any(page is None for page in old):
        return old[:], 'rejected-before-change'
    current = old[:]
    changed = []
    for index in range(len(current)):
        if index == fail_at:
            rollback_failed = False
            for previous in reversed(changed):
                if previous == rollback_fail_at:
                    rollback_failed = True
                else:
                    current[previous] = old[previous]
            return current, 'fatal-rollback-failure' if rollback_failed else 'rejected-restored'
        current[index] = requested
        changed.append(index)
    return current, 'committed'


old = [(True, False), (False, True), (True, True)]
requested = (False, False)
cases = [
    ('success changes all pages', None, None, 'committed',
     [requested, requested, requested]),
    ('missing page rejects without change', None, None, 'rejected-before-change',
     [old[0], None, old[2]]),
    ('mid-range failure restores prior pages', 2, None, 'rejected-restored', old),
    ('rollback failure stops the process', 2, 1, 'fatal-rollback-failure',
     [old[0], requested, old[2]]),
]
for name, fail_at, rollback_fail_at, expected_status, expected_pages in cases:
    start = [old[0], None, old[2]] if expected_status == 'rejected-before-change' else old
    pages, status = protect_model(start, requested, fail_at, rollback_fail_at)
    passed = status == expected_status and pages == expected_pages
    print(name, 'PASS' if passed else 'FAIL')
    if not passed:
        raise SystemExit(1)

print(f'VM protection transaction checks: {len(checks) + len(cases)}/{len(checks) + len(cases)} passed')
