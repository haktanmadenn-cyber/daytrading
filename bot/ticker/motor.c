// Samurai ticker taramasi: hizli motor. Kurallar bot/tunel_v4.py simule4 + degerlendir4 ile birebir ayni (dogrula.py ile sinanir).
// Fikir: bir giris adayinin cikisi filtreye bagli degil. Once butun adaylar ve cikislari bulunur, sonra her filtre bu listeden gecer.
// Derleme: gcc -O3 -march=native -shared -fPIC motor.c -o motor.so -lm
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define TAMPON 0.15
#define KOV 0.5
#define SON 945
#define MAL 0.02
#define KOM 0.05
#define MIN_P0 0.05

static int IGNE = 1;                 // 1: mum T bicimli (fitil) kapanirsa cizgiye degme cikis sayilmaz (panelin kurali; ancak mum kapaninca bilinir). 0: ilk degmede cik. 2: degince mumun kapanisini bekle, T bicimli degilse kapanista cik (0 ve 2 canli yapilabilir)
void igne_ayar(int v) { IGNE = v; }

typedef struct {                     // bir zaman dilimindeki mumlar
    int N, i0;
    const double *o, *h, *l, *c, *atr;
    const int *s, *e, *son_dk;
    const uint8_t *son_mum, *ilk;
    const int *gun;                  // girisin gunu (gun0'dan itibaren, onceki gunler negatif)
    const int *kix;                  // o mumun kapanisina en yakin strike'in sirasi (-1: yok)
} Mum;

typedef struct {                     // dakikalar ve opsiyon fiyatlari
    const double *dl, *dh;
    const int *dk;                   // 0-389
    const int64_t *yer;              // gun -> fiyat matrisinin baslangici
    const int *nk;                   // gun -> strike sayisi
    const float *P;                  // [Call strikelari, sonra Put strikelari] x 390; bos = NaN
    const uint8_t *gecerli;
} Pazar;

// donus: aday sayisi. gi, ci (mum), yon, gdk, cdk (dakika), d (gun), p0, p1, r (100 $'lik islem), gec
int adaylar(const Mum *m, const Pazar *p, const double *Ug, const double *Lg, const double *Uc, const double *Lc, int enc,
            int *gi, int *ci, int8_t *yon, int *gdk, int *cdk, int *gd, double *P0, double *P1, double *R, uint8_t *gec) {
    int n = 0;
    for (int i = m->i0; i < m->N; i++) {
        double at = m->atr[i], ug = Ug[i], uc = Uc[i];
        if (isnan(ug) || isnan(uc) || isnan(at)) continue;
        if (m->son_mum[i] || m->ilk[i] || m->son_dk[i] > SON) continue;
        double tp = TAMPON * at, c = m->c[i], o = m->o[i], g = ug; int y = 0;
        if (c > g + tp && o <= g && c - g <= KOV * at) y = 1;
        else { g = Lg[i]; if (c < g - tp && o >= g && g - c <= KOV * at) y = -1; }
        if (!y) continue;
        int j = i + 1, cik = -1, cd = -1;
        for (; j < m->N; j++) {
            double a2 = m->atr[j];
            if (isnan(Ug[j]) || isnan(Uc[j]) || isnan(a2)) { if (m->son_mum[j]) { cik = j; cd = m->e[j]; break; } continue; }
            double t2 = TAMPON * a2, cj = m->c[j], oj = m->o[j], hj = m->h[j], lj = m->l[j], sev, rng; int deg;
            if (y > 0) {
                sev = Uc[j] - t2; deg = lj <= sev;
                if (deg) { rng = hj - lj; if (IGNE && rng > 0 && fabs(cj - oj) <= 0.3 * rng && (oj < cj ? oj : cj) - lj >= 0.6 * rng && cj > sev) deg = 0; }
            } else {
                sev = Lc[j] + t2; deg = hj >= sev;
                if (deg) { rng = hj - lj; if (IGNE && rng > 0 && fabs(cj - oj) <= 0.3 * rng && hj - (oj > cj ? oj : cj) >= 0.6 * rng && cj < sev) deg = 0; }
            }
            if (deg) {
                int a = m->s[j], b = m->e[j], q = a;
                if (y > 0) { while (q <= b && !(p->dl[q] <= sev)) q++; } else { while (q <= b && !(p->dh[q] >= sev)) q++; }
                cik = j; cd = IGNE == 2 ? b : q <= b ? q : a; break;
            }
            if (m->son_mum[j]) { cik = j; cd = m->e[j]; break; }
        }
        if (cik < 0) break;                                   // veri bitti, islem acik kaldi (eski motor da yazmaz)
        if (n >= enc) return -1;
        int d = m->gun[i], k = m->kix[i]; double p0 = NAN, p1 = NAN;
        if (d >= 0 && k >= 0) {
            const float *A = p->P + p->yer[d] + (int64_t)((y > 0 ? 0 : p->nk[d]) + k) * 390;
            p0 = A[p->dk[m->e[i]]]; p1 = A[p->dk[cd]];
        }
        gi[n] = i; ci[n] = cik; yon[n] = (int8_t)y; gdk[n] = m->e[i]; cdk[n] = cd; gd[n] = d; P0[n] = p0; P1[n] = p1;
        gec[n] = d >= 0 && !isnan(p0) && !isnan(p1) && p0 > 0 && p->gecerli[d];
        double net = 0;
        if (gec[n]) { double x = p1 - MAL; if (x < 0) x = 0; net = (x - (p0 + MAL)) * 100 - 2 * KOM; }
        R[n] = gec[n] && p0 >= MIN_P0 ? net / (p0 * 100) * 100 : 0;
        n++;
    }
    return n;
}

// bir filtreden gec: hangi adaylar islem olur (pozisyon acikken yeni giris yok)
static int gecir(int n, const int *gi, const int *ci, const int8_t *yon, const uint8_t *kL, const uint8_t *kS, uint8_t *al) {
    int son = -1, t = 0;
    for (int q = 0; q < n; q++) {
        al[q] = 0;
        if (gi[q] < son) continue;
        if (yon[q] > 0 ? (kL && kL[gi[q]]) : (kS && kS[gi[q]])) continue;
        al[q] = 1; son = ci[q]; t++;
    }
    return t;
}

#define NM 21
// v: gecerli gunlerin serisi (100 $'lik islem), u: 1 kontrat $. G: kac gun kullanilacak, G1: 2025 sonuna kadar olan gun sayisi
static void olc(int G, int G1, const double *v, const double *u, const int *ay, int na, float *M) {
    int n = 0, w = 0, k10 = 0, k5 = 0, k3 = 0, zay = 0; double top = 0, t1 = 0, us = 0, up = 0, udd = 0, pk = 0, dd = 0, s10 = 0, s5 = 0, s3 = 0, kotu = 0;
    double xm = (G - 1) / 2.0, se = 0, see = 0, sxe = 0, A[90], b5[5] = {0, 0, 0, 0, 0}; memset(A, 0, sizeof(A));
    for (int d = 0; d < G; d++) {
        double r = v[d];
        if (r != 0) {
            n++; if (r > 0) w++;
            if (r > b5[4]) { b5[4] = r; for (int q = 4; q > 0 && b5[q] > b5[q - 1]; q--) { double z = b5[q]; b5[q] = b5[q - 1]; b5[q - 1] = z; } }
        }
        top += r; if (top > pk) pk = top; if (pk - top > dd) dd = pk - top;
        se += top; see += top * top; sxe += (d - xm) * top; if (d < G1) t1 = top;
        us += u[d]; if (us > up) up = us; if (up - us > udd) udd = up - us;
        A[ay[d]] += r;
        s10 += r; s5 += r; s3 += r;
        if (d % 10 == 9) { k10 += s10 > 0; s10 = 0; } if (d % 5 == 4) { k5 += s5 > 0; s5 = 0; } if (d % 3 == 2) { k3 += s3 > 0; s3 = 0; }
    }
    for (int a = 0; a < na; a++) { if (A[a] < kotu) kotu = A[a]; zay += A[a] < 0; }
    double vx = G * ((double)G * G - 1) / 12.0, ve = see - se * se / G, r2 = ve > 1e-9 && vx > 0 ? sxe * sxe / (vx * ve) : 0;
    M[0] = n; M[1] = w; M[2] = top; M[3] = t1; M[4] = top > 0 && sxe > 0 ? r2 : -r2;   /* duz ama asagi giden cizgi istikrarli sayilmaz */ M[5] = dd; M[6] = kotu; M[7] = zay; M[8] = us; M[9] = udd; M[10] = b5[0] + b5[1] + b5[2] + b5[3] + b5[4];
    M[11] = G >= 10 ? (double)k10 / (G / 10) : 0; M[12] = G >= 5 ? (double)k5 / (G / 5) : 0; M[13] = G >= 3 ? (double)k3 / (G / 3) : 0;
}

// Bir strateji ayarini butun filtrelerle olc. M: [NF][2 taraf][NM]. gix: gun -> gecerli gun sirasi (-1: gecersiz)
int tara(const Mum *m, const Pazar *p, const double *Ug, const double *Lg, const double *Uc, const double *Lc, int NF, const uint8_t *kL, const uint8_t *kS,
         int G, int G1, const int *gix, const uint8_t *ayi, const int *ay, int na, float *M) {
    enum { ENC = 6000 };
    static __thread int gi[ENC], ci[ENC], gdk[ENC], cdk[ENC], gd[ENC]; static __thread int8_t yon[ENC]; static __thread double P0[ENC], P1[ENC], R[ENC]; static __thread uint8_t gec[ENC], al[ENC];
    static __thread double v[2][1400], u[2][1400];
    int n = adaylar(m, p, Ug, Lg, Uc, Lc, ENC, gi, ci, yon, gdk, cdk, gd, P0, P1, R, gec);
    if (n < 0) return -1;
    memset(M, 0, sizeof(float) * NF * 2 * NM);
    if (!n) return 0;
    for (int f = 0; f < NF; f++) {
        gecir(n, gi, ci, yon, kL + (int64_t)f * m->N, kS + (int64_t)f * m->N, al);
        memset(v[0], 0, sizeof(double) * G); memset(v[1], 0, sizeof(double) * G); memset(u[0], 0, sizeof(double) * G); memset(u[1], 0, sizeof(double) * G);
        double ek[2][7]; memset(ek, 0, sizeof(ek));
        for (int q = 0; q < n; q++) {
            if (!al[q] || gd[q] < 0) continue;
            int d = gix[gd[q]];
            if (d < 0 || d >= G) continue;                    // gun gecersiz ya da kesim tarihinden sonra
            for (int t = 0; t < 2; t++) {
                if (t && !ayi[gd[q]]) continue;
                ek[t][6]++;                                   // butun sinyaller (opsiyon fiyati bulunmasa da)
                if (!gec[q]) continue;
                double x = P1[q] - MAL; if (x < 0) x = 0; double net = (x - (P0[q] + MAL)) * 100 - 2 * KOM;
                v[t][d] += R[q]; u[t][d] += net;
                ek[t][0]++; ek[t][1] += P0[q] * 100; ek[t][2] += cdk[q] - gdk[q]; if (yon[q] > 0) ek[t][3]++;
                if (P0[q] < 1) { ek[t][4]++; ek[t][5] += R[q]; }
            }
        }
        for (int t = 0; t < 2; t++) {
            float *z = M + ((int64_t)f * 2 + t) * NM;
            if (ek[t][0] == 0) { z[20] = ek[t][6]; continue; }
            olc(G, G1, v[t], u[t], ay, na, z);
            for (int q = 0; q < 7; q++) z[14 + q] = ek[t][q];
        }
    }
    return n;
}

// tek filtre, islem islem dokum
int dok(const Mum *m, const Pazar *p, const double *Ug, const double *Lg, const double *Uc, const double *Lc, const uint8_t *kL, const uint8_t *kS, int enc,
        int *gi, int *ci, int8_t *yon, int *gdk, int *cdk, int *gd, double *P0, double *P1, double *R, uint8_t *gec, uint8_t *al) {
    int n = adaylar(m, p, Ug, Lg, Uc, Lc, enc, gi, ci, yon, gdk, cdk, gd, P0, P1, R, gec);
    if (n > 0) gecir(n, gi, ci, yon, kL, kS, al);
    return n;
}

// opsiyon mumlarindan dakika dakika son fiyat (en cok 15 dakika eski)
void doldur(int n, const int *dk, const float *c, float *A) {
    int q = 0, son = -1000; float v = NAN;
    for (int k = 0; k < 390; k++) {
        while (q < n && dk[q] <= k) { son = dk[q]; v = c[q]; q++; }
        A[k] = k - son <= 15 ? v : NAN;
    }
}
int nm(void) { return NM; }
