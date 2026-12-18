"""Apply the experimental observations to a fresh, isolated V2 runtime copy."""
import argparse
import hashlib
from pathlib import Path

SOURCE = Path('src/coreclr/nativeaot/System.Private.CoreLib/src/Internal/Runtime/CompilerHelpers/InteropHelpers.cs')
V2_SHA = 'C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D'


def instrument(raw):
    if hashlib.sha256(raw).hexdigest().upper() != V2_SHA:
        raise ValueError('Expected the retained Phase 26 V2 source')
    s = raw.decode().replace('\r\n', '\n')

    def replace(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError('Ambiguous source boundary: ' + old[:70])
        s = s.replace(old, new, 1)

    # This page already belongs to the process. The unused tail is reserved
    # solely for this experimental workload. No pointers are recorded.
    helper = '''#if TARGET_GUIDEXOS
        private static unsafe int ExperimentalName(byte* name, int length)
        {
            string expected = length == 25 ? "QueryPerformanceFrequency" :
                length == 27 ? "GuideXosResolverTestMissing" : "";
            if (expected.Length == 0) return 0;
            for (int i = 0; i < length; i++)
                if (name[i] != (byte)expected[i]) return 0;
            return length == 25 ? 1 : 2;
        }

        private static unsafe void ExperimentalObserve(int code)
        {
            uint* log = (uint*)0x0000401100010100UL;
            if (log[0] != 0x52543731U) return;
            uint count = log[1];
            if (count >= 32) { log[2] = 1; return; }
            log[4 + count] = (uint)code;
            log[1] = count + 1;
        }
#endif

'''
    replace('        internal static unsafe void FixupMethodCell(', helper + '        internal static unsafe void FixupMethodCell(')
    replace('            pTarget = ResolveGuidexosProcAddress(hModule, methodName);', '''            int observation = ExperimentalName(methodName, methodNameLength);
            if (observation != 0) ExperimentalObserve(observation == 1 ? 2 : 7);
            if (observation != 0) ExperimentalObserve(observation == 1 ? 3 : 8);
            pTarget = ResolveGuidexosProcAddress(hModule, methodName);
            if (observation != 0) ExperimentalObserve(observation == 1 ?
                (pTarget != IntPtr.Zero ? 4 : 99) : (pTarget == IntPtr.Zero ? 9 : 99));''')
    replace('''#if TARGET_GUIDEXOS
                string entryPointName = Encoding.UTF8.GetString(methodName, methodNameLength);''', '''#if TARGET_GUIDEXOS
                if (observation != 0) ExperimentalObserve(observation == 2 ? 10 : 99);
                string entryPointName = Encoding.UTF8.GetString(methodName, methodNameLength);''')
    replace('''            pCell->Target = pTarget;
        }

#if TARGET_WINDOWS''', '''            pCell->Target = pTarget;
#if TARGET_GUIDEXOS
            if (observation != 0) ExperimentalObserve(observation == 1 ? 5 : 99);
#endif
        }

#if TARGET_WINDOWS''')
    return s.replace('\n', '\r\n').encode()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('runtime', type=Path)
    p.add_argument('--reference', type=Path, help='V2 source in the retained runtime copy')
    args = p.parse_args()
    source = args.runtime / SOURCE
    if args.reference:
        if hashlib.sha256(source.read_bytes()).hexdigest().upper() != 'B58907E652ADA70B188052FDE458DDFFC0A5C6969F310218F0C46301684B0439':
            raise SystemExit('Refusing to replace an unexpected experimental source')
        raw = (args.reference / SOURCE).read_bytes()
    else:
        raw = source.read_bytes()
    source.write_bytes(instrument(raw))
    print(hashlib.sha256(source.read_bytes()).hexdigest().upper())
