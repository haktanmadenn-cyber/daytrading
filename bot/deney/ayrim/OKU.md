# Ayrım araştırması (24 Aralık 2026)

Soru 1: Geçmişte çok kazanan ayarlardan kârda kalanları zarara düşenlerden ne ayırıyor?
Soru 2: Yakın dönemi test edip kazananı sonraki dönemde oynamak işe yarıyor mu?

Veri, iki salt okunur işten gelir ve ayrı dallarda durur: `ayrim-veri` (`deney_ayrim.yml`), `ayrim-islem` ve `ayrim-islem-2` (`deney_ayrim_islem.yml`).
Buradaki betikler o dalları `/tmp/ayv` ve `/tmp/ayi` klasöründe bekler, kendileri `/tmp/ay` klasöründen çalışır. Panele, listelere ve botlara dokunmazlar.

- `aa_sekiz.py`: unsurların 8 sınavı (4 dönem, bull ve bear, aynı hisse içinde)
- `y_medyan.py`: 2025 sonunda seçilenlerin 2026 sonucu
- `d_varyans.py`: farkın ne kadarı hisseden, ne kadarı unsurdan
- `p_ceyrek.py`, `f_maliyet.py`, `z_son.py`: hisse, kontrat fiyatı ve maliyet
- `m_ozet2.py`, `i_oynak.py`, `bb_mevsim.py`: yakın döneme göre seçim sınavı
- `cc_kontrol.py`: ana rakamların başka yoldan hesabı
