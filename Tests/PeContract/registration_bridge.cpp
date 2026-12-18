#include "../../Tools/Phase23/registration_preflight_r24.h"
extern "C" unsigned registration_prepare(const uint8_t* data, size_t size, unsigned policy,
    const guidexos::registration24::Descriptor* descriptor, guidexos::registration24::Plan* plan)
{
    if (!descriptor || !plan || policy > 1) return 1;
    return unsigned(guidexos::registration24::prepare({data, size},
        guidexos::pe::Policy(policy), *descriptor, *plan));
}
