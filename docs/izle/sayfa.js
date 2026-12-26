"use strict";
const $ = i => document.getElementById(i), NB = '\u00a0', esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const say = v => Math.round(v).toLocaleString('tr-TR'), ond = (v, n) => v.toLocaleString('tr-TR', { minimumFractionDigits: n, maximumFractionDigits: n }), dol = v => `${v > 0 ? '+' : v < 0 ? '−' : ''}${say(Math.abs(v))}${NB}$`, renk = v => `<span class="${v > .5 ? 'up' : v < -.5 ? 'dn' : 'mut'}">${dol(v)}</span>`;
const AYL = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'], trh = g => `${+g.slice(8, 10)} ${AYL[+g.slice(5, 7) - 1]}`, KUR = 51.2, tl = v => `${say(v * KUR / 1000)}${NB}bin${NB}TL`;
const EN = { kar: ['💰', 'En kârlı', 'toplam kâr', z => dol(z.kar)], istikrar: ['📈', 'En istikrarlı', 'kâr çizgisi en düz', z => ond(z.r2, 3)], zay: ['🎯', 'En az zararlı ay', 'zararla kapanan ay', z => `${z.zay} / ${U.ay} ay`], guven: ['🛡️', 'En güvenli', 'kâr ÷ en büyük düşüş', z => `${ond(z.kar / Math.max(z.dd, 100), 1)} kat`], denge: ['⚖️', 'Dengeli', 'kâr, düzlük, zararlı ay birlikte', z => dol(z.kar)] }, KE = Object.keys(EN);
const LI = { 2: '2’li', 3: '3’lü', 4: '4’lü', 5: '5’li' }, BU = { 100: '100 bin TL', 250: '250 bin TL', 0: 'Sınırsız' }, HV = { hepsi: 'Bütün değerler', saglam: 'Uzun geçmişli, sık işlem gören' };
const KAT = { kar: '💰 En kârlı', istikrar: '📈 En istikrarlı', basari: '🎯 En başarılı', denge: '⚖️ Dengeli', guven: '🛡️ En güvenli', saglam: '🧱 Şansa en az bağlı', kucuk: '🪙 Küçük sermaye', yildiz: '⭐ Yıldız' };
const PAR = { G: '14:00 sınırı', D: 'dar bölge', Y: 'yapışık bölge', U: 'yön uyumu', A: '0,5 ATR uzak', V: 'dünün VWAP’ı', H: 'HY' }, TEK = 50;      // kârının en az yarısı tek işlemden gelen strateji işaretlenir
const D = { v: 'k', k: '4', b: '100', e: 'kar', h: 'hepsi', s: 'gecmis', ben: false, n: 25, ac: null, kt: 'kar', hc: null }; let S, YN, ID, U, TP = { gun: [], s: {} }, BG = null, L = {}, SON = {};
try { Object.assign(D, JSON.parse(localStorage.getItem('izle') || '{}'), { ac: null, hc: null, n: 25 }); } catch { }
const sakla = () => { try { const { v, k, b, e, h, s, ben, kt } = D; localStorage.setItem('izle', JSON.stringify({ v, k, b, e, h, s, ben, kt })); } catch { } };
const al = async (u, yok) => { try { const r = await fetch(u, { cache: 'no-cache' }); if (!r.ok) throw 0; return await r.json(); } catch { return yok; } };

// ---------- canlı sonuçlar: biten günler (site) + bugün (ayrı dal)
const DAL = 'https://raw.githubusercontent.com/haktanmadenn-cyber/daytrading/izle-veri/bugun.json';
async function canli() { TP = await al('veri/toplam.json', TP); const b = await al(`${DAL}?t=${Math.floor(Date.now() / 60000)}`, null); BG = b && b.gun && !TP.gun.includes(b.gun) ? b : null; SON = {}; }
// strateji → { t: toplam $, n: kapanan işlem, b: bugün $, a: açık pozisyon, bn: bugünkü işlem }
function cn(i) {
  if (SON[i]) return SON[i]; const o = { t: 0, n: 0, b: null, a: 0 }; for (const [, v, n] of TP.s[i] || []) { o.t += v; o.n += n; }
  for (const q of (BG && BG.I[i]) || []) if (q[6] !== null) { o.b = (o.b || 0) + q[6]; o.t += q[6]; q[3] ? o.n++ : o.a++; } return SON[i] = o;
}
const top = I => I.reduce((o, i) => { const c = cn(i); o.t += c.t; o.n += c.n; o.a += c.a; if (c.b !== null) o.b = (o.b || 0) + c.b; return o; }, { t: 0, n: 0, a: 0, b: null });
const basladi = () => TP.gun.length || BG;
const cnY = c => !basladi() ? '<span class="mut">Pazartesi</span>' : c.n || c.a ? `<span class="cn">${renk(c.t)}</span><small style="display:block">${c.n} işlem${c.a ? `, ${c.a} açık` : ''}</small>` : '<span class="mut">işlem yok</span>';
function durum() {
  const g = TP.gun; $('dur').innerHTML = !basladi() ? '<span>İlk canlı sonuç 28 Aralık Pazartesi, 18:20 civarı gelir.</span>' : `${g.length ? `<span>${g.length} gün bitti, son gün ${trh([...g].sort().at(-1))}</span>` : ''}${BG ? `<span>Bugün ${trh(BG.gun)}, piyasa saati ${BG.veri_son} itibarıyla (16 dk gecikmeli)</span>` : ''}`;
}

// ---------- ortak parçalar
const uy = i => `<b class="uyr" title="Kârının %${S[i].tek}’i tek bir işlemden geliyor">⚠️</b>`, isaret = i => (S[i].tek >= TEK ? ` ${uy(i)}` : '') + (S[i].seyrek ? '<i class="w" title="Opsiyonu seyrek işlem görüyor">*</i>' : '');
const adlar = I => `<div class="un">${[...I].sort((a, b) => S[a].t - S[b].t).map(i => `<span class="${S[i].t ? 'r' : ''}">${esc(S[i].kisa)}${isaret(i)}</span>`).join('')}</div>`;
const ayar = u => `${u.y}, RSI ${u.rsi.join('/')}, giriş ${ond(u.gir, u.gir % 1 ? 1 : 0)}, çıkış ${ond(u.cik, u.cik % 1 ? 1 : 0)}, ${u.mum === 390 ? 'günlük' : u.mum + ' dk'}, ${u.f ? [...u.f].map(q => PAR[q]).join(' + ') : 'filtresiz'}`;
const seg = (ad, o, s, at) => `<div class="seg" role="group" aria-label="${ad}">${(Array.isArray(o) ? o : Object.entries(o)).map(([k, v]) => `<button data-${at}="${k}" aria-pressed="${k === s}">${v}</button>`).join('')}</div>`;
const nokta = v => v.length ? `<span class="nk" role="img" aria-label="${v.length} dönemin ${v.filter(q => q > 0).length} tanesinde kârda">${v.map(q => `<i class="${q > 0 ? '' : 'k'}"></i>`).join('')}</span>` : '<span class="mut">geçmişi kısa</span>';
const GUN = {}; const gunAl = async g => GUN[g] ??= await al(`veri/gun_${g}.json`, { I: {} });
async function islemler(I, kutu) {      // canlıda açılan işlemler, yeniden eskiye
  const G = [...new Set(I.flatMap(i => (TP.s[i] || []).map(q => TP.gun[q[0]])))].sort().reverse().slice(0, 20), P = []; await Promise.all(G.map(gunAl)); if (BG) for (const i of I) for (const q of BG.I[i] || []) P.push([BG.gun, i, q]);
  for (const g of G) for (const i of I) for (const q of GUN[g].I[i] || []) P.push([g, i, q]); if (!kutu.isConnected) return;
  P.sort((a, b) => b[0].localeCompare(a[0]) || b[2][2].localeCompare(a[2][2]));
  kutu.innerHTML = P.length ? `<ul class="isl">${P.slice(0, 60).map(([g, i, q]) => `<li><span class="mut">${trh(g)} ${q[2]}–${q[3] || 'açık'}</span><span>${esc(S[i].kisa)}</span><span>${q[0] > 0 ? 'Call' : 'Put'} ${q[1] === null ? '' : ond(q[1], q[1] % 1 ? 1 : 0)}</span><span class="mut">${q[4] === null ? 'opsiyon işlem görmedi' : `${ond(q[4], 2)} → ${q[5] === null ? '?' : ond(q[5], 2)}`}</span>${q[6] === null ? '' : `<b>${renk(q[6])}</b>`}</li>`).join('')}</ul>` : `<p class="acikla">${basladi() ? 'Henüz işlem açılmadı.' : 'Canlı işlemler burada listelenecek.'}</p>`;
}

// ---------- kombinasyonlar
const coz = (z, k) => { const m = z.slice(1, k + 1).map(i => ID[i]), [kar, k26, dd, r2, zay, kotu, ger, tek] = z.slice(k + 1); return { no: z[0], I: m, kar, k26, dd, r2, zay, kotu, ger, tek }; };
const listesi = (h, k, b, e, ben) => { const l = L[k][h][b][e]; if (!l.s.length) return []; const Q = l.s.map(z => coz(z, +k)); return ben && k !== '2' ? l.a.map(i => Q.find(q => q.no === i + 1)) : Q.filter(q => q.no <= l.t); };
async function kombi() {
  L[D.k] ??= await al(`veri/liste_${D.k}.json`, null); if (!L[D.k]) { $('ana').innerHTML = '<section><div class="w"><p class="bos">Liste yüklenemedi. Sayfayı yenile.</p></div></section>'; return; }
  const P = listesi(D.h, D.k, D.b, D.e, D.ben).map(q => ({ ...q, c: top(q.I) })); if (D.s === 'canli') P.sort((a, b) => b.c.t - a.c.t || a.no - b.no); const u = U.say[`${D.h}|${D.k}|${D.b}`], G = P.slice(0, D.n);
  const oz = KE.map(e => { const Q = listesi(D.h, D.k, D.b, e, false).map(q => top(q.I)), i = Q.filter(c => c.n + c.a); return `<tr data-e="${e}" class="${e === D.e ? 'on' : ''}"><td class="l"><button class="ac" aria-pressed="${e === D.e}">${EN[e][0]} ${EN[e][1]}</button><small style="display:block">${EN[e][2]}</small></td><td>${Q.length}</td><td>${i.length ? `${i.filter(c => c.t > 0).length} / ${i.length}` : '<span class="mut">—</span>'}</td><td>${i.length ? renk(i.reduce((s, c) => s + c.t, 0) / i.length) : '<span class="mut">—</span>'}</td><td>${Q[0] && i.length ? renk(Q[0].t) : '<span class="mut">—</span>'}</td></tr>`; }).join('');
  $('ana').innerHTML = `<div class="w ko"><div>${seg('Kaç strateji', LI, D.k, 'k')}${seg('Sermaye', ['100', '250', '0'].map(b => [b, BU[b]]), D.b, 'b')}</div><div>${seg('Havuz', HV, D.h, 'h')}</div></div>
  <section><div class="w"><h2>Hangi “en” canlıda tutuyor</h2><p class="acikla">Her “en”in ilk 100’ünden kaçı canlıda artıda. Satıra dokununca aşağıdaki liste değişir.</p><div class="kay oz5"><table><thead><tr><th class="l">Liste</th><th>Sayı</th><th>Artıda</th><th>Ortalama</th><th>1. sıradaki</th></tr></thead><tbody>${oz}</tbody></table></div></div></section>
  <section><div class="w"><h2>${EN[D.e][0]} ${EN[D.e][1]}, ${LI[D.k]}, ${D.b === '0' ? 'sermaye sınırı yok' : BU[D.b]}</h2><p class="acikla">${u && u[0] ? `${sayB(u[0])} uygun kombinasyon içinden ilk 100.` : ''} Geçmiş rakamlar ${trh(U.bas)} ${U.bas.slice(0, 4)} – ${trh(U.bit)} ${U.bit.slice(0, 4)}, canlı rakamlar gerçek 1’er kontrat. ⚠️ kârının en az yarısı tek işlemden gelen strateji, * opsiyonu seyrek değer.</p>
  <div class="bas">${seg('Sıralama', { gecmis: 'Geçmiş sırası', canli: 'Canlı sonuca göre' }, D.s, 's')}${D.k === '2' ? '' : `<label class="ben"><input type="checkbox" id="ben"${D.ben ? ' checked' : ''}>Benzerleri gizle</label>`}</div>
  <div class="kay"><table id="kt"><thead><tr><th class="no"></th><th class="l">Kombinasyon</th><th>Canlı</th><th class="gz">Bugün</th><th>${EN[D.e][1].replace('En ', '').replace(/^./, c => c.toLocaleUpperCase('tr'))}</th>${D.e === 'kar' || D.e === 'denge' ? '' : '<th class="gz">Geçmiş kâr</th>'}<th class="gz">En büyük düşüş</th><th class="gz">Zararlı ay</th><th class="gz">Gereken</th></tr></thead><tbody>${G.map(q => `<tr class="sat${D.ac === q.no ? ' sec' : ''}" data-no="${q.no}"><td class="no">${q.no}</td><td class="kz"><button class="ac" style="font-weight:400" aria-expanded="${D.ac === q.no}">${adlar(q.I)}</button></td><td>${cnY(q.c)}</td><td class="gz">${q.c.b === null ? '<span class="mut">—</span>' : renk(q.c.b)}</td><td class="nw">${EN[D.e][3](q)}<small class="mb">${tl(q.ger)}</small></td>${D.e === 'kar' || D.e === 'denge' ? '' : `<td class="gz nw">${dol(q.kar)}</td>`}<td class="gz nw">${dol(-q.dd)}</td><td class="gz nw">${q.zay} / ${U.ay}</td><td class="gz nw">${tl(q.ger)}</td></tr>${D.ac === q.no ? `<tr class="det"><td colspan="9">${detay(q)}</td></tr>` : ''}`).join('') || '<tr><td colspan="9" class="bos l">Bu sermayeye sığan yok.</td></tr>'}</tbody></table></div>
  <div class="bas">${P.length > D.n ? `<button class="dg_" data-n="${P.length}">Hepsini göster (${P.length})</button>` : ''}</div></div></section>
  <section><div class="w"><details><summary>Nasıl hesaplandı</summary><ul><li><b>Havuz:</b> paneldeki stratejiler ve tarama sayfasındaki bütün değerlerin kategori birincileri, ${U.havuz.hepsi} strateji. “${HV.saglam}” seçeneğinde ${U.havuz.saglam} strateji var: en az 30 aylık geçmişi olan ve opsiyonu sık işlem gören değerler.</li><li><b>Neden iki havuz:</b> SNDK, SPCX gibi yeni hisselerin zararlı ayı ve düşüşü az görünür, çünkü geçmişleri kısa. “En az zararlı ay” ve “En güvenli” listelerinde öne geçerler.</li><li><b>Kural eskisiyle aynı:</b> en az 1 bull ve 1 bear, aynı hisseden en çok 2, aynı ayda hepsi birden zarar etmiyor (2’lide en çok 2 ay).</li><li><b>Gereken para:</b> kontratların toplamı artı en büyük düşüşün 1,5 katı.</li><li><b>Deneme sayısı:</b> 2’li, 3’lü ve 4’lüde bütün kombinasyonlar tek tek denendi. 5’lide sayı 1 trilyonu geçtiği için güçlü stratejilerin hepsi birbiriyle denendi, sonra listedeki her strateji bütün havuzla tek tek değiştirildi.</li><li><b>Liste donduruldu:</b> haftalık tarama yenilense de bu sıra değişmez. Yoksa canlı test anlamsız olurdu.</li></ul></details></div></section>`;
  const k = $('isl'); if (k) islemler(P.find(q => q.no === D.ac).I, k);
}
const sayB = v => v >= 1e9 ? `${ond(v / 1e9, 1)} milyar` : v >= 1e6 ? `${ond(v / 1e6, 1)} milyon` : say(v);
const detay = q => `<table style="max-width:760px"><thead><tr><th class="l">Strateji</th><th>Canlı</th><th>Geçmiş kâr</th><th class="gz">1 kontrat</th></tr></thead><tbody>${[...q.I].sort((a, b) => S[a].t - S[b].t).map(i => `<tr><td class="l" style="white-space:normal">${S[i].t ? '🔴' : '🟢'} <b>${esc(S[i].kisa)}</b>${isaret(i)}<small style="display:block">${ayar(S[i].u)}${S[i].t ? ', ayı günleri' : ''}${S[i].tek >= TEK ? `. Kârının %${S[i].tek}’i tek işlemden` : ''}</small></td><td>${cnY(cn(i))}</td><td class="nw">${dol(S[i].kar)}</td><td class="gz nw">${say(S[i].kon[1])}${NB}$</td></tr>`).join('')}</tbody></table>
  <p class="acikla">2026 kârı ${dol(q.k26)}, en kötü ay ${dol(q.kotu)}, düzlük ${ond(q.r2, 3)}, gereken ${tl(q.ger)}. En iyi tek gün, kârın %${q.tek}’i.</p><div id="isl"><p class="acikla">İşlemler yükleniyor</p></div>`;

// ---------- 13 yeni hisse
function hisse() {
  const h = Object.entries(YN), t = (x, k) => x.k[k][D.kt], hu = z => z ? `<td class="l gz" style="white-space:normal">${esc(S[z[0]].kisa.replace(/^\S+ /, ''))}${isaret(z[0])}<small style="display:block">geçmiş ${dol(S[z[0]].kar)}</small></td><td>${nokta(z[1])}</td><td>${cnY(cn(z[0]))}</td>` : '<td class="gz"></td><td></td><td><span class="mut">yok</span></td>';
  const ozt = ['bull', 'bear'].map(k => { const c = h.map(([, x]) => t(x, k)).filter(Boolean).map(z => cn(z[0])).filter(c => c.n + c.a); return c.length ? `${k === 'bull' ? '🟢 Bull' : '🔴 Bear'}: ${c.length} hissenin ${c.filter(q => q.t > 0).length} tanesi artıda, toplam ${renk(c.reduce((s, q) => s + q.t, 0))}` : ''; }).filter(Boolean).join('. ');
  $('ana').innerHTML = `<section><div class="w"><div class="bas ara_"><h2>13 yeni hisse, bull ve bear</h2><select id="kt_" aria-label="Kategori">${Object.entries(KAT).map(([k, v]) => `<option value="${k}"${k === D.kt ? ' selected' : ''}>${v}</option>`).join('')}</select></div><p class="acikla">Her hissenin seçtiğin kategorideki bull ve bear stratejisi. Bear sadece ayı günlerinde işlem açar. Noktalar geçmiş sınavı: dolu yeşil o yarıyıl kârda. ${ozt}</p>
  <div class="kay"><table id="ht"><thead><tr><th class="l">Hisse</th><th class="l gz">🟢 Bull</th><th>Sınav</th><th>🟢 Canlı</th><th class="l gz">🔴 Bear</th><th>Sınav</th><th>🔴 Canlı</th></tr></thead><tbody>${h.map(([s, x]) => `<tr class="sat${D.hc === s ? ' sec' : ''}" data-h_="${s}"><td class="l"><button class="ac" aria-expanded="${D.hc === s}">${s}</button><small style="display:block">${say(x.kontrat)}${NB}$${x.gun < 300 ? `, ${x.gun} gün` : ''}</small></td>${hu(t(x, 'bull'))}${hu(t(x, 'bear'))}</tr>${D.hc === s ? `<tr class="det"><td colspan="7">${hdet(s, x)}</td></tr>` : ''}`).join('')}</tbody></table></div></div></section>`;
  const k = $('isl'); if (k) islemler([...new Set(['bull', 'bear'].flatMap(q => Object.values(YN[D.hc].k[q]).map(z => z[0])))], k);
}
const hdet = (s, x) => `<p class="acikla"><b>${esc(x.ad)}</b>. 100 ayardan kazandıran: bull ${x.yuzde[0]}, bear ${x.yuzde[1]}. <a href="../ticker/#${s}">Geçmiş testi</a></p><div class="iki">${['bull', 'bear'].map(k => `<table><thead><tr><th class="l">${k === 'bull' ? '🟢 Bull' : '🔴 Bear'}</th><th>Geçmiş</th><th>Canlı</th></tr></thead><tbody>${Object.entries(KAT).filter(([q]) => x.k[k][q]).map(([q, ad]) => { const i = x.k[k][q][0]; return `<tr><td class="l" style="white-space:normal">${ad}${isaret(i)}<small style="display:block">${ayar(S[i].u)}</small></td><td class="nw">${dol(S[i].kar)}</td><td>${cnY(cn(i))}</td></tr>`; }).join('')}</tbody></table>`).join('')}</div><h3 class="ara">Canlı işlemler</h3><div id="isl"><p class="acikla">Yükleniyor</p></div>`;

// ---------- sayfa
const ciz = async () => { durum(); document.querySelectorAll('.sekme button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === D.v)); sakla(); D.v === 'k' ? await kombi() : hisse(); };
document.addEventListener('click', e => {
  if (e.target.closest('a,summary,select,.det')) return; const b = e.target.closest('button'), d = b ? b.dataset : {};
  if (d.v) { D.v = d.v; history.replaceState(null, '', d.v === 'h' ? '#hisse' : '#kombi'); return ciz(); }
  for (const a of ['k', 'b', 'h', 's']) if (d[a]) { D[a] = d[a]; D.ac = null; D.n = 25; return ciz(); }
  if (d.n) { D.n = +d.n; return ciz(); }
  const r = e.target.closest('tr[data-e]'); if (r) { D.e = r.dataset.e; D.ac = null; D.n = 25; return ciz(); }
  const n = e.target.closest('tr[data-no]'); if (n) { D.ac = D.ac === +n.dataset.no ? null : +n.dataset.no; return ciz(); }
  const h = e.target.closest('tr[data-h_]'); if (h) { D.hc = D.hc === h.dataset.h_ ? null : h.dataset.h_; return ciz(); }
});
document.addEventListener('change', e => { if (e.target.id === 'ben') { D.ben = e.target.checked; D.ac = null; ciz(); } if (e.target.id === 'kt_') { D.kt = e.target.value; ciz(); } });
(async () => {
  const [a, u] = await Promise.all([al('veri/strateji.json', null), al('veri/ust.json', null), canli()]); if (!a || !u) { $('dur').textContent = 'Veri yüklenemedi. Sayfayı yenile.'; return; }
  S = a.s; YN = a.yeni; ID = Object.keys(S); U = u; if (location.hash === '#hisse') D.v = 'h'; if (location.hash === '#kombi') D.v = 'k'; await ciz(); setInterval(async () => { if (document.hidden || D.ac !== null || D.hc) return; const y = scrollY; await canli(); await ciz(); scrollTo(0, y); }, 300000);
})();
