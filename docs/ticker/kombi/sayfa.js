"use strict";
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const V = '4', NB = '\u00a0', AY = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'], KUR = 51.2, TUT = 2000, SINIR = 4e8;
const say = v => Math.abs(Math.round(v)).toLocaleString('tr-TR'), dol = v => `${Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? '−' : ''}${say(v)}${NB}$`, renk = (v, m) => `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : 'mut'}">${m ?? dol(v)}</span>`;
const ond = (v, n = 1) => v.toLocaleString('tr-TR', { minimumFractionDigits: n, maximumFractionDigits: n }).replace('-', '−'), art = (v, n) => (v > 0 ? '+' : '') + ond(v, n), tl = v => `${say(v * KUR / 1000)} bin TL`, trh = t => t.split('-').reverse().join('.');
const adet = n => n >= 1e6 ? `${ond(n / 1e6, n < 1e7 ? 1 : 0)} milyon` : n >= 1e4 ? `${say(n / 1e3)} bin` : say(n);
const EK = n => n % 10 ? ['', 'i', 'si', 'ü', 'ü', 'i', 'sı', 'si', 'i', 'u'][n % 10] : n ? { 10: 'u', 20: 'si', 30: 'u', 40: 'ı', 50: 'si', 60: 'ı', 70: 'i', 80: 'i', 90: 'ı' }[n % 100] ?? 'ü' : 'ı', EKN = n => EK(n) + (/[ıu]$/.test(EK(n)) ? 'nda' : 'nde');
const oku = (k, y) => { try { return localStorage.getItem('kombi-' + k) ?? y; } catch { return y; } }, sakla = (k, v) => { try { localStorage.setItem('kombi-' + k, v); } catch { } };
const al = u => fetch(u, { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).catch(() => null);
const LI = { 2: '2’li', 3: '3’lü', 4: '4’lü', 5: '5’li' }, BU = { 100: '100 bin TL', 250: '250 bin TL', 0: 'Sınırsız' }, GRUP = [['Zaten kombinasyonlarda', 'burada yeni bulunan ayarları denenir'], ['Bizim 23’te var', 'kombinasyonlara girememişti'], ['Yeni', 'sonradan tarandı']], KISA = ['kombinasyonlarda var', 'bizim 23’te var', 'yeni'];
const PAR = { G: '14:00 sınırı', D: 'Dar bölge', Y: 'Yapışık bölge', U: 'Yön uyumu', A: '0,5 ATR uzak', V: 'Dünün VWAP’ı', H: 'HY' }, PK = { G: '14:00', D: 'dar', Y: 'yapışık', U: 'yön', A: 'ATR', V: 'VWAP', H: 'HY' };
// olcu: { kar, k26, dd, ddy, r2, zay, kotu, hz, ger, kyok }
const EN = { kar: ['💰', 'En kârlı', 'toplam kâr', c => dol(c.kar), (a, b) => renk(b.kar - a.kar)], istikrar: ['📈', 'En istikrarlı', 'kâr çizgisi en düz', c => ond(c.r2, 3), (a, b) => renk(b.r2 - a.r2, art(b.r2 - a.r2, 3))],
  zay: ['🎯', 'En az zararlı ay', 'zararla kapanan ay', c => `${c.zay} / ${aylar.length} ay`, (a, b) => b.zay === a.zay ? renk(b.kar - a.kar) : renk(a.zay - b.zay, `${art(b.zay - a.zay, 0)} ay`)], guven: ['🛡️', 'En güvenli', 'kâr ÷ en büyük düşüş', c => `${ond(kat(c))} kat`, (a, b) => renk(kat(b) - kat(a), `${art(kat(b) - kat(a), 1)} kat`)],
  denge: ['⚖️', 'Dengeli', 'kâr, düzlük, zararlı ay birlikte', c => dol(c.kar), () => '<span class="up">geçti</span>'] }      // dengeli tek bir sayı değil, kâr farkı yanıltır
 , KE = Object.keys(EN), kat = c => c.kar / Math.max(c.dd, 100);
let T, L, aylar, ay, hafta, SN = null, X = {}, ON = null, SO = null, IS = 0, GEN = innerWidth >= 1000; const D = { s: [], k: oku('boy', '4'), b: oku('but', '100'), x: oku('en', 'kar'), gor: 'son', ben: oku('ben', '') === '1', n: 0, ac: null };

// ---------- veri
const yukle = async s => { if (X[s]) return; const v = await al(`${s}.json`); if (!v || !v.uye) return; X[s] = v; adla(v); };
function adla(v) {      // ayni kisa adli stratejiler ayirt edilsin: farkli olan ayar eklenir
  const g = {}; for (const [i, u] of Object.entries(v.uye)) { (g[u.kisa + u.t] ??= []).push(u); u.id = i; }
  const gc = u => ond(u.u.gir, u.u.gir % 1 ? 1 : 0), ck = u => ond(u.u.cik, u.u.cik % 1 ? 1 : 0), fl = u => u.u.f ? [...u.u.f].map(q => PK[q]).join(' ') : 'filtresiz', S = [u => `giriş ${gc(u)}`, u => `çıkış ${ck(u)}`, fl, u => `${gc(u)}/${ck(u)}`, u => `giriş ${gc(u)}, ${fl(u)}`, u => `çıkış ${ck(u)}, ${fl(u)}`, u => `${gc(u)}/${ck(u)}, ${fl(u)}`];
  for (const G of Object.values(g)) if (G.length > 1) for (const f of S) { const a = G.map(f); if (new Set(a).size === G.length || f === S.at(-1)) { G.forEach((u, i) => { u.kisa += ` (${a[i]})`; }); break; } }
}
const uye = i => T.uye[i] || X[i.split(':')[0]].uye[i.split(':')[1]], yeni = i => i.includes(':'), kisa = i => uye(i).kisa;
const havuz = (s, k) => { const j = k === 2 ? 0 : 1; return [...Object.entries(T.uye).map(([id, u]) => ({ id, sym: u.sym, t: u.t, kon: u.kon[j], g: u.g, r: u.r })), ...s.filter(q => X[q]).flatMap(q => Object.entries(X[q].uye).map(([id, u]) => ({ id: `${q}:${id}`, sym: q, t: u.t, kon: u.kon[j], g: u.g, r: u.r, yeni: 1, var: X[q].var })))]; };
const cift = (n, k) => { let s = 1; for (let i = 0; i < k; i++) s = s * (n - i) / (i + 1); return s; };
const anah = c => [...c].sort().join('+'), sirala = (P, k, S) => P.sort((a, b) => b[0] - a[0] || a[1] - b[1]).map(([p, c]) => ({ p, c: coz(c, k).map(i => S[i].id) }));
const onH = {}; function once(k, b) {      // bizim 18 strateji: butun uygun kombinasyonlar
  if (onH[k + b]) return onH[k + b]; const S = havuz([], k), H = hazirla(S, T.gun.length, ay, aylar.length), q = kucuk(H, k, b === '0' ? Infinity : b * 1000 / KUR), en = {}, sira = {};
  for (const x of KE) { en[x] = sirala(q.y[x], k, S); sira[x] = new Map(en[x].map((c, i) => [anah(c.c), i + 1])); } return onH[k + b] = { en, sira, uygun: q.uygun, denenen: q.denenen, taban: q.taban, H, ix: new Map(S.map((s, i) => [s.id, i])), S };
}

// ---------- hesap: arka plandaki isciler
let ISCI = null, modul = null; const DEPO = new Map();
const isciler = () => ISCI ??= Array.from({ length: Math.max(1, Math.min(8, navigator.hardwareConcurrency || 4)) }, () => new Worker(`hesap.js?v=${V}`));
function calistir(is, H, k, but, taban, bildir) {
  return new Promise((tamam, olmaz) => {
    const W = isciler(), n = H.n, P = parcalar(n, k), agir = ([a, b]) => k < 4 ? cift(n - a - 1, k - 1) : cift(n - b - 1, k - 2) + 1, top = P.reduce((s, p) => s + agir(p), 0), O = []; let o = [], s = 0; for (const p of P) { o.push(p); s += agir(p); if (s > top / (W.length * 20)) { O.push([o, s]); o = []; s = 0; } } if (o.length) O.push([o, s]);
    let tur = 1, sira = 0, bekle = 0, bit = 0; const hk = new Float64Array(KUTU), hr = new Float64Array(KUTU), hz = new Float64Array(H.NM + 1), y = { kar: [], istikrar: [], zay: [], guven: [], denge: [] }; let uygun = 0, denenen = 0;
    const ver = w => { if (sira < O.length) { const [p, a] = O[sira++]; w.agir = a; w.postMessage({ is: 'tara', no: is, p, tur }); return true; } return false; }, hepsi = m => { bekle = W.length; W.forEach(w => w.postMessage({ ...m, no: is })); }, eksil = () => { if (!--bekle) hepsi({ is: tur === 1 ? 'sayim' : 'denge' }); };      // geç hazır olan işçi de son bekleneni olabilir
    W.forEach(w => {
      w.onerror = e => olmaz(e); w.onmessage = e => {
        const m = e.data; if (m.no !== is) return; if (is !== IS) { tamam(null); return; }
        if (m.is === 'hazir' || m.is === 'hazir2') { if (!ver(w)) eksil(); }
        else if (m.is === 'bitti') { bit += w.agir; bildir((tur === 1 ? 0 : .75) + bit / top * (tur === 1 ? .75 : .25)); if (!ver(w)) eksil(); }
        else if (m.is === 'sayim') { for (let i = 0; i < KUTU; i++) { hk[i] += m.hk[i]; hr[i] += m.hr[i]; } m.hz.forEach((v, i) => hz[i] += v); uygun += m.uygun; denenen += m.denenen; for (const x of KE.slice(0, 4)) y[x].push(...m.y[x]); if (!--bekle) { tur = 2; sira = 0; bit = 0; hepsi({ is: 'sira', hk, hr, hz }); } }
        else if (m.is === 'denge') { y.denge.push(...m.y); if (!--bekle) tamam({ uygun, denenen, y }); }
      };
    });
    bekle = W.length; W.forEach(w => w.postMessage({ is: 'kur', no: is, H, k, but, taban, K: TUT, modul }));
  });
}
let zmn = 0; const iste = () => { clearTimeout(zmn); baslik(); zmn = setTimeout(hesapla, D.s.length > 1 ? 350 : 0); };
async function hesapla() {
  const is = ++IS, k = +D.k; ON = once(k, D.b); SO = null; D.ac = null; D.n = 0; await Promise.all(D.s.map(yukle)); if (is !== IS) return; const s = D.s.filter(q => X[q]), a = `${s}|${k}|${D.b}`;
  if (!s.length) { D.gor = 'once'; $('cub').className = 'cub'; ciz(); return; } if (D.gor === 'once' && !D.elle) D.gor = 'son';
  if (!DEPO.has(a)) {
    const S = havuz(s, k), coksa = cift(S.length, k); if (coksa > SINIR || S.length > COK) { let n = S.length; const m = s.map(q => Object.keys(X[q].uye).length).sort((p, q) => q - p); while (m.length && (cift(n, k) > SINIR || n > COK)) n -= m.shift(); SO = { cok: m.length, su: s.length }; $('cub').className = 'cub'; ciz(); return; }
    const H = hazirla(S, T.gun.length, ay, aylar.length); $('cub').className = 'cub on'; $('cub').firstChild.style.width = '0'; SO = { bekle: coksa }; ciz();
    let r; try { r = await calistir(is, H, k, D.b === '0' ? Infinity : D.b * 1000 / KUR, ON.taban - .01, o => { if (is === IS) $('cub').firstChild.style.width = `${(o * 100).toFixed(1)}%`; }); } catch { SO = { hata: 1 }; $('cub').className = 'cub'; ciz(); return; } if (!r || is !== IS) return;
    const en = {}; for (const x of KE) en[x] = sirala(r.y[x], k, S).slice(0, TUT); if (DEPO.size > 12) DEPO.delete(DEPO.keys().next().value); DEPO.set(a, { en, uygun: r.uygun, denenen: r.denenen, H, S, ix: new Map(S.map((q, i) => [q.id, i])) });
  }
  SO = DEPO.get(a); $('cub').className = 'cub'; ciz();
}

// ---------- olculer
const HX = () => SO && SO.H ? SO : ON;
function olc(c) {
  if (c.o) return c.o; const { H, ix } = HX(), I = c.c.map(i => ix.get(i)), n = H.T, e = new Float64Array(n); for (const i of I) for (let t = 0; t < n; t++) e[t] += H.E[i * n + t]; let tepe = 0, dd = 0; for (const v of e) { tepe = Math.max(tepe, v); dd = Math.max(dd, tepe - v); }
  const ger = I.reduce((a, i) => a + H.kon[i], 0) + 1.5 * dd; let ddy = 0; tepe = 0; for (const v of e) { tepe = Math.max(tepe, v); ddy = Math.max(ddy, (tepe - v) / (ger + tepe)); }
  const xm = (n - 1) / 2, eo = e.reduce((a, b) => a + b, 0) / n; let sxy = 0, sxx = 0, syy = 0; e.forEach((v, t) => { sxy += (t - xm) * v; sxx += (t - xm) ** 2; syy += (v - eo) ** 2; }); let zay = 0, kotu = 0, hz = 0, kyok = 0; const A = [];
  for (let m = 0; m < H.NM; m++) { const v = I.map(i => H.M[i * H.NM + m]), s = v.reduce((a, b) => a + b, 0), yok = I.map(i => HX().S[i].var ? HX().S[i].var[m] === '0' : false), los = v.map((q, j) => !yok[j] && q < -1e-6); A.push(s); if (s < -1e-6) zay++; kotu = Math.min(kotu, s); if (los.some(Boolean) && los.every((q, j) => q || yok[j])) hz++; if (los.some(Boolean) && !v.some(q => q > 1e-6)) kyok++; }
  const g26 = T.gun.findIndex(g => g >= '2026'); return c.o = { kar: e[n - 1], k26: e[n - 1] - e[g26 - 1], dd, ddy: ddy * 100, r2: sxy * sxy / (sxx * syy) * (sxy > 0 ? 1 : -1), zay, kotu, hz, ger, kyok, e, A };
}
const nokta = v => v.length ? `<span class="nk" role="img" aria-label="${v.length} dönemin ${v.filter(q => q > 0).length} tanesinde kârda">${v.map(q => `<i class="${q > 0 ? '' : 'k'}"></i>`).join('')}</span>` : '';
const tekP = i => { const u = uye(i); if (u.tek == null) { let t = 0, m = 0; for (const v of u.r) { t += v; if (v > m) m = v; } u.tek = t > 0 ? Math.round(100 * m / t) : 0; } return u.tek; }, uyr = i => tekP(i) >= 50 ? ` <span role="img" aria-label="tek güne yaslanıyor" title="Kârında tek günün payı %${tekP(i)}">⚠️</span>` : '';      // kari tek gune yaslananlar
const diz = c => [...c].sort((p, q) => yeni(q) - yeni(p) || uye(p).t - uye(q).t), adlar = c => `<div class="un">${diz(c).map(i => `<span class="${uye(i).t ? 'r' : ''}${yeni(i) ? ' y' : ''}">${esc(kisa(i))}${uyr(i)}</span>`).join('')}</div>`;
const bizNo = c => { const n = T.liste[anah(c)]; return n ? `${LI[n[0]]} #${n.split('-')[1]}` : ''; };

// ---------- siralama
const secili = () => D.gor === 'son' && SO && SO.en ? SO.en : ON.en;
function suz(P, k, n) {      // benzerleri gizle: bir oncekinden tek stratejisi farkli olan atlanir; sira numarasi degismez
  const o = []; for (let i = 0; i < P.length && o.length < n; i++) { if (D.ben && k > 2 && o.some(([, q]) => P[i].c.filter(x => q.c.includes(x)).length >= k - 1)) continue; o.push([i + 1, P[i]]); } return o;
}
function hucre(x, c, no) {
  const o = olc(c), b = bizNo(c.c), e0 = no === 1 && x !== 'denge' && D.gor === 'son' && SO.en && c.c.some(yeni) && ON.en[x][0], es = D.gor === 'son' && SO.en && !c.c.some(yeni) ? ON.sira[x].get(anah(c.c)) : 0, et = es ? es === no ? 'yeri aynı' : `önce ${es}.` : '';
  return `<button class="dgr">${EN[x][3](o)}</button>${e0 ? `<span class="et">${EN[x][4](olc(e0), o)}</span>` : et ? `<span class="et">${et}</span>` : ''}${adlar(c.c)}<span class="alt_">${x === 'kar' ? '' : x === 'denge' ? `düzlük ${ond(o.r2, 3)}, zararlı ${o.zay} ay, ` : dol(o.kar) + ', '}${tl(o.ger)}${b ? `, ${b}` : ''}</span>`;
}
function baslik() { $('ad').textContent = D.s.length ? `${D.s.length > 6 ? D.s.slice(0, 6).join(' + ') + ` + ${D.s.length - 6} ticker` : D.s.join(' + ')} eklenince` : 'Ticker eklemeden'; document.querySelectorAll('#sec button[data-s]').forEach(b => b.setAttribute('aria-pressed', D.s.includes(b.dataset.s))); $('tem').hidden = !D.s.length; }
function ozet() {
  const yer = D.b === '0' ? 'sermaye sınırı yok' : `${BU[D.b]}’ye sığanlar`; if (SO && SO.bekle) return `Hesaplanıyor, en çok ${adet(SO.bekle)} kombinasyon.`; if (SO && SO.hata) return 'Hesap yarıda kaldı. Sayfayı yenileyip tekrar dene.';
  if (SO && SO.cok !== undefined) return `${LI[D.k]} hesabı bu kadar ticker’la çok uzun sürer. Seçili ${SO.su} ticker’ı ${SO.cok} taneye indir ya da daha küçük bir kombinasyona geç.`;
  if (!SO) return `${LI[D.k]}, ${yer}: bizim 18 stratejiden kurala uyan ${say(ON.uygun)} kombinasyon. Yukarıdan ticker seçince sıralama yeniden kurulur.`;
  const dg = KE.filter(x => SO.en[x][0] && SO.en[x][0].c.some(yeni)).length, sel = D.s.filter(s => X[s]), kisaG = sel.filter(s => (X[s].var.match(/1/g) || []).length < aylar.length - 2), kn = sel.slice(0, 5).map(s => `${s} ${say(X[s].kon)}${NB}$`).join(', ');
  return `${LI[D.k]}, ${yer}: <b>5 en’in ${dg ? `${dg}’${EK(dg)}nde birinci değişti` : 'hiçbirinde birinci değişmedi'}.</b> ${adet(SO.denenen)} kombinasyon denendi, ${adet(SO.uygun)} tanesi kurala uyuyor (önce ${say(ON.uygun)}). Bir kontrat: ${kn}${sel.length > 5 ? '…' : ''}.${kisaG.map(s => { const n = X[s].var.match(/1/g).length; return ` ${s} opsiyonu ${aylar.length} ayın yalnız ${n}’${EKN(n)} vardı, geçmişi kısa.`; }).join('')}`;
}
function siralama() {
  $('oz').innerHTML = ozet(); $('gor').hidden = !(SO && SO.en); $('gor').innerHTML = [['son', D.s.length ? 'Eklenince' : 'Şimdi'], ['once', 'Önce']].map(([k, ad]) => `<button data-g="${k}" aria-pressed="${D.gor === k}">${ad}</button>`).join(''); $('benB').hidden = D.k === '2';
  if (SO && !SO.en) { $('en').innerHTML = ''; $('dev').innerHTML = ''; return; }
  const G = secili(), k = +D.k, n = [GEN ? 10 : 5, 25, 50, 100][D.n], R = Object.fromEntries(KE.map(x => [x, suz(G[x], k, n)])), son = D.gor === 'son' && SO, en = Math.max(...KE.map(x => R[x].length)), dev = KE.some(x => suz(G[x], k, n + 1).length > n);
  if (!en) { $('en').innerHTML = `<p class="bos">Bu sermayeye sığan ${LI[D.k]} yok. Sermayeyi büyüt.</p>`; $('dev').innerHTML = ''; return; }
  const ilk = x => { const c = ON.en[x][0]; if (!c) return '<span class="mut">sığan yoktu</span>'; const i = SO.en[x].findIndex(q => anah(q.c) === anah(c.c)); return `<button class="dgr mut">${EN[x][3](olc(c))}</button><span class="et">şimdi ${i < 0 ? `ilk ${say(TUT)} dışında` : `${i + 1}.`}</span>${adlar(c.c)}`; }, ac = (x, i) => D.ac && D.ac.x === x && D.ac.i === i;
  if (GEN) $('en').innerHTML = `<div class="kay"><table class="mat"><thead><tr><th class="no"></th>${KE.map(x => `<th>${EN[x][0]} ${EN[x][1]}<small>${EN[x][2]}</small></th>`).join('')}</tr></thead><tbody>${son ? `<tr class="on"><th class="no">Önce 1.</th>${KE.map(x => `<td data-x="${x}" data-i="o" class="${ON.en[x][0] ? '' : 'yk'}${ac(x, 'o') ? ' sec' : ''}">${ilk(x)}</td>`).join('')}</tr>${D.ac && D.ac.i === 'o' ? `<tr class="det"><td colspan="6">${detay()}</td></tr>` : ''}` : ''}${Array.from({ length: en }, (_, i) => `<tr>${D.ben && k > 2 ? '<th class="no"></th>' : `<th class="no">${i + 1}</th>`}${KE.map(x => { const q = R[x][i]; return q ? `<td data-x="${x}" data-i="${q[0]}" class="${ac(x, q[0]) ? 'sec' : ''}">${D.ben && k > 2 ? `<span class="mut">${q[0]}.</span> ` : ''}${hucre(x, q[1], q[0])}</td>` : '<td class="yk"></td>'; }).join('')}</tr>${D.ac && R[D.ac.x][i] && R[D.ac.x][i][0] === D.ac.i ? `<tr class="det"><td colspan="6">${detay()}</td></tr>` : ''}`).join('')}</tbody></table></div>`;
  else $('en').innerHTML = `<nav class="gec" aria-label="Listeler">${KE.map(x => `<a href="#l-${x}" data-git="${x}">${EN[x][0]} ${EN[x][1]}</a>`).join('')}</nav>${KE.map(x => `<div class="lsb" id="l-${x}"><h3>${EN[x][0]} ${EN[x][1]}<small>${EN[x][2]}</small></h3><ol class="ls">${son && ON.en[x][0] ? `<li class="on" data-x="${x}" data-i="o"><b>Önce 1.</b><div>${ilk(x)}</div></li>${ac(x, 'o') ? `<div class="dty">${detay()}</div>` : ''}` : ''}${R[x].map(q => `<li data-x="${x}" data-i="${q[0]}"><b>${q[0]}</b><div>${hucre(x, q[1], q[0])}</div></li>${ac(x, q[0]) ? `<div class="dty">${detay()}</div>` : ''}`).join('') || '<li><b></b><span class="mut">Bu listeye giren yok.</span></li>'}</ol></div>`).join('')}`;
  $('dev').innerHTML = (dev && D.n < 3 ? `<button class="dg_" data-d="1">İlk ${[25, 50, 100][D.n]}’${['i', 'yi', 'ü'][D.n]} göster</button>` : '') + (D.n ? '<button class="dg_" data-d="0">Kısalt</button>' : ''); if (D.ac) fare();
}

// ---------- ayrinti
const cizgi = c => { const e = olc(c).e; return hafta.map(i => e[i]); };
function grafik(o, y) {
  const S = [o && ['--esk', cizgi(o)], y && ['--upf', cizgi(y)]].filter(Boolean), n = hafta.length, W = innerWidth < 760 ? 360 : 620, H = 230, sol = 4, sag = 78, ust = 14, alt = 24, h = S.flatMap(s => s[1]), mx = Math.max(0, ...h), mn = Math.min(0, ...h), px = i => sol + (W - sol - sag) * i / (n - 1), py = v => ust + (H - ust - alt) * (mx - v) / Math.max(mx - mn, 1), G = hafta.map(i => T.gun[i]);
  const yl = G.map((g, i) => [g, i]).filter(([g, i]) => i && g.slice(0, 4) !== G[i - 1].slice(0, 4)), et = S.map(s => ({ c: s[0], v: s[1][n - 1], y: py(s[1][n - 1]) })).sort((p, q) => p.y - q.y); if (et[1] && et[1].y - et[0].y < 17) et[1].y = et[0].y + 17; const ts = Math.max(0, et.at(-1).y - (H - alt)); et.forEach(e => e.y -= ts);
  return `<svg viewBox="0 0 ${W} ${H}" id="gr" role="img" aria-label="Birikmiş kâr">${yl.map(([g, i]) => `<line x1="${px(i)}" x2="${px(i)}" y1="${ust}" y2="${H - alt}" stroke="var(--line)" stroke-width="1.5"/><text x="${px(i) + 5}" y="${H - 6}">${g.slice(0, 4)}</text>`).join('')}<text x="${sol}" y="${H - 6}">2024</text><line x1="${sol}" x2="${W - sag}" y1="${py(0)}" y2="${py(0)}" stroke="var(--axis)"/>${S.map(s => `<path d="${s[1].map((v, i) => `${i ? 'L' : 'M'}${px(i).toFixed(1)} ${py(v).toFixed(1)}`).join('')}" fill="none" stroke="var(${s[0]})" stroke-width="2.5" stroke-linejoin="round"/>`).join('')}${et.map(e => `<text x="${W - sag + 8}" y="${e.y + 5}" style="fill:${e.c === '--esk' ? 'var(--mut)' : 'var(--ink)'};font-weight:600">${dol(e.v)}</text>`).join('')}<line id="im" y1="${ust}" y2="${H - alt}" stroke="var(--ink)" opacity="0"/></svg>`;
}
function ayIzgara(c) {      // satir: strateji, sutun: ay. Ayni ayda hepsinin birden kirmizi olmadigini gosterir
  const { H, ix } = HX(), U = diz(c.c), n = aylar.length, W = innerWidth < 760 ? 360 : 620, sol = innerWidth < 760 ? 122 : 172, g = (W - sol) / n, yk = 20, kes = (s, m) => s.length > m ? s.slice(0, m - 1) + '…' : s, m0 = innerWidth < 760 ? 17 : 25;
  const sat = [...U.map(i => [kisa(i), Array.from({ length: n }, (_, m) => H.M[ix.get(i) * n + m]), yeni(i), yeni(i) ? X[i.split(':')[0]].var : '']), ['Toplam', olc(c).A]], Y = sat.length * yk + 34;
  return `<svg viewBox="0 0 ${W} ${Y}" role="img" aria-label="Ay ay kâr ve zarar">${sat.map(([ad, v, y, vr], r) => { const y0 = r * yk + (r === sat.length - 1 ? 8 : 0); return `<text x="0" y="${y0 + 14}" style="fill:var(--ink);font-weight:${y || r === sat.length - 1 ? 600 : 400}">${esc(kes(ad, m0))}</text>${v.map((q, m) => `<rect x="${(sol + m * g).toFixed(1)}" y="${y0 + 2}" width="${(g - 1.2).toFixed(1)}" height="${yk - 4}" rx="1.5" fill="var(${q > .5 ? '--upf' : q < -.5 ? '--dnf' : '--bos'})" fill-opacity="${vr && vr[m] === '0' ? .3 : 1}"><title>${esc(ad)}, ${AY[+aylar[m].slice(5) - 1]} ${aylar[m].slice(0, 4)}: ${vr && vr[m] === '0' ? 'opsiyonu yoktu' : dol(q)}</title></rect>`).join('')}`; }).join('')}${aylar.map((q, m) => q.endsWith('-01') || !m ? `<text x="${(sol + m * g).toFixed(1)}" y="${Y - 4}">${q.slice(0, 4)}</text>` : '').join('')}</svg>`;
}
const ayar = u => u.u ? `${u.u.y} · RSI ${u.u.rsi.join(', ')} · giriş ${ond(u.u.gir, u.u.gir % 1 ? 1 : 0)} · çıkış ${ond(u.u.cik, u.u.cik % 1 ? 1 : 0)} · ${u.u.mum === 390 ? 'günlük' : u.u.mum + ' dk'} · ${u.u.f ? [...u.u.f].map(q => PAR[q]).join(' + ') : 'filtresiz'}` : `${u.ad} · ${u.f === 'Yok' ? 'filtresiz' : u.f}`;
const acik = () => { const { x, i } = D.ac, son = D.gor === 'son' && SO && SO.en, o = son ? ON.en[x][0] : null, y = i === 'o' ? null : secili()[x][i - 1]; return i === 'o' ? { x, o: null, y: ON.en[x][0], ad: 'önceki birinci' } : { x, o: o && y && anah(o.c) === anah(y.c) ? null : o, y, ad: `${i}. sıra` }; };
function detay() {
  const { x, o, y, ad } = acik(), { H, ix } = HX(), S = [['Toplam kâr', c => renk(c.kar)], ['2026', c => renk(c.k26)], ['En büyük düşüş', c => `${dol(-c.dd)} <span class="mut">−%${ond(c.ddy, c.ddy < 10 ? 1 : 0)}</span>`], ['Düzlük', c => ond(c.r2, 3)], ['Zararlı ay', c => `${c.zay} / ${aylar.length}`], ['En kötü ay', c => renk(c.kotu)], ['Hepsi birden zararda', c => c.hz ? `${c.hz} ay` : 'hiç'], ['Kazananı olmayan ay', c => c.kyok ? `${c.kyok} ay` : 'hiç'], ['Gereken para', c => `${say(c.ger)}${NB}$ <span class="mut">${tl(c.ger)}</span>`]];
  return `<div class="dtb"><h3>${EN[x][0]} ${EN[x][1]}, ${ad}</h3>${adlar(y.c)}<button class="dtl" data-dt="${diz(y.c).map(i => yeni(i) ? i : uye(i).kod).join('+')}" data-ad="${EN[x][1]}, ${ad}">Bütün işlemleri ve grafikleri aç</button></div><div class="iki"><div><p class="acl">${o ? `<span style="--c:var(--esk)"><i></i>Önceki birinci${bizNo(o.c) ? `, ${bizNo(o.c)}` : ''}</span>` : ''}<span style="--c:var(--upf)"><i></i>Bu kombinasyon</span></p>${grafik(o, y)}
  <h3 class="ara">Ay ay</h3><p class="acl"><span style="--c:var(--upf)"><b></b>kâr</span><span style="--c:var(--dnf)"><b></b>zarar</span><span style="--c:var(--bos)"><b></b>işlem yok</span></p>${ayIzgara(y)}</div>
  <table><thead><tr><th class="l"></th>${o ? '<th>Önceki birinci</th>' : ''}<th>Bu</th></tr></thead><tbody>${S.map(([a, f]) => `<tr><td class="l">${a}</td>${o ? `<td class="nw">${f(olc(o))}</td>` : ''}<td class="nw">${f(olc(y))}</td></tr>`).join('')}</tbody></table></div>
  <h3 class="ara">Stratejiler</h3><ul class="uy">${diz(y.c).map(i => { const u = uye(i); return `<li>${u.t ? '🔴' : '🟢'} ${yeni(i) ? `<a href="../#${u.sym}" data-dt="${i}">${esc(kisa(i))}</a>` : `<a href="../../gecmis/#${u.kod}">${esc(kisa(i))}</a> <span class="mut">#${u.no}</span>`} ${renk(H.kar[ix.get(i)])}<small>${esc(ayar(u))}${u.t ? ', ayı günleri' : ''}</small>${uyr(i) ? `<small>⚠️ kârında tek günün payı %${tekP(i)}</small>` : ''}${yeni(i) && u.sinav.length ? `<small>Geçmişte seçilseydi, sonraki ${u.sinav.length} yarıyıl ${nokta(u.sinav)}</small>` : ''}</li>`; }).join('')}</ul>`;
}
function fare() {
  const g = $('gr'), ip = $('ip'); if (!g) return; const { o, y } = acik(), A = o && cizgi(o), B = cizgi(y), n = hafta.length;
  g.onpointermove = e => { const b = g.getBoundingClientRect(), W = g.viewBox.baseVal.width, i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - b.left) * W / b.width - 4) / (W - 82) * (n - 1)))), px = 4 + (W - 82) * i / (n - 1), m = $('im'), t = T.gun[hafta[i]]; m.setAttribute('x1', px); m.setAttribute('x2', px); m.setAttribute('opacity', .4); ip.innerHTML = `${+t.slice(8)} ${AY[+t.slice(5, 7) - 1]} ${t.slice(0, 4)}${A ? `<br>Önceki birinci ${dol(A[i])}` : ''}<br><b>Bu ${dol(B[i])}</b>`; ip.style.opacity = 1; ip.style.left = Math.min(innerWidth - ip.offsetWidth - 8, e.clientX + 14) + 'px'; ip.style.top = Math.max(8, e.clientY - 70) + 'px'; };
  g.onpointerleave = () => { ip.style.opacity = 0; $('im').setAttribute('opacity', 0); };
}

// ---------- tek tek butun ticker'lar
function hepsi() {
  const x = D.x, kr = x === 'kar' || x === 'denge', a = q => `${D.k}|${D.b}|${q}`, cev = z => ({ kar: z[1], dd: z[3], ddy: z[4], r2: z[5], zay: z[6], ger: z[7] }), t = T.en[a(x)], o = t && { kar: t[1], dd: t[3], r2: t[5], zay: t[6] }, puan = { kar: c => c.kar, istikrar: c => c.r2, zay: c => -c.zay, guven: kat, denge: c => c.kar }[x];
  const R = L.filter(d => !d.hata).map(d => { const z = d.en[a(x)]; return z && { d, z: cev(z), g: z[0], ken: z[8], n: KE.filter(q => (d.en[a(q)] || [])[0]).length }; }).filter(Boolean).sort((p, q) => q.g - p.g || puan(q.z) - puan(p.z) || q.z.kar - p.z.kar), yok = L.filter(d => d.hata || !d.en[a(x)]);
  $('hA').innerHTML = `${LI[D.k]}, ${D.b === '0' ? 'sermaye sınırı yok' : BU[D.b]}, ${EN[x][1]} (${EN[x][2]}). ${o ? `Ticker eklemeden en iyisi <b>${EN[x][3](o)}</b>.` : 'Ticker eklemeden bu sermayeye sığan yoktu.'} ${R.filter(r => r.g).length} ticker bunu tek başına geçti. Kendi kârı, ticker’ın o kombinasyondaki payı; azsa kazandıran asıl bizim stratejiler. Satıra dokununca seçime eklenir.`;
  $('hep').innerHTML = R.length ? `<table><thead><tr><th class="l">Eklenen</th><th>Yeni en iyi</th><th>Fark</th><th>Kendi kârı</th>${kr ? '' : '<th class="gz">Toplam kâr</th>'}<th class="gz">En büyük düşüş</th><th class="gz">Gereken</th><th class="gz">Değişen en</th></tr></thead><tbody>${R.map(({ d, z, g, n, ken }) => `<tr class="sat${D.s.includes(d.sym) ? ' sec' : ''}" data-s="${d.sym}"><td class="l"><button class="ac" aria-pressed="${D.s.includes(d.sym)}">${D.s.includes(d.sym) ? '✓ ' : ''}${d.sym}</button><small>${KISA[d.grup]}</small><small class="mb">${n} en değişti</small></td><td class="nw">${g ? `<b>${EN[x][3](z)}</b>` : `<span class="mut">${EN[x][3](z)}</span>`}</td><td class="nw">${g ? (o ? EN[x][4](o, z) : '<span class="up">yeni</span>') : '<span class="mut">geçemedi</span>'}</td><td class="nw">${renk(ken)}</td>${kr ? '' : `<td class="gz nw">${dol(z.kar)}</td>`}<td class="gz nw">−%${ond(z.ddy, z.ddy < 10 ? 1 : 0)}</td><td class="gz nw">${tl(z.ger)}</td><td class="gz">${n} / 5</td></tr>`).join('')}</tbody></table>${yok.length ? `<p class="acikla">Bu ayarda kombinasyon çıkmayanlar: ${yok.map(d => d.sym).join(', ')}.</p>` : ''}` : '<p class="bos">Bu sermayeye sığan yeni kombinasyon yok.</p>';
}
function sinavCiz() {
  if (!SN || !SN.satir) return; $('snB').hidden = false; const ad = { 1: '1 ticker', 3: '3 ticker birden', hepsi: `Hepsi birden` };
  $('snA').textContent = `Üç eski tarihe dönüp aynısını yaptık (${SN.kes.map(trh).join(', ')}): “en”ler yalnız o güne kadarki veriyle seçildi, ticker’lar eklendi, değişen birincilerin sonraki yarıyılına bakıldı. Bizim 18 strateji bugünden bakılarak seçildiği için burada yerlerinde 8 ticker’ımızın o günkü birincileri var.`;
  $('sn').innerHTML = `<table><thead><tr><th class="l">Eklenen</th><th>Deneme</th><th>Önceki birinci kârda</th><th>Yeni birinci kârda</th><th>Yeni birinci daha iyi</th></tr></thead><tbody>${Object.entries(SN.satir).map(([a, z]) => `<tr><td class="l"><b>${ad[a]}</b></td><td>${say(z[0])}</td><td>%${z[1]}</td><td>%${z[2]}</td><td>%${z[3]}</td></tr>`).join('')}</tbody></table><p class="acikla">Ticker eklemek listeyi hep daha iyi gösterir, çünkü seçim sonucu gördükten sonra yapılıyor. Ne kadar çok ticker eklersen bu etki o kadar büyür. Üstteki sıralar adaydır, kanıt değil.</p>`;
}

// ---------- sayfa
const ciz = () => { baslik(); $('boy').innerHTML = Object.entries(LI).map(([k, ad]) => `<button data-k="${k}" aria-pressed="${D.k === k}">${ad}</button>`).join(''); $('but').innerHTML = ['100', '250', '0'].map(b => `<button data-b="${b}" aria-pressed="${D.b === b}">${BU[b]}</button>`).join(''); $('ben').checked = D.ben; $('hen').value = D.x; siralama(); hepsi(); };
const sec = s => { D.s = s; D.elle = false; D.gor = s.length ? 'son' : 'once'; sakla('sec', s.join('+')); history.replaceState(null, '', s.length ? '#' + s.join('+') : location.pathname); hepsi(); iste(); };
const cevir = s => sec(D.s.includes(s) ? D.s.filter(q => q !== s) : [...D.s, s]);
function hap() { const h = $('hap'); h.hidden = !D.s.length; h.textContent = `${D.s.length > 3 ? `${D.s.length} ticker` : D.s.join(' + ')} seçili, sıralamayı göster`; }
function kutular() {
  $('sec').innerHTML = [2, 1, 0].map(g => { const M = L.filter(d => d.grup === g), ok = M.filter(d => !d.hata); return M.length ? `<div class="gr"><p>${GRUP[g][0]}<small>${GRUP[g][1]}</small></p><div class="cp">${M.map(d => `<button data-s="${d.sym}" title="${esc(d.ad || '')}${d.hata ? ': ' + esc(d.hata) : ''}" aria-pressed="false"${d.hata ? ' disabled' : ''}>${d.sym}</button>`).join('')}<button class="hp" data-h="${g}">${ok.length} tanesini seç</button></div></div>` : ''; }).join('') + '<button class="dg_" id="tem" hidden>Seçimi temizle</button>';
}

(async () => {
  let mm; [T, L, SN, mm] = await Promise.all([al('temel.json'), al('liste.json'), al('sinav.json'), fetch(`hesap.wasm?v=${V}`).then(r => r.ok ? r.arrayBuffer() : null).then(b => b && WebAssembly.compile(b)).catch(() => null)]); modul = mm || null;
  if (!T || !T.gun || !L || !L.length) { $('oz').textContent = 'Veri yüklenemedi. Sayfayı yenile.'; return; }
  aylar = [...new Set(T.gun.map(g => g.slice(0, 7)))]; ay = T.gun.map(g => aylar.indexOf(g.slice(0, 7))); hafta = T.gun.map((_, i) => i).filter(i => i % 5 === 4 || i === T.gun.length - 1); kutular();
  $('hen').innerHTML = KE.map(k => `<option value="${k}">${EN[k][0]} ${EN[k][1]}</option>`).join('');
  $('nas').innerHTML = [`<b>Havuz:</b> bizim 18 strateji (7 bull, 11 bear) ve seçilen her ticker’ın 8 kategorideki birincileri. Bir kombinasyona aynı yeni ticker’dan en çok 1 bull ve 1 bear girer. Aynı işlemi iki kez almasın diye ikizler yan yana konmaz.`, `<b>Kural:</b> 3’lü, 4’lü ve 5’lide hiçbir ay stratejilerin hepsi birden zarar etmiyor. 2’lide bunu sıfır yapan neredeyse yok, orada en çok 2 ay kabul edildi. O ay işlem açmayan strateji zarar etmiş sayılmaz. Ayrıca en az 1 bull ve 1 bear olacak, aynı hisseden en çok 2 strateji girecek.`, `<b>Kazananı olmayan ay:</b> en az biri zarar etti, öbürleri ya zarar etti ya hiç işlem açmadı.`, `<b>Ölçü:</b> her stratejiye 1 kontrat. Bizimkilerde paneldeki kontrat fiyatı, eklenen ticker’da son 20 günün ortalaması. Dönem panelle aynı: ${trh(T.bas)} – ${trh(T.bit)}.`, `<b>Düzeltilmiş fiyat:</b> 26 Aralık 2026’dan beri bizim 18 strateji de, eklenen ticker’lar da sinyal anına düzeltilmiş opsiyon fiyatıyla hesaplanıyor. Panel eski fiyatta duruyor, o yüzden rakamlar birkaç yüzde farklı olabilir. En çok MU RSI 2 değişti (%21 daha az kâr).`, `<b>Önce:</b> 18 stratejiyle kurulabilen ve kurala uyan bütün kombinasyonların sıralaması. Bizim listelerdeyse numarası yazar.`, `<b>Benzerleri gizle:</b> üstündekilerden yalnız bir stratejisi farklı olanları atlar, sıra numarası değişmez.`, `<b>Gereken para:</b> kontratların fiyatı + en büyük düşüşün 1,5 katı. Düşüş yüzdesi, zirvedeki hesaba göre.`, `<b>En istikrarlı ve En az zararlı ay:</b> kârı, önceki kombinasyonların ortancasından az olanlar alınmıyor.`, `<b>Güncelleme:</b> Ticker tara’dan yeni bir ticker istediğinde kendiliğinden buraya da eklenir. Hepsi her cumartesi yenilenir.`].map(q => `<li>${q}</li>`).join(''); sinavCiz();
  $('sec').onclick = e => { const b = e.target.closest('button'); if (!b) return; if (b.id === 'tem') sec([]); else if (b.dataset.h) { const G = L.filter(d => d.grup === +b.dataset.h && !d.hata).map(d => d.sym); sec(G.every(s => D.s.includes(s)) ? D.s.filter(s => !G.includes(s)) : [...new Set([...D.s, ...G])]); } else cevir(b.dataset.s); };
  $('boy').onclick = e => { const b = e.target.closest('button'); if (b) { D.k = b.dataset.k; sakla('boy', D.k); hesapla(); } }; $('but').onclick = e => { const b = e.target.closest('button'); if (b) { D.b = b.dataset.b; sakla('but', D.b); hesapla(); } };
  $('gor').onclick = e => { const b = e.target.closest('button'); if (b) { D.gor = b.dataset.g; D.elle = true; D.ac = null; siralama(); } }; $('ben').onchange = () => { D.ben = $('ben').checked; sakla('ben', D.ben ? '1' : ''); D.ac = null; siralama(); };
  $('dev').onclick = e => { const b = e.target.closest('button'); if (b) { D.n = b.dataset.d === '1' ? D.n + 1 : 0; siralama(); } }; $('hen').onchange = () => { D.x = $('hen').value; sakla('en', D.x); hepsi(); };
  $('en').onclick = e => { if (e.target.closest('.det,.dty')) return; const g = e.target.closest('[data-git]'); if (g) { e.preventDefault(); $('l-' + g.dataset.git).scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); return; } const r = e.target.closest('[data-i]'); if (!r) return; const i = r.dataset.i === 'o' ? 'o' : +r.dataset.i, x = r.dataset.x; if (i === 'o' && !ON.en[x][0]) return; D.ac = D.ac && D.ac.x === x && D.ac.i === i ? null : { x, i }; siralama(); };
  $('hep').onclick = e => { const r = e.target.closest('tr.sat'); if (r) { cevir(r.dataset.s); hap(); } }; $('hap').onclick = () => { $('hap').hidden = true; $('ad').scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); }; new IntersectionObserver(q => { if (q.some(v => v.isIntersecting)) $('hap').hidden = true; }).observe($('ad'));
  const oku_ = h => h.toUpperCase().split(/[+,]/).filter((s, i, a) => a.indexOf(s) === i && L.some(d => d.sym === s && !d.hata));
  addEventListener('hashchange', () => { if (/^#l-/.test(location.hash)) return; const h = oku_(decodeURIComponent(location.hash.slice(1))); if (h.join() !== D.s.join()) sec(h); }); let gw = innerWidth; addEventListener('resize', () => { if (innerWidth !== gw) { gw = innerWidth; GEN = gw >= 1000; siralama(); } });
  const h = decodeURIComponent(location.hash.slice(1)), ilk = L.filter(d => !d.hata && d.grup).sort((p, q) => q.grup - p.grup || Object.values(q.en).filter(z => z[0]).length - Object.values(p.en).filter(z => z[0]).length)[0], s = oku_(h || oku('sec', '')); D.s = s.length ? s : ilk ? [ilk.sym] : []; baslik(); hepsi(); hesapla();
})();
