"use strict";
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const oku = (k, y) => { try { return JSON.parse(localStorage.getItem('sinyal-' + k)) ?? y; } catch { return y; } }, yaz = (k, v) => { try { localStorage.setItem('sinyal-' + k, JSON.stringify(v)); } catch { } };
const yeniKanal = () => 'tunel-' + [...crypto.getRandomValues(new Uint8Array(12))].map(b => 'abcdefghjkmnpqrstuvwxyz23456789'[b % 31]).join('');
let kanal = oku('kanal', null); if (!kanal) { kanal = yeniKanal(); yaz('kanal', kanal); }
let L, D = { ayar: { z: 0, acik: false, sec: [] }, acik: [], kapali: [] }, canli = {}, tur = '4', sec, giden = oku('giden', null);
const para = v => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(Math.round(v)).toLocaleString('tr-TR')} $`, renk = v => `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : 'mut'}">${para(v)}</span>`;
const prim = v => v == null ? '—' : v.toFixed(2).replace('.', ',') + ' $', trz = z => new Date(z).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const al = u => fetch(u + '?t=' + Math.floor(Date.now() / 3e4)).then(r => r.ok ? r.json() : null).catch(() => null);
const gecerli = () => giden && giden.z > D.ayar.z ? giden : D.ayar, ayni = (a, b) => a.length === b.length && a.every(x => b.includes(x));
const oge = k => L.hep.get(k), siraNo = k => +k.split('-')[1];

function ciz() {
  const g = gecerli(), bekle = giden && giden.z > D.ayar.z, n = sec.size, yas = D.guncel ? (Date.now() - Date.parse(D.guncel)) / 6e4 : 1e9;
  $('ac').textContent = g.acik ? 'Durdur' : 'Başlat'; $('ac').disabled = !g.acik && !n;
  $('dur').textContent = bekle ? `Ayar ${trz(giden.z)} gönderildi, botun alması bekleniyor. Alınca telefonuna onay bildirimi gelir.` : g.acik ? `Açık. ${g.sec.length} seçim izleniyor.` : n ? 'Kapalı.' : 'Kapalı. Önce aşağıdan en az bir strateji seç.';
  $('son').textContent = !D.guncel ? 'Bot henüz bağlanmadı' : D.hata ? 'Bot hata bildirdi: ' + D.hata.metin : yas > 90 ? `Bot ${trz(D.guncel)}’ten beri ses vermiyor` : `Bot çalışıyor, son kayıt ${trz(D.guncel)}`;
  const deg = g.acik && !ayni([...sec], g.sec); $('alts').hidden = !deg; $('kay').disabled = !n; $('altY').textContent = n ? `${n} seçim. Bot henüz eski seçimi izliyor.` : 'En az bir strateji seç ya da botu durdur.';
  $('cip').innerHTML = n ? [...sec].filter(oge).map(k => `<button data-k="${k}" aria-label="${esc(oge(k).ad)} seçimini kaldır">${esc(oge(k).ad)} ✕</button>`).join('') : '<span class="mut">Henüz seçim yok.</span>';
  document.querySelectorAll('#tur button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === tur));
}
function liste() {
  const q = $('ara').value.trim().toLocaleLowerCase('tr').replace('#', ''), v = [...L.hep.values()].filter(x => q ? (/^\d+$/.test(q) ? x.no.includes(+q) : x.metin.includes(q)) : x.t === tur);
  if ($('sira').value === 'canli') v.sort((a, b) => (canli[b.k] ?? 0) - (canli[a.k] ?? 0));
  $('lis').innerHTML = v.map(x => `<li><label><input type="checkbox" data-k="${x.k}" ${sec.has(x.k) ? 'checked' : ''}><b>${esc(x.ad)}</b><em>${canli[x.k] == null ? '<span class="mut">işlem yok</span>' : renk(canli[x.k])}</em><span>${esc(x.acik)}</span></label></li>`).join('') || '<li class="bos">Bu aramaya uyan strateji yok.</li>';
}
function tablo() {
  const P = [...D.acik.map(p => ({ ...p, ac: 1 })), ...[...D.kapali].reverse()].slice(0, 60);
  $('tab').innerHTML = !P.length ? '<p class="bos">Henüz sinyal gelmedi.</p>' : `<div class="kay"><table><thead><tr><th class="l">Kontrat</th><th class="l">Seçim</th><th>Giriş–çıkış</th><th>Prim</th><th>Sonuç</th></tr></thead><tbody>${P.map(p => `<tr><td class="l"><b>${p.sym} ${p.yon > 0 ? 'Call' : 'Put'}${p.occ ? ' ' + String(+p.occ.slice(-8) / 1000).replace('.', ',') : ''}</b><br><span class="mut">${esc(p.gun.split('-').reverse().slice(0, 2).join('.'))} ${esc(p.kisa)}</span></td><td class="l">${esc(p.adlar.slice(0, 3).join(', '))}${p.adlar.length > 3 ? ' +' + (p.adlar.length - 3) : ''}</td><td>${p.saat0}–${p.ac ? 'açık' : p.saat1 || '?'}</td><td>${prim(p.p0)} → ${prim(p.p1)}</td><td>${p.p0 && p.p1 != null ? renk((p.p1 - p.p0) * 100) : '—'}</td></tr>`).join('')}</tbody></table></div>`;
}
async function yolla(acik) {
  const a = { z: Date.now(), acik, sec: [...sec] }; $('dur').textContent = 'Gönderiliyor…';
  try { const r = await fetch(`https://ntfy.sh/${kanal}-ayar`, { method: 'POST', body: JSON.stringify(a) }); if (!r.ok) throw 0; giden = a; yaz('giden', a); ciz(); }
  catch { ciz(); $('dur').textContent = 'Ayar gönderilemedi. İnternetini kontrol edip tekrar dene.'; }
}
function kanalYaz() { $('kanal').textContent = kanal; $('elle').value = ''; }
async function yenile() { const d = await al('veri/durum.json'); if (d) { const eski = ayni([...sec], gecerli().sec); D = d; if (eski) sec = new Set(gecerli().sec); } ciz(); tablo(); }

(async () => {
  const [l, d, p] = await Promise.all([al('veri/liste.json'), al('veri/durum.json'), al('../veri/pozisyonlar.json')]); if (!l) { $('dur').textContent = 'Strateji listesi yüklenemedi. Sayfayı yenile.'; return; }
  L = l; if (d) D = d; L.hep = new Map(); const kisa = s => `${s.t === 'bear' ? 'Bear' : s.t === 'bull' ? 'Bull' : 'Yıldız'} ${s.kisa}`;
  L.kombi.forEach(k => { const u = k.u.map(i => L.strateji[i]); L.hep.set(k.kod, { k: k.kod, ad: k.ad, t: k.kod[0], no: [siraNo(k.kod)], acik: u.map(s => s.kisa).join(' · '), i: k.u }); });
  L.strateji.forEach((s, i) => L.hep.set(s.kod, { k: s.kod, ad: s.isim, t: 't', no: s.isim.split('#')[1].split('/').map(Number), acik: `${kisa(s)} · ${s.ad} · ${s.f === 'Yok' ? 'filtresiz' : s.f}`, i: [i] }));
  L.hep.forEach(x => x.metin = (x.ad + ' ' + x.acik).toLocaleLowerCase('tr'));
  if (p) { const t = {}, ix = {}; p.strateji.forEach((s, j) => { ix[s.sym + s.ad + s.f] = j; }); p.poz.forEach(r => { if (r[0] >= '2026-12-09' && r[9] != null && !r[12] && r[6] != null) r[10].forEach(j => t[j] = (t[j] || 0) + r[9]); }); L.hep.forEach(x => { const v = x.i.map(i => { const s = L.strateji[i]; return t[ix[s.sym + s.ad + s.f]]; }).filter(z => z != null); if (v.length) canli[x.k] = v.reduce((a, b) => a + b, 0); }); }
  sec = new Set((oku('secim', null) || gecerli().sec).filter(oge));
  $('tur').innerHTML = [['2', "2'li"], ['3', "3'lü"], ['4', "4'lü"], ['5', "5'li"], ['t', 'Tek']].map(([t, a]) => `<button data-t="${t}">${a}</button>`).join('');
  $('kurD').open = !D.guncel; kanalYaz(); ciz(); liste(); tablo();
  const degis = () => { yaz('secim', [...sec]); ciz(); };
  $('tur').onclick = e => { const b = e.target.closest('button'); if (b) { tur = b.dataset.t; $('ara').value = ''; ciz(); liste(); $('lis').scrollTop = 0; } };
  $('ara').oninput = $('sira').onchange = liste;
  $('lis').onchange = e => { const k = e.target.dataset.k; e.target.checked ? sec.add(k) : sec.delete(k); degis(); };
  $('cip').onclick = e => { const b = e.target.closest('button'); if (b) { sec.delete(b.dataset.k); degis(); liste(); } };
  $('ac').onclick = () => yolla(!gecerli().acik); $('kay').onclick = () => yolla(true);
  $('kop').onclick = async () => { try { await navigator.clipboard.writeText(kanal); $('kop').textContent = 'Kopyalandı'; } catch { getSelection().selectAllChildren($('kanal')); } };
  $('dene').onclick = async () => { $('deneS').textContent = 'Gönderiliyor…'; try { const r = await fetch('https://ntfy.sh/', { method: 'POST', body: JSON.stringify({ topic: kanal, title: 'Deneme bildirimi', message: 'Telefonun bağlı. Sinyaller buraya gelecek.', tags: ['bell'], priority: 4 }) }); $('deneS').textContent = r.ok ? 'Gönderildi. Telefonuna gelmediyse uygulamadaki kanal adını kontrol et.' : 'Gönderilemedi, biraz sonra tekrar dene.'; } catch { $('deneS').textContent = 'Gönderilemedi. İnternetini kontrol edip tekrar dene.'; } };
  $('elleB').onclick = () => { const v = $('elle').value.trim(); if (/^[A-Za-z0-9_-]{12,58}$/.test(v)) { kanal = v; yaz('kanal', v); kanalYaz(); $('deneS').textContent = 'Kanal adı değişti.'; } else $('deneS').textContent = 'Kanal adı en az 12 harf ya da rakam olmalı, boşluk olmamalı.'; };
  setInterval(yenile, 6e4);
})();
