"""Compare a fresh Phase 21–23 replay with the runtime used for the build."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
replay, built = out / 'p', out / 'runtime-source'
sys.path.insert(0, str(root / 'Tools/Recovery4R5R7'))
sys.path.insert(0, str(root / 'Tools/Phase26'))
import instrument_corelib as instrumentation
import replay_phase26_resolver_v2 as v2


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


raw = subprocess.check_output(['git', '-C', str(replay), 'ls-files', '-z'])
names = set(raw.decode('utf-8').split('\0')) - {''}
for phase in (21, 22, 23):
    lock = json.loads((root / f'Tools/Phase{phase}/runtime-source.lock.json').read_text(encoding='utf-8-sig'))
    names.update(p.replace('\\', '/') for p in lock.get('repositoryOwnedTemplates', []))
def long_path(path):
    # The Windows checkout contains tracked paths longer than MAX_PATH.
    return Path(chr(92) * 2 + '?' + chr(92) + str(path.resolve())) if sys.platform == 'win32' else path


def adapt_corelib(name, data):
    text = data.decode('utf-8-sig').replace('\r\n', '\n')
    if name.endswith('StartupCodeHelpers.Extensions.cs'):
        assert text.count('#if TARGET_WINDOWS\n') == 1
        return text.replace('#if TARGET_WINDOWS\n', '#if TARGET_WINDOWS && !TARGET_GUIDEXOS\n', 1)
    script = (root / 'Tools/Phase26/build_phase26_managed_proof.ps1').read_text(encoding='utf-8-sig')
    existing = re.search(r"\$threadExistingGuidexos = @'\n(.*?)\n'@", script, re.S).group(1)
    priority = re.search(r"\$threadPriorityGuidexos = @'\n(.*?)\n'@", script, re.S).group(1)
    text, n = re.subn(r'        private void PlatformSpecificInitializeExistingThread\(\)\n        \{\n            _osHandle = GetOSHandleForCurrentThread\(\);\n        \}\n', lambda _: existing, text)
    assert n == 1
    text, n = re.subn(r'        private ThreadPriority GetPriorityLive\(\)\n        \{\n            Debug.Assert\(!_osHandle.IsInvalid\);\n            return MapFromOSPriority\(Interop.Kernel32.GetThreadPriority\(_osHandle\)\);\n        \}\n', lambda _: priority, text)
    assert n == 1
    return text


inventory, differences, missing, adaptations = [], [], [], []
for name in sorted(names):
    a, b = long_path(replay / name), long_path(built / name)
    if not a.is_file() or not b.is_file():
        missing.append(name)
        continue
    left, right = a.read_bytes(), b.read_bytes()
    if name == instrumentation.SOURCE.as_posix():
        left = instrumentation.instrument(v2.apply_transform(left,
            (root / 'Tools/Phase26/phase26_resolver_v2.transform.json').read_bytes()))
    inventory.append({'path': name, 'sha256': sha(right)})
    if left != right:
        if name.endswith(('StartupCode/StartupCodeHelpers.Extensions.cs', 'System/Threading/Thread.NativeAot.Windows.cs')):
            if adapt_corelib(name, left) == right.decode('utf-8-sig').replace('\r\n', '\n'):
                adaptations.append({'path': name, 'replaySha256': sha(left), 'builtSha256': sha(right)})
                continue
        differences.append({'path': name, 'replaySha256': sha(left), 'builtSha256': sha(right),
                            'lineEndingsOnly': left.replace(b'\r\n', b'\n') == right.replace(b'\r\n', b'\n')})
inventory_path = out / 'runtime-source-inventory.json'
inventory_path.write_text(json.dumps(inventory, separators=(',', ':')) + '\n', encoding='utf-8')
report = {'schema': 'APP_MODEL_RUNTIME_REPLAY_COMPARISON/v1', 'count': len(inventory),
          'inventorySha256': sha(inventory_path.read_bytes()), 'missing': missing,
          'verifiedBuildAdaptations': adaptations, 'differences': differences}
(out / 'runtime-replay-comparison.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print('Compared', len(inventory), 'files,', len(differences), 'differences,', len(missing), 'missing')
for item in differences[:20]:
    print(item['path'], 'line-endings-only' if item['lineEndingsOnly'] else 'content')
