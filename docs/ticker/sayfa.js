"use strict";
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const NB = '\u00a0', AY = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'], KUR = 51.2, DEPO = 'haktanmadenn-cyber/daytrading';
const say = v => Math.abs(Math.round(v)).toLocaleString('tr-TR'), dol = v => v == null ? '—' : `${Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? '−' : ''}${say(v)}${NB}$`, renk = v => v == null ? '<span class="mut">—</span>' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : 'mut'}">${dol(v)}</span>`;
const ond = (v, n = 1) => v.toLocaleString('tr-TR', { maximumFractionDigits: n }), trh = (g, y = 1) => `${+g.slice(8, 10)}${NB}${AY[+g.slice(5, 7) - 1]}${y ? NB + g.slice(0, 4) : ''}`;
const oku = (k, y) => { try { return JSON.parse(localStorage.getItem('ticker-' + k)) ?? y; } catch { return y; } }, sakla = (k, v) => { try { localStorage.setItem('ticker-' + k, JSON.stringify(v)); } catch { } };
const al = u => fetch(u, { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).catch(() => null);
const KAT = [['kar', '💰 En kârlı', 'Toplamda en çok kazandıran'], ['istikrar', '📈 En istikrarlı', 'Kâr çizgisi en düz yükselen'], ['basari', '🎯 En başarılı', 'Kazandığı günlerin oranı en yüksek'], ['denge', '⚖️ Dengeli', 'Kâr, istikrar ve kazanma birlikte en iyi'], ['guven', '🛡️ En güvenli', 'Düşüşüne göre en çok kazandıran'], ['saglam', '🧱 Şansa en az bağlı', 'En iyi 5 günü silinince en çok kalan'], ['kucuk', '🪙 Küçük sermaye', 'Gereken paraya göre en çok kazandıran'], ['yildiz', '⭐ Yıldız', '3, 5 ve 10 günlük dönemlerin çoğunu kârda kapatan']];
const PAR = { G: '14:00 sınırı', D: 'Dar bölge', Y: 'Yapışık bölge', U: 'Yön uyumu', A: '0,5 ATR uzak', V: 'Dünün VWAP’ı', H: 'HY' }, YAC = { Tek: '1 RSI, 1 seviye', Y1: '3 RSI, 1 seviye', Y2: '1 RSI, 3 seviye', Y3: '3 RSI, 3 seviye' };
const SK = ['2025-06-30', '2025-12-31', '2026-06-30'];
let L = [], S = null, W = [], X = null, T = 'bull', acik = null, sec = null, sIx = -1, ONR = [], bek = oku('bekleyen', null);

// ---------- strateji yazimi
const mum = m => m === 390 ? 'Günlük' : m + ' dk', fil = f => f ? [...f].map(x => PAR[x]).join(' + ') : 'Filtresiz', kisa = u => `${u.y} · RSI ${u.rsi.join(', ')} · giriş ${ond(u.gir)} · çıkış ${ond(u.cik)} · ${mum(u.mum)}`;
const unsur = (u, t) => `<ul class="un"><li><span>Yöntem</span>${u.y}: ${YAC[u.y]}</li><li><span>RSI</span>${u.rsi.join(', ')}</li><li><span>Giriş çizgisi</span>${ond(u.gir)}</li><li><span>Çıkış çizgisi</span>${ond(u.cik)}</li><li><span>Mum</span>${mum(u.mum)}</li>${(u.f ? [...u.f].map(x => PAR[x]) : ['Filtresiz']).map(x => `<li class="f"><span>Filtre</span>${x}</li>`).join('')}<li><span>Gün</span>${t ? 'Ayı günleri' : 'Her gün'}</li></ul>`;
const gerek = s => s.kontrat + 1.5 * s.usd_dd, nokta = L => L.length ? `<span class="nk" role="img" aria-label="${L.length} sınavın ${L.filter(v => v > 0).length}’inde kârda">${L.map(v => `<i class="${v > 0 ? '' : 'k'}"></i>`).join('')}</span>` : '<span class="mut">—</span>';
const snv = (k, t) => X.sinav.map(z => z[t][k]).filter(Boolean).map(v => v[1]);

function egri(s) {
  const G = X.hafta, E = s.eq, n = E.length, W_ = 560, H = 190, sol = 8, sag = 66, ust = 14, alt = 24, mx = Math.max(0, ...E), mn = Math.min(0, ...E), x = i => sol + (W_ - sol - sag) * i / Math.max(n - 1, 1), y = v => ust + (H - ust - alt) * (mx - v) / Math.max(mx - mn, 1);
  const yl = G.map((g, i) => [g, i]).filter(([g, i]) => i && g.slice(0, 4) !== G[i - 1].slice(0, 4)), d = E.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  return `<svg viewBox="0 0 ${W_} ${H}" data-e="${s.t ? 'r' : 'l'}${s.i}" role="img" aria-label="Birikmiş kâr çizgisi, sonuç ${dol(s.top)}">${yl.map(([g, i]) => `<line x1="${x(i)}" x2="${x(i)}" y1="${ust}" y2="${H - alt}" stroke="var(--line)" stroke-width="1.5"/><text x="${x(i) + 5}" y="${H - 6}">${g.slice(0, 4)}</text>`).join('')}<text x="${sol}" y="${H - 6}">${yl[0] && yl[0][1] < n * .12 ? '' : G[0].slice(0, 4)}</text><line x1="${sol}" x2="${W_ - sag}" y1="${y(0)}" y2="${y(0)}" stroke="var(--axis)"/><path d="${d}" fill="none" stroke="var(--c)" stroke-width="2.5" stroke-linejoin="round"/><circle cx="${x(n - 1)}" cy="${y(E[n - 1])}" r="4.5" fill="var(--c)"/><text x="${x(n - 1) + 9}" y="${y(E[n - 1]) + 5}" style="fill:var(--ink);font-weight:600">${dol(E[n - 1])}</text><line class="im" y1="${ust}" y2="${H - alt}" stroke="var(--ink)" opacity="0"/></svg>`;
}
const olcu = s => `<dl class="ol"><div><dt>2024–25</dt><dd>${renk(s.t25)}</dd></div><div><dt>2026</dt><dd>${renk(s.t26)}</dd></div><div><dt>Kazandığı gün</dt><dd>%${s.kaz}</dd></div><div><dt>En büyük düşüş</dt><dd>${dol(-s.dd)}</dd></div><div><dt>İşlem günü</dt><dd>${s.gun}</dd></div><div><dt>Zararlı ay</dt><dd>${s.zay}</dd></div><div><dt>1 kontrat, ortalama</dt><dd>${say(s.kontrat)} $</dd></div><div><dt>1 kontratla toplam</dt><dd>${renk(s.usd)}</dd></div><div><dt>Gereken para</dt><dd>${say(gerek(s))} $ <span class="mut" style="font-weight:400;font-size:14px">${say(gerek(s) * KUR / 1000)} bin TL</span></dd></div></dl>`;
function dikkat(s) { const a = []; if (s.top > 0 && s.ucuzkar > .5 * s.top) a.push(`Kârın %${Math.min(100, Math.round(100 * s.ucuzkar / s.top))}’i 100 $’dan ucuz kontratlardan gelmiş.`); if (s.ilk5 > s.top) a.push('En iyi 5 günü olmasa zararda.'); if (s.t26 <= 0) a.push('2026’da kazandırmamış.'); if (s.kap < 70) a.push(`Sinyallerin %${100 - s.kap}’inde opsiyon fiyatı yok.`); return a.length ? `<p class="acikla" style="margin-top:12px">Dikkat: ${a.join(' ')}</p>` : ''; }

function kartlar() {
  return ['bull', 'bear'].map(t => {
    const b = X.kategori[t].kar[0], ad = t === 'bull' ? '🟢 En iyi Bull' : '🔴 En iyi Bear', c = `style="--c:var(${t === 'bull' ? '--upf' : '--dnf'})"`; if (!b) return `<div class="kart" ${c}><h3>${ad}</h3><p class="bos">Yeterli işlem yapıp kârda kalan ayar çıkmadı.</p></div>`;
    const s = X.strateji[b], e = snv('kar', t); return `<div class="kart" ${c}><h3>${ad}</h3><p class="bu ${s.top > 0 ? 'up' : 'dn'}">${dol(s.top)}</p><p class="bus">${s.islem} işlem, her birine 100 $${e.length ? `. Sınav: ${e.length} dönemin ${e.filter(v => v > 0).length}’inde kârda` : ''}</p>${unsur(s.u, s.t)}${egri(s)}${olcu(s)}${dikkat(s)}</div>`;
  }).join('');
}
function detay(k) {
  const L_ = X.kategori[T][k], s = X.strateji[L_[sec && L_.includes(sec) ? L_.indexOf(sec) : 0]], z = X.sinav.map(q => [q.kesim, q[T][k], q[T]._]).filter(q => q[1]);
  return `<div class="iki" style="--c:var(${T === 'bull' ? '--upf' : '--dnf'})"><div><p><b>${kisa(s.u)}</b></p>${unsur(s.u, s.t)}${egri(s)}${olcu(s)}${dikkat(s)}</div><div><h3>Bu kategoride ilk ${L_.length}</h3><table><tbody>${L_.map((i, j) => { const q = X.strateji[i]; return `<tr><td class="l"><button class="ac" data-i="${i}" ${q === s ? 'aria-current="true" style="text-decoration:underline"' : ''}>${j + 1}. ${kisa(q.u)}</button><small>${fil(q.u.f)}</small></td><td>${renk(q.top)}</td></tr>`; }).join('')}</tbody></table>
  ${z.length ? `<h3 style="margin-top:22px">Sınav</h3><table><thead><tr><th class="l">Seçildiği tarih</th><th>Sonraki dönem</th><th>Rastgele ayar</th></tr></thead><tbody>${z.map(([g, v, r]) => `<tr><td class="l">${trh(g)}</td><td>${renk(v[1])}</td><td>${renk(r[0])}</td></tr>`).join('')}</tbody></table>` : ''}
  <h3 style="margin-top:22px">Son işlemleri</h3><table><tbody>${[...s.son].reverse().slice(0, 8).map(a => `<tr><td class="l">${trh(a[0])}</td><td class="l">${a[1] > 0 ? 'Call' : 'Put'} ${ond(a[2], 2)}</td><td class="gz">${a[3]}–${a[4]} NY</td><td>${ond(a[5], 2)} → ${ond(a[6], 2)}</td><td>${renk(a[7])}</td></tr>`).join('')}</tbody></table></div></div>`;
}
function kategoriler() {
  const K = X.kategori[T], sat = KAT.map(([k, ad, ac]) => {
    const i = (K[k] || [])[0]; if (!i) return ''; const s = X.strateji[i], a = acik === k; return `<tr class="sat" data-k="${k}"><td class="l"><button class="ac" aria-expanded="${a}">${ad}</button><small>${ac}</small></td><td class="l gz">${kisa(s.u)}<small>${fil(s.u.f)}</small></td><td><b>${renk(s.top)}</b><small class="mb">%${s.kaz} kazanma</small></td><td class="gz">${renk(s.t26)}</td><td class="gz">%${s.kaz}</td><td class="gz">${dol(-s.dd)}</td><td class="gz">${say(gerek(s))} $</td><td>${nokta(snv(k, T))}</td></tr>${a ? `<tr class="det"><td colspan="8">${detay(k)}</td></tr>` : ''}`;
  }).join('');
  $('kt').innerHTML = sat ? `<table><thead><tr><th class="l">Kategori</th><th class="l gz">Strateji</th><th>Kâr</th><th class="gz">2026</th><th class="gz">Kazandığı gün</th><th class="gz">En büyük düşüş</th><th class="gz">Gereken para</th><th>Sınav</th></tr></thead><tbody>${sat}</tbody></table>` : '<p class="bos">Bu tarafta yeterli işlem yapıp kârda kalan ayar çıkmadı.</p>';
  document.querySelectorAll('#taraf button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === T));
}
function ciz() {
  if (!X) { $('sonuc').innerHTML = ''; return; }
  if (X.hata) { $('sonuc').innerHTML = `<section><div class="w"><div class="kim"><h2>${X.sym}</h2><span>${esc(X.ad || '')}</span></div><p class="acikla">Bu değer test edilemedi: ${esc(X.hata)}.</p></div></section>`; return; }
  const b = X.birlikte;
  $('sonuc').innerHTML = `<section><div class="w"><div class="kim"><h2>${X.sym}</h2><span>${esc(X.ad || '')}</span></div><p class="bilgi"><span>Test <b>${trh(X.ilk)} – ${trh(X.son)}</b>, ${X.gun} gün</span><span>Ortalama kontrat <b>${say(X.kontrat)} $</b></span><span>Günlük hareket <b>%${ond(X.hareket)}</b></span><span>Tarandı <b>${trh(X.tarih)}</b></span></p>${X.uyari.length ? `<ul class="uy">${X.uyari.map(u => `<li>${esc(u[1])}</li>`).join('')}</ul>` : ''}<div class="iki">${kartlar()}</div>${b ? `<p class="acikla" style="margin-top:22px">İkisi birlikte oynasaydı: ${dol(b.top)}, en büyük düşüş ${dol(-b.dd)}, ${b.ay} ayın ${b.zay}’i zararda.</p>` : ''}</div></section>
  <section><div class="w"><div class="bas"><h2>Kategorilerin en iyileri</h2><div class="seg tam" id="taraf" role="group" aria-label="Taraf"><button data-t="bull">🟢 Bull</button><button data-t="bear">🔴 Bear</button></div></div><p class="acikla" id="ktA"></p><div class="kay" id="kt"></div></div></section>`;
  $('ktA').textContent = `Satıra dokun: grafik, alternatifler ve son işlemler açılır. ${X.sym} için işlem sayısı yeten ayarların bull tarafında %${X.genel.bull.karli}’i, bear tarafında %${X.genel.bear.karli}’i kârda.`; kategoriler();
}

// ---------- liste
function liste() {
  const q = $('sira').value, top = z => z ? z.top : -1e9, gec = z => (z?.sinav || []).filter(v => v > 0).length, V = [...L].sort((a, b) => q === 'ad' ? a.sym < b.sym ? -1 : 1 : q === 'sinav' ? gec(b.bull) + gec(b.bear) - gec(a.bull) - gec(a.bear) || top(b.bull) - top(a.bull) : top(b[q]) - top(a[q]));
  const hu = z => z ? `<b>${renk(z.top)}</b><small class="gz">${z.u.y} · RSI ${z.u.rsi.join(', ')} · ${mum(z.u.mum)}</small>` : '<span class="mut">—</span>';
  $('lis').innerHTML = V.length ? `<table><thead><tr><th class="l">Değer</th><th class="gz">Kontrat</th><th>En iyi Bull</th><th>Sınav</th><th>En iyi Bear</th><th>Sınav</th></tr></thead><tbody>${V.map(d => `<tr class="sat" data-s="${d.sym}"><td class="l"><button class="ac">${d.sym}</button><small>${esc((d.ad || '').slice(0, 34))}</small></td>${d.hata ? `<td colspan="5" class="l mut">${esc(d.hata)}</td>` : `<td class="gz">${say(d.kontrat)} $</td><td>${hu(d.bull)}</td><td>${nokta(d.bull?.sinav || [])}</td><td>${hu(d.bear)}</td><td>${nokta(d.bear?.sinav || [])}</td>`}</tr>`).join('')}</tbody></table>` : '<p class="bos">Henüz taranan değer yok.</p>';
  const B = L.flatMap(d => d.bull?.sinav || []), R = L.flatMap(d => d.bear?.sinav || []), o = A => `%${Math.round(100 * A.filter(v => v > 0).length / A.length)}`;
  $('lisA').textContent = B.length && R.length ? `${L.length} değerde “En kârlı” seçiminin sınav karnesi: bull ${o(B)}, bear ${o(R)} kârda kaldı. En iyi geçmiş, tek başına geleceği göstermiyor.` : '';
}

// ---------- arama
const sade = s => s.toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
function oner(q) {
  const k = sade(q.trim()), Q = q.trim().toLocaleUpperCase('en').replace(/İ/g, 'I'), out = [], gor = new Set(), ek = (sym, ad, not) => { if (!gor.has(sym) && out.length < 9) { gor.add(sym); out.push({ sym, ad, not }); } }; if (!k) return out;
  S.filter(a => a[0] === Q).forEach(a => ek(a[0], a[1], ''));
  W.filter(d => sade(d[1]).includes(k) || sade(d[2]).split(' ').some(x => x.startsWith(k)) || sade(d[2]).includes(k)).forEach(d => ek(d[3], d[1], d[4] === 1 ? 'karşılığı' : ''));
  if (Q.length > 1) S.filter(a => a[0].startsWith(Q)).slice(0, 5).forEach(a => ek(a[0], a[1], ''));
  if (k.length > 2) S.filter(a => sade(a[1]).split(' ').some(x => x.startsWith(k.split(' ')[0])) && sade(a[1]).includes(k)).sort((a, b) => a[1].length - b[1].length).slice(0, 9).forEach(a => ek(a[0], a[1], ''));
  return out;
}
async function oneri() {
  S ??= (await al('semboller.json')) || []; const q = $('ara').value; ONR = oner(q); sIx = -1; const o = $('oner'); o.hidden = !ONR.length; $('ara').setAttribute('aria-expanded', !o.hidden);
  o.innerHTML = ONR.map((x, i) => `<li role="option" id="o${i}" data-i="${i}" aria-selected="false"><b>${x.sym}</b><span>${esc(x.ad)}</span><em>${L.some(d => d.sym === x.sym) ? 'tarandı' : x.not}</em></li>`).join('');
}
function kapat() { $('oner').hidden = true; $('ara').setAttribute('aria-expanded', 'false'); $('ara').removeAttribute('aria-activedescendant'); }
async function sembol() { const Q = $('ara').value.trim().toLocaleUpperCase('en').replace(/İ/g, 'I'); S ??= (await al('semboller.json')) || []; return S.some(a => a[0] === Q) ? Q : (oner($('ara').value)[0] || {}).sym; }

// ---------- secim ve tarama istegi
const dolay = s => { const d = W.find(d => d[3] === s && d[4] === 1); return d ? `${d[1]} için ABD’deki karşılığı ${s} kullanılıyor. ` : ''; };
async function goster(s, kaydir) {
  kapat(); $('ara').value = s; acik = sec = null; if (location.hash.slice(1) !== s) history.replaceState(null, '', '#' + s); const v = L.some(d => d.sym === s) ? await al(`veri/${s}.json`) : null; X = v; ciz(); durum();
  if (kaydir && X) $('sonuc').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth', block: 'start' });
}
let istekAd = '';
function durum(ek) {
  const s = $('ara').value.trim().toUpperCase(), v = L.find(d => d.sym === s); let m = '';
  if (bek && Date.now() - bek.z < 5 * 36e5) m = ek || `${bek.sym} isteğini aldım. GitHub sayfasında yeşil Create düğmesine bastıysan tarama birkaç saniyede başlar, bitince sonuç burada açılır.`;
  else if (v) m = dolay(s); else if (S && s && S.some(a => a[0] === s)) m = `${dolay(s)}${s} henüz taranmadı. Tara’ya bas, açılan GitHub sayfasında yeşil Create düğmesine bas. Sonuç genelde 10–25 dakikada burada açılır.`;
  $('dur').textContent = m; $('tara').textContent = v ? 'Yeniden tara' : 'Tara';
}
async function iste() {
  const s = await sembol(); if (!s) { $('dur').textContent = 'Bu değerin ABD’de opsiyonu bulunamadı. Aşağıdaki dünya piyasalarından karşılığını seçebilirsin.'; return; }
  if ($('ara').value.trim().toUpperCase() !== s) { await goster(s, true); return; }
  const u = new URL(`https://github.com/${DEPO}/issues/new`); u.searchParams.set('title', `Samurai tara: ${s}`); u.searchParams.set('body', `Yeşil Create düğmesine bas, başka bir şey değiştirme.\n\n${s} için en iyi bull ve bear stratejisi aranacak. Bitince sonuç buraya ve sayfaya yazılır.`);
  bek = { sym: s, z: Date.now() }; sakla('bekleyen', bek); window.open(u, '_blank', 'noopener'); durum(); izle();
}
let zam = null;
async function izle() {
  clearTimeout(zam); if (!bek) return; if (Date.now() - bek.z > 5 * 36e5) { bek = null; sakla('bekleyen', null); durum(); return; }
  const l = await al('veri/liste.json'), d = l && l.find(q => q.sym === bek.sym), t = d && Date.parse(d.tarih.replace(' ', 'T') + ':00+03:00');
  if (t && t > bek.z) { L = l; const s = bek.sym; bek = null; sakla('bekleyen', null); liste(); await goster(s, true); return; }
  const r = await al(`https://api.github.com/repos/${DEPO}/actions/workflows/ticker.yml/runs?per_page=4`), c = r && r.workflow_runs && r.workflow_runs.filter(q => q.event === 'issues' && Date.parse(q.created_at) > bek.z - 6e4 && q.conclusion !== 'skipped'), q = c && c[0];
  durum(q && (q.status === 'in_progress' ? `${bek.sym} taranıyor, ${Math.max(1, Math.round((Date.now() - Date.parse(q.run_started_at)) / 6e4))} dakika oldu. Sayfayı kapatabilirsin.` : q.status === 'completed' ? `${bek.sym} taraması bitti, sonuç siteye birazdan düşer.` : `${bek.sym} sırada, önceki tarama bitince başlayacak.`)); zam = setTimeout(izle, 9e4);
}

// ---------- baslangic
(async () => {
  [L, W] = await Promise.all([al('veri/liste.json'), al('dunya.json')]); L ||= []; W ||= [];
  $('dunya').innerHTML = [...new Set(W.map(d => d[0]))].map(g => `<div class="grp"><h3>${g}</h3><div>${W.filter(d => d[0] === g).map(d => `<button data-s="${d[3]}">${esc(d[1])}<i>${d[3]}</i></button>`).join('')}</div></div>`).join('');
  liste(); const h = location.hash.slice(1).toUpperCase(); S = null; if (h) { S = await al('semboller.json'); await goster(h); } else if (L.length) { const e = L.filter(d => d.bull).sort((a, b) => b.bull.top - a.bull.top)[0]; if (e) { X = await al(`veri/${e.sym}.json`); ciz(); } }
  if (L.length) $('taze').textContent = `${L.length} değer tarandı`;
  $('ara').oninput = async () => { await oneri(); durum(); }; $('ara').onfocus = () => { if ($('ara').value) oneri(); };
  $('ara').onkeydown = e => { const n = ONR.length; if (e.key === 'Escape') kapat(); else if (e.key === 'Enter') { e.preventDefault(); if (sIx >= 0) goster(ONR[sIx].sym, true); else sembol().then(s => s && goster(s, true)); } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && n) { e.preventDefault(); sIx = (sIx + (e.key === 'ArrowDown' ? 1 : -1) + n) % n; document.querySelectorAll('#oner li').forEach((l, i) => l.setAttribute('aria-selected', i === sIx)); $('ara').setAttribute('aria-activedescendant', 'o' + sIx); } };
  $('oner').onmousedown = e => { e.preventDefault(); const l = e.target.closest('li'); if (l) goster(ONR[+l.dataset.i].sym, true); };
  document.addEventListener('click', e => { if (!e.target.closest('.kutu')) kapat(); });
  $('tara').onclick = iste; $('sira').onchange = liste;
  $('dunya').onclick = e => { const b = e.target.closest('button'); if (b) { al('semboller.json').then(s => { S ??= s || []; goster(b.dataset.s); scrollTo({ top: 0, behavior: 'smooth' }); }); } };
  $('lis').onclick = e => { const r = e.target.closest('tr.sat'); if (r) goster(r.dataset.s).then(() => scrollTo({ top: 0, behavior: 'smooth' })); };
  $('sonuc').onclick = e => { const t = e.target.closest('#taraf button'), i = e.target.closest('[data-i]'), r = e.target.closest('tr.sat'); if (t) { T = t.dataset.t; acik = sec = null; kategoriler(); } else if (i) { sec = i.dataset.i; kategoriler(); } else if (r) { acik = acik === r.dataset.k ? null : r.dataset.k; sec = null; kategoriler(); } };
  $('sonuc').onpointermove = e => { const g = e.target.closest('svg[data-e]'), ip = $('ip'); if (!g) { ip.style.opacity = 0; return; } const b = g.getBoundingClientRect(), s = X.strateji[g.dataset.e], n = s.eq.length, o = 560 / b.width, i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - b.left) * o - 8) / (560 - 74) * (n - 1)))), m = g.querySelector('.im'), px = 8 + 486 * i / (n - 1); m.setAttribute('x1', px); m.setAttribute('x2', px); m.setAttribute('opacity', .4); ip.innerHTML = `${trh(X.hafta[i])}<br><b>${dol(s.eq[i])}</b>`; ip.style.opacity = 1; ip.style.left = Math.min(innerWidth - ip.offsetWidth - 8, e.clientX + 14) + 'px'; ip.style.top = e.clientY - 54 + 'px'; };
  $('sonuc').onpointerleave = () => { $('ip').style.opacity = 0; document.querySelectorAll('.im').forEach(m => m.setAttribute('opacity', 0)); };
  addEventListener('hashchange', () => { const h = location.hash.slice(1).toUpperCase(); if (h && h !== $('ara').value) goster(h); }); durum(); izle();
})();
