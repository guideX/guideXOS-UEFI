#include "pe_contract.h"

#if defined(_WIN32)
#define PE_EXPORT extern "C" __declspec(dllexport)
#else
#define PE_EXPORT extern "C" __attribute__((visibility("default")))
#endif

PE_EXPORT uint32_t pe_inspect(const uint8_t* data, size_t size, uint32_t policy,
                              guidexos::pe::Image* image) {
    if (!image) return uint32_t(guidexos::pe::Error::Argument);
    return uint32_t(guidexos::pe::inspect({data, size}, guidexos::pe::Policy(policy), *image));
}
PE_EXPORT uint32_t pe_stage(const uint8_t* data, size_t size, uint32_t policy,
                            uint64_t base, uint8_t* destination, size_t capacity) {
    return uint32_t(guidexos::pe::stage({data, size}, guidexos::pe::Policy(policy),
                                      base, destination, capacity));
}
