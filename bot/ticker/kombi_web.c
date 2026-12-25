/* Ticker eklenince sayfasinin hizli hesabi (docs/ticker/kombi/hesap.wasm). hesap.js'teki Tarayici ile ayni kurallar, ayni sonuc; orada yedek olarak duruyor.
   Derleme: clang --target=wasm32 -O3 -msimd128 -ffast-math -fno-finite-math-only -nostdlib -Wl,--no-entry -Wl,--export-dynamic -Wl,-z,stack-size=65536 -Wl,--initial-memory=1048576 -o docs/ticker/kombi/hesap.wasm bot/ticker/kombi_web.c */
#include <stdint.h>
#include <wasm_simd128.h>
#define AC __attribute__((visibility("default")))
#define KUTU (1 << 18)
#define COK 512            /* en cok strateji; kombinasyon kodu da bu tabanda */
extern unsigned char __heap_base; static uint32_t yer;
AC void *ayir(uint32_t b) { if (!yer) yer = (uint32_t)&__heap_base; yer = (yer + 15) & ~15u; void *p = (void *)yer; yer += b; uint32_t s = (yer + 65535) >> 16, v = __builtin_wasm_memory_size(0); if (s > v && __builtin_wasm_memory_grow(0, s - v) == (__SIZE_TYPE__)-1) return 0; return p; }
void *memset(void *d, int c, __SIZE_TYPE__ n) { unsigned char *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, __SIZE_TYPE__ n) { unsigned char *p = d; const unsigned char *q = s; while (n--) *p++ = *q++; return d; }

typedef struct { double *p, *c; int n; double esik; } Yigin;
static int n, T, NM, k, K, ns, tur; static double but, taban, sxx, fk; static int sinir;
static const double *E, *M, *kar, *st, *se, *G, *kon; static const float *F; static const uint8_t *X, *bul, *sem; static const int32_t *Llo, *Lhi, *Alo, *Ahi;
static Yigin Y[5]; static uint32_t *hk, *hr, *hz; static double *Rk, *Rr, *Rz; AC double sayi[2];       /* uygun, denenen */
static uint16_t L[5][COK]; static uint8_t say[256]; static double PM[5][64], GP[5][COK]; static float PE[4096];
typedef struct { int i, bul, alo, ahi, olo, ohi; double kar, kon, st, se, see, kod; } On; static On on[5];

AC void kur(int n_, int T_, int NM_, int k_, int K_, int ns_, double but_, double taban_, double sxx_, double fk_, const double *E_, const float *F_, const double *M_, const double *kar_, const double *st_, const double *se_, const double *G_, const double *kon_, const uint8_t *X_, const uint8_t *bul_, const uint8_t *sem_, const int32_t *a, const int32_t *b, const int32_t *c, const int32_t *d)
{
    n = n_; T = T_; NM = NM_; k = k_; K = K_; ns = ns_; but = but_; sinir = but_ < 1e300; taban = taban_; sxx = sxx_; fk = fk_; E = E_; F = F_; M = M_; kar = kar_; st = st_; se = se_; G = G_; kon = kon_; X = X_; bul = bul_; sem = sem_; Llo = a; Lhi = b; Alo = c; Ahi = d;
    for (int i = 0; i < 5; i++) { Y[i].p = ayir(8 * K); Y[i].c = ayir(8 * K); Y[i].n = 0; Y[i].esik = -1e300; }
    hk = ayir(4 * KUTU); hr = ayir(4 * KUTU); hz = ayir(4 * 65); Rk = ayir(8 * KUTU); Rr = ayir(8 * KUTU); Rz = ayir(8 * 65);
    memset(hk, 0, 4 * KUTU); memset(hr, 0, 4 * KUTU); memset(hz, 0, 4 * 65); sayi[0] = sayi[1] = 0;
}
AC uint32_t *sayim(int i) { return i == 0 ? hk : i == 1 ? hr : hz; }
AC double *sira(int i) { return i == 0 ? Rk : i == 1 ? Rr : Rz; }
AC double *yp(int i) { return Y[i].p; } AC double *yc(int i) { return Y[i].c; } AC int yn(int i) { return Y[i].n; } AC double *sayilar(void) { return sayi; }

static void ekle(Yigin *y, double p, double c)
{
    double *P = y->p, *C = y->c; int i;
    if (y->n < K) { i = y->n++; while (i) { int u = (i - 1) >> 1; if (P[u] <= p) break; P[i] = P[u]; C[i] = C[u]; i = u; } P[i] = p; C[i] = c; if (y->n == K) y->esik = P[0]; return; }
    i = 0; for (;;) { int q = 2 * i + 1; if (q >= K) break; if (q + 1 < K && P[q + 1] < P[q]) q++; if (P[q] >= p) break; P[i] = P[q]; C[i] = C[q]; i = q; } P[i] = p; C[i] = c; y->esik = P[0];
}
typedef struct { int m, z; double kr, kt, r2, dd; } Aday;
static double kesin(int d, int m) { double e = 0, tepe = 0, dd = 0; for (int t = 0; t < T; t++) { double x = E[(long)m * T + t]; for (int j = 0; j < d; j++) x += E[(long)on[j].i * T + t]; if (x > tepe) tepe = x; else if (tepe - x > dd) dd = tepe - x; } (void)e; return dd; }
static void dortlu(const Aday *a, int s, float *dd)      /* en cok 4 kombinasyonun gunluk en buyuk dususu birlikte */
{
    const float *f0 = F + (long)a[0].m * T, *f1 = F + (long)a[s > 1 ? 1 : 0].m * T, *f2 = F + (long)a[s > 2 ? 2 : 0].m * T, *f3 = F + (long)a[s > 3 ? 3 : 0].m * T; v128_t tepe = wasm_f32x4_splat(0), d = tepe; int t = 0;
    for (; t + 4 <= T; t += 4) {
        v128_t q = wasm_v128_load(PE + t), a0 = wasm_f32x4_add(q, wasm_v128_load(f0 + t)), a1 = wasm_f32x4_add(q, wasm_v128_load(f1 + t)), a2 = wasm_f32x4_add(q, wasm_v128_load(f2 + t)), a3 = wasm_f32x4_add(q, wasm_v128_load(f3 + t));
        v128_t b0 = wasm_i32x4_shuffle(a0, a1, 0, 4, 1, 5), b1 = wasm_i32x4_shuffle(a0, a1, 2, 6, 3, 7), b2 = wasm_i32x4_shuffle(a2, a3, 0, 4, 1, 5), b3 = wasm_i32x4_shuffle(a2, a3, 2, 6, 3, 7);
        v128_t c[4] = {wasm_i64x2_shuffle(b0, b2, 0, 2), wasm_i64x2_shuffle(b0, b2, 1, 3), wasm_i64x2_shuffle(b1, b3, 0, 2), wasm_i64x2_shuffle(b1, b3, 1, 3)};
        for (int j = 0; j < 4; j++) { tepe = wasm_f32x4_pmax(tepe, c[j]); d = wasm_f32x4_pmax(d, wasm_f32x4_sub(tepe, c[j])); }
    }
    for (; t < T; t++) { v128_t c = wasm_f32x4_add(wasm_f32x4_splat(PE[t]), wasm_f32x4_make(f0[t], f1[t], f2[t], f3[t])); tepe = wasm_f32x4_pmax(tepe, c); d = wasm_f32x4_pmax(d, wasm_f32x4_sub(tepe, c)); }
    wasm_v128_store(dd, d);
}
static void son(int d, int nc)
{
    const On *o = &on[d - 1]; const double *pm = PM[d - 1], *gp = GP[d - 1]; const uint16_t *l = L[d - 1]; static Aday A[COK]; int na = 0; const double fr = (KUTU - 2) / 2.0;
    for (int c = 0; c < nc; c++) {
        int m = l[c], b = o->bul + bul[m]; if (b == 0 || b == k) continue; sayi[1]++;
        int lo = o->alo & Alo[m] & (o->olo | Llo[m]), hi = o->ahi & Ahi[m] & (o->ohi | Lhi[m]); if (lo | hi) { if (k > 2 || __builtin_popcount(lo) + __builtin_popcount(hi) > 2) continue; }
        double kr = o->kar + kar[m]; if (kr <= 0) continue; double kt = o->kon + kon[m]; if (kt > but) continue;
        double e = 0, tepe = 0, dd = 0; int z = 0; const double *w = M + (long)m * NM; for (int a = 0; a < NM; a++) { double s = pm[a] + w[a]; z += s < -1e-6; e += s; tepe = e > tepe ? e : tepe; double q = tepe - e; dd = q > dd ? q : dd; }
        if (sinir && kt + 1.5 * dd > but) continue;
        double s1 = o->st + st[m], s0 = o->se + se[m], sv = o->see + 2 * gp[m] + G[(long)m * n + m] - s0 * s0 / T, r2 = sv > 0 ? s1 * s1 / (sxx * sv) : 0; if (!(s1 > 0)) r2 = -r2;
        if (tur == 1) {
            if (!sinir) {      /* sermaye siniri yoksa uygunluk belli, gunluk dusus yalniz "en guvenli" icin gerekir */
                double kod = o->kod * COK + m; sayi[0]++; hk[(int)(kr * fk)]++; hr[(int)((r2 + 1) * fr)]++; hz[z]++;
                if (kr > Y[0].esik) ekle(&Y[0], kr, kod);
                if (kr >= taban) { if (r2 > Y[1].esik) ekle(&Y[1], r2, kod); double p = -z * 1e7 + kr; if (p > Y[2].esik) ekle(&Y[2], p, kod); }
                if (kr / (dd > 100 ? dd : 100) <= Y[3].esik) continue;
            }
        } else {
            double p = -(Rk[(int)(kr * fk)] + Rr[(int)((r2 + 1) * fr)] + Rz[z]) + kr * 1e-9; if (p <= Y[4].esik) continue;
            if (!sinir) { ekle(&Y[4], p, o->kod * COK + m); continue; } dd = p;
        }
        A[na++] = (Aday){m, z, kr, kt, r2, dd};
    }
    if (!na) return;
    for (int t = 0; t < T; t++) { float s = 0; for (int j = 0; j < d; j++) s += F[(long)on[j].i * T + t]; PE[t] = s; }
    for (int i = 0; i < na; i += 4) {
        int s = na - i < 4 ? na - i : 4; float q[4]; dortlu(A + i, s, q);
        for (int j = 0; j < s; j++) {
            Aday *a = A + i + j; double dd = q[j], kod = o->kod * COK + a->m; if (sinir) { double f = a->kt + 1.5 * dd - but; if (f > .5) continue; if (f > -.5) { dd = kesin(d, a->m); if (a->kt + 1.5 * dd > but) continue; } }
            if (tur == 2) { if (a->dd > Y[4].esik) ekle(&Y[4], a->dd, kod); continue; }
            if (sinir) { sayi[0]++; hk[(int)(a->kr * fk)]++; hr[(int)((a->r2 + 1) * fr)]++; hz[a->z]++; if (a->kr > Y[0].esik) ekle(&Y[0], a->kr, kod); if (a->kr >= taban) { if (a->r2 > Y[1].esik) ekle(&Y[1], a->r2, kod); double p = -a->z * 1e7 + a->kr; if (p > Y[2].esik) ekle(&Y[2], p, kod); } }
            double p = a->kr / (dd > 100 ? dd : 100); if (p * 1.0001 > Y[3].esik) { dd = kesin(d, a->m); p = a->kr / (dd > 100 ? dd : 100); if (p > Y[3].esik) ekle(&Y[3], p, kod); }
        }
    }
}
static void in_(int d, int i, int nc, int tek)
{
    int u = d - 1; On *o = &on[u]; const On *q = u ? &on[u - 1] : 0; say[sem[i]]++;
    for (int a = 0; a < NM; a++) PM[u][a] = (u ? PM[u - 1][a] : 0) + M[(long)i * NM + a];
    for (int m = 0; m < n; m++) GP[u][m] = (u ? GP[u - 1][m] : 0) + G[(long)i * n + m];
    *o = q ? (On){i, q->bul + bul[i], q->alo & Alo[i], q->ahi & Ahi[i], q->olo | Llo[i], q->ohi | Lhi[i], q->kar + kar[i], q->kon + kon[i], q->st + st[i], q->se + se[i], q->see + 2 * GP[u - 1][i] + G[(long)i * n + i], q->kod * COK + i} : (On){i, bul[i], Alo[i], Ahi[i], Llo[i], Lhi[i], kar[i], kon[i], st[i], se[i], G[(long)i * n + i], i};
    if (d == k - 1) son(d, nc);
    else for (int c = 0; c < nc; c++) {
        int j = L[u][c], y = 0; if (tek >= 0 && j != tek) continue;
        for (int e = c + 1; e < nc; e++) { int m = L[u][e]; if (!X[(long)j * n + m] && say[sem[m]] + (sem[m] == sem[j]) < 2) L[d][y++] = m; }
        if (o->kon + kon[j] < but) in_(d + 1, j, y, -1);
    }
    say[sem[i]]--;
}
AC void tara(int a, int b, int t)      /* b < 0: a ile baslayan hepsi */
{
    int c = 0; tur = t; memset(say, 0, 256); if (b >= 0 && X[(long)a * n + b]) return;
    for (int m = a + 1; m < n; m++) if (!X[(long)a * n + m]) L[0][c++] = m;
    in_(1, a, c, b);
}
