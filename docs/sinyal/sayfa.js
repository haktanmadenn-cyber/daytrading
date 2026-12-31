"use strict";
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const oku = (k, y) => { try { return JSON.parse(localStorage.getItem('sinyal-' + k)) ?? y; } catch { return y; } }, yaz = (k, v) => { try { localStorage.setItem('sinyal-' + k, JSON.stringify(v)); } catch { } };
const yeniKanal = () => 'tunel-' + [...crypto.getRandomValues(new Uint8Array(12))].map(b => 'abcdefghjkmnpqrstuvwxyz23456789'[b % 31]).join('');
let kanal = oku('kanal', null); if (!kanal) { kanal = yeniKanal(); yaz('kanal', kanal); }
let L, D = { ayar: { z: 0, acik: false, sec: [] }, acik: [], kapali: [] }, E = { ayar: { z: 0, acik: false, sec: [] }, acik: [], kapali: [] }, canli = {}, tur = '4', sec, sec11, sur = oku('surum', '10'), giden = oku('giden', null);
const para = v => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(Math.round(v)).toLocaleString('tr-TR')} $`, renk = v => `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : 'mut'}">${para(v)}</span>`;
const prim = v => v == null ? '—' : v.toFixed(2).replace('.', ',') + ' $', trz = z => new Date(z).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const al = u => fetch(u + '?t=' + Math.floor(Date.now() / 3e4)).then(r => r.ok ? r.json() : null).catch(() => null);
const ayni = (a, b) => a.length === b.length && a.every(x => b.includes(x)), oge = k => L.hep.get(k), siraNo = k => +k.split('-')[1], etiket = y => `<span class="sr${y ? ' y' : ''}">${y ? 'v1.1' : 'v1.0'}</span>`;

// ---------- v1.1: her vade günü kuralının kendi listesi var. Anahtar: "kural|strateji+strateji"
const KU = { atla: ['atla/', 'Vade günü işlem açma'], n: ['', 'O gün biten opsiyonu al'], sonraki: ['sonraki/', 'Bir sonraki vadeyi al'] }, BAS11 = '2026-12-30', EN_COK = 20, LI = { 2: "2'li", 3: "3'lü", 4: "4'lü", 5: "5'li" }, BU = { 100: '100 bin', 250: '250 bin', 0: 'sınırsız' };
const S11 = {}, F11 = { r: 'atla', b: '250', e: 'kar', ...oku('f11', {}) }; if (!KU[F11.r]) F11.r = 'atla'; let TP = { gun: [] }, BG = null, L11 = [], sira = 0;
const yukle11 = r => S11[r] ??= Promise.all([al(`../v11/veri/${KU[r][0]}strateji.json`), al(`../v11/veri/${KU[r][0]}liste_hepsi.json`)]).then(([x, f]) => { if (!x) { delete S11[r]; return null; } const S = x.s.map(z => Object.fromEntries(x.alan.map((q, i) => [q, z[i]]))); return HZ[r] = { S, F: f, M: new Map(S.map(s => [s.k, s])) }; }), HZ = {};
const gunler11 = () => al('../izle/veri/toplam.json').then(t => { if (t) TP = t; }), bugun11 = () => fetch(`https://raw.githubusercontent.com/haktanmadenn-cyber/daytrading/izle-veri/bugun.json?t=${Math.floor(Date.now() / 6e4)}`).then(r => r.json()).then(b => { BG = b && b.gun && !TP.gun.includes(b.gun) ? b : null; }).catch(() => { });
function canli11(k) {      // v1.1 sayfasındaki canlı sütunuyla aynı hesap, 1'er kontrat
  const [r, u] = k.split('|'), o = { t: 0, n: 0, a: 0 };
  for (const a of u.split('+')) {
    const h = a.split(':')[0], i = HZ[r]?.M.get(a)?.iz || a, vg = g => (TP.v?.[g] || []).includes(h), ek = (A, f) => { for (const [g, v, n] of A || []) if (TP.gun[g] >= BAS11 && f(g)) { o.t += v; o.n += n; } };
    ek(TP.k?.[i], g => r === 'n' || !vg(g)); if (r === 'sonraki') ek(TP.j?.[i], vg);
    if (BG && BG.gun >= BAS11) for (const q of (r !== 'n' && BG.S?.[h]?.vade === BG.gun ? r === 'atla' ? [] : BG.J?.[i] : BG.K?.[i]) || []) if (q[6] !== null) { o.t += q[6]; q[3] ? o.n++ : o.a++; }
  }
  return o;
}
const cY = c => c.n + c.a ? `${renk(c.t)}<small>${c.n ? c.n + ' işlem' : ''}${c.n && c.a ? ', ' : ''}${c.a ? c.a + ' açık' : ''}</small>` : '<span class="mut">işlem yok</span>';
const uy11 = k => { const [r, u] = k.split('|'); return u.split('+').map(a => { const s = HZ[r]?.M.get(a); return s ? `${s.t ? 'Bear' : 'Bull'} ${s.a}` : a; }).join(' · '); };

function ciz() {
  const a1 = D.ayar.acik ? D.ayar.sec : [], a2 = E.ayar.acik ? E.ayar.sec.map(q => q.k) : [], acik = a1.length + a2.length > 0, z = Math.max(D.ayar.z, E.ayar.z), bekle = giden && giden.z > z && Date.now() - giden.z < 36e5, n = sec.size + sec11.size, yas = D.guncel ? (Date.now() - Date.parse(D.guncel)) / 6e4 : 1e9, h = D.hata || E.hata;
  $('ac').textContent = acik ? 'Durdur' : 'Başlat'; $('ac').disabled = !acik && !n;
  $('dur').textContent = bekle ? 'GitHub sayfasında yeşil Create düğmesine bastıysan ayar birkaç dakikada bota ulaşır ve telefonuna onay gelir. Basmadıysan tekrar dene.' : acik ? `Açık. İzlenen: ${[a1.length && `${a1.length} tane v1.0`, a2.length && `${a2.length} tane v1.1`].filter(Boolean).join(', ')}.` : n ? 'Kapalı.' : 'Kapalı. Önce aşağıdan en az bir strateji ekle.';
  $('son').textContent = !D.guncel ? 'Bot henüz bağlanmadı' : h ? 'Bot hata bildirdi: ' + h.metin : yas > 90 ? `Bot ${trz(D.guncel)}’ten beri ses vermiyor` : `Bot çalışıyor, son kayıt ${trz(D.guncel)}`;
  const deg = acik && !(ayni([...sec], a1) && ayni([...sec11.keys()], a2)); $('alts').hidden = !deg; $('kay').disabled = !n; $('altY').textContent = n ? `Listende ${n} seçim var. Bot henüz eski listeyi izliyor.` : 'En az bir strateji ekle ya da botu durdur.';
  const yeni = k => acik && !a1.includes(k) && !a2.includes(k) ? '<small>Bota henüz gönderilmedi</small>' : '', sil = (k, ad) => `<button class="dgm sil" data-sil="${esc(k)}" aria-label="${esc(ad)}, listeden çıkar">Çıkar</button>`;
  $('liste').innerHTML = !n ? '<p class="bos">Listen boş. Aşağıdan ekle.</p>' : `<p class="acikla">Canlı sonuç 1’er kontratla. v1.0 için 9 Aralık’tan, v1.1 için 30 Aralık’tan beri. Ada dokun, bütün işlemleri açılsın.</p><div class="kay"><table><thead><tr><th class="l">Sürüm</th><th class="l">Seçim</th><th>Canlı</th><th></th></tr></thead><tbody>${[...sec].filter(oge).map(k => { const x = oge(k); return `<tr><td class="l">${etiket(0)}</td><td class="l"><button class="lnk" data-dt="${k}">${esc(x.ad)}</button><small>${esc(x.acik)}</small>${yeni(k)}</td><td>${canli[k] == null ? '<span class="mut">işlem yok</span>' : renk(canli[k])}</td><td>${sil(k, 'v1.0 ' + x.ad)}</td></tr>`; }).join('')}${[...sec11].map(([k, ad]) => `<tr><td class="l">${etiket(1)}</td><td class="l"><button class="lnk" data-dt="${k.split('|')[1]}" data-kr="${k.split('|')[0]}" data-ad="${esc(ad)}">${esc(ad.replace(/^v1\.1 /, ''))}</button><small>${esc(uy11(k))}</small><small>Vade günü kuralı: ${KU[k.split('|')[0]][1].toLocaleLowerCase('tr')}</small>${yeni(k)}</td><td>${cY(canli11(k))}</td><td>${sil(k, ad)}</td></tr>`).join('')}</tbody></table></div>`;
  document.querySelectorAll('#tur button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === tur)); document.querySelectorAll('#sur button').forEach(b => b.setAttribute('aria-pressed', b.dataset.s === sur));
}
const satir = (k, s, ad, u, sag, dt) => `<li><label><input type="checkbox" data-k="${esc(k)}" ${s ? 'checked' : ''}><b>${esc(ad)}</b><em>${sag}</em><span>${u} ${dt}</span></label></li>`;
async function liste() {
  const q = $('ara').value.trim().toLocaleLowerCase('tr').replace('#', ''), no = /^\d+$/.test(q), ben = ++sira; $('k11').hidden = sur !== '11'; $('ara').placeholder = sur === '11' ? 'Ara: COIN, RSI 13…' : 'Ara: 94, COIN, GLD…'; $('en11').hidden = $('but11').hidden = tur === 't';
  $('surA').textContent = sur === '11' ? 'Sıra v1.1 sayfasındakiyle aynı: o bütçenin tamamıyla en çok kazanan önde. Rakam, 2 yıl 11 aylık testteki kâr (1’er kontrat). Altında 30 Aralık’tan beri canlı sonuç.' : 'Adlar ve numaralar paneldekiyle aynı. Rakam, 9 Aralık’tan beri canlı testteki sonuç (1’er kontrat).';
  if (sur !== '11') {
    const v = [...L.hep.values()].filter(x => q ? (no ? x.no.includes(+q) : x.metin.includes(q)) : x.t === tur); if ($('sira').value === 'canli') v.sort((a, b) => (canli[b.k] ?? 0) - (canli[a.k] ?? 0));
    $('lis').innerHTML = v.map(x => satir(x.k, sec.has(x.k), x.ad, esc(x.acik), canli[x.k] == null ? '<span class="mut">işlem yok</span>' : renk(canli[x.k]), `<a href="../gecmis/#${x.k}" aria-label="${esc(x.ad)} geçmişi">geçmişi</a>`)).join('') || '<li class="bos">Bu aramaya uyan strateji yok.</li>'; return;
  }
  const r = F11.r; if (!HZ[r]) $('lis').innerHTML = '<li class="bos">Yükleniyor…</li>'; const x = await yukle11(r); if (ben !== sira) return; if (!x || !x.F && tur !== 't') { $('lis').innerHTML = '<li class="bos">v1.1 listesi yüklenemedi. Sayfayı yenile.</li>'; return; }
  const ek = `${BU[F11.b]}${F11.e === 'kayip' ? ', az kayıp' : ''}`, V = tur === 't' ? x.S.filter(s => s.kar > 0).sort((a, b) => b.kar - a.kar).map(s => ({ k: `${r}|${s.k}`, no: 0, ad: s.a.slice(0, 26), g: s.a, u: [s], kar: s.kar })) : (x.F[tur]?.[F11.b]?.[F11.e] || []).map((z, i) => ({ no: i + 1, ad: `${LI[tur]} #${i + 1}`, u: z[0].map(j => x.S[j]), kar: z[2] })).map(z => ({ ...z, k: `${r}|${z.u.map(s => s.k).sort().join('+')}`, g: `${z.ad} · ${ek}` }));
  L11 = V.filter(z => !q || (no && z.no ? z.no === +q : z.u.map(s => s.a + ' ' + s.x).join(' ').toLocaleLowerCase('tr').includes(q))); if ($('sira').value === 'canli') { L11.forEach(z => z.c = canli11(z.k)); L11.sort((a, b) => b.c.t - a.c.t); } L11 = L11.slice(0, 100);
  $('lis').innerHTML = L11.map(z => satir(z.k, sec11.has(z.k), z.ad, z.u.map(s => esc(`${s.t ? 'Bear' : 'Bull'} ${s.a}${tur === 't' ? ', ' + s.x : ''}`)).join(' · '), `${renk(z.kar)}<small>${(c => c.n + c.a ? `canlı ${para(c.t)}` : 'canlı işlem yok')(z.c || canli11(z.k))}</small>`, '')).join('') || '<li class="bos">Bu seçime uyan kombinasyon yok.</li>';
}
function tablo() {
  const P = [...[...D.acik, ...E.acik].map(p => ({ ...p, ac: 1 })), ...[...D.kapali, ...E.kapali].sort((a, b) => a.gun + a.saat0 < b.gun + b.saat0 ? 1 : -1)].slice(0, 80);
  $('tab').innerHTML = !P.length ? '<p class="bos">Henüz sinyal gelmedi.</p>' : `<div class="kay"><table><thead><tr><th class="l">Sürüm</th><th class="l">Kontrat</th><th class="l">Seçim</th><th>Giriş–çıkış</th><th>Prim</th><th>Sonuç</th></tr></thead><tbody>${P.map(p => `<tr><td class="l">${etiket(p.r)}</td><td class="l"><b>${p.sym} ${p.yon > 0 ? 'Call' : 'Put'}${p.occ ? ' ' + String(+p.occ.slice(-8) / 1000).replace('.', ',') : ''}</b><br><span class="mut">${esc(p.gun.split('-').reverse().slice(0, 2).join('.'))} ${esc(p.kisa)}</span></td><td class="l">${esc(p.adlar.slice(0, 3).map(a => a.replace(/^v1\.1 /, '')).join(', '))}${p.adlar.length > 3 ? ' +' + (p.adlar.length - 3) : ''}</td><td>${p.saat0}–${p.ac ? 'açık' : p.saat1 || '?'}</td><td>${prim(p.p0)} → ${prim(p.p1)}</td><td>${p.p0 && p.p1 != null ? renk((p.p1 - p.p0) * 100) : '—'}</td></tr>`).join('')}</tbody></table></div>`;
}
function yolla(acik) {
  const a = { acik, sec: [...sec], sec11: [...sec11].map(([k, ad]) => ({ k, ad })) }, ad = [...[...sec].filter(oge).map(k => 'v1.0 ' + oge(k).ad), ...sec11.values()], u = new URL('https://github.com/haktanmadenn-cyber/daytrading/issues/new');
  u.searchParams.set('title', `Sinyal ayarı: ${acik ? 'başlat' : 'durdur'}`); u.searchParams.set('body', `Create düğmesine bas, başka bir şey değiştirme.\n\n${acik ? ad.slice(0, 40).join(', ') + (ad.length > 40 ? ' …' : '') : 'Bot durdurulacak.'}\n\n${JSON.stringify(a)}`);
  giden = { z: Date.now() }; yaz('giden', giden); window.open(u, '_blank', 'noopener'); ciz();
}
function kanalYaz() { $('kanal').textContent = kanal; $('elle').value = ''; }
const s11 = L => new Map((Array.isArray(L) ? L : []).filter(q => q && KU[String(q.k).split('|')[0]]).map(q => [q.k, String(q.ad)]));
async function yenile() {
  const [d, e] = await Promise.all([al('veri/durum.json'), al('../v11/veri/izleme.json')]); if (d) { const eski = ayni([...sec], D.ayar.sec); D = d; if (eski) sec = new Set(D.ayar.sec); }
  if (e) { const eski = ayni([...sec11.keys()], E.ayar.sec.map(q => q.k)); E = e; if (eski) sec11 = s11(E.ayar.sec); } await gunler11(); await bugun11(); await Promise.all([...new Set([...sec11.keys()].map(k => k.split('|')[0]))].map(yukle11)); ciz(); tablo();
}

(async () => {
  const [l, d, p, e] = await Promise.all([al('veri/liste.json'), al('veri/durum.json'), al('../veri/pozisyonlar.json'), al('../v11/veri/izleme.json'), gunler11()]); if (!l) { $('dur').textContent = 'Strateji listesi yüklenemedi. Sayfayı yenile.'; return; }
  L = l; if (d) D = d; if (e) E = e; L.hep = new Map(); const kisa = s => `${s.t === 'bear' ? 'Bear' : s.t === 'bull' ? 'Bull' : 'Yıldız'} ${s.kisa}`;
  L.kombi.forEach(k => { const u = k.u.map(i => L.strateji[i]); L.hep.set(k.kod, { k: k.kod, ad: k.ad, t: k.kod[0], no: [siraNo(k.kod)], acik: u.map(s => s.kisa).join(' · '), i: k.u }); });
  L.strateji.forEach((s, i) => L.hep.set(s.kod, { k: s.kod, ad: s.isim, t: 't', no: s.isim.split('#')[1].split('/').map(Number), acik: `${kisa(s)} · ${s.ad} · ${s.f === 'Yok' ? 'filtresiz' : s.f}`, i: [i] }));
  L.hep.forEach(x => x.metin = (x.ad + ' ' + x.acik).toLocaleLowerCase('tr'));
  if (p) { const t = {}, ix = {}; p.strateji.forEach((s, j) => { ix[s.sym + s.ad + s.f + s.t] = j; }); p.poz.forEach(r => { if (r[0] >= '2026-12-09' && r[9] != null && !r[12] && r[6] != null) r[10].forEach(j => t[j] = (t[j] || 0) + r[9]); }); L.hep.forEach(x => { const v = x.i.map(i => { const s = L.strateji[i]; return t[ix[s.sym + s.ad + s.f + s.t]]; }).filter(z => z != null); if (v.length) canli[x.k] = v.reduce((a, b) => a + b, 0); }); }
  sec = new Set((oku('secim', null) || D.ayar.sec).filter(oge)); sec11 = s11(oku('secim11', null) || E.ayar.sec);
  const hz = decodeURIComponent(location.hash).match(/^#ekle=(atla|n|sonraki)\|([A-Z]{1,6}:[ue]\d{1,7}(?:\+[A-Z]{1,6}:[ue]\d{1,7}){0,4})(?:&ad=([0-9A-Za-zÇĞİÖŞÜçğıöşü #'·.,-]{1,34}))?$/);      // hazır bağlantı: sadece bu tarayıcıdaki listeye ekler, bota yine elle gönderilir
  if (hz) { const x = await yukle11(hz[1]), u = hz[2].split('+'), k = `${hz[1]}|${[...u].sort().join('+')}`; if (x && u.every(q => x.M.has(q)) && (sec11.has(k) || sec11.size < EN_COK)) { sec11.set(k, 'v1.1 ' + (hz[3] || LI[u.length] || 'Tek')); yaz('secim11', [...sec11].map(([k, ad]) => ({ k, ad }))); sur = '11'; } history.replaceState(null, '', location.pathname); }
  $('tur').innerHTML = [['2', "2'li"], ['3', "3'lü"], ['4', "4'lü"], ['5', "5'li"], ['t', 'Tek']].map(([t, a]) => `<button data-t="${t}">${a}</button>`).join(''); $('kur11').innerHTML = Object.entries(KU).map(([r, x]) => `<option value="${r}">${x[1]}</option>`).join(''); if (sur === '11') tur = '5';
  $('kur11').value = F11.r; $('but11').value = F11.b; $('en11').value = F11.e;
  $('kurD').open = !D.guncel; kanalYaz(); ciz(); tablo(); await Promise.all([liste(), bugun11(), ...new Set([...sec11.keys()].map(k => k.split('|')[0]))].map(x => typeof x === 'string' ? yukle11(x) : x)); if (sec11.size) ciz();
  const degis = () => { yaz('secim', [...sec]); yaz('secim11', [...sec11].map(([k, ad]) => ({ k, ad }))); ciz(); };
  $('sur').onclick = e => { const b = e.target.closest('button'); if (b) { sur = b.dataset.s; yaz('surum', sur); $('ara').value = ''; if (sur === '11' && tur === '4') tur = '5'; ciz(); liste(); $('lis').scrollTop = 0; } };
  $('tur').onclick = e => { const b = e.target.closest('button'); if (b) { tur = b.dataset.t; $('ara').value = ''; ciz(); liste(); $('lis').scrollTop = 0; } };
  $('k11').onchange = () => { F11.r = $('kur11').value; F11.b = $('but11').value; F11.e = $('en11').value; yaz('f11', F11); liste(); $('lis').scrollTop = 0; };
  $('ara').oninput = $('sira').onchange = () => liste();
  $('lis').onchange = e => {
    const k = e.target.dataset.k, on = e.target.checked; if (!k.includes('|')) { on ? sec.add(k) : sec.delete(k); degis(); return; }
    if (on && sec11.size >= EN_COK) { e.target.checked = false; alert11(); return; } const z = L11.find(q => q.k === k); on ? sec11.set(k, ('v1.1 ' + (z?.g || '')).slice(0, 40)) : sec11.delete(k); degis();
  };
  const alert11 = () => { $('surA').textContent = `v1.1’den en çok ${EN_COK} seçim eklenebilir. Önce listenden birini çıkar.`; };
  $('liste').onclick = e => { const b = e.target.closest('[data-sil]'); if (b) { const k = b.dataset.sil; k.includes('|') ? sec11.delete(k) : sec.delete(k); degis(); liste(); } };
  $('ac').onclick = () => yolla($('ac').textContent === 'Başlat'); $('kay').onclick = () => yolla(true);
  $('kop').onclick = async () => { try { await navigator.clipboard.writeText(kanal); $('kop').textContent = 'Kopyalandı'; } catch { getSelection().selectAllChildren($('kanal')); } };
  $('elleB').onclick = () => { const v = $('elle').value.trim(); if (/^[A-Za-z0-9_-]{12,58}$/.test(v)) { kanal = v; yaz('kanal', v); kanalYaz(); $('deneS').textContent = 'Kanal adı değişti.'; } else $('deneS').textContent = 'Kanal adı en az 12 harf ya da rakam olmalı, boşluk olmamalı.'; };
  setInterval(yenile, 6e4);
})();
