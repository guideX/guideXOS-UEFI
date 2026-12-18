"""Stage the pinned RuntimeInstance integration without changing the retained runtime."""
import argparse
import hashlib
from pathlib import Path
import shutil

HASHES = {
    "RuntimeInstance.h": "508592AE383F9DD32A332B480E21ED0C30ED840C69536EBA35FA6F3E2304B883",
    "RuntimeInstance.cpp": "E65306D911B9BFA4C89AB007581EC26D5E30B08D31536D69ABBD84A6AB6E769A",
}

def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Source seam mismatch: " + old[:90])
    return text.replace(old, new, 1)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Output already exists")
    for name, digest in HASHES.items():
        if hashlib.sha256((args.runtime / name).read_bytes()).hexdigest().upper() != digest:
            raise SystemExit("Unexpected source identity: " + name)
    h = (args.runtime / "RuntimeInstance.h").read_text(encoding="utf-8")
    c = (args.runtime / "RuntimeInstance.cpp").read_text(encoding="utf-8")
    h = replace(h, '#include "ICodeManager.h"', '''#include "ICodeManager.h"
#ifdef TARGET_GUIDEXOS
#include "guidexos/code_registration_r25.h"
#endif''')
    # Preserve the offsets used by the retained runtime archive. Only the
    # RuntimeInstance constructor allocates the enlarged instance.
    h = replace(h, '''    bool ShouldHijackLoopForGcStress(uintptr_t CallsiteIP);
};''', '''    bool ShouldHijackLoopForGcStress(uintptr_t CallsiteIP);
#ifdef TARGET_GUIDEXOS
private:
    guidexos::registration25::Registry m_GuidexosCodeRegistry;
#endif
};''')
    h = replace(h, '    void RegisterCodeManager(ICodeManager * pCodeManager, PTR_VOID pvStartRange, uint32_t cbRange);', '''#ifdef TARGET_GUIDEXOS
    // Success transfers ownership of the immutable record to this runtime.
    // The caller retains ownership on failure and keeps the manager/image alive.
    bool RegisterPreparedCodeManager(const guidexos::registration25::Record* record);
#endif
    void RegisterCodeManager(ICodeManager * pCodeManager, PTR_VOID pvStartRange, uint32_t cbRange);''')
    c = replace(c, '#include "RuntimeInstance.h"', '''#include "RuntimeInstance.h"
#ifdef TARGET_GUIDEXOS
#include "guidexos/bounded_eh_r25.h"
#endif''')
    c = replace(c, '''    return (dac_cast<TADDR>(pvAddress) - dac_cast<TADDR>(m_pvManagedCodeStartRange) < m_cbManagedCodeRange);''', '''#ifdef TARGET_GUIDEXOS
    return m_GuidexosCodeRegistry.ForAddress(dac_cast<TADDR>(pvAddress), false) != NULL;
#else
    return (dac_cast<TADDR>(pvAddress) - dac_cast<TADDR>(m_pvManagedCodeStartRange) < m_cbManagedCodeRange);
#endif''')
    c = replace(c, '''    if (!IsManaged(pvAddress))
    {
        return NULL;
    }

    return m_CodeManager;''', '''#ifdef TARGET_GUIDEXOS
    const auto* record = m_GuidexosCodeRegistry.ForAddress(dac_cast<TADDR>(pvAddress), false);
    return record ? static_cast<ICodeManager*>(record->Manager) : NULL;
#else
    if (!IsManaged(pvAddress))
    {
        return NULL;
    }

    return m_CodeManager;
#endif''')
    c = replace(c, '''RuntimeInstance::~RuntimeInstance()
{''', '''RuntimeInstance::~RuntimeInstance()
{
#ifdef TARGET_GUIDEXOS
    // Runtime destruction requires all code-manager readers to have stopped.
    delete m_GuidexosCodeRegistry.DetachAtShutdown();
#endif''')
    c = replace(c, '''void RuntimeInstance::RegisterCodeManager(ICodeManager * pCodeManager, PTR_VOID pvStartRange, uint32_t cbRange)
{''', '''#ifdef TARGET_GUIDEXOS
bool RuntimeInstance::RegisterPreparedCodeManager(const guidexos::registration25::Record* record)
{
    if (record == NULL || guidexos::registration25::Validate(*record) != guidexos::registration25::Status::Ok ||
        !guidexos::eh25::ValidateRoots(*record))
        return false;
    return m_GuidexosCodeRegistry.Publish(record) == guidexos::registration25::Status::Ok;
}
#endif

void RuntimeInstance::RegisterCodeManager(ICodeManager * pCodeManager, PTR_VOID pvStartRange, uint32_t cbRange)
{
#ifdef TARGET_GUIDEXOS
    // Separate publication would expose a partially registered module.
    RhFailFast();
#else''')
    c = replace(c, '''    m_cbManagedCodeRange = cbRange;
}''', '''    m_cbManagedCodeRange = cbRange;
#endif
}''')
    c = replace(c, '''bool RuntimeInstance::RegisterUnboxingStubs(PTR_VOID pvStartRange, uint32_t cbRange)
{''', '''bool RuntimeInstance::RegisterUnboxingStubs(PTR_VOID pvStartRange, uint32_t cbRange)
{
#ifdef TARGET_GUIDEXOS
    // Only the combined registration path may publish GUIDEXOS ranges.
    return false;
#else''')
    c = replace(c, '''    return true;
}

bool RuntimeInstance::IsUnboxingStub''', '''    return true;
#endif
}

bool RuntimeInstance::IsUnboxingStub''')
    c = replace(c, '''bool RuntimeInstance::IsUnboxingStub(uint8_t* pCode)
{''', '''bool RuntimeInstance::IsUnboxingStub(uint8_t* pCode)
{
#ifdef TARGET_GUIDEXOS
    return m_GuidexosCodeRegistry.ForAddress(reinterpret_cast<TADDR>(pCode), true) != NULL;
#else''')
    c = replace(c, '''        pCurrent = pCurrent->m_pNextRegion;
    }

    return false;
}''', '''        pCurrent = pCurrent->m_pNextRegion;
    }

    return false;
#endif
}''')
    args.output.mkdir(parents=True)
    (args.output / "guidexos").mkdir()
    for name, text in (("RuntimeInstance.h", h), ("RuntimeInstance.cpp", c)):
        (args.output / name).write_text(text, encoding="utf-8", newline="\r\n")
    shutil.copyfile(Path(__file__).with_name("code_registration_r25.h"),
                    args.output / "guidexos/code_registration_r25.h")
    shutil.copyfile(Path(__file__).with_name("bounded_eh_r25.h"),
                    args.output / "guidexos/bounded_eh_r25.h")

if __name__ == "__main__":
    main()
