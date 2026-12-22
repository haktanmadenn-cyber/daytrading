// Ayrı testler sayfası. Sadece okur: deney/veri/ozet.json, ornek_bosluk.json, anlik_durum.json ve veri/pozisyonlar.json
const $ = i => document.getElementById(i), esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const sayi = (v, b = 0) => Math.abs(v).toLocaleString('tr-TR', { minimumFractionDigits: b, maximumFractionDigits: b });
const eksi = v => v < 0 ? '−' : '', isr = v => v > 0 ? '+' : v < 0 ? '−' : '';
const para = v => v == null ? '—' : `${eksi(Math.round(v))}${sayi(v)} $`, dol = v => v == null ? '—' : `${isr(Math.round(v))}${sayi(v)} $`, yz = (v, b = 0) => v == null ? '—' : `${eksi(v)}%${sayi(v, b)}`;
const rk = v => v == null ? '' : v > 0 ? 'up' : v < 0 ? 'dn' : '', renk = (v, f = dol) => `<span class="${rk(v)}">${f(v)}</span>`;
const prim = v => v == null ? '—' : v.toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' $';
const AY = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'], AYU = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
const trh = (g, u) => { const [y, m, d] = g.split('-').map(Number); return u ? `${d} ${AYU[m - 1]} ${y}` : `${d} ${AY[m - 1]}`; };
const hm = m => `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
function fark(g) { const [y, m, d] = g.split('-').map(Number), pz = (a, n) => { const w = new Date(Date.UTC(y, a, 1)).getUTCDay(); return 1 + (7 - w) % 7 + 7 * (n - 1); }; const x = m * 100 + d; return x >= 300 + pz(2, 2) && x < 1100 + pz(10, 1) ? 7 : 8; }
const FL = { 'Yok': '', '14:00 sonrası girme': '14:00', "VWAP 0,5–1σ'da girme": 'dar bölge', '14:00 + VWAP 0,5–1σ': '14:00 + dar bölge', '14:00 + VWAP 0–1σ': '14:00 + VWAP’a yapışık', 'Düşük hacim + aşırı yatay kapalı': 'HY', '14:00 + VWAP 0,5–1σ + düşük hacim/yatay kapalı': '14:00 + dar bölge + HY' };
function kisa(ad) {
  let m, r = ad;
  if (m = /^Y2 · RSI (\S+) · Aday (\S+) · Onay (\S+) · (\d+) dk/.exec(ad)) r = `RSI ${m[1]}, ${m[2]}/${m[3]}, ${m[4]} dk`;
  else if (m = /^Tek · RSI (\S+) · (\S+) · (\d+) dk/.exec(ad)) r = `Tek RSI ${m[1]}, ${m[2]}, ${m[3]} dk`;
  else if (m = /^Y3 · (\d+)@(\S+) · (\d+)@(\S+) · (\d+)@(\S+) · (\d+) dk/.exec(ad)) r = `Y3 ${m[1]}/${m[3]}/${m[5]}, ${m[7]} dk`;
  else if (m = /^Y1 · Aday (\d+) · Radar (\d+) · Onay (\d+) · (\d+) dk/.exec(ad)) r = `Y1 ${m[1]}/${m[2]}/${m[3]}, ${m[4]} dk`;
  return r.replace(/(\d)\.(\d)/g, '$1,$2');
}
let O, B = null, A = null, J = null; const U = i => O.uye[i], uAd = i => `${U(i).sym} ${kisa(U(i).ad)}`, uKisa = i => `${U(i).sym} ${kisa(U(i).ad).split(',')[0]}`;
const tablo = (bas, sat, ek = '') => `<div class="kay"><table ${ek}><thead><tr>${bas.map(b => `<th class="${b[1] || ''}">${b[0]}</th>`).join('')}</tr></thead><tbody>${sat.join('')}</tbody></table></div>`;
const td = (v, c = '') => `<td class="${c}">${v}</td>`, sat = (h, ek = '') => `<tr ${ek}>${h.join('')}</tr>`;
function ipucu(el, f) { const g = (x, y) => { const i = $('ip'); i.innerHTML = f(); i.style.opacity = 1; const b = i.getBoundingClientRect(); i.style.left = Math.min(innerWidth - b.width - 8, Math.max(8, x + 12)) + 'px'; i.style.top = (y + 18 + b.height > innerHeight ? y - b.height - 12 : y + 18) + 'px'; }; el.onpointermove = e => g(e.clientX, e.clientY); el.onpointerleave = () => $('ip').style.opacity = 0; }

/* ---------- grafikler ---------- */
function sutunlar(el, G, ad) { // G: [{ad, alt, v:[a,b], ip}] iki seri: seçilen (mavi), hepsi (gri)
  const W = el.clientWidth || 900, h = 250, ust = 26, alt = 44, mx = Math.max(...G.flatMap(g => g.v)), mn = Math.min(0, ...G.flatMap(g => g.v)), Y = v => ust + (mx - v) / (mx - mn || 1) * (h - ust - alt), gw = W / G.length, bw = Math.min(34, gw / 3.2);
  let s = `<svg width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(ad)}">`;
  G.forEach((g, i) => { const x = (i + .5) * gw; g.v.forEach((v, k) => { const a = Y(Math.max(v, 0)), b = Y(Math.min(v, 0)), hh = Math.max(1.5, b - a), X = x + (k ? 1 : -bw - 1), r = Math.min(4, hh / 2); s += `<path d="M${X} ${v >= 0 ? b : a}V${v >= 0 ? a + r : b - r}Q${X} ${v >= 0 ? a : b} ${X + r} ${v >= 0 ? a : b}H${X + bw - r}Q${X + bw} ${v >= 0 ? a : b} ${X + bw} ${v >= 0 ? a + r : b - r}V${v >= 0 ? b : a}Z" fill="${k ? 'var(--axis)' : 'var(--acc)'}"/><text x="${X + bw / 2}" y="${v >= 0 ? a - 6 : b + 15}" text-anchor="middle" ${k ? 'class="m"' : 'font-weight="600"'}>${eksi(v)}${sayi(v, 1)}</text>`; }); s += `<text x="${x}" y="${h - 24}" text-anchor="middle">${esc(g.ad)}</text><text class="m" x="${x}" y="${h - 6}" text-anchor="middle">${esc(g.alt)}</text>`; });
  s += `<line x1="0" x2="${W}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--ink)" stroke-width="1.2"/>`; G.forEach((g, i) => s += `<rect data-i="${i}" x="${i * gw}" y="0" width="${gw}" height="${h}" fill="transparent"/>`);
  el.innerHTML = s + '</svg>'; el.querySelectorAll('[data-i]').forEach(e => ipucu(e, () => G[+e.dataset.i].ip));
}
function egriCiz(el, V, kesim, ad) { // birikimli kâr
  const W = el.clientWidth || 800, h = 240, sol = 0, sag = 76, ust = 14, alt = 26, H = O.hafta, n = H.length, mx = Math.max(0, ...V), mn = Math.min(0, ...V), X = i => sol + i / (n - 1) * (W - sol - sag), Y = v => ust + (mx - v) / (mx - mn || 1) * (h - ust - alt), k = H.findIndex(d => d > kesim), kx = k < 0 ? null : X(k) - (X(1) - X(0)) / 2;
  let s = `<svg width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(ad)}">`; const ad4 = mx / 3, us = 10 ** Math.floor(Math.log10(ad4 || 1)), bir = [1, 2, 2.5, 5, 10].map(q => q * us).find(q => q >= ad4) || 1;
  for (let v = 0; v <= mx; v += bir) s += `<line x1="0" x2="${W - sag}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text class="m" x="2" y="${Y(v) - 4}">${para(v)}</text>`;
  if (kx != null) s += `<rect x="${kx}" y="${ust}" width="${W - sag - kx}" height="${h - ust - alt}" fill="var(--soft)"/><line x1="${kx}" x2="${kx}" y1="${ust}" y2="${h - alt}" stroke="var(--ink)" stroke-dasharray="4 4"/>`;
  s += `<path d="${V.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join('')}" fill="none" stroke="var(--acc)" stroke-width="2" stroke-linejoin="round"/><circle cx="${X(n - 1)}" cy="${Y(V[n - 1])}" r="4.5" fill="var(--acc)" stroke="var(--bg)" stroke-width="2"/><text x="${W - sag + 10}" y="${Y(V[n - 1]) + 5}" font-weight="600">${para(V[n - 1])}</text>`;
  H.forEach((d, i) => { if (i && d.slice(0, 4) !== H[i - 1].slice(0, 4)) s += `<text class="m" x="${X(i)}" y="${h - 6}">${d.slice(0, 4)}</text>`; }); s += `<text class="m" x="0" y="${h - 6}">${H[0].slice(0, 4)}</text><line id="im" y1="${ust}" y2="${h - alt}" stroke="var(--axis)" visibility="hidden"/><rect class="yk" x="0" y="0" width="${W}" height="${h}" fill="transparent"/></svg>`;
  el.innerHTML = s; const e = el.querySelector('.yk'), im = el.querySelector('#im'); let i = 0; ipucu(e, () => `<b>${trh(H[i], 1)}</b><br>O güne kadar ${para(V[i])}${k >= 0 && i >= k ? '<br>Seçimde görülmemiş dönem' : ''}`);
  const o = e.onpointermove; e.onpointermove = ev => { const b = e.getBoundingClientRect(); i = Math.max(0, Math.min(n - 1, Math.round((ev.clientX - b.left) / (W - sag) * (n - 1)))); im.setAttribute('x1', X(i)); im.setAttribute('x2', X(i)); im.setAttribute('visibility', 'visible'); o(ev); };
}
function boslukGrafik(el) { // AMD 17 Aralık 2026: kuralın ne yaptığını gösteren gerçek örnek
  const T = B.tf['30'], C = B.st['0'].c, ilk = T.findIndex(q => q[0]), W = el.clientWidth || 800, dar = W < 620, bas = ilk - (dar ? 3 : 6), K = T.slice(bas), L = C.slice(bas), n = K.length, sag = dar ? 14 : 118, h1 = dar ? 320 : 380, ust = 30, alt = 26, h = ust + h1 + alt, sw = (W - sag) / n, X = i => (i + .5) * sw;
  const V = K.flatMap((q, i) => [q[3], q[4]].concat(q[0] ? [L[i][0], L[i][1]] : [])); let mn = Math.min(...V), mx = Math.max(...V); const p = (mx - mn) * .06; mn -= p; mx += p * 1.6; const Y = v => ust + (mx - v) / (mx - mn) * h1, i0 = ilk - bas, ny = 'veri', f = fark('2026-12-17');
  let s = `<svg width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" role="img" aria-label="AMD 17 Aralık 2026: açılış boşluğu, ilk mum kapanışında giriş ve gün sonu çıkışı"><clipPath id="bk"><rect x="0" y="${ust}" width="${W}" height="${h1}"/></clipPath>`;
  const ad = (mx - mn) / 6, us = 10 ** Math.floor(Math.log10(ad)), bir = [1, 2, 2.5, 5, 10].map(q => q * us).find(q => q >= ad); for (let v = Math.ceil(mn / bir) * bir; v < mx; v += bir) s += `<line x1="0" x2="${W - sag}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text class="m" x="2" y="${Y(v) - 4}">${v}</text>`;
  const yol = j => L.map((c, i) => c[j] == null ? '' : `${i && L[i - 1][j] != null ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(c[j]).toFixed(1)}`).join('');
  s += `<g clip-path="url(#bk)"><path d="${yol(0)}" fill="none" stroke="var(--uc)" stroke-width="2"/><path d="${yol(1)}" fill="none" stroke="var(--uc)" stroke-width="2" stroke-dasharray="7 5"/></g>`;
  K.forEach((q, i) => { const [bu, , o, H, l, c] = q, yk = c >= o, r = yk ? 'var(--upf)' : 'var(--dnf)', bw = Math.max(3, Math.min(24, sw * .62)), a = Y(Math.max(o, c)), b = Y(Math.min(o, c)); s += `<g opacity="${bu ? 1 : .45}"><line x1="${X(i)}" x2="${X(i)}" y1="${Y(H)}" y2="${Y(l)}" stroke="${r}" stroke-width="1.5"/><rect x="${X(i) - bw / 2}" y="${a}" width="${bw}" height="${Math.max(1.5, b - a)}" fill="${yk ? 'var(--bg)' : r}" stroke="${r}" stroke-width="1.5"/></g>`; });
  const dun = K[i0 - 1][5], ac = K[i0][2], gir = K[i0][5], cik = K[n - 1][5], xs = i0 * sw;
  s += `<line x1="${xs}" x2="${xs}" y1="${Y(dun)}" y2="${Y(ac)}" stroke="var(--ink)" stroke-width="2"/><path d="M${xs - 5} ${Y(ac) + 8}L${xs} ${Y(ac)}L${xs + 5} ${Y(ac) + 8}" fill="none" stroke="var(--ink)" stroke-width="2"/><text x="${xs - 10}" y="${(Y(dun) + Y(ac)) / 2 + 5}" text-anchor="end" font-weight="600">1. Boşluk ${dol(ac - dun)}</text>`;
  const gx = (i0 + 1) * sw; s += `<path d="M${gx} ${Y(gir) + 5}l-8 14h16Z" fill="var(--ink)" stroke="var(--bg)" stroke-width="1.5"/><text x="${gx + 14}" y="${Y(gir) + 24}" font-weight="600">2. Yeni kural burada girer</text><text class="m" x="${gx + 14}" y="${Y(gir) + 42}">485 Call, 10,87 $</text>`;
  const cx = n * sw - 2; s += `<path d="M${cx - 7} ${Y(cik) - 7}l14 14m0-14l-14 14" stroke="var(--bg)" stroke-width="6"/><path d="M${cx - 7} ${Y(cik) - 7}l14 14m0-14l-14 14" stroke="var(--ink)" stroke-width="3"/><text x="${dar ? cx - 14 : cx + 14}" y="${Y(cik) + (dar ? -16 : 2)}" text-anchor="${dar ? 'end' : 'start'}" font-weight="600">3. Gün sonu</text><text class="m" x="${dar ? cx - 14 : cx + 14}" y="${Y(cik) + (dar ? 24 : 20)}" text-anchor="${dar ? 'end' : 'start'}">25,39 $</text>`;
  s += `<text class="m" x="${xs - 6}" y="16" text-anchor="end">16 Aralık</text><text class="m" x="${xs + 6}" y="16">17 Aralık</text><line x1="${xs}" x2="${xs}" y1="0" y2="${ust + h1}" stroke="var(--axis)" stroke-dasharray="2 4"/>`;
  K.forEach((q, i) => { if (q[0] && (i - i0) % (dar ? 4 : 2) === 0) s += `<text class="m" x="${i * sw}" y="${h - 6}" text-anchor="middle">${hm(q[1] + 60 * f)}</text>`; });
  K.forEach((q, i) => s += `<rect data-i="${i}" x="${i * sw}" y="${ust}" width="${sw}" height="${h1}" fill="transparent"/>`);
  el.innerHTML = s + '</svg>'; el.querySelectorAll('[data-i]').forEach(e => { const q = K[+e.dataset.i], c = L[+e.dataset.i], v = x => x.toLocaleString('tr-TR', { minimumFractionDigits: 2 }); ipucu(e, () => `<b>${hm(q[1] + 60 * f)}</b><br>Açılış ${v(q[2])}, kapanış ${v(q[5])}<br>Call giriş çizgisi ${v(c[0])}<br>Call çıkış çizgisi ${v(c[1])}`); });
}

/* ---------- bölümler ---------- */
const S = { grup: 'kâr', ac: null, sira: 'kar', hepsi: false, liste: 'A|bull', acB: null };
const GRUP = { 'kâr': 'Kâra göre', 'kâr / düşüş': 'Kâr / düşüş dengesine göre', '100 bin TL': '100.000 TL’ye sığanlar' };
const kombAd = k => k.uy.map(u => `<b>${esc(uKisa(u))}</b>`).join(', ');
function kombiTablo(ad, b) { // b: A ya da B
  const L = O[`kombi${b}`].filter(k => k.grup === S.grup || b === 'B' && k.grup === 'kâr'), ac = b === 'A' ? S.ac : S.acB;
  const bas = b === 'A' ? [['Stratejiler', 'l'], ['Kâr, 2,8 yıl'], ['En büyük düşüş', 'gz'], ['Zararlı ay', 'gz'], ['Gereken'], ['20 Kas’tan beri', 'gz'], ['11 Ara’dan beri']] : [['Stratejiler', 'l'], ['2024–25 (seçildiği dönem)'], ['2026 (görmediği dönem)'], ['2026’da en büyük düşüş', 'gz'], ['Gereken', 'gz']];
  const s = L.map((k, i) => { const id = b + k.grup + i, h = b === 'A' ? [td(kombAd(k), 'l g'), td(`<b>${para(k.kar)}</b>`), td(para(k.dusus), 'gz'), td(`${k.zarar_ay} / ${k.ay}`, 'gz'), td(`${k.gerek} bin TL`), td(renk(k.bol), 'gz'), td(renk(k.yeni))] : [td(kombAd(k), 'l g'), td(para(k.kar)), td(`<b>${renk(k.t26)}</b>`), td(para(k.dd26), 'gz'), td(`${k.gerek} bin TL`, 'gz')];
    return sat(h, `class="sat${ac === id ? ' sec' : ''}" data-k="${id}" tabindex="0"`) + (ac === id ? `<tr class="det"><td colspan="${bas.length}"><div class="ic"><ul style="margin:0 0 6px;padding-left:18px">${k.uy.map(u => `<li>${U(u).t === 'bull' ? 'Bull' : 'Bear'} ${esc(uAd(u))}${FL[U(u).f] ? ', ' + esc(FL[U(u).f]) : ''}</li>`).join('')}</ul><p class="acikla" style="margin:0">Birikimli kâr, her stratejiye 1 kontrat. Kesikli çizginin sağı seçim sırasında görülmemiş dönem.</p><div class="svgk" data-eg="${b}|${L.indexOf(k)}"></div></div></td></tr>` : ''); });
  return tablo(bas, s);
}
function mevcutTablo() {
  const K = { kar: k => -k.kar, bol: k => -k.bol, yeni: k => -k.yeni }[S.sira], L = [...O.mevcut].sort((a, b) => K(a) - K(b)), n = S.hepsi ? L.length : 12;
  return tablo([['Kombinasyon', 'l'], ['Panelde yazan', 'gz'], ['Düzeltilmiş kâr'], ['En büyük düşüş', 'gz'], ['20 Kas’tan beri'], ['11 Ara’dan beri']], L.slice(0, n).map(k => sat([td(`<b>${esc(k.ad)}</b><span class="kc">${esc(k.uy.join(', '))}</span>`, 'l g'), td(para(k.eski), 'gz'), td(`<b>${para(k.kar)}</b>`), td(para(k.dusus), 'gz'), td(renk(k.bol)), td(renk(k.yeni))]))) + (S.hepsi ? '' : `<p style="margin-top:14px"><button class="dgm" id="mH">144 kombinasyonun hepsini göster</button></p>`);
}
function listeTablo(k) {
  const L = O.liste[k], a = k[0] === 'A';
  return Object.entries(L).filter(([o]) => a || o !== 'SNDK en iyileri').map(([o, l]) => l.length ? `<h3 style="font-size:16px;margin-top:22px">${esc(o)}</h3>` + tablo([['Strateji', 'l'], [a ? '2,8 yıl' : '2024–25'], ['Kazanma', 'gz'], [a ? '20 Kas’tan beri' : '2026'], ['11 Ara’dan beri', 'gz']], l.map(i => { const u = U(i); return sat([td(`<b>${esc(uAd(i))}</b>${FL[u.f] ? `<span class="kc">${esc(FL[u.f])}</span>` : ''}`, `l g`), td(para(u.top)), td(yz(100 * u.kaz), 'gz'), td(renk(a ? u.bol : u.t26)), td(renk(u.yeni), 'gz')]); })) : '').join('');
}
function kural(v, a) { return O.kural[v].bull[a] + O.kural[v].bear[a]; }
const kOrt = (v, a) => (O.kural[v].bull[a] * O.kural[v].bull.n + O.kural[v].bear[a] * O.kural[v].bear.n) / (O.kural[v].bull.n + O.kural[v].bear.n);
const KN = () => O.kural.baz.bull.n + O.kural.baz.bear.n;

function ciz() {
  const y5 = O.ozet5, sn = O.sndk_sinav, la = O.liste_ozet, enA = O.kombiA.filter(k => k.grup === 'kâr')[0], enM = [...O.mevcut].filter(k => k.uy.length > 2).sort((a, b) => b.kar - a.kar)[0];
  const kB = O.kombiB.filter(k => k.grup === 'kâr'), bT = la['B|bull'].sonra + la['B|bear'].sonra, bO = la['B|bull'].once + la['B|bear'].once, bN = la['B|bull'].n + la['B|bear'].n, bK = la['B|bull'].karli + la['B|bear'].karli;
  const vp = 100 * kural('vwap', 'top') / kural('baz', 'top'), tp = 100 * (1 - kural('temas', 'top') / kural('baz', 'top')), kp = O.kural.kapanis ? 100 * (1 - kural('kapanis', 'top') / kural('baz', 'top')) : null;
  const ilk5 = Object.entries(O.liste).filter(([k]) => k[0] === 'A').flatMap(([k, L]) => Object.entries(L).filter(([o]) => o !== 'SNDK en iyileri').map(([o, l]) => l.some(i => U(i).sym === 'SNDK'))), nIlk = ilk5.filter(Boolean).length;
  const ayni = l => l.map(k => k.sym).join();
  $('taze').textContent = `Son seans: ${trh(O.son, 1)}`;
  const d = A, em = d && d.emir, acik = d ? Object.values(d.acik) : [], kap = d ? d.kapali : [];
  $('ana').innerHTML = `
<section id="ozet"><h2>Kısaca</h2>${tablo([['Test', 'l'], ['Ne çıktı', 'l'], ['Önerim', 'l']], [
    [`<a href="#sndk">SNDK ve bölünmeler</a>`, `Haklıymışsın. SNDK, düzeltilmiş veriyle ${ilk5.length} listenin ${nIlk}’inde ilk beşte. SNDK’li en kârlı kombinasyon ${para(enA.kar)}, şu ankilerin en iyisi ${para(enM.kar)}.`, 'Yeni kombinasyonları ayrıca izle'],
    [`<a href="#gor">Görülmemiş dönem</a>`, `2024–25’e bakarak seçilen ${bN} strateji 2026’da toplam ${renk(bT)} yaptı. ${bN} stratejinin ${bK}’i kârda.`, 'Geçmişin en iyisi, tek başına yeterli değil'],
    [`<a href="#bos">Boşluklu günler</a>`, `Yeni kural 2026 kârını ${para(kural('baz', 'y26'))}’dan ${para(kural('b50', 'y26'))}’a çıkarıyor. 2025’te ise ${para(kural('baz', 'y25'))}’dan ${para(kural('b50', 'y25'))}’a düşürüyor.`, 'Ayrı izlemeye devam'],
    [`<a href="#vwap">VWAP çıkışı</a>`, `Kârın ${yz(vp)}’i kalıyor, ortalama en büyük düşüş ${para(kOrt('baz', 'dusus'))}’dan ${para(kOrt('vwap', 'dusus'))}’a iniyor.`, 'Daha az düşüş istersen seçenek'],
    [`<a href="#bot">Anlık bot</a>`, em ? 'Çalışıyor, ikinci paper hesabına emir gönderiyor.' : 'Çalışıyor. İkinci paper hesabının anahtarı girilene kadar emir göndermiyor, sanal kayıt tutuyor.', em ? 'Eski botla yan yana izle' : 'İkinci paper hesabını bağla'],
    [`<a href="#cikis">T mumu</a>`, `Testteki kârın ${yz(tp)}’i, canlıda o anda bilinemeyecek bir ayrıntıya dayanıyor.`, 'Beklentiyi buna göre düşür']
  ].map(r => sat([td(`<b>${r[0]}</b>`, 'l'), td(r[1], 'l g'), td(r[2], 'l g')])))}</section>

<section id="sndk"><h2>SNDK ve hisse bölünmeleri</h2><p class="sonuc">SNDK listede yoktu, çünkü kontratını 2.860 $ sanıp ben elemiştim. Hisse 20 Kasım’da 8’e bölündü, şimdi bir kontrat yaklaşık ${para(O.fiyat.SNDK)}.</p>
<h3>Yeni listelerde SNDK’nin yeri</h3>${tablo([['Liste', 'l'], ['Bull’da en iyi sırası'], ['Bear’da en iyi sırası']], ['En kârlı', 'İstikrarlı artan', 'En çok kazanmış', 'Üçünde birden'].map(o => sat([td(`<b>${o}</b>`, 'l'), td(`${O.siralama[`A|bull|${o}`][0]}.`), td(`${O.siralama[`A|bear|${o}`][0]}.`)])))}
<p class="acikla">Bull’da ${sayi(O.siralama['A|bull|En kârlı'][1])}, bear’da ${sayi(O.siralama['A|bear|En kârlı'][1])} kârlı aday arasında.</p>
<h3>Bölünme düzeltmesi hisse hisse</h3>${tablo([['Hisse', 'l'], ['Kârlı strateji payı, önce'], ['Sonra'], ['Ortanca sonuç, önce', 'gz'], ['Sonra', 'gz'], ['En iyi strateji, önce', 'gz'], ['Sonra', 'gz']], ['SNDK', 'MSTR', 'AVGO', 'NVDA', 'TQQQ'].map(s => { const e = y5[s].eski, n = y5[s].son; return sat([td(`<b>${s}</b>`, 'l'), td(yz(e.karli)), td(yz(n.karli)), td(para(e.ortanca), 'gz'), td(para(n.ortanca), 'gz'), td(para(e.en_iyi), 'gz'), td(para(n.en_iyi), 'gz')]); }))}
<p class="acikla">Düzeltme genel resmi değiştirmedi. SNDK’nin yokluğunun sebebi bölünme değil, benim fiyat elememdi.</p>
<h3>SNDK’nin sınavı: seçilen 20 strateji, görmediği dönemde seans başına ne kazandırdı</h3>
<div class="lej"><span><i style="background:var(--acc)"></i>O güne kadarki en iyi 20 SNDK stratejisi</span><span><i style="background:var(--axis)"></i>Bütün SNDK stratejilerinin ortalaması</span></div><div class="svgk" id="gSn"></div>
<p class="acikla">Dolar, her işleme 100 $ prim. İlk dört tarihte 20 stratejinin 16–20’si sonrasında da kârda kaldı, bu başka hiçbir hissede olmadı. Ama kazanç giderek küçülüyor ve bölünmeden beri 20’de ${sn[4].ilk20_karli}. SNDK bu sürede 7 $’dan 284 $’a çıkıp 92 $ civarına indi. Böyle hareketli bir dönem tekrar gelmeyebilir.</p>
<h3>SNDK’li yeni kombinasyonlar</h3><p class="acikla">Kural aynı: hiçbir ayda hepsi birden zarar etmesin, bir hisseden en çok iki strateji. 10 Aralık’a kadarki veriyle seçildi. Satıra dokununca eğrisi açılır.</p>
<div class="seg" style="margin-top:12px;flex-wrap:wrap" id="gSeg">${Object.entries(GRUP).map(([k, v]) => `<button data-g="${k}" aria-pressed="${S.grup === k}">${v}</button>`).join('')}</div><div id="kA">${kombiTablo('', 'A')}</div>
<h3>Şu anki 144 kombinasyon, düzeltilmiş veriyle</h3><p class="acikla">“20 Kas’tan beri” sütunu SNDK’nin bölünmesinden bu yana gerçek kontrat fiyatlarıyla sonuç.</p>
<div class="seg" style="margin-top:12px" id="mSeg">${[['kar', 'Kâr'], ['bol', '20 Kas’tan beri'], ['yeni', '11 Ara’dan beri']].map(([k, v]) => `<button data-s="${k}" aria-pressed="${S.sira === k}">${v}</button>`).join('')}</div><div id="mT">${mevcutTablo()}</div></section>

<section id="gor"><h2>2024–25’e bakarak seç, 2026’da dene</h2><p class="sonuc">Bu listeler seçilirken 2026’ya hiç bakılmadı. ${bN} strateji 2024–25’te toplam ${para(bO)} yapmıştı, 2026’da ${renk(bT)} yaptı. ${bK}’i kârda kaldı.</p>
<h3>Bu listeden kurulan en kârlı 10 kombinasyon</h3><div id="kB">${kombiTablo('', 'B')}</div>
<p class="acikla">SNDK bu sınava giremedi, 2026’dan önce yeterli opsiyon verisi yok. O yüzden yukarıda kendi sınavını yaptım.</p>
<h3>Bütün ayrı listeler</h3><div class="seg" style="margin-top:12px;flex-wrap:wrap" id="lSeg">${[['A|bull', 'Bütün dönem, bull'], ['A|bear', 'Bütün dönem, bear'], ['B|bull', '2024–25, bull'], ['B|bear', '2024–25, bear']].map(([k, v]) => `<button data-l="${k}" aria-pressed="${S.liste === k}">${v}</button>`).join('')}</div><div id="lT">${listeTablo(S.liste)}</div></section>

<section id="bos"><h2>Boşlukla açılıp giden günler</h2><p class="sonuc">Hisse bazen gece haber alıp sabah çok yukarıdan ya da aşağıdan açılır ve gün boyu aynı yöne gider. Bizim kuralımız ilk mumda girişi yasakladığı için bu günleri kaçırıyoruz.</p>
<h3>Gerçek örnek: AMD, 17 Aralık 2026</h3><div class="svgk" id="gBos"></div><p class="acikla">Türkiye saati. Düz çizgi Call girişi, kesikli çizgi Call çıkışı. Şu anki kural bu gün AMD’de hiç işlem açmadı. Yeni kuralla 1 kontrat ${dol(1452)} yapardı.</p>
<ol class="adim"><li><b>Boşluk büyük mü?</b>Açılış, dünkü kapanıştan günlük ortalama hareketin en az yarısı kadar uzakta olmalı.</li><li><b>İlk mum onaylıyor mu?</b>İlk mum boşluk yönünde ve giriş çizgisinin dışında kapanmalı.</li><li><b>Çıkış aynı</b>Fiyat çıkış çizgisine dönünce ya da gün bitince. Diğer bütün kurallar değişmiyor.</li></ol>
<h3>İzlediğimiz ${KN()} stratejiye eklenince</h3>${tablo([['Kural', 'l'], ['2024'], ['2025'], ['2026'], ['Ortalama en büyük düşüş', 'gz'], ['İşlem', 'gz'], ['İyileşen strateji', 'gz']], [['baz', 'Şu anki kural'], ['b25', 'Küçük boşluklar da (%25)'], ['b50', 'Orta ve büyük boşluklar (%50)'], ['b100', 'Yalnız çok büyük boşluklar (%100)']].map(([v, a]) => sat([td(`<b>${a}</b>`, 'l g'), ...['y24', 'y25', 'y26'].map(k => td(para(kural(v, k)))), td(para(kOrt(v, 'dusus')), 'gz'), td(sayi(kural(v, 'islem')), 'gz'), td(v === 'baz' ? '—' : `${kural(v, 'iyi')} / ${KN()}`, 'gz')])))}
<p class="acikla">Her işleme 100 $ prim, bütün stratejilerin toplamı. Yüzdeler, boşluğun günlük ortalama harekete oranı.</p>
<h3>Yalnız sabah açılan yeni işlemler, gün gün</h3>${tablo([['Boşluk', 'l'], ['Gün'], ['Ortalama sonuç'], ['Kazanan gün', 'gz'], ['2024'], ['2025'], ['2026']], [['b25', '%25 ve üstü'], ['b50', '%50 ve üstü'], ['b100', '%100 ve üstü']].map(([v, a]) => { const q = O.bosluk[v]; return sat([td(`<b>${a}</b>`, 'l'), td(q.gun), td(`${renk(q.ort, x => isr(x) + yz(Math.abs(x)))} <span class="mut">±%${sayi(q.hata)}</span>`), td(yz(q.kaz), 'gz'), ...['2024', '2025', '2026'].map(y => td(renk(q.yil[y][0], x => isr(x) + yz(Math.abs(x)))))]); }))}
<p class="acikla">Aynı hissede aynı sabah birçok strateji birden girdiği için her gün bir kez sayıldı. Yüzde, ödenen prime göre. ± hata payı: ortalama bunun iki katından küçükse şans olabilir.</p></section>

<section id="vwap"><h2>Fiyat VWAP’ı ters kesince çıkmak</h2><p class="sonuc">Call açıkken fiyat önce VWAP’ın üstüne çıkıp sonra altına inerse pozisyon hemen kapanıyor. Put’ta tersi.</p>
${tablo([['Kural', 'l'], ['2,8 yıl'], ['2024–25', 'gz'], ['2026'], ['Ortalama en büyük düşüş'], ['Düşüşü azalan', 'gz'], ['Kârı artan', 'gz']], ['bull', 'bear'].flatMap(t => ['baz', 'vwap'].map(v => { const q = O.kural[v][t]; return sat([td(`<b>${t === 'bull' ? 'Bull' : 'Bear'}</b> ${v === 'baz' ? 'şu anki çıkış' : 'VWAP’la çıkış'}`, 'l g'), td(para(q.top)), td(para(q.y24 + q.y25), 'gz'), td(para(q.y26)), td(para(q.dusus)), td(v === 'baz' ? '—' : `${q.iyi_dd} / ${q.n}`, 'gz'), td(v === 'baz' ? '—' : `${q.iyi} / ${q.n}`, 'gz')]); })))}
<p class="acikla">Her işleme 100 $ prim. Kural sadece çıkışı değiştiriyor, aynı gün yeniden giriş hesaba katılmadı. 9 Aralık’tan beri canlı günlerde: şu anki çıkış ${renk(kural('baz', 'canli'))}, VWAP’la ${renk(kural('vwap', 'canli'))}.</p></section>

<section id="bot"><h2>Anlık fiyatlı ayrı paper bot</h2><div id="botI"></div></section>

<section id="cikis"><h2>Testteki bir iyimserlik: T mumu</h2><p class="sonuc">Testte fiyat çıkış çizgisine değse bile mum T şeklinde kapanırsa pozisyon açık kalıyor, kapanmazsa çizginin fiyatından çıkılmış sayılıyor. Canlıda ise mumun nasıl kapanacağını değdiği anda bilemeyiz.</p>
${tablo([['Çıkış biçimi', 'l'], ['2,8 yıl'], ['2026'], ['Ortalama en büyük düşüş', 'gz'], ['Teste göre']], [['baz', 'Testteki hesap', ''], ['temas', 'Çizgiye değince hemen çık', 'Anlık bot böyle çalışıyor'], ['kapanis', 'Mumun kapanmasını bekle, T değilse çık', '']].filter(([v]) => O.kural[v]).map(([v, a, n]) => sat([td(`<b>${a}</b>${n ? `<span class="kc">${n}</span>` : ''}`, 'l g'), td(para(kural(v, 'top'))), td(para(kural(v, 'y26'))), td(para(kOrt(v, 'dusus')), 'gz'), td(v === 'baz' ? '—' : renk(100 * (kural(v, 'top') / kural('baz', 'top') - 1), x => isr(x) + yz(Math.abs(x))))])))}
<p class="acikla">Bu, listelerdeki sıralamayı değil beklenen kârı etkiliyor.</p></section>`;
  $('dip').innerHTML = 'Bütün sonuçlar gerçek dakikalık opsiyon primleriyle, hisse fiyatı bölünmeye göre düzeltilerek hesaplandı. Alışta ve satışta 2’şer sent fiyat farkı ve 5’er sent komisyon düşüldü. Kombinasyon kârları her stratejiye 1 kontrat, bugünkü kontrat fiyatıyla. Geçmiş sonuçlar gelecek için garanti değildir.';
  sutunlar($('gSn'), sn.map(q => ({ ad: trh(q.kesim) + ' ' + q.kesim.slice(0, 4), alt: `sonraki ${q.gun_sonra} seans`, v: [q.ilk20_sonra / q.gun_sonra, q.hepsi_sonra / q.gun_sonra], ip: `<b>${trh(q.kesim, 1)}’e kadar seçildi</b><br>Seçilen 20: ortalama ${dol(q.ilk20_sonra)}, ${q.ilk20_karli}’si kârda<br>Bütün SNDK: ortalama ${dol(q.hepsi_sonra)}, ${yz(q.hepsi_karli)} kârda` })), 'SNDK stratejilerinin görmedikleri dönemde seans başına ortalama kazancı');
  if (B) boslukGrafik($('gBos')); botCiz(); bagla();
}
function bagla() {
  const y = (sec, f) => document.querySelectorAll(sec).forEach(f);
  y('#gSeg button', b => b.onclick = () => { S.grup = b.dataset.g; S.ac = null; y('#gSeg button', q => q.setAttribute('aria-pressed', q === b)); $('kA').innerHTML = kombiTablo('', 'A'); satirlar(); });
  y('#mSeg button', b => b.onclick = () => { S.sira = b.dataset.s; y('#mSeg button', q => q.setAttribute('aria-pressed', q === b)); $('mT').innerHTML = mevcutTablo(); satirlar(); });
  y('#lSeg button', b => b.onclick = () => { S.liste = b.dataset.l; y('#lSeg button', q => q.setAttribute('aria-pressed', q === b)); $('lT').innerHTML = listeTablo(S.liste); }); satirlar();
}
function satirlar() {
  if ($('mH')) $('mH').onclick = () => { S.hepsi = true; $('mT').innerHTML = mevcutTablo(); };
  document.querySelectorAll('#kA tr.sat,#kB tr.sat').forEach(t => { const b = t.closest('#kA') ? 'A' : 'B', f = () => { const k = t.dataset.k; if (b === 'A') S.ac = S.ac === k ? null : k; else S.acB = S.acB === k ? null : k; $('k' + b).innerHTML = kombiTablo('', b); satirlar(); }; t.onclick = f; t.onkeydown = e => { if (e.key === 'Enter') f(); }; });
  document.querySelectorAll('[data-eg]').forEach(e => { const [b, i] = e.dataset.eg.split('|'), k = O[`kombi${b}`].filter(q => q.grup === (b === 'A' ? S.grup : 'kâr'))[+i]; egriCiz(e, k.egri, b === 'A' ? '2026-12-10' : '2025-12-31', 'Birikimli kâr'); });
}
function botCiz() {
  const el = $('botI'); if (!A) { el.innerHTML = '<p class="bos">Bot henüz ilk kaydını yazmadı.</p>'; return; }
  const RJ = { ayi: 'ayı', boga: 'boğa', kararsiz: 'kararsız' }, P = Object.values(A.acik).map(p => ({ ...p, ac: 1 })).concat([...A.kapali].reverse()), gun = p => (p.anahtar || '').split('|')[0], f = fark(A.guncel.slice(0, 10)), tr = z => z ? hm((+z.slice(0, 2)) * 60 + +z.slice(3, 5) + 60 * f) : '—';
  const al = p => p.al?.id ? p.al.fiyat : p.al?.sanal, sa = p => p.sat?.id ? p.sat.fiyat : p.sat?.sanal;
  let h = `<p class="sonuc">${A.emir ? 'Bot ikinci paper hesabına gerçek zamanlı emir gönderiyor.' : 'Bot çalışıyor ama henüz emir göndermiyor. Sinyal gelince o andaki alış ve satış fiyatını yazıp sanal kayıt tutuyor.'} Son kayıt ${trh(A.guncel.slice(0, 10))} ${tr(A.guncel.slice(11))}, Türkiye saati.</p>`;
  if (A.hata) h += `<p class="not"><b>Son hata:</b> ${esc(A.hata.zaman)} (New York) ${esc(A.hata.metin)}</p>`;
  h += tablo([['', 'l'], ['Şimdiki paper botu', 'l'], ['Anlık bot', 'l']], [['Hisse fiyatı', '16 dakika gecikmeli', 'Anlık. Eski dakikalar bütün borsalardan, son 16 dakika IEX’ten'], ['Kontrol', '15 dakikada bir', 'Dakikada bir'], ['Emir', 'Sinyalden 15–30 dakika sonra', 'Mum kapandıktan birkaç saniye sonra'], ['Strateji ve kontrat', '4’lü #2, 1’er kontrat', 'Aynısı'], ['Son giriş ve kapanış', '23:30 ve 23:40', 'Aynısı']].map(r => sat([td(`<b>${r[0]}</b>`, 'l'), td(r[1], 'l g'), td(r[2], 'l g')])));
  h += `<p class="acikla">Bugünkü rejim: ${Object.entries(A.rejim || {}).map(([s, r]) => `${s} ${RJ[r]}`).join(', ')}. AMD ve MSTR stratejileri yalnızca ayı gününde çalışır.</p>`;
  if (!A.emir) h += `<h3>Emir göndermesi için senden gereken</h3><ol class="adim"><li><b>İkinci paper hesabını aç</b>Alpaca’da sol üstteki hesap adına tıkla, yeni paper hesabı aç.</li><li><b>Anahtar üret</b>Yeni hesap seçiliyken API Keys bölümünden anahtar oluştur. Anahtarı bana yazma.</li><li><b>GitHub’a kendin gir</b>Depoda Settings, Secrets and variables, Actions. İki yeni kayıt: <b style="display:inline">ALPACA_KEY2</b> ve <b style="display:inline">ALPACA_SECRET2</b>.</li></ol>`;
  h += '<h3>Botun işlemleri</h3>' + (P.length ? tablo([['Kontrat', 'l'], ['Giriş–çıkış'], ['Gecikme', 'gz'], ['Giriş primi'], ['Çıkış primi'], ['Sonuç'], ['Neden', 'l gz']], P.map(p => { const m = /^([A-Z]+)\d{6}([CP])(\d{8})$/.exec(p.occ) || []; return sat([td(`<b>${esc(m[1])} ${m[2] === 'C' ? 'Call' : 'Put'} ${(+m[3] / 1000).toLocaleString('tr-TR')}</b><span class="kc">${esc(p.kisa)}${gun(p) ? ', ' + trh(gun(p)) : ''}</span>`, 'l g'), td(`${tr(p.al?.zaman)}–${p.ac ? 'açık' : tr(p.sat?.zaman)}`), td(p.gecikme_sn == null ? '—' : `${p.gecikme_sn} sn`, 'gz'), td(prim(al(p))), td(prim(sa(p))), td(p.kar == null ? '—' : `<b>${renk(p.kar)}</b>`), td(esc(p.neden || ''), 'l gz')]); })) : '<p class="bos">Henüz işlem yok. İlk mumda giriş olmadığı için en erken giriş saati 18:30.</p>');
  if (J) {
    const ks = J.kombi.find(k => k.paper), G = {}; const ek = (g, k, v) => { if (g >= '2026-12-22' && v != null) (G[g] = G[g] || { s: 0, p: 0, a: 0, ns: 0, np: 0, na: 0 }, G[g][k] += v, G[g]['n' + k]++); };
    J.poz.forEach(r => { if (!r[12] && r[6] != null) r[10].filter(i => ks.u.includes(i)).forEach(() => ek(r[0], 's', r[9])); }); (J.paper?.kapali || []).forEach(p => ek(gun(p), 'p', p.kar)); A.kapali.forEach(p => ek(gun(p), 'a', p.kar));
    const L = Object.entries(G).sort().reverse(); if (L.length) h += '<h3>Aynı dört strateji, üç defter</h3>' + tablo([['Gün', 'l'], ['Sanal defter (gecikmesiz)'], ['Şimdiki paper botu'], ['Anlık bot']], L.map(([g, q]) => sat([td(`<b>${trh(g, 1)}</b>`, 'l'), ...['s', 'p', 'a'].map(k => td(q['n' + k] ? `${renk(q[k])} <span class="mut">${q['n' + k]} işlem</span>` : '<span class="mut">işlem yok</span>'))])));
  }
  el.innerHTML = h;
}
const al = async (u, y = null) => { try { const r = await fetch(u + '?' + Date.now()); return r.ok ? await r.json() : y; } catch (e) { return y; } };
(async () => {
  [O, B, A, J] = await Promise.all([al('veri/ozet.json'), al('veri/ornek_bosluk.json'), al('veri/anlik_durum.json'), al('../veri/pozisyonlar.json')]);
  if (!O) { $('ana').innerHTML = '<p class="bos">Sonuç dosyası açılamadı. Bağlantını kontrol edip sayfayı yenile.</p>'; return; }
  ciz(); if (location.hash) document.querySelector(location.hash)?.scrollIntoView(); let w = innerWidth, t; addEventListener('resize', () => { if (innerWidth !== w) { w = innerWidth; clearTimeout(t); t = setTimeout(ciz, 200); } });
  setInterval(async () => { const y = await al('veri/anlik_durum.json'); if (y && y.guncel !== A?.guncel) { A = y; J = await al('../veri/pozisyonlar.json', J); botCiz(); } }, 60000);
})();
