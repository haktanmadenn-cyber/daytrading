// "Geçmişte yapsaydık tutar mıydı": üç eski tarihte, yalnız o güne kadarki veriyle seçilmiş stratejilerle aynı sıralamalar kurulur, sonraki yarıyıla bakılır.
// Önce: bizim 8 ticker'ın o günkü birincileri. Sonra: üstüne 1, 3 ya da bütün yeni ticker'ların birincileri. Hesap sayfanın kendi hesabıdır (docs/ticker/kombi/hesap.js).
// Kullanım: node bot/ticker/kombi_sinav.js   (docs/ticker/seri -> docs/ticker/kombi/sinav.json)
"use strict";
const fs = require('fs'), path = require('path'), DOCS = path.join(__dirname, '..', '..', 'docs', 'ticker'), K = require(path.join(DOCS, 'kombi', 'hesap.js')), KUR = 51.2, KAT = ['kar', 'denge'], BUTCE = [100, 250, 0], modul = new WebAssembly.Module(fs.readFileSync(path.join(DOCS, 'kombi', 'hesap.wasm')));
const oku = f => JSON.parse(fs.readFileSync(f, 'utf8')), temel = oku(path.join(DOCS, 'kombi', 'temel.json')), S = {}; for (const f of fs.readdirSync(path.join(DOCS, 'seri')).sort()) { const v = oku(path.join(DOCS, 'seri', f)); if (v.kontrat) S[v.sym] = v; }
const biz = [...new Set(Object.values(temel.uye).map(u => u.sym))].filter(s => S[s]), gun = [...new Set(Object.values(S).flatMap(v => v.gun))].sort(), sira = new Map(gun.map((g, i) => [g, i])), KES = [...new Set(Object.values(S).flatMap(v => Object.keys(v.sinav)))].sort(), SON = [...KES.slice(1), gun.at(-1)];
const cekirdek = t => () => { t = (t * 1664525 + 1013904223) >>> 0; return t / 4294967296; }, rast = cekirdek(26);
const sec = (L, n) => { const a = [...L]; for (let i = 0; i < n; i++) { const j = i + Math.floor(rast() * (a.length - i)); [a[i], a[j]] = [a[j], a[i]]; } return a.slice(0, n).sort(); };

const sonuc = { 1: new Map(), 3: new Map(), hepsi: new Map() };
KES.forEach((kes, q) => {
  const n0 = gun.filter(g => g <= kes).length, n1 = gun.filter(g => g <= SON[q]).length, aylar = [...new Set(gun.slice(0, n0).map(g => g.slice(0, 7)))], ay = gun.slice(0, n0).map(g => aylar.indexOf(g.slice(0, 7)));
  const al = (s, yeni) => { const v = S[s], z = v.sinav[kes], o = []; if (!z) return o; const var_ = new Set(v.gun.filter(g => g <= kes).map(g => g.slice(0, 7))), vr = aylar.map(a => var_.has(a) ? '1' : '0').join('');
    for (const t of ['bull', 'bear']) for (const i of new Set(KAT.map(x => z[t][x]).filter(Boolean))) { const g = [], r = []; let sonra = 0; v.s[i][0].forEach((d, j) => { const x = sira.get(v.gun[d]); if (x < n0) { g.push(x); r.push(v.s[i][1][j]); } else if (x < n1) sonra += v.s[i][1][j]; }); o.push({ sym: s, t: +(t === 'bear'), kon: v.kontrat, g, r, var: vr, yeni, sonra: sonra * v.kontrat / 100 }); } return o; };
  const T = biz.flatMap(s => al(s, 0)), yeniler = Object.keys(S).filter(s => !biz.includes(s) && S[s].sinav[kes]), H0 = K.hazirla(T, n0, ay, aylar.length);
  const getiri = (H, L, ids) => { let tepe = 0, dd = 0; for (let t = 0; t < n0; t++) { let e = 0; for (const i of ids) e += H.E[i * n0 + t]; tepe = Math.max(tepe, e); dd = Math.max(dd, tepe - e); } return 100 * ids.reduce((a, i) => a + L[i].sonra, 0) / (ids.reduce((a, i) => a + L[i].kon, 0) + 1.5 * dd); };
  const B = {}; for (const k of [2, 3, 4, 5]) for (const b of BUTCE) { const z = K.kucuk(H0, k, b ? b * 1000 / KUR : Infinity, 1); if (z.uygun) B[`${k}|${b}`] = z; }
  const gruplar = { 1: yeniler.map(s => [s]), 3: Array.from({ length: 30 }, () => sec(yeniler, 3)), hepsi: [yeniler] };
  for (const [ad, G] of Object.entries(gruplar)) for (const g of G) {
    const L = [...T, ...g.flatMap(s => al(s, 1))]; if (L.length === T.length) continue; const H = K.hazirla(L, n0, ay, aylar.length);
    for (const k of ad === 'hepsi' ? [2, 3, 4] : [2, 3, 4, 5]) for (const b of BUTCE) {
      const o = B[`${k}|${b}`]; if (!o) continue; const W = new K.HizliTarayici(H, k, b ? b * 1000 / KUR : Infinity, o.taban - .01, 1, modul), P = K.parcalar(H.n, k); for (const p of P) W.tara(p, 1); const s = W.sayim(); W.siralar(s.hk, s.hr, s.hz); for (const p of P) W.tara(p, 2);
      for (const x of K.ENLER) { const a = o.y[x][0], y = W.y[x].liste()[0]; if (!a || !y) continue; const yi = K.coz(y[1], k); if (yi.every(i => i < T.length)) continue;      // birinci değişmedi
        const e = getiri(H0, T, K.coz(a[1], k)), n = getiri(H, L, yi); sonuc[ad].set([k, x, kes, g.join('+'), e.toFixed(3), n.toFixed(3)].join('|'), [e, n]); }      // aynı çift farklı sermayelerde bir kez sayılır
    }
  }
  console.log(kes, SON[q], 'bizim', T.length, 'strateji, yeni ticker', yeniler.length, Object.entries(sonuc).map(([a, m]) => `${a}: ${m.size}`).join(' '));
});
const oz = m => { const v = [...m.values()], y = f => Math.round(100 * v.filter(f).length / v.length); return [v.length, y(q => q[0] > 0), y(q => q[1] > 0), y(q => q[1] > q[0])]; };
const cik = { kes: KES, son: gun.at(-1), satir: Object.fromEntries(Object.entries(sonuc).map(([a, m]) => [a, oz(m)])), ticker: Object.keys(S).filter(s => !biz.includes(s)).length }; fs.writeFileSync(path.join(DOCS, 'kombi', 'sinav.json'), JSON.stringify(cik)); console.log(JSON.stringify(cik));
