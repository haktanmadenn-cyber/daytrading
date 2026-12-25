/* kombinasyon olculeri: her stratejiye 1 kontrat, gun gun toplam. Cikti sirasi kombi.py'deki OL ile ayni */
#include <math.h>
#include <stdint.h>
#define NO 12
#define SIFIR 1e-6          /* toplami sifir olan ay, ondalik artigi yuzunden zarar sayilmasin */
void kombi(const double *D, const double *M, const uint8_t *yok, const double *kon, int ng, int nay, int g26, const int32_t *ix, const int32_t *kk, int64_t n, double *out)
{
    double xm = (ng - 1) / 2.0, sxx = 0, eq[4096];
    for (int g = 0; g < ng; g++) sxx += (g - xm) * (g - xm);
    for (int64_t i = 0; i < n; i++) {
        const int32_t *c = ix + 5 * i; int k = kk[i]; const double *d[5]; double kont = 0;
        for (int j = 0; j < k; j++) { d[j] = D + (int64_t)c[j] * ng; kont += kon[c[j]]; }
        double e = 0, t = 0, dd = 0, se = 0, see = 0, sxe = 0, e26 = 0;
        for (int g = 0; g < ng; g++) {
            double v = 0; for (int j = 0; j < k; j++) v += d[j][g];
            e += v; eq[g] = e; if (e > t) t = e; if (e - t < dd) dd = e - t;
            se += e; see += e * e; sxe += (g - xm) * e; if (g == g26 - 1) e26 = e;
        }
        double ger = kont - 1.5 * dd, ddy = 0; t = 0;                    /* gereken para = kontratlar + en buyuk dususun 1,5 kati; yuzde: hesap = gereken + tepe kar */
        for (int g = 0; g < ng; g++) { if (eq[g] > t) t = eq[g]; double y = (eq[g] - t) / (ger + t); if (y < ddy) ddy = y; }
        double sv = see - se * se / ng, r2 = sv > 0 ? sxe * sxe / (sxx * sv) : 0; if (!(sxe > 0 && e > 0)) r2 = -r2;
        int zay = 0, hz = 0, iki = 0, kurt = 0, kyok = 0; double kotu = 0;
        for (int m = 0; m < nay; m++) {
            double s = 0; int los = 0, bos = 0, kaz = 0;
            for (int j = 0; j < k; j++) { double x = M[(int64_t)c[j] * nay + m]; s += x; if (x > SIFIR) kaz++; if (yok[(int64_t)c[j] * nay + m]) bos++; else if (x < -SIFIR) los++; }
            if (s < -SIFIR) zay++;
            if (s < kotu) kotu = s;
            if (los && los + bos == k) hz++;                             /* o ay islem gorebilen butun stratejiler zararda (henuz borsada olmayan kurtarici sayilmaz) */
            if (los && !kaz) kyok++;                                     /* zarar var, kazanan hic yok (oburleri islem acmamis olabilir) */
            if (los >= 2) { iki++; if (s > 0) kurt++; }
        }
        double *o = out + (int64_t)NO * i;
        o[0] = e; o[1] = e - e26; o[2] = -dd; o[3] = -100 * ddy; o[4] = r2; o[5] = zay; o[6] = kotu; o[7] = hz; o[8] = ger; o[9] = iki; o[10] = kurt; o[11] = kyok;
    }
}
