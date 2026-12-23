#pragma once
#include <stdint.h>

// SHA-256 for recording the bytes read from the boot ESP before firmware exits.
namespace guideXOS { namespace boot_hash {
struct Context {
    uint32_t h[8];
    uint64_t bytes;
    uint8_t block[64];
    unsigned used;
};
static const uint32_t K[64] = {
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
};
static inline uint32_t R(uint32_t x,unsigned n) { return (x>>n)|(x<<(32-n)); }
static inline void Transform(Context* c) {
    uint32_t w[64];
    for(unsigned i=0;i<16;i++) {
        unsigned j=i*4;
        w[i]=((uint32_t)c->block[j]<<24)|((uint32_t)c->block[j+1]<<16)|
             ((uint32_t)c->block[j+2]<<8)|c->block[j+3];
    }
    for(unsigned i=16;i<64;i++) {
        uint32_t x=w[i-15],y=w[i-2];
        w[i]=(R(y,17)^R(y,19)^(y>>10))+w[i-7]+(R(x,7)^R(x,18)^(x>>3))+w[i-16];
    }
    uint32_t a=c->h[0],b=c->h[1],d=c->h[3],e=c->h[4],f=c->h[5],g=c->h[6],h=c->h[7],v=c->h[2];
    for(unsigned i=0;i<64;i++) {
        uint32_t t=h+(R(e,6)^R(e,11)^R(e,25))+((e&f)^(~e&g))+K[i]+w[i];
        uint32_t u=(R(a,2)^R(a,13)^R(a,22))+((a&b)^(a&v)^(b&v));
        h=g; g=f; f=e; e=d+t; d=v; v=b; b=a; a=t+u;
    }
    c->h[0]+=a; c->h[1]+=b; c->h[2]+=v; c->h[3]+=d;
    c->h[4]+=e; c->h[5]+=f; c->h[6]+=g; c->h[7]+=h;
}
static inline void Init(Context* c) {
    c->h[0]=0x6a09e667; c->h[1]=0xbb67ae85; c->h[2]=0x3c6ef372; c->h[3]=0xa54ff53a;
    c->h[4]=0x510e527f; c->h[5]=0x9b05688c; c->h[6]=0x1f83d9ab; c->h[7]=0x5be0cd19;
    c->bytes=0; c->used=0;
}
static inline void Update(Context* c,const uint8_t* p,uint64_t n) {
    c->bytes+=n;
    while(n--) {
        c->block[c->used++]=*p++;
        if(c->used==64) { Transform(c); c->used=0; }
    }
}
static inline void Final(Context* c,uint8_t* out) {
    uint64_t bits=c->bytes*8;
    c->block[c->used++]=0x80;
    if(c->used>56) { while(c->used<64) c->block[c->used++]=0; Transform(c); c->used=0; }
    while(c->used<56) c->block[c->used++]=0;
    for(unsigned i=0;i<8;i++) c->block[56+i]=(uint8_t)(bits>>(56-8*i));
    Transform(c);
    for(unsigned i=0;i<8;i++)
        for(unsigned j=0;j<4;j++) out[i*4+j]=(uint8_t)(c->h[i]>>(24-8*j));
}
} }
