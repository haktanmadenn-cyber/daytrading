# Samurai v1.0 · canlı gözlem botu (kâğıt defter)

Samurai, RSI-ABAH tünel stratejisinin adı (24 Aralık 2026’ya kadar “Tünel” diye geçiyordu). Bu bot stratejinin v4 kartezyen birleşimlerini **gerçek zamanlı ama sanal** olarak izler. Hiçbir gerçek emir gönderilmez.

- **Ne izler:** 19 sembol × 12 aday strateji × 9 giriş filtresi × 65 çıkış kuralı × gün-stop (var/yok) × lot (1 kontrat / prime göre)
- **Ne sıklıkla:** piyasa açıkken her 15 dakikada bir (GitHub Actions)
- **Veri:** Alpaca ücretsiz plan, ~16 dk gecikmeli; sadece tamamlanmış mumlar (backtest ile birebir aynı kurallar)
- **Panel:** `docs/index.html` → GitHub Pages

## Kurulum (bir kez)

1. **Anahtarlar:** Settings → Secrets and variables → Actions → *New repository secret*
   - `ALPACA_KEY` = Alpaca API Key ID
   - `ALPACA_SECRET` = Alpaca Secret Key
2. **Panel:** Settings → Pages → *Build and deployment* → Source: **Deploy from a branch** → Branch: **main**, klasör: **/docs** → Save
3. **İlk çalıştırma (isteğe bağlı):** Actions → *Tunel canli gozlem* → *Run workflow*

Panel adresi: `https://haktanmadenn-cyber.github.io/daytrading/`

## Klasörler

| Yol | İçerik |
|---|---|
| `bot/canli.py` | Canlı gözlem botu |
| `bot/tunel_v3.py`, `bot/tunel_v4.py` | Backtest çekirdeği (aynı kurallar) |
| `bot/adaylar.json` | v4 giriş yarışından seçilen 12 aday / sembol |
| `bot/bt_referans.json` | v4 backtest sonuçları (karşılaştırma için) |
| `docs/veri/gun_*.json` | Her günün işlemleri ve 65 çıkış sonucu |
| `bot/ticker/`, `docs/ticker/`, `.github/workflows/ticker.yml` | Ticker tara: girilen değer için bütün unsurları dener, en iyi bull ve bear stratejisini çıkarır (panelden ve botlardan bağımsız, emir göndermez) |
| `bot/ticker/kombi.py`, `docs/ticker/kombi/` | Ticker eklenince: seçilen bir ya da birkaç ticker'ın birincileri bizim 18 stratejiye eklenir, 2'li–5'li "en"lerin bütün sıralaması yeniden kurulur. Hesabı sayfa kendisi yapar (`hesap.js`; hızlısı `hesap.wasm`, kaynağı `bot/ticker/kombi_web.c`). Geçmiş sınavı `bot/ticker/kombi_sinav.js` |
| `.github/workflows/canli.yml` | Zamanlayıcı |
