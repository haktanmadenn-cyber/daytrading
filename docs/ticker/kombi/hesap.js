"use strict";
// Kombinasyon hesabı. Sayfa bunu arka planda (Worker) çalıştırır; aynı dosya Node'da da sınanır.
// Kural: 3'lü-5'lide hiçbir ay hepsi birden zararda değil (2'lide en çok 2 ay), en az 1 bull 1 bear, aynı hisseden en çok 2,
// birbirinin ikizi olanlar (X) yan yana konmaz. Ölçü: her stratejiye 1 kontrat, gereken para = kontratlar + en büyük düşüşün 1,5 katı.
const SIFIR = 1e-6, KUTU = 1 << 18, COK = 512, ENLER = ['kar', 'istikrar', 'zay', 'guven', 'denge'];

// S: [{ sym, t, kon, g, r, var, yeni }], T: gün sayısı, ay: her günün ay sırası, NM: ay sayısı
function hazirla(S, T, ay, NM) {
  const n = S.length, E = new Float64Array(n * T), M = new Float64Array(n * NM), kar = new Float64Array(n), st = new Float64Array(n), se = new Float64Array(n), G = new Float64Array(n * n), X = new Uint8Array(n * n), kon = Float64Array.from(S, s => s.kon), bul = Uint8Array.from(S, s => s.t ? 0 : 1);
  const ad = [...new Set(S.map(s => s.sym))], sem = Uint8Array.from(S, s => ad.indexOf(s.sym)), Llo = new Int32Array(n), Lhi = new Int32Array(n), Alo = new Int32Array(n), Ahi = new Int32Array(n), xm = (T - 1) / 2, D = [];
  S.forEach((s, i) => {
    const d = new Float64Array(T); s.g.forEach((g, j) => { d[g] += s.r[j]; }); D.push(d); let e = 0;
    for (let t = 0; t < T; t++) { const v = d[t] * s.kon / 100; e += v; E[i * T + t] = e; M[i * NM + ay[t]] += v; st[i] += (t - xm) * e; se[i] += e; }
    kar[i] = e;
    for (let m = 0; m < NM; m++) { const yok = s.var ? s.var[m] === '0' : false, los = !yok && M[i * NM + m] < -SIFIR; if (los) m < 32 ? Llo[i] |= 1 << m : Lhi[i] |= 1 << (m - 32); if (los || yok) m < 32 ? Alo[i] |= 1 << m : Ahi[i] |= 1 << (m - 32); }
  });
  for (let i = 0; i < n; i++) for (let j = 0; j <= i; j++) { let q = 0; for (let t = 0; t < T; t++) q += E[i * T + t] * E[j * T + t]; G[i * n + j] = G[j * n + i] = q; }
  // yan yana gelemeyenler: aynı yeni ticker'dan iki bull ya da iki bear; ikizler (günlük sonuçları 0,85'ten fazla birlikte oynayanlar)
  const ort = D.map(d => d.reduce((a, b) => a + b, 0) / T), sap = D.map((d, i) => Math.sqrt(d.reduce((a, b) => a + (b - ort[i]) ** 2, 0)));
  for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) {
    if (!S[i].yeni && !S[j].yeni) continue; let x = S[i].yeni && S[j].yeni && S[i].sym === S[j].sym && S[i].t === S[j].t;
    if (!x) { let q = 0; const a = D[i], b = D[j]; for (let t = 0; t < T; t++) q += a[t] * b[t]; x = (q - T * ort[i] * ort[j]) / (sap[i] * sap[j]) > .85; }
    if (x) X[i * n + j] = X[j * n + i] = 1;
  }
  return { n, T, NM, E, M, kar, st, se, G, X, kon, bul, sem, ns: ad.length, Llo, Lhi, Alo, Ahi };
}

class Yigin {      // en iyi K: en kötüsü tepede
  constructor(K) { this.K = K; this.p = new Float64Array(K); this.c = new Float64Array(K); this.n = 0; this.esik = -Infinity; }
  ekle(p, c) {
    const P = this.p, C = this.c; let i;
    if (this.n < this.K) { i = this.n++; while (i) { const u = (i - 1) >> 1; if (P[u] <= p) break; P[i] = P[u]; C[i] = C[u]; i = u; } P[i] = p; C[i] = c; if (this.n === this.K) this.esik = P[0]; return; }
    i = 0; const n = this.n; for (;;) { let y = 2 * i + 1; if (y >= n) break; if (y + 1 < n && P[y + 1] < P[y]) y++; if (P[y] >= p) break; P[i] = P[y]; C[i] = C[y]; i = y; } P[i] = p; C[i] = c; this.esik = P[0];
  }
  liste() { return Array.from({ length: this.n }, (_, i) => [this.p[i], this.c[i]]); }
}
const coz = (c, k) => { const o = Array(k); for (let i = k - 1; i >= 0; i--) { o[i] = c % COK; c = Math.floor(c / COK); } return o; };
const bit = x => { let s = 0; while (x) { x &= x - 1; s++; } return s; };

// H: hazirla sonucu, k: kaç strateji, but: $ sınırı (Infinity = yok), taban: istikrar ve zararlı ayda en az kâr, K: her listede kaç kombinasyon
class Tarayici {
  constructor(H, k, but, taban, K) {
    Object.assign(this, { H, k, but, taban, K }); this.y = { kar: new Yigin(K), istikrar: new Yigin(K), zay: new Yigin(K), guven: new Yigin(K), denge: new Yigin(K) };
    let ust = 0; for (const v of [...H.kar].sort((a, b) => b - a).slice(0, k)) ust += Math.max(v, 0); this.fk = (KUTU - 2) / Math.max(ust, 1); this.hk = new Uint32Array(KUTU); this.hr = new Uint32Array(KUTU); this.hz = new Uint32Array(H.NM + 1); this.uygun = 0; this.denenen = 0;
    this.PM = Array.from({ length: k }, () => new Float64Array(H.NM)); this.PE = new Float64Array(H.T); this.GP = Array.from({ length: k }, () => new Float64Array(H.n)); this.L = Array.from({ length: k }, () => new Uint16Array(H.n)); this.say = new Uint8Array(H.ns); this.on = [];
    const xm = (H.T - 1) / 2; this.sxx = 0; for (let t = 0; t < H.T; t++) this.sxx += (t - xm) ** 2;
  }
  // tur 1: kâr, istikrar, zararlı ay, güvenli listeleri + sıralama sayımı; tur 2: dengeli (sayım bütün parçalardan toplanmış olmalı)
  tara(ilk, tur) {      // ilk: ilk üyelerin sırası (parça parça dağıtılır)
    const n = this.H.n; this.tur = tur; const L = this.L[0]; let c = 0; const [a, b] = ilk; this.on.length = 0; this.say.fill(0);
    if (b === undefined) { for (let m = a + 1; m < n; m++) if (this.olur(a, m, 0)) L[c++] = m; this.in_(1, a, c, null); return; }
    if (!this.olur(a, b, 0)) return; for (let m = a + 1; m < n; m++) if (this.olur(a, m, 0)) L[c++] = m; this.yalniz = b; this.in_(1, a, c, b); this.yalniz = undefined;
  }
  olur(i, m, s) { const H = this.H; return !H.X[i * H.n + m] && (H.sem[i] !== H.sem[m] ? this.say[H.sem[m]] + 0 < 2 : this.say[H.sem[m]] + 1 < 2 || s === 0); }
  // d: seçilmiş üye sayısı (i dahil), L[d-1]: i'den sonra gelebilecekler
  in_(d, i, nc, tek) {
    const H = this.H, { n, NM } = H, k = this.k, u = d - 1, PM = this.PM[u], GP = this.GP[u], q = u ? this.on[u - 1] : null; this.say[H.sem[i]]++;
    for (let a = 0, b = i * NM; a < NM; a++) PM[a] = (u ? this.PM[u - 1][a] : 0) + H.M[b + a];
    for (let m = 0, b = i * n; m < n; m++) GP[m] = (u ? this.GP[u - 1][m] : 0) + H.G[b + m];
    this.on[u] = { i, kar: (q ? q.kar : 0) + H.kar[i], kon: (q ? q.kon : 0) + H.kon[i], st: (q ? q.st : 0) + H.st[i], se: (q ? q.se : 0) + H.se[i], see: q ? q.see + 2 * this.GP[u - 1][i] + H.G[i * n + i] : H.G[i * n + i], bul: (q ? q.bul : 0) + H.bul[i], alo: q ? q.alo & H.Alo[i] : H.Alo[i], ahi: q ? q.ahi & H.Ahi[i] : H.Ahi[i], olo: q ? q.olo | H.Llo[i] : H.Llo[i], ohi: q ? q.ohi | H.Lhi[i] : H.Lhi[i], kod: (q ? q.kod * COK : 0) + i };
    if (d === k - 1) this.son(d, nc);
    else {
      const L = this.L[u], Y = this.L[d];
      for (let c = 0; c < nc; c++) {
        const j = L[c]; if (tek !== null && j !== tek) continue; let y = 0;
        for (let e = c + 1; e < nc; e++) { const m = L[e]; if (!H.X[j * n + m] && this.say[H.sem[m]] + (H.sem[m] === H.sem[j] ? 1 : 0) < 2) Y[y++] = m; }
        if (this.on[u].kon + H.kon[j] < this.but) this.in_(d + 1, j, y, null);
      }
    }
    this.say[H.sem[i]]--; this.on.length = u;
  }
  son(d, nc) {
    const H = this.H, { NM, T, M, E, G, n } = H, k = this.k, o = this.on[d - 1], PM = this.PM[d - 1], GP = this.GP[d - 1], L = this.L[d - 1], but = this.but, sinir = but < Infinity, taban = this.taban, { kar: yk, istikrar: yi, zay: yz, guven: yg, denge: yd } = this.y, PE = this.PE, sxx = this.sxx, fk = this.fk, fr = (KUTU - 2) / 2, ilk = this.tur === 1, { hk, hr, hz } = this;
    let hazir = false, on = null; if (d > 1 || k === 2) on = this.on.slice(0, d).map(q => q.i);
    const gunluk = m => {
      if (!hazir) { PE.fill(0); for (const i of on) for (let t = 0, b = i * T; t < T; t++) PE[t] += E[b + t]; hazir = true; }
      let tepe = 0, dd = 0; for (let t = 0, b = m * T; t < T; t++) { const e = PE[t] + E[b + t]; if (e > tepe) tepe = e; else if (tepe - e > dd) dd = tepe - e; } return dd;
    };
    for (let c = 0; c < nc; c++) {
      const m = L[c], bu = H.bul[m]; if (o.bul + bu === 0 || o.bul + bu === k) continue; this.denenen++;
      const lo = o.alo & H.Alo[m] & (o.olo | H.Llo[m]), hi = o.ahi & H.Ahi[m] & (o.ohi | H.Lhi[m]); if (lo | hi) { if (k > 2 || bit(lo) + bit(hi) > 2) continue; }
      const kr = o.kar + H.kar[m]; if (kr <= 0) continue; const kt = o.kon + H.kon[m]; if (kt > but) continue;
      let e = 0, tepe = 0, dd = 0, z = 0; for (let a = 0, b = m * NM; a < NM; a++) { const s = PM[a] + M[b + a]; if (s < -SIFIR) z++; e += s; if (e > tepe) tepe = e; else if (tepe - e > dd) dd = tepe - e; }
      if (sinir && kt + 1.5 * dd > but) continue;
      const st = o.st + H.st[m], se = o.se + H.se[m], sv = o.see + 2 * GP[m] + G[m * n + m] - se * se / T; let r2 = sv > 0 ? st * st / (sxx * sv) : 0; if (!(st > 0)) r2 = -r2;
      let tam = false;
      if (ilk) {
        if (sinir) { dd = gunluk(m); tam = true; if (kt + 1.5 * dd > but) continue; }
        const kod = o.kod * COK + m; this.uygun++; if (this.karlar) this.karlar.push(kr); hk[(kr * fk) | 0]++; hr[((r2 + 1) * fr) | 0]++; hz[z]++;
        if (kr > yk.esik) yk.ekle(kr, kod);
        if (kr >= taban) { if (r2 > yi.esik) yi.ekle(r2, kod); const p = -z * 1e7 + kr; if (p > yz.esik) yz.ekle(p, kod); }
        if (kr / Math.max(dd, 100) > yg.esik) { if (!tam) dd = gunluk(m); const p = kr / Math.max(dd, 100); if (p > yg.esik) yg.ekle(p, kod); }
      } else {
        const p = -(this.Rk[(kr * fk) | 0] + this.Rr[((r2 + 1) * fr) | 0] + this.Rz[z]) + kr * 1e-9; if (p <= yd.esik) continue;      // eşitlikte kârı çok olan önde
        if (sinir && kt + 1.5 * gunluk(m) > but) continue; yd.ekle(p, o.kod * COK + m);
      }
    }
  }
  sayim() { return { hk: this.hk, hr: this.hr, hz: this.hz, uygun: this.uygun, denenen: this.denenen }; }
  siralar(hk, hr, hz) { [this.Rk, this.Rr, this.Rz] = siraCevir(hk, hr, hz); }
}
// toplanmış sayımdan: bu kutudan daha iyi kaç kombinasyon var (eşitler aynı sırada)
function siraCevir(hk, hr, hz) { const ust = h => { const o = new Float64Array(h.length); let s = 0; for (let i = h.length - 1; i >= 0; i--) { o[i] = s; s += h[i]; } return o; }, alt = h => { const o = new Float64Array(h.length); let s = 0; for (let i = 0; i < h.length; i++) { o[i] = s; s += h[i]; } return o; }; return [ust(hk), ust(hr), alt(hz)]; }
// aynı hesabın hızlısı (bot/ticker/kombi_web.c). Tarayıcı desteklemiyorsa yukarıdaki kullanılır.
class HizliTarayici {
  constructor(H, k, but, taban, K, modul) {
    const w = this.w = new WebAssembly.Instance(modul, {}).exports, { n, T, NM } = H; Object.assign(this, { H, k, K, w }); let ust = 0; for (const v of [...H.kar].sort((a, b) => b - a).slice(0, k)) ust += Math.max(v, 0);
    const xm = (T - 1) / 2; let sxx = 0; for (let t = 0; t < T; t++) sxx += (t - xm) ** 2; const koy = (a, Tur) => { const p = w.ayir(a.length * Tur.BYTES_PER_ELEMENT); new Tur(w.memory.buffer, p, a.length).set(a); return p; };
    const E = koy(H.E, Float64Array), F = koy(H.E, Float32Array), D = ['M', 'kar', 'st', 'se', 'G', 'kon'].map(x => koy(H[x], Float64Array)), B = ['X', 'bul', 'sem'].map(x => koy(H[x], Uint8Array)), I = ['Llo', 'Lhi', 'Alo', 'Ahi'].map(x => koy(H[x], Int32Array));
    w.kur(n, T, NM, k, K, H.ns, but < Infinity ? but : 1e308, Math.max(taban, -1e300), sxx, (KUTU - 2) / Math.max(ust, 1), E, F, ...D, ...B, ...I);
  }
  tara([a, b], tur) { this.w.tara(a, b === undefined ? -1 : b, tur); }
  sayim() { const w = this.w, b = w.memory.buffer, s = new Float64Array(b, w.sayilar(), 2); return { hk: new Uint32Array(b, w.sayim(0), KUTU).slice(), hr: new Uint32Array(b, w.sayim(1), KUTU).slice(), hz: new Uint32Array(b, w.sayim(2), this.H.NM + 1).slice(), uygun: s[0], denenen: s[1] }; }
  siralar(hk, hr, hz) { siraCevir(hk, hr, hz).forEach((a, i) => new Float64Array(this.w.memory.buffer, this.w.sira(i), a.length).set(a)); }
  get y() { const w = this.w, b = w.memory.buffer; return Object.fromEntries(ENLER.map((x, i) => [x, { liste: () => { const n = w.yn(i), p = new Float64Array(b, w.yp(i), n), c = new Float64Array(b, w.yc(i), n); return Array.from(p, (v, j) => [v, c[j]]); } }])); }
}
const parcalar = (n, k) => { const o = []; for (let a = 0; a < n - 1; a++) if (k < 4) o.push([a]); else for (let b = a + 1; b < n; b++) o.push([a, b]); return o; };

// küçük havuz (bizim 18 strateji): tek seferde, bütün uygun kombinasyonlar
function kucuk(H, k, but, K = 9000) {
  const bir = new Tarayici(H, k, but, -Infinity, 1); bir.karlar = []; for (const p of parcalar(H.n, k)) bir.tara(p, 1); const kr = bir.karlar.sort((a, b) => a - b), n = kr.length, taban = n ? (n % 2 ? kr[(n - 1) / 2] : (kr[n / 2 - 1] + kr[n / 2]) / 2) : 0;
  const T = new Tarayici(H, k, but, taban - .01, K); for (const p of parcalar(H.n, k)) T.tara(p, 1); T.siralar(T.hk, T.hr, T.hz); for (const p of parcalar(H.n, k)) T.tara(p, 2); return { taban, uygun: T.uygun, denenen: T.denenen, y: Object.fromEntries(ENLER.map(x => [x, T.y[x].liste()])) };
}

if (typeof WorkerGlobalScope !== 'undefined' && typeof importScripts === 'function') {
  let T = null, no = -1;
  onmessage = e => {
    const m = e.data;
    if (m.is === 'kur') { no = m.no; try { T = m.modul ? new HizliTarayici(m.H, m.k, m.but, m.taban, m.K, m.modul) : null; } catch { T = null; } T ??= new Tarayici(m.H, m.k, m.but, m.taban, m.K); postMessage({ is: 'hazir', no }); return; }
    if (m.no !== no) return;
    if (m.is === 'tara') { for (const p of m.p) T.tara(p, m.tur); postMessage({ is: 'bitti', no, tur: m.tur, n: m.p.length }); }
    if (m.is === 'sayim') postMessage({ is: 'sayim', no, ...T.sayim(), y: Object.fromEntries(ENLER.slice(0, 4).map(x => [x, T.y[x].liste()])), hizli: T instanceof HizliTarayici });
    if (m.is === 'sira') { T.siralar(m.hk, m.hr, m.hz); postMessage({ is: 'hazir2', no }); }
    if (m.is === 'denge') postMessage({ is: 'denge', no, y: T.y.denge.liste() });
  };
}
if (typeof module !== 'undefined') module.exports = { COK, hazirla, Tarayici, HizliTarayici, parcalar, kucuk, coz, ENLER };
