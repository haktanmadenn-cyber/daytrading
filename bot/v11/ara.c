/* Samurai v1.1 kombinasyon aramasi. Bir kombinasyonun butun gunlerini gercek kontrat parasiyla oynatir:
   gereken para = hangi gun baslarsan basla para bitmesin: max_gun [ o gunun primleri + f x (o gune kadarki dusus) ]; ayni hesap bugunku kontrat fiyatiyla da (P2, C2: T + 1 satir, ilki hepsi ayni gun acilirsa) yapilir, buyugu alinir
   taban: k-1'li bir grup; eklenecek butun stratejiler ayni anda 8'erli denenir.
   gcc -O3 -march=native -fopenmp -shared -fPIC -o ara.so ara.c */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <omp.h>
#include <immintrin.h>
#define B 32
typedef float v8 __attribute__((vector_size(32)));
static inline v8 mx(v8 a, v8 b) { return (v8)_mm256_max_ps((__m256)a, (__m256)b); }
/* n strateji, T gun. P: kar/zarar (T x n), C: odenen prim (T x n), ikisi de gun oncelikli ve n 8'in kati. taban: m adet, her biri kt uyeli.
   cikti: m x n -> G (gereken), Z (kaybeden gunlerin toplami, arti sayi) */
static void bir(int n, int T, const float *P, const float *C, const int32_t *u, int kt, float f, float *G, float *Z, int ek)
{
    float *bp = aligned_alloc(32, 4 * ((T + 7) & ~7)), *bc = aligned_alloc(32, 4 * ((T + 7) & ~7));
    for (int d = 0; d < T; d++) { float a = 0, b = 0; for (int j = 0; j < kt; j++) { a += P[(long)d * n + u[j]]; b += C[(long)d * n + u[j]]; } bp[d] = a; bc[d] = b; }
    for (int m0 = 0; m0 < n; m0 += B) {
        v8 e[B / 8], t[B / 8], g[B / 8], z[B / 8]; memset(e, 0, sizeof e); memset(t, 0, sizeof t); memset(g, 0, sizeof g); memset(z, 0, sizeof z); if (ek) memcpy(g, G + m0, sizeof g);
        for (int d = 0; d < T; d++) {
            const v8 *p = (const v8 *)(P + (long)d * n + m0), *c = (const v8 *)(C + (long)d * n + m0);
            for (int q = 0; q < B / 8; q++) {
                v8 x = p[q] + bp[d]; g[q] = mx(g[q], c[q] + bc[d] + f * (t[q] - e[q])); z[q] += mx(-x, (v8){0}); e[q] += x; t[q] = mx(t[q], e[q]);
            }
        }
        for (int q = 0; q < B / 8; q++) { g[q] = mx(g[q], f * (t[q] - e[q])); memcpy(G + m0 + 8 * q, &g[q], 32); if (!ek) memcpy(Z + m0 + 8 * q, &z[q], 32); }
    }
    free(bp); free(bc);
}
typedef struct { float s; int32_t b, m; } Y;                  /* yigin: puan, taban sirasi, eklenen */
static void koy(Y *h, int *hn, int K, float s, int b, int m)
{
    int i; if (*hn < K) { i = (*hn)++; while (i) { int u = (i - 1) >> 1; if (h[u].s <= s) break; h[i] = h[u]; i = u; } h[i] = (Y){s, b, m}; return; }
    if (s <= h[0].s) return; i = 0; for (;;) { int q = 2 * i + 1; if (q >= K) break; if (q + 1 < K && h[q + 1].s < h[q].s) q++; if (h[q].s >= s) break; h[i] = h[q]; i = q; } h[i] = (Y){s, b, m};
}
/* genislet: her tabana, tabandaki en buyuk siradan sonraki (sirali=1) ya da butun (sirali=0) uygun stratejileri ekle; nb butce ve iki olcu icin ilk K.
   but[nb]: butce (<=0: sinirsiz). olcu 0: takim x kar; olcu 1: kazanc / kayip, kari taban[b] ustunde olanlardan; olcu 2: (yalniz isin genisligi icin) butce/gerek x kar, tam sayisiz
   his: hisse numarasi (ayni hisseden en cok 2), yeni + enaz: en az bir uyesi yeni hisseden olsun. ys: [nb*3][K] yigin ciktilari; yn sayilari */
void genislet(int n, int T, const float *P, const float *C, const float *P2, const float *C2, const double *kar, const uint8_t *yasak, const int32_t *his, const uint8_t *yeni, int enaz, long m, const int32_t *tab, int kt, int sirali, float f, int nb, const double *but, const double *taban, int K, Y *ys, int *yn, double *sayi)
{
    int nt = omp_get_max_threads(); Y *hy = malloc(sizeof(Y) * (size_t)K * nb * 3 * nt); int *hn = calloc(nb * 3 * nt, sizeof(int)); double say = 0;
#pragma omp parallel reduction(+ : say)
    {
        int w = omp_get_thread_num(); float *G = aligned_alloc(32, 4 * (size_t)n), *Z = aligned_alloc(32, 4 * (size_t)n); Y *h = hy + (size_t)K * nb * 3 * w; int *q = hn + nb * 3 * w;
#pragma omp for schedule(dynamic, 64)
        for (long i = 0; i < m; i++) {
            const int32_t *u = tab + i * kt; double kr = 0; int en = -1; for (int j = 0; j < kt; j++) { kr += kar[u[j]]; if (u[j] > en) en = u[j]; }
            int h1 = -1, h2 = -1, yn_ = 0; for (int j = 0; j < kt; j++) { yn_ |= yeni[u[j]]; for (int l = 0; l < j; l++) if (his[u[j]] == his[u[l]]) { if (h1 < 0) h1 = his[u[j]]; else h2 = his[u[j]]; } }
            bir(n, T, P, C, u, kt, f, G, Z, 0); if (P2) bir(n, T + 1, P2, C2, u, kt, f, G, Z, 1);
            for (int a = sirali ? en + 1 : 0; a < n; a++) {
                if (his[a] == h1 || his[a] == h2 || (enaz && !yn_ && !yeni[a])) continue;
                int kotu = 0; for (int j = 0; j < kt; j++) kotu |= yasak[(long)u[j] * n + a]; if (kotu) continue;
                double k = kr + kar[a]; if (k <= 0) continue; say++;
                for (int b = 0; b < nb; b++) {
                    double tk = 1, oran = 1; if (but[b] > 0) { oran = but[b] / G[a]; if (oran < 1) continue; tk = floor(oran); }
                    Y *hh = h + (size_t)K * 3 * b; koy(hh, q + 3 * b, K, (float)(tk * k), i, a); koy(hh + 2 * K, q + 3 * b + 2, K, (float)(oran * k), i, a);
                    if (tk * k >= taban[b]) koy(hh + K, q + 3 * b + 1, K, (float)((k + Z[a]) / (Z[a] + 1)), i, a);
                }
            }
        }
        free(G); free(Z);
    }
    for (int s = 0; s < nb * 3; s++) { yn[s] = 0; for (int w = 0; w < nt; w++) { Y *h = hy + (size_t)K * (nb * 3 * w + s); for (int i = 0; i < hn[nb * 3 * w + s]; i++) koy(ys + (size_t)K * s, yn + s, K, h[i].s, h[i].b, h[i].m); } }
    sayi[0] = say; free(hy); free(hn);
}
