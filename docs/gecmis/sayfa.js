"use strict";
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const NB = '\u00a0', AY = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'], AYU = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
const say = v => Math.abs(Math.round(v)).toLocaleString('tr-TR'), dol = v => v == null ? '—' : `${Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? '−' : ''}${say(v)}${NB}$`, rk = v => Math.round(v) > 0 ? 'up' : Math.round(v) < 0 ? 'dn' : 'mut', renk = v => v == null ? '<span class="mut">—</span>' : `<span class="${rk(v)}">${dol(v)}</span>`;
const prim = v => v == null ? '—' : v.toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), yz = v => `${v > 0 ? '+' : v < 0 ? '−' : ''}%${Math.abs(v) >= 10 ? Math.round(Math.abs(v)) : Math.abs(v).toFixed(1).replace('.', ',')}`;
const trh = (g, yil = 1) => `${+g.slice(8)}${NB}${AY[+g.slice(5, 7) - 1]}${yil ? NB + g.slice(0, 4) : ''}`, sa = m => `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
const OF = {}, trs = (g, m) => { if (OF[g] == null) { const s = +new Intl.DateTimeFormat('en-GB', { timeZone: 'America/New_York', hour: '2-digit', hour12: false }).format(new Date(g + 'T15:00:00Z')); OF[g] = (18 - s) * 60; } return sa(m + OF[g]); };
const trgun = (g, m) => { trs(g, m); if (m + OF[g] < 1440) return g; const t = new Date(g + 'T12:00:00Z'); t.setUTCDate(t.getUTCDate() + 1); return t.toISOString().slice(0, 10); };
const oku = (k, y) => { try { return localStorage.getItem('gecmis-' + k) ?? y; } catch { return y; } }, sakla = (k, v) => { try { localStorage.setItem('gecmis-' + k, v); } catch { } };
const al = u => fetch(u).then(r => r.ok ? r.json() : null).catch(() => null), taraf = { bull: 'Bull', bear: 'Bear', yildiz: 'Yıldız' };
let L, P, HEP, X = null, T = [], CN = {}; const D = { donem: 'hepsi', olcu: oku('olcu', 'k'), dus: oku('dus', 'y'), mod: 't', u: '', s: 'yeni', n: 60, tur: '4' }, DOS = {};
const net = (a, b) => (Math.max(b - .02, 0) - (a + .02)) * 100 - .1;

// ---------- veri
async function yukle(x) {                                          // secilen birlesimin butun islemleri: gecmis test + canli
  await Promise.all(x.u.map(async i => { const k = L.strateji[i].kod; DOS[k] ??= await al(`veri/${k}.json`); }));
  const A = [];
  x.u.forEach((i, j) => {
    const s = L.strateji[i], d = DOS[s.kod]; if (!d) return;
    d.i.forEach(t => { const r = net(t[5], t[6]) / t[5]; A.push({ g: L.gun[t[0]], u: j, sym: s.sym, y: t[1], a: t[2] + 1, b: t[3] + 1, k: t[4], p0: t[5], p1: t[6], h0: t[7], h1: t[8], v: t[9], r, kon: r * x.k[j] / 100 }); });
    (CN[i] || []).forEach(t => A.push({ ...t, u: j }));
  });
  return A.sort((a, b) => a.g < b.g ? -1 : a.g > b.g ? 1 : a.b - b.b);
}
const cbas = i => L.strateji[i].t === 'yildiz' ? L.strateji[i].sec : L.canli;
const dk = s => s ? +s.slice(0, 2) * 60 + +s.slice(3, 5) + 1 : null, deg = t => D.olcu === 'k' ? t.kon : t.r;
function canliHazirla() {
  if (!P) return; const ix = {}; L.strateji.forEach((s, i) => ix[s.sym + s.ad + s.f + s.t] = i);
  P.poz.forEach(r => { if (r[12] || r[0] < L.canli || r[9] == null) return; r[10].forEach(j => { const s = P.strateji[j], i = ix[s.sym + s.ad + s.f + s.t]; if (i == null || r[0] < cbas(i)) return; const ac = r[6] == null; (CN[i] ??= []).push({ g: r[0], sym: r[1], y: r[2], a: dk(r[5]), b: ac ? 9999 : dk(r[6]), k: r[3], p0: r[7], p1: r[8], v: null, r: r[9] / r[7], kon: r[9], c: 1, ac }); }); });
}
const cTop = u => { let n = 0, v = 0; u.forEach(i => (CN[i] || []).forEach(t => { if (!t.ac) { n++; v += t.kon; } })); return n ? v : null; };

// ---------- donem
const ic = g => D.donem === 'hepsi' ? true : D.donem === 'canli' ? g >= X.cb : g.startsWith(D.donem);
const donemAd = () => D.donem === 'hepsi' ? 'Başından beri' : D.donem === 'canli' ? 'Canlı dönem' : D.donem.length === 4 ? D.donem : `${AYU[+D.donem.slice(5) - 1]} ${D.donem.slice(0, 4)}`;
const kapa = t => !t.ac, BTm = t => !t.c, CNm = t => t.c && kapa(t), TEK = t => t.c ? kapa(t) : t.g < X.cb;   // TEK: ayni gun iki kez sayilmasin
function gunluk(A) { const o = new Map(); A.forEach(t => o.set(t.g, (o.get(t.g) || 0) + deg(t))); return o; }
function istat(A) {
  const G = gunluk(A), ay = {}; let c = 0, m = 0, dd = 0, dg = null; for (const [g, v] of G) { c += v; m = Math.max(m, c); if (c - m < dd) { dd = c - m; dg = g; } ay[g.slice(0, 7)] = (ay[g.slice(0, 7)] || 0) + v; }
  const w = A.filter(t => deg(t) > 0).length; return { kar: c, dd, dg, n: A.length, w, ay: Object.values(ay), gun: G.size, gk: [...G.values()].filter(v => v > 0).length };
}

// zirveden dusus yuzdesi icin hesabin baslangic parasi = gereken para: kontratlarin primi + gecmis testteki en buyuk dususun 1,5 kati
const kasa = () => D.olcu === 'k' ? X.gerek ?? X.k.reduce((a, b) => a + b, 0) + 1.5 * Math.abs(X.o.dd) : 100 * X.u.length + 1.5 * Math.abs(istat(T.filter(BTm)).dd);

// ---------- cizim
function ozetCiz() {
  const B = T.filter(t => BTm(t) && ic(t.g)), C = T.filter(t => CNm(t) && ic(t.g)), b = istat(B), c = istat(C), ac = T.filter(t => t.ac).length, li = (a, v) => `<li><span>${a}</span><span>${v}</span></li>`;
  const ayS = new Set(L.gun.filter(ic).map(g => g.slice(0, 7))).size, oran = q => q.n ? `${q.w} / ${q.n} (%${Math.round(100 * q.w / q.n)})` : '—', tb = L.test;
  const blok = (q, ad, alt, r, ek) => `<div class="ana" style="--c:var(${r})"><p class="ad">${ad}</p><p class="mut" style="font-size:15px">${alt}</p><p class="bu ${q.n ? rk(q.kar) : 'mut'}">${q.n ? dol(q.kar) : 'İşlem yok'}</p>${q.n ? `<ul>${ek}</ul>` : ''}</div>`;
  const btAlt = D.donem === 'hepsi' ? `${trh(tb.bas)} – ${trh(tb.bit)}, ${tb.gun} işlem günü` : donemAd() + (D.donem.startsWith('2026') && (D.donem.length === 4 || D.donem === '2026-12') ? `, ${trh(tb.bit, 0)}’ya kadar` : '');
  let h = ''; if (D.donem !== 'canli' && !(D.donem > tb.bit.slice(0, 7) && D.donem !== 'hepsi')) h += blok(b, 'Geçmiş test', btAlt, '--s1', li('En büyük düşüş', dol(b.dd)) + (b.ay.length > 1 ? li('Aylar', (k => `${k} kârlı, ${b.ay.length - k} zararlı${ayS > b.ay.length ? `, ${ayS - b.ay.length} işlemsiz` : ''}`)(b.ay.filter(v => v > 0).length)) : li('Kârlı gün', `${b.gk} / ${b.gun}`)) + li('Kârlı işlem', oran(b)));
  const cGor = D.donem === 'hepsi' || D.donem === 'canli' || D.donem >= X.cb.slice(0, D.donem.length); if (cGor) h += blok(c, 'Canlı', `${+X.cb.slice(8)} Aralık’tan beri${ac ? `, ${ac} açık pozisyon hariç` : ''}`, '--s2', li('En büyük düşüş', dol(c.dd)) + li('Kârlı gün', `${c.gk} / ${c.gun}`) + li('Kârlı işlem', oran(c)));
  $('ozet').innerHTML = h; $('ozetN').textContent = D.donem !== 'hepsi' ? '' : X.t === 'yildiz' ? 'Yıldızlar sadece 8 Eylül – 9 Aralık 2026 arasına bakılarak seçildi. Mavi dönemin geri kalanı seçimde hiç kullanılmadı.' : `Bu ${X.kombi ? 'kombinasyon' : 'strateji'} mavi döneme bakılarak seçildi, orada iyi görünmesi normal. Asıl sınav turuncu bölüm.`;
}
const olc = document.createElement('canvas').getContext('2d'), gen = a => { olc.font = '14px "IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif'; return olc.measureText(a).width; };
const adimBul = (a, b, n) => { const h = (b - a) / n, u = 10 ** Math.floor(Math.log10(h || 1)); return [1, 2, 2.5, 5, 10].map(k => k * u).find(k => k >= h) || 10 * u; };
function egriCiz() {
  const w = Math.max(320, Math.round($('egri').clientWidth)), dar = w < 620, sag = 10, h1 = dar ? 270 : 340, ara = 78, h2 = dar ? 96 : 120, h = h1 + ara + h2 + 28, ust = 18;
  const tumG = [...new Set([...L.gun, ...T.filter(t => t.c).map(t => t.g), ...(P ? P.poz.filter(r => !r[12]).map(r => r[0]) : [])])].sort().filter(ic); if (tumG.length < 1) { $('egri').innerHTML = '<p class="bos">Bu dönemde veri yok.</p>'; return; }
  const tek = X.u.length > 1 && D.mod === 's', ix = new Map(tumG.map((g, i) => [g, i])), n = tumG.length, KL = `${D.donem}`;
  const cum = (A) => { const G = gunluk(A), o = []; let c = 0; tumG.forEach(g => { c += G.get(g) || 0; o.push(c); }); return o; };
  let S; const cb = tumG.findIndex(g => g >= X.cb), bs = tumG.findLastIndex(g => g <= L.test.bit), oncesi = cb > 0 ? cb - 1 : -1;
  if (tek) S = X.u.map((i, j) => ({ ad: L.strateji[i].kisa, c: `--s${j + 1}`, v: cum(T.filter(t => t.u === j && TEK(t))), a: 0, b: n - 1 }));
  else {
    const b = cum(T.filter(BTm)), c = cum(T.filter(CNm)); S = []; if (bs >= 0 && D.donem !== 'canli') S.push({ ad: 'Geçmiş test', c: '--s1', v: b, a: 0, b: bs });
    if (cb >= 0) { const t0 = D.donem === 'canli' || oncesi < 0 ? 0 : b[oncesi]; S.push({ ad: 'Canlı', c: '--s2', v: c.map(v => v + t0), a: Math.max(oncesi, 0), b: n - 1, t0 }); }
  }
  const hep = S.flatMap(s => s.v.slice(s.a, s.b + 1)); let mn = Math.min(0, ...hep), mx = Math.max(0, ...hep); if (mx === mn) mx = mn + 1; const ad = adimBul(mn, mx, dar ? 4 : 5), y1 = Math.ceil(mx / ad) * ad, y0 = mn < 0 ? Math.max(Math.floor(mn / ad) * ad, mn - (y1 - mn) * .05) : 0;
  // zirveden dusus: gecmis test + canli tek seri. dT dolar, dY zirvedeki hesabin (baslangic parasi + o ana kadarki en yuksek kâr) yuzdesi; yillikta hesap her yil basinda yeniden baslar
  const t = cum(T.filter(TEK)), K0 = kasa(), yil = D.dus === 'p' && D.donem === 'hepsi', yuz = D.dus !== 't', dT = [], dY = [], yb_ = []; { let m = 0, v0 = 0; t.forEach((v, i) => { if (yil && i && tumG[i].slice(0, 4) !== tumG[i - 1].slice(0, 4)) { v0 = t[i - 1]; m = 0; yb_.push(i); } m = Math.max(m, v - v0); dT.push(v - v0 - m); dY.push((v - v0 - m) / (K0 + m) * 100); }); }
  const dd = yuz ? dY : dT, di = dd.reduce((a, v, i) => v < dd[a] ? i : a, 0), dm = dd[di], dyaz = v => yuz ? yz(v) : dol(v), dizg = []; if (dm < 0) { const a = adimBul(0, -dm, 3); for (let v = a; v <= -dm; v += a) dizg.push(-v); }
  const yaz = v => dol(v).replace('+', ''), izg = []; for (let v = Math.ceil(y0 / ad - 1e-9) * ad; v <= y1 + ad / 9; v += ad) izg.push(v);
  const sol = Math.ceil(Math.max(...izg.map(v => gen(yaz(v))), ...dizg.map(v => gen(dyaz(v))))) + 12, etW = tek && !dar ? Math.ceil(Math.max(...S.map(q => gen(q.ad)))) + 14 : 0, x = i => n === 1 ? (sol + w) / 2 : sol + i / (n - 1) * (w - sol - sag - etW), Y = v => ust + (y1 - v) / (y1 - y0) * (h1 - ust); let s = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Birikmiş kâr grafiği, ${esc(donemAd())}">`, et = '';
  for (const v of izg) { s += `<line x1="${sol}" x2="${w - etW}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(${Math.abs(v) < ad / 9 ? '--axis' : '--line'})"/>`; et += `<text class="m" x="${sol - 8}" y="${Y(v) + 5}" text-anchor="end">${yaz(v)}</text>`; }
  // tarih ekseni
  const ty = h1 + 20; let sonX = -99; tumG.forEach((g, i) => { const o = i ? tumG[i - 1] : null, yb = !o || o.slice(0, 7) !== g.slice(0, 7); let e = null; if (n > 400) { if (yb && (+g.slice(5, 7) - 1) % 6 === 0) e = `${AY[+g.slice(5, 7) - 1]} ${g.slice(dar ? 2 : 0, 4)}`; } else if (n > 45) { if (yb) e = AY[+g.slice(5, 7) - 1]; } else if (i % Math.ceil(n / (dar ? 4 : 8)) === 0) e = trh(g, 0); if (e && x(i) - sonX > (dar ? 58 : 66) && x(i) < w - (n > 400 && !dar ? 66 : 46)) { s += `<text class="m" x="${x(i)}" y="${ty}">${e}</text>`; sonX = x(i); } });
  S.forEach(q => { let p = q.a === 0 && !q.t0 ? `M${x(0).toFixed(1)} ${Y(0).toFixed(1)}` : ''; for (let i = q.a; i <= q.b; i++) p += `${p ? 'L' : 'M'}${x(i).toFixed(1)} ${Y(q.v[i]).toFixed(1)}`; s += `<path d="${p}" fill="none" stroke="var(${q.c})" stroke-width="${tek ? 2 : 2.4}" stroke-linejoin="round"/>`; if (q.a === q.b) s += `<circle cx="${x(q.a)}" cy="${Y(q.v[q.a])}" r="4" fill="var(${q.c})"/>`; });
  if (etW) { const E = S.map(q => ({ ad: q.ad, y: Y(q.v[q.b]) })).sort((a, b) => a.y - b.y); for (let i = 1; i < E.length; i++) E[i].y = Math.max(E[i].y, E[i - 1].y + 16); const tas = Math.max(0, E.at(-1).y - h1); E.forEach(e => s += `<text x="${w - etW - sag + 8}" y="${e.y - tas + 4}">${esc(e.ad)}</text>`); }
  const u2 = h1 + ara + 4, Y2 = v => u2 + (dm ? v / dm : 0) * h2; for (const v of dizg) { s += `<line x1="${sol}" x2="${w - etW}" y1="${Y2(v)}" y2="${Y2(v)}" stroke="var(--line)"/>`; et += `<text class="m" x="${sol - 8}" y="${Y2(v) + 5}" text-anchor="end">${dyaz(v)}</text>`; }
  for (const i of yb_) s += `<line x1="${x(i)}" x2="${x(i)}" y1="${u2}" y2="${u2 + h2}" stroke="var(--axis)" stroke-dasharray="3 4"/>`;
  s += `<line x1="${sol}" x2="${w - etW}" y1="${u2}" y2="${u2}" stroke="var(--axis)"/><path d="M${x(0)} ${u2}${dd.map((v, i) => `L${x(i).toFixed(1)} ${Y2(v).toFixed(1)}`).join('')}L${x(n - 1)} ${u2}Z" fill="var(--dn)" fill-opacity=".28" stroke="var(--dn)" stroke-width="1"/>`;
  et += `<text class="h" x="${sol}" y="${u2 - 14}">Zirveden düşüş${dar ? '' : yil ? ', her yıl baştan' : yuz ? ', hesabın yüzdesi' : ', dolar'}</text>`; if (dm < 0) { const e = `en derin ${yuz ? `${yz(dY[di])} (${dol(dT[di])})` : `${dol(dT[di])} (${yz(dY[di])})`}, ${trh(tumG[di])}`, g = gen(e); et += `<circle cx="${x(di)}" cy="${Y2(dm)}" r="3.5" fill="var(--dn)"/><text class="h" x="${Math.max(0, Math.min(w - g - 2, x(di) - g / 2))}" y="${u2 + h2 + 19}">${e}</text>`; }
  s += et + `<g id="im" visibility="hidden"><line id="iL" y1="${ust}" y2="${u2 + h2}" stroke="var(--ink)" stroke-width="1"/>${S.map((q, j) => `<circle id="iC${j}" r="4.5" fill="var(${q.c})" stroke="var(--bg)" stroke-width="2"/>`).join('')}</g></svg>`;
  const dug = [['y', '%', 'Hesabın yüzdesi']]; if (D.donem === 'hepsi') dug.push(['p', 'Yıllık', 'Her yıl baştan, yüzde']); dug.push(['t', '$', 'Dolar']); const sec_ = yil ? 'p' : yuz ? 'y' : 't';
  $('egri').innerHTML = s + `<div class="seg kuc" id="dus" role="group" aria-label="Düşüş nasıl gösterilsin" style="top:${u2 - 45}px">${dug.map(([k, a, l]) => `<button data-b="${k}" aria-pressed="${k === sec_}" aria-label="${l}">${a}</button>`).join('')}</div>`;
  const kon = D.olcu === 'k' ? 'Kontrat sayısı hep 1' : 'İşlem tutarı hep 100 $', bas = `${say(K0)}${NB}$`;
  $('eN').textContent = yil ? `Hesap her yıl başında ${bas} ile (gereken para) yeniden başlıyor. Yılları birbiriyle karşılaştırmak için bu uygun.` : yuz ? `Yüzde, düşüşten önceki en yüksek hesaba göre. Hesap ${D.donem === 'hepsi' ? '' : donemAd() + ' başında '}${bas} ile (gereken para) başlıyor. ${kon} kaldığı için hesap büyüdükçe yüzde küçülür.` : 'Dolar olarak. Hesap büyüdükçe aynı dolarlık düşüş yüzdede küçülür.';
  $('eA').innerHTML = S.map(q => `<span><i style="--c:var(${q.c})"></i>${esc(q.ad)}${tek ? ` ${renk(q.v[q.b])}` : ''}</span>`).join(''); $('eB').textContent = D.donem === 'hepsi' ? 'Birikmiş kâr' : `Birikmiş kâr, ${donemAd()}`;
  $('mod').hidden = X.u.length < 2; $('mod').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.m === D.mod));
  const svg = $('egri').firstChild, gz = () => { $('ip').style.opacity = 0; $('im')?.setAttribute('visibility', 'hidden'); }, gG = new Map(); T.filter(t => TEK(t) && ic(t.g)).forEach(z => { if (!gG.has(z.g)) gG.set(z.g, []); gG.get(z.g).push(z); });
  svg.onpointermove = svg.onpointerdown = e => {
    const R = svg.getBoundingClientRect(), px = (e.clientX - R.left) * w / R.width, i = Math.max(0, Math.min(n - 1, Math.round((px - sol) / (w - sol - sag - etW) * (n - 1)))), g = tumG[i], I = gG.get(g) || [], dv = I.reduce((a, z) => a + deg(z), 0);
    $('im').setAttribute('visibility', 'visible'); $('iL').setAttribute('x1', x(i)); $('iL').setAttribute('x2', x(i)); S.forEach((q, j) => { const v = i >= q.a && i <= q.b, c = $('iC' + j); c.setAttribute('visibility', v ? 'visible' : 'hidden'); if (v) { c.setAttribute('cx', x(i)); c.setAttribute('cy', Y(q.v[i])); } });
    const ip = $('ip'); ip.innerHTML = `<b>${trh(g)}</b><br>Toplam ${dol(t[i])}<br>${dT[i] < -.5 ? `${yil ? 'Yılın zirvesinden' : 'Zirveden'} ${yz(dY[i])} (${dol(dT[i])})` : yil ? 'Yılın zirvesinde' : 'Zirvede'}<br>${I.length ? `O gün ${dol(dv)}<br>` + I.slice(0, 5).map(z => `${z.sym} ${z.y > 0 ? 'Call' : 'Put'} ${dol(deg(z))}`).join('<br>') + (I.length > 5 ? `<br>+${I.length - 5} işlem` : '') : 'O gün işlem yok'}`;
    ip.style.opacity = 1; const q = ip.getBoundingClientRect(); ip.style.left = Math.max(8, Math.min(innerWidth - q.width - 8, e.clientX + (e.clientX > innerWidth / 2 ? -q.width - 14 : 14))) + 'px'; ip.style.top = Math.max(8, e.clientY - q.height - 14) + 'px';
  };
  svg.onpointerleave = svg.onpointercancel = gz; onscroll = gz;
}
function ayCiz() {
  const M = {}; T.filter(TEK).forEach(t => { const k = t.g.slice(0, 7); M[k] = (M[k] || 0) + deg(t); }); const yl = [...new Set([...L.gun.map(g => g.slice(0, 4)), ...Object.keys(M).map(k => k.slice(0, 4))])].sort(), mk = Math.max(1, ...Object.values(M).map(Math.abs));
  let h = '<div class="k"></div>' + AY.map(a => `<div class="k">${a}</div>`).join('') + '<div class="k t">Toplam</div>';
  yl.forEach(y => { let top = 0; h += `<div class="y">${y}</div>`; for (let m = 1; m <= 12; m++) { const k = `${y}-${String(m).padStart(2, '0')}`, v = M[k]; if (v != null) top += v; h += v == null ? `<button disabled aria-label="${AYU[m - 1]} ${y}, işlem yok">·</button>` : `<button data-a="${k}" aria-pressed="${D.donem === k}" aria-label="${AYU[m - 1]} ${y}, ${dol(v)}" style="background:color-mix(in srgb,var(${v >= 0 ? '--up' : '--dn'}) ${Math.round(12 + 38 * Math.sqrt(Math.abs(v) / mk))}%,var(--bg))">${v < 0 ? '−' : ''}${say(v)}</button>`; } h += `<div class="t ${rk(top)}">${dol(top)}</div>`; });
  $('aylar').innerHTML = h; $('ayN').textContent = '2024 şubattan başlıyor. Aralık 2026’da ' + (+X.cb.slice(8) - 1) + ' Aralık’a kadar geçmiş test, sonrası canlı.';
}
function gunCiz() {
  const G = [...gunluk(T.filter(t => TEK(t) && ic(t.g)))].sort((a, b) => b[1] - a[1]), sat = ([g, v]) => { const I = T.filter(t => t.g === g && TEK(t)).sort((a, b) => Math.abs(deg(b)) - Math.abs(deg(a))), y = {}; I.forEach(t => { const k = `${t.sym} ${t.y > 0 ? 'Call' : 'Put'}`; y[k] = (y[k] || 0) + deg(t); }); return `<tr><td class="l">${trh(g)}</td><td class="l g mut">${Object.entries(y).slice(0, 4).map(([k, q]) => `${k}${NB}${dol(q)}`).join(', ')}</td><td><b class="${rk(v)}">${dol(v)}</b></td></tr>`; };
  const iyi = G.filter(q => q[1] > 0).slice(0, 5), kt = G.filter(q => q[1] < 0).slice(-5).reverse(); $('iyi').innerHTML = iyi.map(sat).join('') || '<tr><td class="l bos">Kârlı gün yok</td></tr>'; $('kotu').innerHTML = kt.map(sat).join('') || '<tr><td class="l bos">Zararlı gün yok</td></tr>';
}
function uyeCiz() {
  if (X.kombi) {
    $('uB').textContent = 'İçindeki stratejiler';
    $('uT').innerHTML = `<div class="kay"><table><thead><tr><th class="l">Strateji</th><th>Geçmiş</th><th class="gz">En büyük düşüş</th><th>Kârlı işlem</th><th>Canlı</th></tr></thead><tbody>${X.u.map((i, j) => { const s = L.strateji[i], b = istat(T.filter(t => t.u === j && BTm(t) && ic(t.g))), c = T.filter(t => t.u === j && CNm(t) && ic(t.g)); return `<tr><td class="l g"><a href="#${s.kod}"><b>${esc(s.kisa)}</b></a>${uyr(i)} <span class="mut">${taraf[s.t]}</span><small>${esc(s.isim)}, ${esc(s.ad)}</small></td><td>${b.n ? renk(b.kar) : '—'}</td><td class="gz">${b.n ? dol(b.dd) : '—'}</td><td>${b.n ? `%${Math.round(100 * b.w / b.n)}<small>${b.n} işlem</small>` : '—'}</td><td>${c.length ? renk(c.reduce((a, t) => a + deg(t), 0)) : '<span class="mut">işlem yok</span>'}</td></tr>`; }).join('')}</tbody></table></div>`;
  } else {
    const K = L.kombi.filter(k => k.u.includes(X.u[0])).sort((a, b) => b.o.kar - a.o.kar); $('uB').textContent = K.length ? `Bu strateji ${K.length} kombinasyonda var` : 'Bu strateji hiçbir kombinasyonda yok';
    $('uT').innerHTML = K.length ? `<div class="cips">${K.slice(0, 24).map(k => `<a href="#${k.kod}">${esc(k.ad)}</a>`).join('')}</div>${K.length > 24 ? `<p class="acikla">Geçmişte en çok kazandıran 24 tanesi. Kalan ${K.length - 24} tanesi üstteki seçicide.</p>` : ''}` : '';
  }
}
const listem = () => { const A = T.filter(t => ic(t.g) && (t.c || t.g < X.cb) && (D.u === '' || t.u === +D.u)), f = { yeni: (a, b) => a.g < b.g ? 1 : a.g > b.g ? -1 : b.a - a.a, eski: (a, b) => a.g < b.g ? -1 : a.g > b.g ? 1 : a.a - b.a, iyi: (a, b) => deg(b) - deg(a), kotu: (a, b) => deg(a) - deg(b) }[D.s]; return A.sort(f); };
function islCiz() {
  const A = listem(), S = X.u.map(i => L.strateji[i]); $('iB').textContent = `${A.length.toLocaleString('tr-TR')} işlem${D.donem === 'hepsi' ? '' : ', ' + donemAd()}`; $('iU').hidden = !X.kombi;
  $('iT').innerHTML = `<thead><tr><th class="l">Kontrat</th>${X.kombi ? '<th class="l gz">Strateji</th>' : ''}<th class="gz">Giriş–çıkış (TR)</th><th class="gz">Hisse</th><th>Prim</th><th class="gz">Getiri</th><th>Sonuç</th></tr></thead><tbody>${A.slice(0, D.n).map(t => { const st = `${trs(t.g, t.a)}–${t.ac ? 'açık' : trs(t.g, t.b)}`, gt = yz(t.r); return `<tr class="dti" data-dt="${S[t.u].kod}" data-is="${t.g}|${t.a}"><td class="l g"><b>${t.sym} ${t.y > 0 ? 'Call' : 'Put'} ${String(t.k).replace('.', ',')}</b>${t.c ? '<span class="ett">canlı</span>' : ''}<small>${trh(t.g)}<span class="mb">${X.kombi ? esc(S[t.u].kisa) + ', ' : ''}<span style="white-space:nowrap">${st}</span></span></small></td>${X.kombi ? `<td class="l gz">${esc(S[t.u].kisa)}</td>` : ''}<td class="gz">${st}</td><td class="gz">${t.h0 ? `${prim(t.h0)} → ${prim(t.h1)}` : '—'}</td><td>${prim(t.p0)} → ${prim(t.p1)}</td><td class="gz ${t.r > 0 ? 'up' : 'dn'}">${gt}</td><td><b class="${rk(deg(t))}">${dol(deg(t))}</b><small class="mb">${gt}</small></td></tr>`; }).join('')}</tbody>`;
  $('daha').hidden = A.length <= D.n;
}
// kari tek isleme yaslananlar: en buyuk islemin toplam kara orani (veri/tek.json)
let TK = {}; const uyr = i => (TK || {})[L.strateji[i].kod] >= 50 ? ' ⚠️' : '';
function nasilCiz() {
  const S = [...new Map(X.u.map((i, j) => [L.strateji[i].sym, { s: L.strateji[i], k: X.k[j] }])).values()], ek = S.filter(q => q.s.eksikGun), bol = S.filter(q => q.s.bol.length), ayi = X.u.map(i => L.strateji[i]).find(s => s.ayiGun), li = a => `<li>${a}</li>`;
  $('nasil').innerHTML = li(`Geçmiş test ${trh(L.test.bas)} – ${trh(L.test.bit)} arasındaki ${L.test.gun} işlem günü. Opsiyonların o günkü gerçek fiyatları kullanıldı. ±0,02 $ kayma ve 0,05 $ komisyon düşüldü.`)
    + li(`“1 kontrat ile” ölçüsünde her işlemin yüzde getirisi bugünkü kontrat fiyatına çevrildi: ${S.map(q => `${q.s.sym} ${q.k} $`).join(', ')}. Paneldeki BT rakamlarıyla aynı hesap. Canlı işlemler gerçek 1 kontrattır.`)
    + (X.u.some(uyr) ? li(`⚠️ Kârının yarısı ya da fazlası tek bir işlemden geliyor: ${X.u.filter(uyr).map(i => `${L.strateji[i].kisa}, tek işlemin payı %${TK[L.strateji[i].kod]}`).join('. ')} (işleme 100 $ ölçüsünde).`) : '')
    + li('Zirveden düşüş yüzdesi = düşüş ÷ (başlangıç parası + o ana kadarki en yüksek kâr). Başlangıç parası paneldeki gereken para: kontratların primi + en büyük düşüşün 1,5 katı. Yıllıkta hesap her ocakta bu parayla baştan başlar.')
    + (X.t === '2' ? li('2’li tablosunda düşüş ve aylar haftalık hesaplanmıştı, burada günlük ve takvim ayı. Kâr aynı, düşüş biraz daha derin görünebilir.') : '')
    + (!X.kombi && L.strateji[X.u[0]].bt != null && Math.abs(L.strateji[X.u[0]].bt - L.strateji[X.u[0]].y) > 3 ? li(`Bull / Bear tablosunda BT kâr ${dol(L.strateji[X.u[0]].bt)}, burada ${dol(L.strateji[X.u[0]].y)} (işleme 100 $). Fark VWAP’ın iki hesapta çok az farklı çıkmasından.`) : '')
    + li('“Her işleme 100 $” ölçüsünde her işleme 100 $ prim konmuş sayılır. Bull / Bear tablosu bu ölçüyü kullanır.')
    + (ayi ? li(`Bear stratejileri sadece hissenin ayı günlerinde işlem açar. ${ayi.sym} için bu dönemde ${ayi.ayiGun} ayı günü vardı.`) : '')
    + (ek.length ? li(`Opsiyon fiyatı eksik günler sayılmadı: ${ek.map(q => `${q.s.sym} ${q.s.eksikGun} gün`).join(', ')}.`) : '')
    + (X.u.some(i => L.strateji[i].ucuz) ? li(`Giriş primi 0,05 $’ın altında olan işlemler sayılmadı: ${X.u.filter(i => L.strateji[i].ucuz).map(i => `${L.strateji[i].kisa} ${L.strateji[i].ucuz} işlem`).join(', ')}.`) : '')
    + (bol.length ? li(`Hisse bölünmesi: ${bol.map(q => q.s.bol.map(([g, r]) => `${q.s.sym} ${trh(g)} (1’e ${r})`).join(', ')).join(', ')}. Önceki işlemlerde o günkü fiyatlar yazıyor.`) : '');
}
function hepsiCiz() {
  const yl = [...new Set(L.gun.map(g => g.slice(0, 4)).concat(T.map(t => t.g.slice(0, 4))))].sort(), ozel = D.donem.length === 7;
  $('donem').innerHTML = [['hepsi', 'Hepsi'], ...yl.map(y => [y, y]), ['canli', 'Canlı']].map(([k, a]) => `<button data-d="${k}" aria-pressed="${D.donem === k}">${a}</button>`).join(''); $('ozelAy').hidden = !ozel; $('ozelAy').textContent = ozel ? donemAd() + ' ✕' : '';
  ozetCiz(); egriCiz(); ayCiz(); gunCiz(); uyeCiz(); islCiz(); nasilCiz();
}

// ---------- secim
function listeCiz() {
  const q = $('ara').value.trim().toLocaleLowerCase('tr').replace('#', ''), V = [...HEP.values()].filter(x => q ? (/^\d+$/.test(q) ? x.no.includes(+q) : x.metin.includes(q)) : x.t === D.tur), s = $('sira').value;
  if (s !== 'no') V.sort((a, b) => s === 'kar' ? b.o.kar - a.o.kar : s === 'oran' ? b.o.kar / -(b.o.dd || -1) - a.o.kar / -(a.o.dd || -1) : (b.canli ?? -1e9) - (a.canli ?? -1e9));
  $('lis').innerHTML = V.map(x => `<li><a href="#${x.kod}" ${X && X.kod === x.kod ? 'aria-current="true"' : ''}><b>${esc(x.ad)}</b><span>${esc(x.acik)}</span><em>${renk(x.o.kar)}</em><em>${x.canli == null ? '<span class="mut">—</span>' : renk(x.canli)}</em></a></li>`).join('') || '<li class="bos" style="padding-left:10px">Bu aramaya uyan strateji yok.</li>';
  $('tur').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === D.tur && !q));
}
const secAc = a => { $('secici').hidden = !a; $('degis').setAttribute('aria-expanded', a); $('degis').textContent = a ? 'Listeyi kapat' : 'Başka strateji seç'; if (a) { listeCiz(); $('lis').querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' }); } };
const komsu = y => { const V = [...HEP.values()].filter(x => x.t === X.t), i = V.findIndex(x => x.kod === X.kod) + y; return V[i]; };
async function ac(kod) {
  const x = HEP.get(kod) || HEP.get((L.strateji.find(s => s.no.some(n => 's-' + n === kod)) || {}).kod); if (!x) { X = null; $('govde').hidden = true; $('ad').textContent = 'Geçmiş'; $('uye').textContent = 'Bir kombinasyon ya da strateji seç. 2,8 yıllık geçmişi ve canlı sonucu burada açılır.'; $('once').hidden = $('sonra').hidden = true; document.title = 'Samurai: geçmiş'; secAc(true); return; }
  X = x; $('konum').href = '../konum/#' + x.kod; D.tur = x.t; D.donem = 'hepsi'; D.u = ''; D.n = 60; D.s = 'yeni'; $('iS').value = 'yeni'; $('ad').textContent = x.ad; $('uye').textContent = x.acik; document.title = `${x.ad} geçmişi`; $('once').hidden = $('sonra').hidden = false; $('once').disabled = !komsu(-1); $('sonra').disabled = !komsu(1);
  secAc(false); T = await yukle(x); if (X !== x) return;
  if (!x.u.every(i => DOS[L.strateji[i].kod])) { $('govde').hidden = true; $('uye').textContent = 'Bu stratejinin geçmişi yüklenemedi. Sayfayı yenile.'; return; }
  $('iU').innerHTML = `<option value="">Bütün stratejiler</option>` + x.u.map((i, j) => `<option value="${j}">${esc(L.strateji[i].kisa)}</option>`).join(''); $('govde').hidden = false; hepsiCiz(); scrollTo(0, 0);
}
function csv() {
  const c = v => v == null ? '' : typeof v === 'number' ? String(+v.toFixed(3)).replace('.', ',') : `"${v}"`, S = X.u.map(i => L.strateji[i]);
  const R = [['Tarih', 'Kaynak', 'Strateji', 'Hisse', 'Yön', 'Kullanım fiyatı', 'Giriş (TR)', 'Çıkış (TR)', 'Hisse giriş', 'Hisse çıkış', 'Prim giriş', 'Prim çıkış', 'Getiri %', D.olcu === 'k' ? 'Sonuç $ (1 kontrat)' : 'Sonuç $ (işleme 100 $)'], ...listem().map(t => [t.g, t.c ? 'Canlı' : 'Geçmiş test', `${S[t.u].isim} ${S[t.u].kisa}`, t.sym, t.y > 0 ? 'Call' : 'Put', t.k, trs(t.g, t.a), t.ac ? 'açık' : trs(t.g, t.b), t.h0, t.h1, t.p0, t.p1, t.r, deg(t)])].map(r => r.map(c).join(';')).join('\r\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + R], { type: 'text/csv;charset=utf-8' })); a.download = `gecmis_${X.kod}_${D.donem}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
(async () => {
  [L, P, TK] = await Promise.all([al('veri/liste.json'), al('../veri/pozisyonlar.json?' + Math.floor(Date.now() / 3e5)), al('../veri/tek.json')]); if (!L) { $('uye').textContent = 'Veri yüklenemedi. Sayfayı yenile.'; return; }
  canliHazirla(); HEP = new Map(); const pg = P && P.guncel.slice(0, 10), pm = P && dk(P.guncel.slice(11)) - 1; $('taze').textContent = P ? `Canlı bölüm ${trh(trgun(pg, pm), 0)} ${trs(pg, pm)} itibarıyla` : 'Canlı sonuçlar yüklenemedi';
  L.kombi.forEach(k => HEP.set(k.kod, { kod: k.kod, kombi: 1, gerek: k.gerek, ad: k.ad, t: k.kod[0], no: [+k.kod.split('-')[1]], u: k.u, k: k.k, o: k.o, acik: k.u.map(i => L.strateji[i].kisa + uyr(i)).join(' · '), canli: cTop(k.u), cb: L.canli }));
  L.strateji.forEach((s, i) => HEP.set(s.kod, { kod: s.kod, ad: s.isim, t: s.t, no: s.no.length ? s.no : [+s.kod.split('-')[1]], u: [i], k: [s.k], o: s.o, kisa: s.kisa, acik: `${s.t === 'yildiz' ? '' : taraf[s.t] + ' · '}${s.sym} · ${s.ad} · ${s.f === 'Yok' ? 'filtresiz' : s.f}${uyr(i)}`, canli: cTop([i]), cb: cbas(i) }));
  HEP.forEach(x => x.metin = (x.ad + ' ' + (x.kisa || '') + ' ' + x.acik).toLocaleLowerCase('tr'));
  $('tur').innerHTML = [['2', "2'li"], ['3', "3'lü"], ['4', "4'lü"], ['5', "5'li"], ['bull', 'Bull'], ['bear', 'Bear'], ['yildiz', 'Yıldız']].map(([t, a]) => `<button data-t="${t}">${a}</button>`).join('');
  $('olcu').value = D.olcu; $('olcu').onchange = () => { D.olcu = $('olcu').value; sakla('olcu', D.olcu); hepsiCiz(); };
  $('tur').onclick = e => { const b = e.target.closest('button'); if (b) { D.tur = b.dataset.t; $('ara').value = ''; listeCiz(); $('lis').scrollTop = 0; } }; $('ara').oninput = $('sira').onchange = listeCiz;
  $('degis').onclick = () => secAc($('secici').hidden); $('lis').onclick = e => { const a = e.target.closest('a'); if (!a || e.ctrlKey || e.metaKey) return; e.preventDefault(); if (a.hash === location.hash) secAc(false); else location.replace(a.hash); };
  let ic_ = 0; $('govde').addEventListener('click', e => { if (e.target.closest('a[href^="#"]')) ic_++; }); $('geri').onclick = e => { if (!ic_ && document.referrer && new URL(document.referrer).pathname === new URL('../', location.href).pathname && history.length > 1) { e.preventDefault(); history.back(); } };
  const git = k => location.replace('#' + k); $('once').onclick = () => { const k = komsu(-1); if (k) git(k.kod); }; $('sonra').onclick = () => { const k = komsu(1); if (k) git(k.kod); };
  $('donem').onclick = e => { const b = e.target.closest('button'); if (b) { D.donem = b.dataset.d; D.n = 60; hepsiCiz(); } }; $('ozelAy').onclick = () => { D.donem = 'hepsi'; D.n = 60; hepsiCiz(); };
  $('aylar').onclick = e => { const b = e.target.closest('button[data-a]'); if (b) { D.donem = D.donem === b.dataset.a ? 'hepsi' : b.dataset.a; D.n = 60; hepsiCiz(); $('donem').scrollIntoView({ block: 'nearest' }); scrollTo({ top: $('govde').offsetTop, behavior: 'smooth' }); } };
  $('egri').addEventListener('click', e => { const b = e.target.closest('#dus button'); if (b) { D.dus = b.dataset.b; sakla('dus', D.dus); egriCiz(); $('dus').querySelector('[aria-pressed=true]').focus({ preventScroll: true }); } });
  $('mod').onclick = e => { const b = e.target.closest('button'); if (b) { D.mod = b.dataset.m; egriCiz(); } }; $('iU').onchange = () => { D.u = $('iU').value; D.n = 60; islCiz(); }; $('iS').onchange = () => { D.s = $('iS').value; D.n = 60; islCiz(); };
  $('daha').onclick = () => { D.n += 120; islCiz(); }; $('csv').onclick = csv; let gw = innerWidth; addEventListener('resize', () => { if (innerWidth !== gw && X) { gw = innerWidth; egriCiz(); } });
  document.fonts?.ready.then(() => { if (X && !$('govde').hidden) egriCiz(); }); addEventListener('hashchange', () => ac(location.hash.slice(1))); ac(location.hash.slice(1));
})();
