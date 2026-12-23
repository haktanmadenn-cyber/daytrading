"use strict";
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), NB = '\u00a0';
const bin = v => Math.round(v).toLocaleString('tr-TR').replace('-', '−'), dol = v => `${bin(v)}${NB}$`, ond = (v, b) => v.toLocaleString('tr-TR', { minimumFractionDigits: b, maximumFractionDigits: b }).replace('-', '−');
const OL = {
  kar: { ad: 'Kâr', f: dol, k: dol }, oran: { ad: 'Kâr ÷ en büyük düşüş', f: v => ond(v, 1) + NB + 'kat', k: v => ond(v, 0) + NB + 'kat' },
  getiri: { ad: 'Kâr ÷ gereken para', f: v => ond(v, 1) + NB + 'kat', k: v => ond(v, 0) + NB + 'kat' }, r2: { ad: 'İstikrar puanı', f: v => ond(v, 1), k: v => ond(v, 0) }, kaz: { ad: 'Kârlı gün oranı', f: v => '%' + ond(v, 1), k: v => '%' + ond(v, 0) } };
const ACK = { kar: '', oran: 'Kârın en büyük düşüşün kaç katı olduğu. En az 60 gün işlem açan ayarlar sayılır.', r2: '100 = kâr çizgisi dümdüz yükseliyor. En az 60 gün işlem açan ayarlar sayılır.', kaz: 'İşlem açılan günlerin yüzde kaçı kârlı bitti. En az 60 gün işlem açan ayarlar sayılır.' };
const LI = { 2: "2'li", 3: "3'lü", 4: "4'lü", 5: "5'li" }, LIM = { 2: 'ikilimiz', 3: 'üçlümüz', 4: 'dörtlümüz', 5: 'beşlimiz' }, LIY = { 2: 'ikilinin', 3: 'üçlünün', 4: 'dörtlünün', 5: 'beşlinin' };
const yzd = p => '%' + (p >= 99.99 ? ond(Math.min(p, 99.9999), 4).replace(/0+$/, '').replace(/,$/, '') : p >= 99 ? ond(Math.min(p, 99.99), 2) : p >= 10 ? ond(p, 0) : ond(p, 1));
const EK = p => ({ 0: 'ından', 1: 'inden', 2: 'sinden', 3: 'ünden', 4: 'ünden', 5: 'inden', 6: 'sından', 7: 'sinden', 8: 'inden', 9: 'undan' }[p]), eki = s => { const m = s.replace(/[^\d]/g, ''), son = m.at(-1); if (son !== '0' || s.includes(',')) return EK(son); const o = +m.slice(-2); return { 0: 'ünden', 10: 'undan', 20: 'sinden', 30: 'undan', 40: 'ından', 50: 'sinden', 60: 'ından', 70: 'inden', 80: 'inden', 90: 'ından' }[o] || 'ından'; };
const iyi = p => { const s = yzd(p); return `${s}’${eki(s)}`; };
let O, S, SI, KI; const D = { taraf: 'bull', hisse: 'HEPSI', so: 'kar', boy: '4', ko: 'kar', s: 's-6', k: '4-2', st: 0, kt: 0 }, BIZIM = '4-2';
const kisaNo = s => s.t === 'yildiz' ? '★' + s.kod.split('-')[1] : String(s.no[0]);

// ---------- cizim: solda butun kume (gri), sagda bizimkiler (numarali toplar); asagidan yukari artar
const olc = document.createElement('canvas').getContext('2d'), gen = a => { olc.font = '14px "IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif'; return olc.measureText(a).width; };
const adim = (a, b, n) => { const h = (b - a) / n, u = 10 ** Math.floor(Math.log10(h || 1)); return (h > 10 ? [1, 2, 2.5, 5, 10] : [1, 2, 5, 10]).map(k => k * u).find(k => k >= h) || 10 * u; };
function merdiven(id, K, T, o, sec, basinca) {
  const el = $(id), W = Math.max(300, Math.round(el.clientWidth)), dar = W < 520, H = 620, us = 16, al = 34, f = OL[o], hi = K.hi + (K.hi - K.lo) * .015, lo = K.lo;
  const ad = adim(lo, hi, dar ? 6 : 8), iz = []; for (let v = Math.ceil(lo / ad - 1e-9) * ad; v <= hi + ad / 99; v += ad) iz.push(Math.abs(v) < ad / 9 ? 0 : v);
  const ek = v => dar ? f.k(v).replace(NB + '$', '').replace(NB + 'kat', '') : f.k(v), sol = Math.ceil(Math.max(...iz.map(v => gen(ek(v))))) + 10, Y = v => us + (hi - v) / (hi - lo) * (H - us - al), sw = (W - sol) * (W > 700 ? .4 : dar ? .17 : .24), mx = Math.max(...K.c), kh = (K.hi - K.lo) / K.c.length;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(f.ad)}, aşağıdan yukarı artan sırada">`;
  iz.forEach(v => s += `<line x1="${sol}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(${v === 0 && lo < 0 ? '--axis' : '--line'})"/><text class="m" x="${sol - 7}" y="${Y(v) + 5}" text-anchor="end">${ek(v)}</text>`);
  K.c.forEach((c, i) => { if (!c) return; const a = K.lo + i * kh, y1 = Y(a + kh), h = Math.max(1, Y(a) - y1 - 1); s += `<rect data-i="${i}" x="${sol}" y="${y1.toFixed(1)}" width="${Math.max(1.5, c / mx * sw).toFixed(1)}" height="${h.toFixed(1)}" rx="1" fill="var(--kalabalik)"/>`; });
  let son = 1e9; const CZ = [], CY = v => { if (!dar) CZ.push(v); }, ET = gen('%99,9’u altta') + 6; [['50', 'yarısı altta'], ['90', '%90’ı altta'], ['99', '%99’u altta'], ['99.9', '%99,9’u altta']].forEach(([p, a]) => { const v = K.q[p]; if (v == null || v <= lo) return; const y = Y(v); if (son - y < 19) return; son = y; CY(y); s += `<line x1="${sol}" x2="${W}" y1="${y}" y2="${y}" stroke="var(--mut)" stroke-dasharray="2 4"/><text class="h" x="${dar ? sol + 3 : W}" y="${y - 5}" ${dar ? '' : 'text-anchor="end"'}>${dar ? a.split('’')[0].replace('yarısı altta', '%50') : a}</text>`; });
  // toplar: ayni yukseklikte olanlar yan yana
  const x0 = sol + sw + (dar ? 6 : 14), V = [...T].sort((a, b) => b.v - a.v); let P, r;
  for (r of [15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4]) {
    if (r > 13 && W < 700) continue;
    P = []; let ok = true;
    for (const t of V) { const y = Y(t.v), eng = P.filter(q => Math.abs(q.y - y) < 2 * r + 1).map(q => { const d = Math.sqrt((2 * r + 1) ** 2 - (q.y - y) ** 2); return [q.x - d, q.x + d]; }).sort((a, b) => a[0] - b[0]); let x = x0 + r; for (const [a, b] of eng) if (x > a && x < b) x = b; if (x > (CZ.some(c => y > c - 19 - r && y < c - 2 + r) ? W - ET - r : W - r - 1)) { ok = false; break; } P.push({ ...t, x, y }); }
    if (ok) break;
  }
  const yb = r >= 14 ? 14 : r >= 12 ? 13 : r >= 11 ? 12 : 11; P.forEach(t => s += `<g class="t${t.o ? ' o' : ''}" data-k="${t.kod}" role="button" tabindex="0" aria-pressed="${t.kod === sec}" aria-label="${esc(t.ad)}, ${esc(f.f(t.v))}"><circle cx="${t.x.toFixed(1)}" cy="${t.y.toFixed(1)}" r="${r}"/>${r >= (t.et.length > 2 ? 10 : 9) ? `<text x="${t.x.toFixed(1)}" y="${(t.y + yb * .35).toFixed(1)}" style="font-size:${t.et.length > 2 || t.et[0] === '★' ? Math.min(yb - 1, 11.5) : yb}px">${t.et}</text>` : ''}</g>`);
  s += `<text class="m" x="${dar ? 0 : sol}" y="${H - 9}">${K.alt ? `${bin(K.alt)} tanesi daha aşağıda, en kötüsü ${f.k(K.min)}` : `En kötüsü ${f.f(K.min)}`}</text></svg>`; el.innerHTML = s;
  const svg = el.firstChild, ip = $('ip'), gz = () => ip.style.opacity = 0;
  svg.onpointermove = e => {
    const g = e.target.closest('.t'), b = e.target.closest('rect'); if (!g && !b) return gz();
    if (g) { const t = P.find(q => q.kod === g.dataset.k); ip.innerHTML = `<b>${esc(t.ad)}</b><br>${esc(t.acik)}<br>${f.f(t.v)}, ${t.sira}`; } else { const i = +b.dataset.i, a = K.lo + i * kh; ip.innerHTML = `${f.k(a)} ile ${f.k(a + kh)} arası<br><b>${bin(K.c[i])}</b> tane`; }
    ip.style.opacity = 1; const q = ip.getBoundingClientRect(); ip.style.left = Math.max(8, Math.min(innerWidth - q.width - 8, e.clientX + (e.clientX > innerWidth / 2 ? -q.width - 14 : 14))) + 'px'; ip.style.top = Math.max(8, e.clientY - q.height - 14) + 'px';
  };
  svg.onpointerleave = svg.onpointercancel = gz; svg.onclick = e => { const g = e.target.closest('.t'); if (g) { gz(); basinca(g.dataset.k); } }; svg.onkeydown = e => { const g = e.target.closest('.t'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); basinca(g.dataset.k); } };
}

// ---------- tek stratejiler
const sBiz = () => S.filter(x => (x.s.t === 'bear') === (D.taraf === 'bear') && (D.hisse === 'HEPSI' || x.s.sym === D.hisse)), uyeler = () => new Set(KI.get(BIZIM).u.map(i => SI[i].kod));
const sSira = (x, o) => D.hisse === 'HEPSI' ? x.b.s[o].h : [...x.b.s[o].s, 100 * (1 - (x.b.s[o].s[0] - 1) / x.b.s[o].s[1])];
function strCiz() {
  const o = D.so, K = O.strateji[D.taraf][o][D.hisse], B = sBiz().sort((a, b) => b.b.d[o] - a.b.d[o]), uy = uyeler(); $('taraf').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === D.taraf));
  if (!B.some(x => x.s.kod === D.s)) D.s = (B.find(x => uy.has(x.s.kod)) || B[0]).s.kod;
  const p = B.map(x => sSira(x, o)[2]), say = e => p.filter(v => v >= e).length, dusuk = B.filter((x, i) => p[i] < 90), ne = D.hisse === 'HEPSI' ? `${bin(K.n)} ayarın` : `${D.hisse}’deki ${bin(K.n)} ayarın`;
  $('sC').innerHTML = `Gri kısım ${ne} hepsi, mavi toplar bizim ${B.length} ${D.taraf} stratejimiz. ${say(99.9) ? `<b>${say(99.9)} tanesi en üst binde birde</b>, ` : ''}${say(99)} tanesi en üst %1’de${dusuk.length && dusuk.length <= 6 ? `. En üst %10’a giremeyen: ${dusuk.map(x => x.s.isim).join(', ')}` : ''}. ${ACK[o]}`;
  $('sA').innerHTML = `<span><i class="k" style="--c:var(--kalabalik)"></i>Bütün ayarlar</span><span><i style="--c:var(--top)"></i>Listemizdekiler</span>${B.some(x => uy.has(x.s.kod)) ? '<span><i style="--c:var(--sec)"></i>4’lü #2’nin stratejileri</span>' : ''}${B.some(x => x.s.t === 'yildiz') ? '<span>★ Yıldızlar</span>' : ''}<span class="mut">Noktalı çizgi: yüzde kaçı onun altında</span>`;
  merdiven('sG', K, B.map(x => ({ kod: x.s.kod, et: kisaNo(x.s), v: x.b.d[o], ad: x.s.isim, acik: `${x.s.sym} · ${x.s.ad}`, o: uy.has(x.s.kod), sira: `üstten ${bin(sSira(x, o)[0])}.` })), o, D.s, k => { D.s = k; strCiz(); });
  const x = B.find(q => q.s.kod === D.s), h = x.b.s[o].h, hs = x.b.s[o].s, hf = x.b.s[o].f;
  $('sS').innerHTML = `<p><b>${esc(x.s.isim)}</b>, ${esc(x.s.sym)} · ${esc(x.s.ad)} · ${x.s.f === 'Yok' ? 'filtresiz' : esc(x.s.f)}. ${OL[o].ad}: <b>${OL[o].f(x.b.d[o])}</b>. ${bin(h[1])} ayar içinde üstten <b>${bin(h[0])}.</b> (alttan ${bin(h[1] - h[0] + 1)}.), kendi hissesinde ${bin(hs[0])}.${hf ? `, aynı hisse ve filtrede ${bin(hf[0])}.` : ''}</p><a href="../gecmis/#${x.s.kod}">Geçmişini aç</a>`;
  const n = D.st ? B.length : 12; $('sD').hidden = B.length <= 12 || !!D.st;
  $('sT').innerHTML = `<thead><tr><th class="l">Strateji</th><th>${OL[o].ad}</th><th>Hepsinde üstten</th><th class="gz">Kendi hissesinde</th><th class="gz">Aynı hisse ve filtrede</th></tr></thead><tbody>${B.slice(0, n).map(q => { const [a, N] = q.b.s[o].h, z = q.b.s[o].s, y = q.b.s[o].f; return `<tr data-k="${q.s.kod}" aria-selected="${q.s.kod === D.s}"><td class="l g"><a href="../gecmis/#${q.s.kod}"><b>${esc(q.s.isim)}</b></a><small>${esc(q.s.kisa)}<span class="mb">hissesinde ${bin(z[0])}.</span></small></td><td class="${o === 'kar' ? q.b.d[o] > 0 ? 'up' : 'dn' : ''}">${OL[o].f(q.b.d[o])}</td><td><b>${bin(a)}.</b><small>alttan ${bin(N - a + 1)}.</small></td><td class="gz">${bin(z[0])}.<small>${bin(z[1])} içinde</small></td><td class="gz">${y ? `${bin(y[0])}.<small>${bin(y[1])} içinde</small>` : '<span class="mut">ek VWAP filtresi</span>'}</td></tr>`; }).join('')}</tbody>`;
}

// ---------- kombinasyonlar
const medyan = a => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; }, tl = d => `${bin(d * O.kur / 1000)} bin TL`;
function komCiz() {
  const n = D.boy, o = D.ko, L = [...KI.values()].filter(k => k.kod[0] === n), Z = O.kbiz; if (D.k[0] !== n) D.k = n === '4' ? BIZIM : L[0].kod; $('boy').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === n));
  const T = (q, m) => L.map(k => ({ kod: k.kod, et: k.kod.split('-')[1], v: Z[k.kod].d[o], ad: k.ad, acik: k.u.map(i => SI[i].kisa).join(' · '), o: k.kod === BIZIM, sira: `${m} içinde üstten ${bin(Z[k.kod][q][o][0])}.` })), sec = k => { D.k = k; komCiz(); };
  $('kA').innerHTML = `<span><i class="k" style="--c:var(--kalabalik)"></i>Kümedeki bütün ${LI[n]}ler</span><span><i style="--c:var(--top)"></i>Bizim ${L.length} ${LI[n]}</span>${n === '4' ? '<span><i style="--c:var(--sec)"></i>4’lü #2 (paper hesapta)</span>' : ''}<span class="mut">Noktalı çizgi: kümenin yüzde kaçı onun altında</span>`;
  const A = O.kombi[n].rastgele[o], B = O.kombi[n].bizim[o], ra = L.map(k => Z[k.kod].r[o]), rb = L.map(k => Z[k.kod].s[o]);
  $('aB').textContent = `Bütün stratejilerden rastgele 1 milyon ${LI[n]} içinde`; const enI = Math.min(...ra.map(x => x[0])), enK = Math.min(...ra.map(x => x[2]));
  $('aC').innerHTML = ra.every(x => x[0] === 1) ? `Bizim ${L.length} ${LI[n]}nin <b>hepsi 1 milyonun tamamından yukarıda</b>.` : `${enI === 1 ? 'En iyimiz 1 milyonun hepsinden yukarıda.' : `En iyimiz 1 milyonda ${bin(enI)}.`} En alttaki ${LIM[n]} bile <b>${iyi(enK)} iyi</b>.`; merdiven('aG', A, T('r', '1 milyon'), o, D.k, sec);
  $('bB').textContent = `Kendi 18 stratejimizden çıkan ${bin(B.n)} ${LI[n]} içinde`; const md = medyan(rb.map(x => x[2]));
  $('bC').innerHTML = `Yapılabilecek bütün ${LI[n]}ler bunlar. Ortadaki ${LIM[n]} <b>${iyi(md)} iyi</b>${md < 40 ? ', yani alttayız' : md > 60 ? ', yani üst taraftayız' : ', yani ortadayız'}.`; merdiven('bG', B, T('s', bin(B.n)), o, D.k, sec);
  const k = KI.get(D.k), z = Z[D.k]; $('kS').innerHTML = `<p><b>${esc(k.ad)}</b>, ${esc(k.u.map(i => SI[i].kisa).join(' · '))}. ${OL[o].ad}: <b>${OL[o].f(z.d[o])}</b>. Kendi kümemizde ${bin(z.s[o][1])} içinde üstten <b>${bin(z.s[o][0])}.</b> (alttan ${bin(z.s[o][1] - z.s[o][0] + 1)}.), rastgele 1 milyonda üstten ${bin(z.r[o][0])}.</p><a href="../gecmis/#${k.kod}">Geçmişini aç</a>`;
  const g = O.sigan[n]; $('kN').innerHTML = n === '2' ? 'İkililer beş ayrı listeden geldi (kârlı, istikrarlı, başarılı, dengeli, küçük sermaye), o yüzden dağınık duruyorlar.' : `Kâra göre altta kalmamızın nedeni para: 100.000 TL’ye sığsın diye ucuz kontratlardan seçmiştik. Ortadaki ${LI[n]} ${tl(g[2])} istiyor, bizim ortadakimiz ${tl(g[3])}. ${LI[n]}lerin en kârlısı ${B0(n)}. Paraya göre bakınca (ölçü: Kâr ÷ gereken para) ortadaki ${LIM[n]} ${iyi(medyan(L.map(k => Z[k.kod].s.getiri[2])))} iyi.`;
  const V = [...L].sort((a, b) => Z[b.kod].d[o] - Z[a.kod].d[o]), m = D.kt ? V.length : 12; $('kD').hidden = V.length <= 12 || !!D.kt;
  $('kT').innerHTML = `<thead><tr><th class="l">Kombinasyon</th><th>${OL[o].ad}</th><th class="gz">Gereken para</th><th>Kendi kümemizde</th><th class="gz">Rastgele 1 milyonda</th></tr></thead><tbody>${V.slice(0, m).map(q => { const w = Z[q.kod]; return `<tr data-k="${q.kod}" aria-selected="${q.kod === D.k}"><td class="l g"><a href="../gecmis/#${q.kod}"><b>${esc(q.ad)}</b></a><small>${esc(q.u.map(i => SI[i].kisa).join(' · '))}<span class="mb">${tl(w.gerek)}, rastgelede ${bin(w.r[o][0])}.</span></small></td><td class="${o === 'kar' ? 'up' : ''}">${OL[o].f(w.d[o])}</td><td class="gz">${tl(w.gerek)}</td><td><b>${bin(w.s[o][0])}.</b><small>alttan ${bin(w.s[o][1] - w.s[o][0] + 1)}.</small></td><td class="gz">${bin(w.r[o][0])}.<small>alttan ${bin(1e6 - w.r[o][0] + 1)}.</small></td></tr>`; }).join('')}</tbody>`;
}
const B0 = n => { const q = O.kombi[n].bizim.kar.ilk[0]; return `${q.u.join(' + ')}: ${dol(q.kar)}, ama ${tl(q.gerek)} istiyor`; };

// ---------- ozet ve hisseler
function kisaCiz() {
  const g = t => S.filter(x => (x.s.t === 'bear') === (t === 'bear')), say = (L, e) => L.filter(x => x.b.s.kar.h[2] >= e).length, bu = g('bull'), be = g('bear'), dus = bu.filter(x => x.b.s.kar.h[2] < 90), KK = Object.values(O.kbiz), nK = [2, 3, 4, 5].reduce((a, n) => a + O.kombi[n].bizim.kar.n, 0);
  const enA = Math.min(...KK.map(k => k.r.kar[2])), alt = KK.filter(k => k.s.kar[2] < 50).length, ust = KK.filter(k => k.s.getiri[2] >= 50).length;
  $('kisa').innerHTML = `<thead><tr><th class="l">Bizimkiler</th><th class="l">Neyin içinde</th><th class="l">Kâra göre yerimiz</th></tr></thead><tbody>
<tr><td class="l"><b>${bu.length} bull strateji</b></td><td class="l">${bin(O.ayar)} ayar</td><td class="l"><b>${say(bu, 99.9)} tanesi en üst binde birde.</b> ${dus.map(x => x.s.isim).join(', ')} ise ortada.</td></tr>
<tr><td class="l"><b>${be.length} bear strateji</b></td><td class="l">${bin(O.ayar)} ayar</td><td class="l"><b>${say(be, 99.9)} tanesi en üst binde birde</b>, ${say(be, 99)} tanesi en üst %1’de.</td></tr>
<tr><td class="l"><b>${KK.length} kombinasyon</b></td><td class="l">Bütün stratejilerden rastgele 4 milyon</td><td class="l"><b>Hepsi en üst %${ond(Math.ceil(100 - enA), 0)}’te.</b></td></tr>
<tr><td class="l"><b>${KK.length} kombinasyon</b></td><td class="l">Kendi 18 stratejimizden çıkan ${bin(nK)}</td><td class="l"><b>${alt} tanesi alt yarıda.</b> Gereken paraya göre bakınca ${ust} tanesi üst yarıda.</td></tr></tbody>`;
}
function hisseCiz() {
  const biz = (s, t) => S.filter(x => x.s.sym === s && (x.s.t === 'bear') === (t === 'bear')).sort((a, b) => a.b.s.kar.h[0] - b.b.s.kar.h[0])[0], H = Object.keys(O.ust.bull.tepe).sort((a, b) => Math.min(O.ust.bull.tepe[a].sira, O.ust.bear.tepe[a]?.sira ?? 1e9) - Math.min(O.ust.bull.tepe[b].sira, O.ust.bear.tepe[b]?.sira ?? 1e9));
  const hu = (s, t) => { const q = O.ust[t].tepe[s], b = biz(s, t); if (!q) return '<td>—</td><td class="gz">—</td>'; return `<td><span class="${q.kar > 0 ? 'up' : 'dn'}">${dol(q.kar)}</span><small>${bin(q.sira)}. sırada<span class="mb">${b ? `bizde ${b.s.t === 'yildiz' ? '★' : '#'}${b.s.kod.split('-')[1]}: ${bin(b.b.s.kar.h[0])}.` : 'bizde yok'}</span></small></td><td class="l gz">${b ? `${b.s.t === 'yildiz' ? '★' : '#'}${b.s.kod.split('-')[1]}<small>${bin(b.b.s.kar.h[0])}. sırada</small>` : '<span class="mut">yok</span>'}</td>`; };
  $('hT').innerHTML = `<thead><tr><th class="l">Hisse</th><th>En iyi bull ayarı</th><th class="l gz">Bizdeki</th><th>En iyi bear ayarı</th><th class="l gz">Bizdeki</th></tr></thead><tbody>${H.slice(0, D.ht ? 99 : 12).map(s => `<tr><td class="l"><b>${s}</b></td>${hu(s, 'bull')}${hu(s, 'bear')}</tr>`).join('')}</tbody>`;
  $('hD').hidden = !!D.ht;
  const li = a => `<li>${a}</li>`; $('nasil').innerHTML = li(`Test dönemi 1 Şubat 2024 – 10 Aralık 2026, ${O.test.gun} işlem günü. Rakamlar paneldeki BT rakamlarıyla aynı.`) + li(`Tek stratejiler: ${O.hisse} hisse × 17.776 strateji × 7 filtre = ${bin(O.ayar)} ayar. Bull her gün, bear sadece ayı günleri çalışır. Her işleme 100 $ prim konmuş sayılır.`)
    + li('41–65 numaralı stratejilerde sonradan eklenen VWAP filtreleri var. O filtreler 17.776 stratejinin hepsiyle denenmedi, bu yüzden bu stratejilerin sırası “kümeye girselerdi nerede dururlardı” demek.') + li('Kombinasyonlar: her stratejiden 1 kontrat. Bütün stratejilerden kurulabilecek kombinasyon sayısı trilyonları aşıyor, hepsi denenemez. O yüzden her boydan 1 milyon tane rastgele çekildi.')
    + li('Kendi 18 stratejimiz: birbirine benzeyenler tek sayıldığında listemizden kalan 7 bull ve 11 bear. İkililer 1 bull + 1 bear.') + li('Gereken para = alınan kontratların bugünkü primi + en büyük düşüşün 1,5 katı. Kur ' + ond(O.kur, 1) + ' TL.') + li('Listelerimizi bu testin tepesinden seçtik. Üstte durmaları bu yüzden beklenen bir şey, gelecekte de üstte kalacakları anlamına gelmez.');
}
function hash() { const k = location.hash.slice(1); if (KI.has(k)) { D.k = k; D.boy = k[0]; return 'kom'; } const x = S.find(q => q.s.kod === k || q.s.no.some(n => 's-' + n === k)); if (x) { D.s = x.s.kod; D.taraf = x.s.t === 'bear' ? 'bear' : 'bull'; D.hisse = 'HEPSI'; return 'str'; } return null; }
function hisseSec() { const sy = [...new Set(S.filter(x => (x.s.t === 'bear') === (D.taraf === 'bear')).map(x => x.s.sym))].sort(); if (D.hisse !== 'HEPSI' && !sy.includes(D.hisse)) D.hisse = 'HEPSI'; $('hisse').innerHTML = `<option value="HEPSI">Bütün hisseler</option>` + sy.map(s => `<option ${s === D.hisse ? 'selected' : ''}>${s}</option>`).join(''); }
(async () => {
  const al = u => fetch(u).then(r => r.ok ? r.json() : null).catch(() => null); let L; [O, L] = await Promise.all([al('veri/ozet.json'), al('../gecmis/veri/liste.json')]); if (!O || !L) { $('alt').textContent = 'Veri yüklenemedi. Sayfayı yenile.'; return; }
  SI = L.strateji; const Bm = new Map(O.biz.map(b => [b.kod, b])); S = SI.map(s => ({ s, b: Bm.get(s.kod) })); KI = new Map(L.kombi.map(k => [k.kod, k]));
  $('alt').textContent = `2,8 yıllık testte denenen her şeyi en kötüden en iyiye, aşağıdan yukarı dizdim. Numaralı toplar bizim stratejilerimiz ve kombinasyonlarımız.`;
  $('so').innerHTML = ['kar', 'oran', 'r2', 'kaz'].map(o => `<option value="${o}">${OL[o].ad}</option>`).join(''); $('ko').innerHTML = ['kar', 'oran', 'getiri'].map(o => `<option value="${o}">${OL[o].ad}</option>`).join(''); $('boy').innerHTML = ['2', '3', '4', '5'].map(n => `<button data-v="${n}">${LI[n]}</button>`).join('');
  $('taraf').onclick = e => { const b = e.target.closest('button'); if (b) { D.taraf = b.dataset.v; D.st = 0; hisseSec(); strCiz(); } }; $('hisse').onchange = () => { D.hisse = $('hisse').value; D.st = 0; strCiz(); }; $('so').onchange = () => { D.so = $('so').value; strCiz(); };
  $('boy').onclick = e => { const b = e.target.closest('button'); if (b) { D.boy = b.dataset.v; D.kt = 0; komCiz(); } }; $('ko').onchange = () => { D.ko = $('ko').value; komCiz(); }; $('sD').onclick = () => { D.st = 1; strCiz(); }; $('kD').onclick = () => { D.kt = 1; komCiz(); }; $('hD').onclick = () => { D.ht = 1; hisseCiz(); };
  $('sT').onclick = e => { const r = e.target.closest('tr[data-k]'); if (r && !e.target.closest('a')) { D.s = r.dataset.k; strCiz(); } }; $('kT').onclick = e => { const r = e.target.closest('tr[data-k]'); if (r && !e.target.closest('a')) { D.k = r.dataset.k; komCiz(); } };
  const git = () => { const y = hash(); hisseSec(); strCiz(); komCiz(); if (y) $(y).scrollIntoView(); }; $('govde').hidden = false; kisaCiz(); hisseCiz(); git(); addEventListener('hashchange', git);
  let gw = innerWidth; addEventListener('resize', () => { if (innerWidth !== gw) { gw = innerWidth; strCiz(); komCiz(); } }); document.fonts?.ready.then(() => { strCiz(); komCiz(); }); addEventListener('scroll', () => $('ip').style.opacity = 0, { passive: true });
})();
