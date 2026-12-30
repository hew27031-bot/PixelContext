// Freestanding x64. All scratch memory belongs to the caller, is zero initialized,
// and is private to a single invocation. No allocation or persistent state.
#include <immintrin.h>
#include <cpuid.h>
#include <stdint.h>
#include <stddef.h>
#define EXPORT extern "C" __declspec(dllexport)
using byte = uint8_t;
using u32 = uint32_t;
using usize = size_t;
using i64 = int64_t;

__attribute__((target("xsave"))) static unsigned long long xstate() { return _xgetbv(0); }
EXPORT int probe316() {
    unsigned a,b,c,d;
    if (!__get_cpuid(1,&a,&b,&c,&d) ||
        (c & 0x1c000000u) != 0x1c000000u || (xstate() & 6) != 6) return 0;
    return __get_cpuid_count(7,0,&a,&b,&c,&d) && (b & (1u<<5));
}

static inline bool worse(u32 a, u32 b, const double* scores) {
    return scores[a] < scores[b] || (scores[a] == scores[b] && a < b);
}
static inline void sift(u32* heap, usize count, usize i, const double* scores) {
    const u32 v = heap[i];
    for (usize child = 2*i+1; child < count; child = 2*i+1) {
        if (child+1<count && worse(heap[child+1],heap[child],scores)) ++child;
        if (!worse(heap[child],v,scores)) break;
        heap[i] = heap[child];
        i = child;
    }
    heap[i] = v;
}
// The tag bit is frequently unpredictable. Select one of two precomputed
// contributions without a branch. Invalid IDs go to the unused zero slot.
static inline void accumulate319(const u32* data, usize count, usize n, double w, double* scores) {
    const double contribution[2]={w,w+w};
    #pragma clang loop unroll_count(4)
    for (usize i=0; i<count; ++i) {
        const u32 v=data[i], id=v&0x7fffffff;
        scores[id<=n?id:0]+=contribution[v>>31];
    }
}

// Accumulate compact postings, then select a bounded top-k with the weakest hit
// at the root. Descending traversal cheaply rejects later ties.
EXPORT usize rank316(usize n, const u32* const* lists, const usize* counts,
                     const double* weights, usize k, usize cap, const byte* allowed,
                     double* scores, u32* heap) {
    if (!cap) return 0;
    for (usize t=0; t<k; ++t) accumulate319(lists[t],counts[t],n,weights[t],scores);
    usize used=0;
    for (u32 d=(u32)n; d; --d) {
        if (!(scores[d]>0) || (allowed && !allowed[d])) continue;
        if (used < cap) {
            heap[used++]=d;
            if (used==cap) for (usize i=used/2; i; --i) sift(heap,used,i-1,scores);
        } else if (worse(heap[0],d,scores)) {
            heap[0]=d;
            sift(heap,used,0,scores);
        }
    }
    if (used<cap) for (usize i=used/2; i; --i) sift(heap,used,i-1,scores);
    for (usize len=used; len>1; ) {
        u32 root=heap[0];
        heap[0]=heap[--len];
        heap[len]=root;
        sift(heap,len,0,scores);
    }
    return used;
}

// Small posting batches cross the FFI as a single immutable byte string. This
// avoids building per-term ctypes pointers. Larger batches stay zero-copy.
EXPORT usize rank317(usize n, const u32* data, const usize* bytes,
                     const double* weights, usize k, usize cap, const byte* allowed,
                     double* scores, u32* heap) {
    for (usize t=0; t<k; ++t) {
        const usize count=bytes[t]/4;
        accumulate319(data,count,n,weights[t],scores);
        data+=count;
    }
    return rank316(n,nullptr,nullptr,nullptr,0,cap,allowed,scores,heap);
}

// SSE2 expands four RGB24 pixels to little-endian words. AVX2 expands eight
// pixels with two overlapping 128-bit loads and a lane-local byte shuffle.
// Both read four extra bytes and require those bytes to be inside the input.
static inline __m128i unpack4(const byte* p) {
    __m128i v=_mm_loadu_si128((const __m128i*)p);
    auto a=_mm_and_si128(v, _mm_set_epi32(0,0,0,0xffffff));
    auto b=_mm_and_si128(_mm_slli_si128(v,1),_mm_set_epi32(0,0,0xffffff,0));
    auto c=_mm_and_si128(_mm_slli_si128(v,2),_mm_set_epi32(0,0xffffff,0,0));
    auto d=_mm_and_si128(_mm_slli_si128(v,3),_mm_set_epi32(0xffffff,0,0,0));
    return _mm_or_si128(_mm_or_si128(a,b), _mm_or_si128(c,d));
}
__attribute__((target("avx2"))) static inline __m256i unpack8(const byte* p) {
    auto lo = _mm_loadu_si128((const __m128i*)p);
    auto hi = _mm_loadu_si128((const __m128i*)(p+12));
    auto v = _mm256_inserti128_si256(_mm256_castsi128_si256(lo),hi,1);
    auto mask = _mm_setr_epi8(0,1,2,-1,3,4,5,-1,6,7,8,-1,9,10,11,-1);
    return _mm256_shuffle_epi8(v,_mm256_broadcastsi128_si256(mask));
}
static inline u32 mask4(__m128i x, __m128i key) {
    return _mm_movemask_ps(_mm_castsi128_ps(_mm_cmpeq_epi32(x,key)));
}
__attribute__((target("avx2"))) static inline u32 mask8(__m256i x, __m256i key) {
    return _mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpeq_epi32(x,key)));
}

// Each batch shares its decoded pixels across up to eight active colors.
// Compare four consecutive blocks per key to amortize branch and mask costs.
#define RGB_SCAN(NAME,ATTR,TYPE,SET,UNPACK,MASK,L) \
EXPORT ATTR void NAME(const byte* data, usize n, const u32* codes, usize k, i64* result) { \
    for (usize base=0; base<k; base+=8) { \
        TYPE keys[8]; usize ids[8]; \
        usize live=k-base<8?k-base:8; \
        for (usize j=0; j<live; ++j) { \
            ids[j]=base+j; result[base+j]=-1; \
            keys[j]=SET(__builtin_bswap32(codes[base+j])>>8); \
        } \
        usize i=0; \
        for (; live && i+4*L+2<=n; i+=4*L) { \
            auto p=data+3*i; \
            TYPE a=UNPACK(p), b=UNPACK(p+3*L), c=UNPACK(p+6*L), d=UNPACK(p+9*L); \
            for (usize j=0; j<live; ) { \
                TYPE key=keys[j]; \
                u32 mask=MASK(a,key) | (MASK(b,key)<<L) | (MASK(c,key)<<(2*L)) | (MASK(d,key)<<(3*L)); \
                if (!mask) { ++j; continue; } \
                result[ids[j]]=i+__builtin_ctz(mask); \
                --live; ids[j]=ids[live]; keys[j]=keys[live]; \
            } \
        } \
        for (usize j=0; j<live; ++j) { \
            u32 code=codes[ids[j]]; \
            for (usize pos=i; pos<n; ++pos) { \
                auto p=data+3*pos; \
                if ((((u32)p[0]<<16) | (p[1]<<8) | p[2])==code) {result[ids[j]]=pos; break;} \
            } \
        } \
    } \
}
RGB_SCAN(rgb316_sse2,,__m128i,_mm_set1_epi32,unpack4,mask4,4)
RGB_SCAN(rgb316_avx2,__attribute__((target("avx2"))),__m256i,_mm256_set1_epi32,unpack8,mask8,8)

static inline void interval(usize l, usize r, double w, double* delta, byte* changes) {
    delta[l]+=w;
    delta[r+1]-=w;
    changes[l]=changes[r+1]=1;
}
// For occurrence [p,p+m), starts in [p+m-width,p] contain it. Merge those
// intervals per term before adding their weights to the difference array.
EXPORT usize window316(const u32* text, usize n, const u32* const* words,
                       const usize* sizes, const double* weights, usize count,
                       usize width, double* delta, byte* changes) {
    if (!width || n<=width) return 0;
    const usize last=n-width;
    for (usize t=0; t<count; ++t) {
        const u32* key=words[t];
        const usize m=sizes[t];
        if (!m || m>width) continue;
        const __m128i first=_mm_set1_epi32(key[0]);
        usize left=0, right=0;
        bool have=false;
        for (usize p=0; p<=n-m; ) {
            if (p+4<=n-m+1) {
                u32 mask=mask4(_mm_loadu_si128((const __m128i*)(text+p)),first);
                if (!mask) { p+=4; continue; }
                p+=__builtin_ctz(mask);
            } else if (text[p]!=key[0]) { ++p; continue; }
            usize j=1;
            while (j<m && text[p+j]==key[j]) ++j;
            if (j==m) {
                usize start=(p+m>width)?p+m-width:0;
                if (!have || start>right+1) {
                    if (have) interval(left,right,weights[t],delta,changes);
                    have=true;
                    left=start;
                }
                right=p<last?p:last;
                if (right==last) break;
            }
            ++p;
        }
        if (have) interval(left,right,weights[t],delta,changes);
    }
    double best=0, current=0;
    usize begin=0, span=0, result=0;
    for (usize end=0; end<=last+1; ++end) {
        if (!changes[end] && end!=last+1) continue;
        double eps=best*1e-12;
        if (current>best+eps || (current>=best-eps && end-begin>span)) {
            best=current;
            span=end-begin;
            result=(begin+end-1)/2;
        }
        begin=end;
        current+=delta[end];
    }
    return result;
}

// UTF-32 code-point indices, end exclusive. The query metadata and hints are
// packed by the Python wrapper. All scratch arrays are private to this call.
struct Term317 { usize len; double weight; };
struct Sentence317 { u32 begin, end; double novelty; };
static_assert(sizeof(Term317)==16 && sizeof(Sentence317)==16);

static inline usize find317(const u32* src, usize n, const u32* word, usize m, u32* out) {
    const auto first=_mm_set1_epi32(word[0]);
    const auto last=_mm_set1_epi32(word[m-1]);
    usize p=0, used=0;
    for (; p+4<=n-m+1; p+=4) {
        auto a=_mm_loadu_si128((const __m128i*)(src+p));
        auto z=_mm_loadu_si128((const __m128i*)(src+p+m-1));
        u32 bits=mask4(a,first) & mask4(z,last);
        while (bits) {
            usize pos=p+__builtin_ctz(bits);
            usize j=1;
            while (j+1<m && src[pos+j]==word[j]) ++j;
            if (j+1>=m) out[used++]=(u32)pos;
            bits&=bits-1;
        }
    }
    for (; p+m<=n; ++p) {
        usize j=0;
        while (j<m && src[p+j]==word[j]) ++j;
        if (j==m) out[used++]=(u32)p;
    }
    return used;
}

// A document-local table of position chains. The low ten bits pick a bucket,
// never a match. Full UTF-32 comparisons resolve all collisions. Prepending in
// reverse order preserves ascending hit positions, including overlapping hits.
static inline usize find319(const u32* src, usize n, const u32* word, usize m, u32* out,
                            const uint16_t* buckets) {
    const auto next=buckets+1024;
    usize used=0;
    for (usize i=buckets[word[0]&1023]; i; i=next[i-1]) {
        const usize p=i-1;
        if (p+m>n || src[p]!=word[0] || src[p+m-1]!=word[m-1]) continue;
        usize j=1;
        while (j+1<m && src[p+j]==word[j]) ++j;
        if (j+1>=m) out[used++]=(u32)p;
    }
    return used;
}

static usize focus_impl(const u32* text, usize n, const u32* words, const Term317* terms,
                        usize k, const Sentence317* hints, usize h, usize width, double* work,
                        uint16_t* buckets) {
    if (!width || width>=n) return 0;
    const usize last=n-width;
    auto window=work;
    auto sentences=work+last+2;
    auto hits=(u32*)(sentences+h);
    if (buckets) {
        auto next=buckets+1024;
        for (usize i=n; i; --i) {
            auto& head=buckets[text[i-1]&1023];
            next[i-1]=head;
            head=(uint16_t)i;
        }
    }
    bool matched=false;
    for (usize t=0; t<k; ++t) {
        const auto key=words;
        const usize m=terms[t].len;
        words+=m;
        if (!m || m>width || !(terms[t].weight>0 && terms[t].weight<1e100)) continue;
        usize count=buckets?find319(text,n,key,m,hits,buckets):find317(text,n,key,m,hits);
        if (!count) continue;
        matched=true;
        // Diminishing local frequency suppresses boilerplate without discarding it.
        double w=terms[t].weight*(0.3+1.4/(1.+0.4*(count-1)));
        usize left=0, right=0;
        for (usize j=0; j<count; ++j) {
            usize p=hits[j];
            usize start=p+m>width?p+m-width:0;
            if (!j || start>right+1) {
                if (j) { window[left]+=w; window[right+1]-=w; }
                left=start;
            }
            right=p<last?p:last;
            if (right==last) break;
        }
        window[left]+=w;
        window[right+1]-=w;
        // Count once per sentence, even for overlapping hints in arbitrary order.
        usize p=0;
        for (usize s=0; s<h; ++s) {
            if (s && hints[s].begin<hints[s-1].begin) p=0;
            while (p<count && hits[p]<hints[s].begin) ++p;
            if (p<count && hits[p]+m<=hints[s].end) sentences[s]+=w;
        }
    }
    usize result=0, span=0, runs=0;
    double best=0., current=0.;
    for (usize i=0; i<=last; ) {
        current+=window[i];
        usize l=i;
        hits[runs++]=(u32)i;
        do { window[i++]=current; } while (i<=last && window[i]==0.);
        const double eps=best*1e-12;
        if (current>best+eps || (current>=best-eps && i-l>span)) {
            best=current; span=i-l; result=(l+i-1)/2;
        }
    }
    if (!matched) result=0;
    // The strongest intact sentence is the anchor. Repeated sentences never
    // accumulate bonuses. Ties favor balanced context around the anchor.
    usize gap=n+1;
    for (usize s=0; s<h; ++s) {
        usize a=hints[s].begin, b=hints[s].end;
        if (a>=b || b>n || b-a>width) continue;
        double prior=hints[s].novelty;
        prior=prior>1.?1.:(prior>0.?prior:0.);
        double bonus=matched?sentences[s]*(0.42+0.82*prior):prior;
        if (!(bonus>0)) continue;
        usize start=b>width?b-width:0, stop=a<last?a:last;
        // Find the first intersecting constant-score run, then check only
        // the most balanced point in each run that contains the entire hint.
        usize lo=0, hi=runs;
        while (lo+1<hi) {
            usize mid=(lo+hi)/2;
            if (hits[mid]<=start) lo=mid; else hi=mid;
        }
        const usize center=a+b>width?(a+b-width)/2:0;
        for (usize j=lo; j<runs && hits[j]<=stop; ++j) {
            const double score=window[hits[j]]+bonus, eps=best*1e-12;
            if (score<best-eps) continue;
            usize l=hits[j]>start?hits[j]:start;
            usize r=j+1<runs && hits[j+1]<=stop?hits[j+1]-1:stop;
            usize i=center<l?l:(center>r?r:center);
            const usize x=2*i+width, y=a+b, d=x>y?x-y:y-x;
            if (score>best+eps || d<gap || (d==gap && i<result)) {
                best=score; gap=d; result=i;
            }
        }
    }
    return result;
}

EXPORT usize focus317(const u32* text, usize n, const u32* words, const Term317* terms,
                      usize k, const Sentence317* hints, usize h, usize width, double* work) {
    return focus_impl(text,n,words,terms,k,hints,h,width,work,nullptr);
}

EXPORT usize focus319(const u32* text, usize n, const u32* words, const Term317* terms,
                      usize k, const Sentence317* hints, usize h, usize width, double* work) {
    if (!width || width>=n || n>65535) return 0;
    auto buckets=(uint16_t*)(work+n-width+2+h+(n+1)/2);
    return focus_impl(text,n,words,terms,k,hints,h,width,work,buckets);
}
