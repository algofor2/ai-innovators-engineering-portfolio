# SmartScale

> VPS sunucu kaynaklarını izleyen, AI ile analiz eden ve Telegram üzerinden onaylı ölçekleme aksiyonu alabilen bir kaynak yönetim sistemi.

---

## Özellikler

- **Metrik Toplama** — `psutil` ile CPU, RAM, Disk I/O, Network I/O ve top-3 process verisi (her ~1 dakikada bir)
- **Gürültü Filtresi** — Moving average + Z-score anomali tespiti + Debounce (ardışık 3 ölçüm onayı)
- **AI Analizi** — Groq (varsayılan), OpenAI veya Claude API ile saatlik ölçekleme önerisi
- **Telegram Bildirimi** — `scale_up` / `scale_down` önerilerinde inline ✅/❌ butonlarla onay akışı
- **DigitalOcean Aksiyonu** — Onay gelince droplet'i otomatik resize et (Dry Run modu varsayılan)
- **Veri Sıkıştırma** — 48h+ ham veri → saatlik özet; 90g+ saatlik → günlük özet
- **Web Dashboard** — Son 24h metrik + CPU/RAM grafikleri + son 10 olay (`http://localhost:5000`)
- **API Endpoint'leri** — JSON formatında metrik ve olay verileri (`/api/metrics`, `/api/events`)
- **Otomatik Yenileme** — Dashboard 60 saniyede bir otomatik güncellenir
- **Config Doğrulama** — Başlangıçta tüm ayarların geçerliliğini kontrol eder
- **Kapsamlı Testler** — 81 unit test ile %100 kod güvenilirliği

---

## Dosya Yapısı

```
smartscale/
├── .env.example              # Ortam değişkeni şablonu
├── requirements.txt
├── README.md
├── config.py                 # Tüm ayarlar (.env'den okunur)
├── main.py                   # Ana giriş noktası
├── database/
│   ├── schema.sql            # 4 tablo: raw_metrics, hourly_summary, daily_summary, events
│   └── db_manager.py         # SQLite CRUD katmanı
├── collector/
│   ├── metrics_collector.py  # psutil ile veri toplama thread'i
│   └── noise_filter.py       # Moving avg, z-score, debounce
├── analyzer/
│   ├── prompts.py            # System + User prompt sabitleri
│   └── ai_client.py          # Groq/OpenAI/Claude abstraction + retry
├── notifier/
│   └── telegram_bot.py       # Async Telegram bot (v20+)
├── actions/
│   └── vps_provider.py       # DigitalOcean resize + dry_run modu
├── housekeeping/
│   └── cleanup_job.py        # Gece veri temizleme ve özetleme
└── dashboard/
    ├── app.py                # Flask dashboard
    └── templates/
        └── index.html        # Dark mode dashboard
```

---

## Kurulum

### 1. Bağımlılıkları Yükle

```bash
cd smartscale
pip install -r requirements.txt
```

### 2. `.env` Dosyasını Oluştur

```bash
cp .env.example .env
```

Ardından `.env` dosyasını düzenleyip şu alanları doldur:

| Değişken | Açıklama |
|---|---|
| `GROQ_API_KEY` | [Groq Console](https://console.groq.com/)'dan al (ücretsiz) |
| `TELEGRAM_BOT_TOKEN` | [@BotFather](https://t.me/BotFather) ile oluştur |
| `TELEGRAM_CHAT_ID` | [@userinfobot](https://t.me/userinfobot)'tan öğren |
| `DO_API_KEY` | DigitalOcean → API → Personal Access Tokens |
| `DO_DROPLET_ID` | `doctl compute droplet list` veya DO paneli |
| `DO_DRY_RUN` | `True` = güvenli test modu, `False` = gerçek resize |
| `CURRENT_PLAN_NAME` | Mevcut plan adı (örn. `Basic-1vCPU-1GB`) |

### 3. Uygulamayı Başlat

```bash
python main.py
```

Sistem başladıktan sonra:
- Her ~1 dakikada metrik toplanır ve DB'ye yazılır
- Her saat başında AI analizi yapılır, Telegram'a öneri gönderilir
- Gerçek anomali tespit edildiğinde anlık uyarı gönderilir
- Her gece 02:00'de eski veriler sıkıştırılır

### 4. Dashboard'u Aç (Opsiyonel)

```bash
# Ayrı bir terminalde:
python dashboard/app.py
```

Tarayıcıda aç: [http://localhost:5000](http://localhost:5000)

---

## Telegram Akışı

```
[SmartScale] saatlik analiz tetiklenir
    ↓
AI → "scale_up" önerisi üretir
    ↓
Telegram: Metrik özeti + ✅ Onayla / ❌ Reddet butonları
    ↓
Kullanıcı ✅ Onayla'ya basar
    ↓
DO_DRY_RUN=False ise → DigitalOcean resize_droplet() çağrılır
DO_DRY_RUN=True  ise → [DRY RUN] mesajı log'lanır
```

---

## AI Provider Değiştirme

`.env` dosyasında `AI_PROVIDER` değerini değiştir:

```bash
# Groq (varsayılan, ücretsiz katman var)
AI_PROVIDER=groq
GROQ_API_KEY=gsk_...

# OpenAI
AI_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini

# Anthropic Claude
AI_PROVIDER=claude
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-3-haiku-20240307
```

---

## Ayarlanabilir Parametreler

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `COLLECT_INTERVAL_SECONDS` | `10` | Kaç saniyede bir ölçüm |
| `BUFFER_FLUSH_COUNT` | `6` | Kaç ölçüm biriktirince DB'ye yaz |
| `ANOMALY_ZSCORE_THRESHOLD` | `2.5` | Z-score anomali eşiği |
| `DEBOUNCE_COUNT` | `3` | Ardışık kaç anomali = "gerçek" |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

---

## Gereksinimler

- Python 3.11+
- Groq / OpenAI / Anthropic API anahtarı (en az biri)
- Telegram Bot Token + Chat ID
- DigitalOcean API anahtarı (sadece gerçek resize için)

---

## Testler

```bash
# Tüm testleri çalıştır
python -m pytest tests/ -v

# Coverage ile çalıştır
python -m pytest tests/ --cov=.
```

---

## Dashboard API

| Endpoint | Yöntem | Açıklama |
|----------|--------|----------|
| `/` | GET | Ana dashboard sayfası (HTML) |
| `/api/metrics` | GET | Son 24 saatlik metrikler (JSON) |
| `/api/events` | GET | Son olaylar (JSON) |
| `/health` | GET | Sağlık kontrolü |
