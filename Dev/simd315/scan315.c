/* RGB24 scan, x64 Clang. Caller supplies an immutable buffer, length in bytes.
   Vector blocks consist of 3 vectors so every iteration starts on red. */
#include <immintrin.h>
#include <cpuid.h>
#include <stdint.h>
#define EX __declspec(dllexport)
typedef unsigned char byte;
typedef int64_t idx;

__attribute__((target("xsave"))) static unsigned long long xstate(void) {
    return _xgetbv(0);
}

EX int scan315_avx2_supported(void) {
    unsigned a,b,c,d;
    if (!__get_cpuid(1,&a,&b,&c,&d) ||
        (c & 0x1c000000u) != 0x1c000000u || (xstate() & 6) != 6) return 0;
    return __get_cpuid_count(7,0,&a,&b,&c,&d) && (b & (1u<<5));
}

static inline idx tail(const byte *data, idx n, unsigned rgb, idx i) {
    for (; i < n; ++i) {
        const byte *p = data + 3*i;
        if (p[0]==(rgb>>16) && p[1]==(byte)(rgb>>8) && p[2]==(byte)rgb) return i;
    }
    return -1;
}

static inline uint64_t triples(uint64_t v) {
    return v & (v >> 1) & (v >> 2);
}

#define SIX(a,b,c) a,b,c,a,b,c
#define V16(a,b,c) _mm_setr_epi8(SIX(a,b,c),SIX(a,b,c),a,b,c,a)
#define V32(a,b,c) _mm256_setr_epi8(SIX(a,b,c),SIX(a,b,c),SIX(a,b,c),SIX(a,b,c),SIX(a,b,c),a,b)
#define MASK16(a,p) ((uint64_t)_mm_movemask_epi8(_mm_cmpeq_epi8(a,_mm_loadu_si128((const __m128i *)(p)))))
#define MASK32(a,p) ((uint64_t)(uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(a,_mm256_loadu_si256((const __m256i *)(p)))))

EX idx scan315_sse2(const byte *data, idx bytes, unsigned rgb, idx i) {
    idx n = bytes/3;
    if (!data || i<0 || i>=n || rgb>0xffffff) return -1;
    char r=(char)(rgb>>16),g=(char)(rgb>>8),b=(char)rgb;
    __m128i a=V16(r,g,b), c=V16(g,b,r), d=V16(b,r,g);
    for (; n-i>=16; i+=16) {
        const byte *p = data+3*i;
        uint64_t bits = MASK16(a,p) | (MASK16(c,p+16)<<16) | (MASK16(d,p+32)<<32);
        uint64_t matches = triples(bits) & 0x249249249249ULL;
        if (matches) return i + __builtin_ctzll(matches)/3;
    }
    return tail(data,n,rgb,i);
}

EX __attribute__((target("avx2")))
idx scan315_avx2(const byte *data, idx bytes, unsigned rgb, idx i) {
    idx n = bytes/3;
    if (!data || i<0 || i>=n || rgb>0xffffff) return -1;
    char r=(char)(rgb>>16),g=(char)(rgb>>8),b=(char)rgb;
    __m256i a=V32(r,g,b), c=V32(b,r,g), d=V32(g,b,r);
    for (; n-i>=32; i+=32) {
        const byte *p = data+3*i;
        uint64_t x=MASK32(a,p), y=MASK32(c,p+32), z=MASK32(d,p+64);
        /* Two overlapping 64-bit windows preserve triples crossing lanes.
           First tests starts 0..60. Second tests 63..93, relative to byte 32. */
        uint64_t lo = triples(x | (y<<32)) & 0x1249249249249249ULL;
        uint64_t hi = triples(y | (z<<32)) & 0x2492492480000000ULL;
        if (lo | hi) return i + (lo ? __builtin_ctzll(lo) : 32+__builtin_ctzll(hi))/3;
    }
    return tail(data,n,rgb,i);
}
