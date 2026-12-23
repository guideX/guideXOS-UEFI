#include "../../guideXOSBootLoader/boot_sha256.h"
#include <cstdio>
#include <cstring>

int main() {
    const char* input="abc";
    const unsigned char expected[32]={
        0xba,0x78,0x16,0xbf,0x8f,0x01,0xcf,0xea,0x41,0x41,0x40,0xde,0x5d,0xae,0x22,0x23,
        0xb0,0x03,0x61,0xa3,0x96,0x17,0x7a,0x9c,0xb4,0x10,0xff,0x61,0xf2,0x00,0x15,0xad };
    guideXOS::boot_hash::Context ctx;
    guideXOS::boot_hash::Init(&ctx);
    guideXOS::boot_hash::Update(&ctx,(const uint8_t*)input,1);
    guideXOS::boot_hash::Update(&ctx,(const uint8_t*)input+1,2);
    unsigned char out[32];
    guideXOS::boot_hash::Final(&ctx,out);
    if (std::memcmp(out,expected,32)!=0) return 1;
    std::puts("PASS: boot SHA-256 known vector and incremental update");
    return 0;
}
