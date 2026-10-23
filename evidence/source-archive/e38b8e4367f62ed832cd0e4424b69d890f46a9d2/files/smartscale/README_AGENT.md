# SmartScale — AI Coding Agent İçin Kapsamlı Görev Talimatı

> **Bu dosyayı bir AI coding agent'a (Claude Code, Cursor, Copilot Workspace, vb.) doğrudan yapıştır.**
> Agent bu talimata göre projenin tüm kodunu baştan sona yazacak.
> Önce plan çıkar, onay al, sonra koda başla.

---

## 1. GÖREVİN TANIMI

Aşağıda tam olarak tanımlanan **SmartScale** projesini, belirtilen mimariye ve dosya yapısına **tam uygun** şekilde, **çalışır durumda** bir Python projesi olarak yaz.

### Kritik Kurallar

1. **Önce plan yap**: Dosya yapısını, yazım sırasını ve yaklaşımını bana özetle. Onay verdikten sonra koda başla.
2. **Hiçbir dosyayı atlama**: Belirtilen klasör yapısına birebir uy.
3. **Çalıştırılabilir ol**: Tüm kod `import` edildiğinde veya `python main.py` ile çalıştırıldığında hata vermemeli.
4. **`.env` bağımlılığı**: Hiçbir API key/secret hardcoded olmasın, hepsi `.env`'den okunsun.
5. **dry_run varsayılanı True**: Gerçek VPS resize/droplet işlemleri test modunda kalsın.
6. **Mevcut kodu bozma**: Eğer bu dosyadaki talimatlarla çelişen mevcut kod varsa, bu talimatlar geçerlidir.

---

## 2. PROJE ÖZETİ

**SmartScale**, küçük VPS sunucularında CPU/RAM/disk/network kullanımını izleyen, bu verileri AI modeline (Groq/OpenAI/Claude) yorumlatarak dikey veya yatay ölçekleme önerisi üreten, Telegram/Discord/Slack üzerinden onay alıp gerçek aksiyon uygulayabilen bir kaynak yönetim platformudur.

### Temel Özellikler

- **Metrik Toplama**: `psutil` ile CPU, RAM, Disk I/O, Network I/O ve top-3 process verisi (her ~1 dakikada bir)
- **Gürültü Filtresi**: Debounce + threshold tabanlı anomali tespiti
- **AI Analizi**: Groq/OpenAI/Claude API ile akıllı ölçekleme önerisi
- **Bildirim**: Telegram (onay butonlu), Discord, Slack
- **Aksiyon**: DigitalOcean API ile otomatik/ONAYLI droplet resize
- **Dashboard**: Flask ile web arayüzü (Basic Auth korumalı)
- **Housekeeping**: Eski verilerin otomatik özetlenip temizlenmesi

### Teknik Yığın

| Bileşen | Teknoloji |
|---------|-----------|
| Dil | Python 3.11+ |
| Veritabanı | SQLite (dosya tabanlı) |
| AI API | Groq (varsayılan, ücretsiz) / OpenAI / Claude |
| Bildirim | Telegram Bot API, Discord Webhook, Slack Webhook |
| Zamanlama | `schedule` kütüphanesi |
| Metrik | `psutil` |
| Dashboard | Flask |
| Veri İşleme | pandas (housekeeping için) |

---

## 3. DOSYA YAPISI (Birebir Oluştur)

```
smartscale/
├── .env.example                    # Ortam değişkenleri şablonu
├── .env                            # Gerçek ortam değişkenleri (git'e ekleme)
├── requirements.txt                # Python bağımlılıkları
├── README.md                       # Proje dokümantasyonu
├── config.py                       # Merkezi konfigürasyon
├── main.py                         # Ana giriş noktası
├── smartscale.db                   # SQLite veritabanı (otomatik oluşur)
├── smartscale.log                  # Log dosyası (otomatik oluşur)
├── utils/
│   ├── __init__.py                 # SanitizeFilter + sanitize_log_message
├── database/
│   ├── __init__.py
│   ├── schema.sql                  # SQL şeması
│   └── db_manager.py               # Veritabanı CRUD işlemleri
├── collector/
│   ├── __init__.py
│   ├── metrics_collector.py        # psutil ile metrik toplama
│   └── noise_filter.py             # Threshold + debounce filtresi
├── analyzer/
│   ├── __init__.py
│   ├── prompts.py                  # System/User prompt sabitleri
│   └── ai_client.py                # AI API istemcisi (Groq/OpenAI/Claude)
├── notifier/
│   ├── __init__.py                 # Factory fonksiyonları
│   ├── base.py                     # BaseNotifier soyut sınıfı
│   ├── telegram_bot.py             # Telegram bot + onay butonları
│   ├── discord_bot.py              # Discord webhook bildirici
│   └── slack_bot.py                # Slack webhook bildirici
├── actions/
│   ├── __init__.py
│   └── vps_provider.py             # DigitalOcean API aksiyonları
├── housekeeping/
│   ├── __init__.py
│   └── cleanup_job.py              # Eski veri temizleme (pandas)
├── dashboard/
│   ├── app.py                      # Flask web uygulaması
│   └── templates/
│       └── index.html              # Dashboard HTML şablonu
├── dashboard-ui/                   # (Opsiyonel) React frontend
│   └── ...
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_config.py
    ├── test_db_manager.py
    ├── test_metrics_collector.py
    ├── test_noise_filter.py
    ├── test_notifiers.py
    ├── test_vps_provider.py
    ├── test_dashboard.py
    ├── test_security.py
    └── test_integration.py
```

---

## 4. MODÜL BAZINDA DETAYLI GEREKSİNİMLER

### 4.1 `config.py` — Merkezi Konfigürasyon

`.env` dosyasını yükler, tüm ayarları tek bir yerden sağlar.

**Zorunlu Özellikler:**
- `_get(key, default, cast)` — Ortam değişkenini oku ve tipe dönüştür
- `_get_secret(key, default)` — Hassas bilgi için getter (log'larda maskelenir)
- `_mask_value(val)` — Hassas değeri maskele
- `setup_logging()` — Rotating file handler + SanitizeFilter
- `validate_config()` — Zorunlu alanları doğrula, `ConfigValidationError` fırlat
- `ConfigValidationError` — Özel hata sınıfı

**Zorunlu Konfigürasyon Alanları:**

```python
# AI Provider
AI_PROVIDER: str          # "groq" | "openai" | "claude"
GROQ_API_KEY: str
GROQ_MODEL: str           # Varsayılan: "llama-3.3-70b-versatile"
OPENAI_API_KEY: str
OPENAI_MODEL: str         # Varsayılan: "gpt-4o-mini"
ANTHROPIC_API_KEY: str
ANTHROPIC_MODEL: str      # Varsayılan: "claude-haiku-4-5-20251001"

# Telegram
TELEGRAM_BOT_TOKEN: str
TELEGRAM_CHAT_ID: str

# Discord
DISCORD_WEBHOOK_URL: str
DISCORD_BOT_NAME: str     # Varsayılan: "SmartScale"

# Slack
SLACK_WEBHOOK_URL: str
SLACK_CHANNEL: str

# Bildirim Provider
NOTIFICATION_PROVIDER: str  # "telegram" | "discord" | "slack" | "all"

# Mevcut VPS Planı
CURRENT_PLAN_NAME: str
CURRENT_CPU_COUNT: int
CURRENT_RAM_GB: float
CURRENT_MONTHLY_COST_USD: float

# Kullanılabilir Planlar (list of dict)
AVAILABLE_PLANS: list  # [{"name": "s-1vcpu-1gb", "cpu": 1, "ram_gb": 1, "monthly_usd": 6}, ...]

# DigitalOcean
DO_API_KEY: str
DO_DROPLET_ID: str
DO_DRY_RUN: bool          # Varsayılan: True (güvenlik!)
DO_BASE_DROPLET_SIZE: str
DO_LOAD_BALANCER_ID: str
DO_BASE_SNAPSHOT_ID: str
MIN_INSTANCES: int        # Varsayılan: 1
MAX_INSTANCES: int        # Varsayılan: 5

# Veritabanı
DB_PATH: str

# Metrik Toplama
COLLECT_INTERVAL_SECONDS: int   # Varsayılan: 10
BUFFER_FLUSH_COUNT: int         # Varsayılan: 6 (~1 dakika)
HARD_CPU_THRESHOLD: float       # Varsayılan: 85.0
HARD_RAM_THRESHOLD: float       # Varsayılan: 90.0
SCALE_IN_CPU_THRESHOLD: float   # Varsayılan: 20.0
ANOMALY_ZSCORE_THRESHOLD: float # Varsayılan: 2.5
DEBOUNCE_COUNT: int             # Varsayılan: 3

# Dashboard
DASHBOARD_HOST: str
DASHBOARD_PORT: int
DASHBOARD_DEBUG: bool
DASHBOARD_USERNAME: str
DASHBOARD_PASSWORD: str

# Loglama
LOG_LEVEL: str             # "DEBUG" | "INFO" | "WARNING" | "ERROR"
LOG_FILE: str
```

**`validate_config()` Kontrol Listesi:**
- `AI_PROVIDER` geçerli bir değer mi?
- Seçilen provider'ın API key'i tanımlı mı?
- `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` var mı (uyarı)?
- `DO_API_KEY` ve `DO_DROPLET_ID` var mı (uyarı)?
- `COLLECT_INTERVAL_SECONDS` >= 5 mi?
- `BUFFER_FLUSH_COUNT` >= 1 mi?
- `HARD_CPU_THRESHOLD` 1-100 arasında mı?
- `SCALE_IN_CPU_THRESHOLD` < `HARD_CPU_THRESHOLD` mı?
- `DEBOUNCE_COUNT` >= 1 mi?
- `ANOMALY_ZSCORE_THRESHOLD` 1-10 arasında mı?
- `CURRENT_MONTHLY_COST_USD` negatif değil mi?
- `MIN_INSTANCES` >= 1 mi?
- `MAX_INSTANCES` >= `MIN_INSTANCES` mı?
- `DASHBOARD_PORT` 1-65535 arasında mı?
- `DASHBOARD_PASSWORD` tanımlı mı?

---

### 4.2 `database/schema.sql` — Veritabanı Şeması

```sql
-- Ham metrikler: her ~1 dakikada bir satır
CREATE TABLE IF NOT EXISTS raw_metrics (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   INTEGER NOT NULL,
    cpu_avg     REAL,
    cpu_max     REAL,
    ram_avg     REAL,
    ram_max     REAL,
    disk_io     REAL,
    net_io      REAL,
    top_process TEXT
);

-- Saatlik özetler: 48 saatten eski raw veriler buraya taşınır
CREATE TABLE IF NOT EXISTS hourly_summary (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    hour_start  INTEGER NOT NULL,
    cpu_avg     REAL,
    cpu_p95     REAL,
    cpu_max     REAL,
    ram_avg     REAL,
    ram_p95     REAL,
    ram_max     REAL
);

-- Günlük özetler: 90 günden eski saatlik veriler buraya taşınır
CREATE TABLE IF NOT EXISTS daily_summary (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day_start   INTEGER NOT NULL,
    cpu_avg     REAL,
    cpu_max     REAL,
    ram_avg     REAL,
    ram_max     REAL
);

-- Olaylar: AI analizleri, onaylar, aksiyonlar
CREATE TABLE IF NOT EXISTS events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp    INTEGER NOT NULL,
    event_type   TEXT,
    severity     TEXT,
    raw_snapshot TEXT,
    ai_comment   TEXT,
    action_taken TEXT
);

-- İndeksler
CREATE INDEX IF NOT EXISTS idx_raw_metrics_timestamp    ON raw_metrics (timestamp);
CREATE INDEX IF NOT EXISTS idx_hourly_summary_hour      ON hourly_summary (hour_start);
CREATE INDEX IF NOT EXISTS idx_daily_summary_day        ON daily_summary (day_start);
CREATE INDEX IF NOT EXISTS idx_events_timestamp         ON events (timestamp);
```

---

### 4.3 `database/db_manager.py` — Veritabanı Yöneticisi

**Özellikler:**
- Thread-safe SQLite bağlantısı (thread-local connection pool)
- WAL journal mode + busy_timeout
- Context manager ile transaction yönetimi
- `_get_conn()` → context manager, `init_db()` → schema uygula

**Zorunlu Fonksiyonlar:**

```python
def init_db() -> None
def insert_raw_metric(cpu_avg, cpu_max, ram_avg, ram_max, disk_io, net_io, top_process, timestamp=None) -> None
def get_raw_metrics(since_ts, until_ts=None) -> List[Row]
def delete_raw_metrics_before(ts) -> int
def insert_hourly_summary(hour_start, cpu_avg, cpu_p95, cpu_max, ram_avg, ram_p95, ram_max) -> None
def get_hourly_summaries(since_ts, until_ts=None) -> List[Row]
def delete_hourly_summaries_before(ts) -> int
def insert_daily_summary(day_start, cpu_avg, cpu_max, ram_avg, ram_max) -> None
def delete_daily_summaries_before(ts) -> int
def insert_event(event_type, severity, raw_snapshot, ai_comment=None, action_taken=None, timestamp=None) -> None
def get_recent_events(limit=10) -> List[Row]
```

---

### 4.4 `collector/metrics_collector.py` — Metrik Toplayıcı

**Özellikler:**
- `psutil` ile her `COLLECT_INTERVAL_SECONDS` saniyede ölçüm
- Bellekte buffer → `BUFFER_FLUSH_COUNT` ölçüme ulaşınca DB'ye yaz
- `on_flush` callback ile main.py'ye bildirim
- Thread tabanlı, `start()` / `stop()` ile kontrol
- İlk CPU ölçümünü `interval=1` ile ısındır (psutil ilk çağrıda 0 döner)

**Tek Bir Ölçüm (`_collect_single_sample()`):**
- `psutil.cpu_percent(interval=None)` — non-blocking
- `psutil.virtual_memory().percent`
- `psutil.disk_io_counters()` — rate hesapla (MB/s)
- `psutil.net_io_counters()` — rate hesapla (MB/s)
- En yoğun 3 process (CPU'ya göre sıralı)

**Buffer Flush (`_flush_buffer()`):**
- Ortalama ve maks hesapla
- DB'ye `insert_raw_metric()` ile yaz
- `check_thresholds()` ile threshold kontrolü
- `get_action_required()` ile debounce kontrolü
- Anomali bayrağını güncelle

**`MetricsCollector` Sınıfı:**
```python
class MetricsCollector:
    def __init__(self, on_flush=None)
    def start(self) -> None
    def stop(self) -> None
    def _run(self) -> None  # Ana döngü (thread içinde)
```

---

### 4.5 `collector/noise_filter.py` — Gürültü Filtresi

**Fonksiyonlar:**

```python
def check_thresholds(cpu_avg: float, ram_avg: float) -> str:
    """
   cpu >= HARD_CPU_THRESHOLD veya ram >= HARD_RAM_THRESHOLD → "high"
    cpu <= SCALE_IN_CPU_THRESHOLD → "low"
    diğer → "normal"
    """

def get_action_required(history: List[str], required_count=None) -> str:
    """
    Debounce mantığı:
    - Son `required_count` (DEBOUNCE_COUNT) ölçümün hepsi "high" → "scale_out"
    - Son `required_count` ölçümün hepsi "low" → "scale_in"
    - Diğer → "no_action"
    """
```

---

### 4.6 `analyzer/prompts.py` — AI Prompt Şablonları

**Bu dosya salt string sabitleri içerir, hiçbir iş mantığı yoktur.**

```python
SYSTEM_PROMPT = """Sen bir VPS sunucu kaynak yönetimi uzmanısın. Görevin, sana verilen
sunucu metriklerini ve bağlamsal bilgiyi analiz ederek, sunucunun
mevcut planının (CPU/RAM) doğru boyutta olup olmadığına dair
gerekçeli bir öneri sunmaktır.

KURALLAR:
1. Sadece anlık bir spike'a göre karar verme. Sana verilen veri zaten
   gürültü filtresinden geçmiş (debounce uygulanmış), yani gördüğün
   yüksek/düşük kullanım gerçek bir trenddir — ama yine de "çalışan
   process" bilgisine bakarak bunun geçici bir iş (batch job, yedekleme
   vb.) mi yoksa kalıcı bir ihtiyaç mı olduğunu değerlendir.
2. Geçmiş 7 günlük saatlik pattern verisine bakarak, eğer belirli
   saatlerde tekrar eden bir yoğunluk/azlık varsa bunu öngörü olarak
   belirt (örn. "her gün 14:00-16:00 arası yoğunluk artıyor").
3. Önerini her zaman şu seçeneklerden biriyle ver:
   "scale_up", "scale_down", "no_action".
4. Eğer "scale_up" veya "scale_down" öneriyorsan, mutlaka:
   - Gerekçeni 1-2 cümlede açıkla.
   - Önerinin ne kadar güvenilir olduğunu belirt (confidence:
     "low" / "medium" / "high").
   - Tahmini aylık maliyet etkisini hesapla (verilen fiyat tablosuna göre).
5. Eğer veri yetersiz veya belirsizse, "no_action" öner ve nedenini açıkla
   — riskli bir tahminde bulunma.
6. SADECE belirtilen JSON formatında cevap ver. Açıklama, markdown,
   kod bloğu (```), veya ek metin EKLEME. Sadece geçerli JSON döndür.

ÇIKIŞ FORMATI (zorunlu):
{
  "action": "scale_up" | "scale_down" | "no_action",
  "confidence": "low" | "medium" | "high",
  "reasoning": "kısa, net gerekçe (Türkçe, 1-2 cümle)",
  "predicted_pattern": "varsa tekrarlayan bir pattern tespiti, yoksa null",
  "estimated_monthly_cost_impact_usd": sayı,
  "recommended_plan": "önerilen yeni plan adı/boyutu"
}"""
```

**USER_PROMPT_TEMPLATE:**
```python
USER_PROMPT_TEMPLATE = """## Anlık Sunucu Durumu

**Mevcut Plan:** {current_plan_name}
- vCPU: {current_cpu}
- RAM: {current_ram} GB
- Aylık Maliyet: ${current_monthly_cost}

---

## Son 1 Saatlik Metrikler (gürültü filtreli)

| Metrik     | Ortalama  | Maksimum  |
|------------|-----------|-----------|
| CPU        | {cpu_avg:.1f}%   | {cpu_max:.1f}%   |
| RAM        | {ram_avg:.1f}%   | {ram_max:.1f}%   |

**En Yoğun 3 Process:**
{top_processes}

---

## Geçmiş 7 Günlük Saatlik Pattern Özeti

{historical_pattern_summary}

---

## Son Önemli Olaylar

{recent_events}

---

## Mevcut Plan Seçenekleri ve Fiyatlar

{available_plans_with_prices}

---

Yukarıdaki verilere göre bir ölçekleme önerisi üret.
Yalnızca belirtilen JSON formatında yanıt ver, başka metin ekleme."""
```

**Placeholder'lar:** `current_plan_name, current_cpu, current_ram, current_monthly_cost, cpu_avg, cpu_max, ram_avg, ram_max, top_processes, historical_pattern_summary, recent_events, available_plans_with_prices`

---

### 4.7 `analyzer/ai_client.py` — AI İstemcisi

**Özellikler:**
- Groq, OpenAI, Claude API desteği (provider abstraction)
- Exponential backoff retry (3 deneme, 2s → 4s → 8s)
- Rate limiting (dakikada max 10 çağrı)
- JSON parse temizliği (markdown kod bloklarını temizle)
- **JSON doğrulama** (action ve recommended_plan kontrolü)
- Fallback yanıtı (tüm denemeler başarısız olursa)

**`_FALLBACK_RESPONSE`:**
```python
{
    "action": "no_action",
    "confidence": "low",
    "reasoning": "AI cevabı alınamadı veya parse edilemedi.",
    "predicted_pattern": None,
    "estimated_monthly_cost_impact_usd": 0,
    "recommended_plan": config.CURRENT_PLAN_NAME,
}
```

**Zorunlu Fonksiyonlar:**

```python
def _check_rate_limit() -> bool
def _get_backoff_delay(attempt: int) -> float
def _build_user_prompt(metrics: Dict) -> str
def _parse_json_response(raw_text: str) -> Optional[Dict]
def _validate_ai_response(parsed: Dict) -> bool  # YENİ: JSON doğrulama
def _call_groq(messages: list) -> str
def _call_openai(messages: list) -> str
def _call_claude(messages: list, system: str) -> str
def get_ai_recommendation(metrics: Dict, provider: Optional[str] = None) -> Dict
```

**`_validate_ai_response()` Kritik — Bunu Ekle:**
```python
def _validate_ai_response(parsed: Dict) -> bool:
    """
    AI yanıtını doğrular:
    - action değeri ["scale_up", "scale_down", "no_action"] içinde olmalı
    - scale_up/scale_down ise recommended_plan AVAILABLE_PLANS'daki bir name olmalı
    - confidence ["low", "medium", "high"] içinde olmalı
    - estimated_monthly_cost_impact_usd sayı olmalı
    """
    action = parsed.get("action")
    if action not in ("scale_up", "scale_down", "no_action"):
        return False

    confidence = parsed.get("confidence")
    if confidence not in ("low", "medium", "high"):
        return False

    if action in ("scale_up", "scale_down"):
        recommended_plan = parsed.get("recommended_plan")
        available_plan_names = [p["name"] for p in config.AVAILABLE_PLANS]
        if recommended_plan not in available_plan_names:
            return False

    cost = parsed.get("estimated_monthly_cost_impact_usd")
    if not isinstance(cost, (int, float)):
        return False

    return True
```

**`get_ai_recommendation()` Akışı:**
1. Rate limit kontrolü
2. Provider seçimi (config.AI_PROVIDER veya parametre)
3. User prompt oluştur (`_build_user_prompt`)
4. Mesaj listesini hazırla (system + user)
5. Exponential backoff ile deneme (max 3)
6. Her denemede: API çağrısı → JSON parse → **doğrulama**
7. Başarısız olursa fallback yanıtı
8. Sonucu `events` tablosuna kaydet
9. Log'la ve sonucu döndür

---

### 4.8 `notifier/base.py` — Soyut Bildirici Sınıfı

```python
class BaseNotifier(ABC):
    def __init__(self, name: str)
    def send(self, message: str, buttons: Optional[List[Dict]] = None) -> bool  # abstract
    def send_with_buttons(self, message: str, buttons: List[Dict]) -> bool
    def format_metrics(self, metrics: Dict, recommendation: Dict) -> str
```

---

### 4.9 `notifier/telegram_bot.py` — Telegram Bot

**Özellikler:**
- `python-telegram-bot` v20+ (async API)
- Inline "✅ Onayla" / "❌ Reddet" butonları
- Callback handler → `vps_provider.execute_action()` çağırır
- Thread-safe `send_recommendation()` metodu
- `SmartScaleBot` sınıfı + `TelegramNotifier(BaseNotifier)` uyumluluk

**`_format_message()` Formatı:**
```
🖥 SmartScale — Kaynak Analizi

Mevcut Plan: {plan}
  CPU ort: %X  maks: %Y
  RAM ort: %X  maks: %Y

{emoji} Öneri: {action}
{emoji} Güven: {confidence}
📋 Gerekçe: {reasoning}

🔮 Öngörülen Pattern: {pattern}
💰 Tahmini Maliyet Etkisi: ${cost}/ay
🎯 Önerilen Plan: {recommended_plan}
```

**Callback Akışı:**
1. `approve` basıldı → `execute_action(action, recommended_plan, metrics)`
2. Sonucu `events` tablosuna kaydet
3. Mesajı "Aksiyon tamamlandı" olarak güncelle
4. `reject` basıldı → Sadece log + mesajı güncelle

---

### 4.10 `notifier/discord_bot.py` ve `notifier/slack_bot.py`

Her ikisi de `BaseNotifier`'dan türetilmiş, `send()` metodunu implemente eden basit webhook bildiricileri.

- **Discord**: `DISCORD_WEBHOOK_URL`'ye POST (embed formatı)
- **Slack**: `SLACK_WEBHOOK_URL`'ye POST (block kit formatı)

---

### 4.11 `actions/vps_provider.py` — VPS Aksiyon Yöneticisi

> ⚠️ **KRİTİK DÜZELTME**: Bu dosyada power-off → resize → power-on akışı uygulanmalıdır. DigitalOcean'da dikey ölçekleme (CPU/RAM artırma/azaltma) droplet açıkken çalışmaz.

**Özellikler:**
- DigitalOcean API v2
- DRY_RUN modu (varsayılan True)
- Horizontal scaling: Scale Out (yeni droplet) + Scale In (droplet sil)
- **Dikey ölçekleme için**: power_off → wait → resize → wait → power_on

**Yardımcı Fonksiyonlar:**
```python
def _do_headers() -> Dict[str, str]
def get_droplet_info(droplet_id: str) -> Dict
def get_action_status(action_id: int) -> str
def _wait_for_droplet_active(droplet_id: int, timeout=300, poll_interval=10) -> Tuple[bool, str]
def _wait_for_action_completion(action_id: int, timeout=300, poll_interval=10) -> Tuple[bool, str]
```

**Power-Off / Power-On Fonksiyonları (YENİ):**
```python
def shutdown_droplet(droplet_id: str) -> int:
    """
    Droplet'i nazikçe kapatır (DO API: /actions with type: "shutdown").
    Action ID döndürür.
    Raises: RuntimeError, requests.HTTPError
    """

def power_on_droplet(droplet_id: str) -> int:
    """
    Droplet'i tekrar açar (DO API: /actions with type: "power_on").
    Action ID döndürür.
    Raises: RuntimeError, requests.HTTPError
    """

def resize_droplet(droplet_id: str, new_size_slug: str) -> int:
    """
    Droplet boyutunu değiştirir (DO API: /actions with type: "resize").
    Droplet KAPALI olmalı, aksi halde hata döner.
    Action ID döndürür.
    Raises: RuntimeError, requests.HTTPError
    """
```

**Dikey Ölçekleme Akışı (`_do_vertical_resize()`):**
```
1. shutdown_droplet(droplet_id)
   → Telegram: "🔌 Sunucu kapatılıyor..."
2. _wait_for_action_completion(action_id) veya _wait_for_droplet_status("off")
   → Telegram: "⏳ Sunucu kapatılana kadar bekleniyor..."
3. resize_droplet(droplet_id, new_size_slug)
   → Telegram: "🔧 Sunucu yeniden boyutlandırılıyor: {new_size}"
4. _wait_for_action_completion(action_id)
   → Telegram: "⏳ Boyutlandırma tamamlanıyor..."
5. power_on_droplet(droplet_id)
   → Telegram: "⚡ Sunucu tekrar açılıyor..."
6. _wait_for_droplet_active(droplet_id)
   → Telegram: "✅ Sunucu aktif! Yeni boyut: {new_size}"
```

**Rollback:** Herhangi bir adımda hata olursa, droplet kapalı kalmaması için `power_on_droplet()` çağrılmalı.

**Horizontal Scaling Fonksiyonları:**
```python
def create_droplet_from_snapshot(snapshot_id=None, name_suffix=None) -> Dict
def add_droplet_to_load_balancer(droplet_id: int, lb_id=None) -> None
def list_lb_droplets(lb_id=None) -> List[Dict]
def remove_droplet_from_load_balancer(droplet_id: int, lb_id=None) -> None
def delete_droplet(droplet_id: int) -> None
```

**`execute_action()` Ana Giriş Noktası:**
```python
def execute_action(
    action: str,                    # "scale_out" | "scale_in" | "scale_up" | "scale_down" | "no_action"
    metrics: Optional[Dict] = None,
    notify: Optional[Callable] = None,
    recommended_plan: Optional[str] = None,
) -> str
```

**DRY_RUN Modu:** Tüm fonksiyonlar `config.DO_DRY_RUN=True` iken sadece log yazmalı, gerçek API çağrısı yapmamalı.

---

### 4.12 `housekeeping/cleanup_job.py` — Veri Temizleme

**pandas** kullanarak:

1. **raw_metrics → hourly_summary**: 48 saatten eski kayıtları saatlik gruba ayır, istatistik hesapla (mean, p95, max), hourly_summary'ye yaz, raw_metrics'ten sil.
2. **hourly_summary → daily_summary**: 90 günden eski kayıtları günlük gruba ayır, istatistik hesapla, daily_summary'ye yaz, hourly_summary'den sil.
3. **events tablosuna dokunma.**

```python
def run_cleanup() -> None
```

---

### 4.13 `dashboard/app.py` — Flask Web Dashboard

**Endpoint'ler:**
- `GET /` → Ana sayfa (son 24 saatlik metrikler + son 10 event)
- `GET /api/metrics` → Son 24 saatlik metrikler (JSON)
- `GET /api/events` → Son olaylar (JSON)
- `GET /health` → Sağlık kontrolü (auth gerektirmez)
- `GET /login` → Giriş sayfası
- `POST /login` → Giriş işlemi

**Güvenlik:**
- Basic HTTP Authentication (`.env`'den DASHBOARD_USERNAME/PASSWORD)
- `/health` endpoint'i auth gerektirmez
- `secrets.compare_digest()` ile timing attack koruması
- `app.secret_key = secrets.token_hex(32)`

**CORS:** Sadece same-origin ve localhost isteklerine izin ver.

---

### 4.14 `main.py` — Ana Giriş Noktası

**Başlatma Sırası:**
1. `config.setup_logging()`
2. `config.validate_config()`
3. `db_manager.init_db()`
4. `MetricsCollector(on_flush=_on_metrics_flush).start()`
5. `schedule.every().hour.at(":00").do(_hourly_analysis)`
6. `schedule.every().day.at("02:00").do(_nightly_cleanup)`
7. Telegram bot thread'ini başlat
8. `_run_schedule_loop(stop_event)` — sonsuz döngü

**`_on_metrics_flush()` Callback:**
- Son metriği global `_last_metrics`'e kaydet
- Eğer `action_required` "scale_out" veya "scale_in" ise → AI'a sormadan direkt bildirim gönder

**`_hourly_analysis()`:**
- Son metrik özetini al
- `get_ai_recommendation(metrics)` çağır
- Tüm platformlara bildirim gönder

**Signal Handling:** SIGINT/SIGTERM → collector'ı durdur, temiz çık.

---

### 4.15 `utils/__init__.py` — Log Filtresi

```python
def sanitize_log_message(message: str) -> str
class SanitizeFilter:
    def filter(self, record) -> True
```

API key'leri, token'ları regex ile maskeler:
- Groq: `gsk_...`
- OpenAI: `sk-...`
- Anthropic: `sk-ant-...`
- Telegram: `bot:XXXXX/XXXXXXXX`
- DigitalOcean: `dop_v1_...`

---

### 4.16 `notifier/__init__.py` — Factory Fonksiyonları

```python
def create_notifier(provider: Optional[str] = None) -> BaseNotifier
def create_all_notifiers() -> List[BaseNotifier]
def notify_recommendation(metrics, recommendation=None, provider=None) -> bool
```

`NOTIFICATION_PROVIDER` "all" ise tüm aktif bildiricilere gönder.

---

## 5. `.env.example` Şablonu

```bash
# ── Groq API ──────────────────────────
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile

# ── AI Provider (groq | openai | claude) ──────
AI_PROVIDER=groq

# OpenAI (isteğe bağlı)
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini

# Anthropic Claude (isteğe bağlı)
ANTHROPIC_API_KEY=your_anthropic_api_key_here
ANTHROPIC_MODEL=claude-haiku-4-5-20251001

# ── Telegram Bot ──────────────────────
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_CHAT_ID=your_telegram_chat_id_here

# ── Discord (isteğe bağlı) ────────────
DISCORD_WEBHOOK_URL=
DISCORD_BOT_NAME=SmartScale

# ── Slack (isteğe bağlı) ──────────────
SLACK_WEBHOOK_URL=
SLACK_CHANNEL=

# ── Bildirim Provider ─────────────────
NOTIFICATION_PROVIDER=telegram

# ── DigitalOcean API ──────────────────
DO_API_KEY=your_digitalocean_api_key_here
DO_DROPLET_ID=your_droplet_id_here
DO_DRY_RUN=True
DO_BASE_DROPLET_SIZE=s-1vcpu-1gb
DO_LOAD_BALANCER_ID=
DO_BASE_SNAPSHOT_ID=
MIN_INSTANCES=1
MAX_INSTANCES=5

# ── Mevcut VPS Planı ──────────────────
CURRENT_PLAN_NAME=Basic-1vCPU-1GB
CURRENT_CPU_COUNT=1
CURRENT_RAM_GB=1
CURRENT_MONTHLY_COST_USD=6

# ── Veritabanı ────────────────────────
DB_PATH=smartscale.db

# ── Metrik Toplama ────────────────────
COLLECT_INTERVAL_SECONDS=10
BUFFER_FLUSH_COUNT=6
HARD_CPU_THRESHOLD=85.0
HARD_RAM_THRESHOLD=90.0
SCALE_IN_CPU_THRESHOLD=20.0
ANOMALY_ZSCORE_THRESHOLD=2.5
DEBOUNCE_COUNT=3

# ── Dashboard ─────────────────────────
DASHBOARD_HOST=0.0.0.0
DASHBOARD_PORT=5000
DASHBOARD_DEBUG=False
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD=your_secure_password_here

# ── Loglama ───────────────────────────
LOG_LEVEL=INFO
LOG_FILE=smartscale.log
```

---

## 6. `requirements.txt`

```
psutil>=5.9.0,<6.0.0
requests>=2.31.0,<3.0.0
python-telegram-bot>=20.7,<21.0
python-dotenv>=1.0.0,<2.0.0
schedule>=1.2.0,<2.0.0
flask>=3.0.0,<4.0.0
pandas>=2.0.0,<3.0.0
```

---

## 7. KOD KALİTESİ VE GÜVENLİK BEKLENTİLERİ

### 7.1 Genel Kod Kalitesi
- Her fonksiyona **docstring** ekle (Args, Returns, Raises bölümleri)
- `print()` yerine **`logging`** modülü kullan
- `try/except` her dış API çağrısında olmalı — sessizce çökmesin
- **Type hints** (`typing` modülünden) her fonksiyonda olmalı
- Modül docstring'leri dosyanın başında olmalı

### 7.2 Güvenlik
- Hiçbir API key/secret **hardcoded** olmasın
- Tüm hassas bilgiler `.env`'den okunsun
- Log'larda hassas bilgi **maskelensin** (SanitizeFilter)
- Dashboard'da **Basic Auth** zorunlu
- `DO_DRY_RUN` varsayılan olarak `True` olsun
- `secrets.compare_digest()` ile timing attack koruması

### 7.3 Hata Yönetimi
- Tüm API çağrılarında `try/except` → log'la → kullanıcıya bildir
- AI yanıtı parse edilemezse → fallback yanıtı dön
- VPS aksiyonu başarısız olursa → rollback dene (droplet'i tekrar aç)
- Veritabanı hatası → session rollback

### 7.4 Rate Limiting & Retry
- AI API için: exponential backoff (2s → 4s → 8s), max 3 deneme
- Rate limit: dakikada max 10 çağrı
- 429 HTTP hatası → daha uzun bekleme

---

## 8. TEST GEREKSİNİMLERİ

Her modül için `tests/` altında test dosyaları oluştur:

| Dosya | Ne Test Eder |
|-------|-------------|
| `test_config.py` | Config yükleme, validate_config, _get, _get_secret |
| `test_db_manager.py` | CRUD işlemleri, transaction, thread safety |
| `test_metrics_collector.py` | Buffer flush, sample collection, callback |
| `test_noise_filter.py` | Threshold hesaplama, debounce mantığı |
| `test_notifiers.py` | Mesaj formatı, BaseNotifier interface |
| `test_vps_provider.py` | DRY_RUN modu, scale out/in mantığı |
| `test_dashboard.py` | Route'lar, auth, API yanıtları |
| `test_security.py` | Log sanitization, auth koruması |
| `test_integration.py` | Modüller arası haberleşme |

**Test Araçları:** `pytest`, `unittest.mock`

---

## 9. ÇALIŞTIRMA ADIMLARI

```bash
# 1. Bağımlılıkları kur
pip install -r requirements.txt

# 2. .env dosyasını oluştur
cp .env.example .env
# .env dosyasını doldur (AI key, Telegram token, DO key)

# 3. Ana uygulamayı çalıştır
python main.py

# 4. Dashboard'u ayrı çalıştır (opsiyonel)
python dashboard/app.py

# 5. Testleri çalıştır
pytest tests/ -v
```

---

## 10. TESLİM KONTROL LİSTESİ

Agent kodu bitirdikten sonra şu kontrol listesini uygula:

- [ ] Tüm dosyalar oluşturuldu mu? (3. maddedeki listeyi kontrol et)
- [ ] `.env.example` tüm alanları içeriyor mu?
- [ ] `requirements.txt` eksik kütüphane var mı?
- [ ] `config.py` `validate_config()` tüm kontrolleri yapıyor mu?
- [ ] `ai_client.py` `_validate_ai_response()` var mı?
- [ ] `vps_provider.py` power-off → resize → power-on akışı var mı?
- [ ] `vps_provider.py` DRY_RUN True iken gerçek API çağrısı yapmıyor mu?
- [ ] `prompts.py` system prompt talimatla birebir aynı mı?
- [ ] `main.py` signal handling (SIGINT/SIGTERM) var mı?
- [ ] `dashboard/app.py` Basic Auth koruması var mı?
- [ ] `utils/__init__.py` SanitizeFilter var mı?
- [ ] Tüm fonksiyonlarda docstring var mı?
- [ ] Hiçbir API key hardcoded değil mi?
- [ ] `pytest tests/ -v` çalıştırılabilir mi?

---

## 11. EKİP VE GÖREV DAĞILIMI

Bu proje 4 kişilik ekip için tasarlanmıştır. Her kişi kendi modülü üzerinde çalışır:

| Kişi | Sorumluluk | Modüller |
|------|-----------|----------|
| Kişi 1 | Veri toplama + veritabanı | `collector/`, `database/`, `utils/` |
| Kişi 2 | AI analiz katmanı | `analyzer/` (prompts, ai_client) |
| Kişi 3 | Bildirim + aksiyon | `notifier/`, `actions/` |
| Kişi 4 | Dashboard + housekeeping + entegrasyon | `dashboard/`, `housekeeping/`, `main.py`, `config.py` |

### Git Workflow
- Herkes kendi branch'inde çalışsın: `feature/collector`, `feature/ai-client`, `feature/notifier`, `feature/dashboard`
- Pull Request + en az 1 kişi review kuralı
- `main` branch'e direkt push yasak
- **Özellikle `actions/vps_provider.py` dosyasında 2 kişi onayı şart**

---

## 12. FAZ 2 — PLATFORM GENİŞLETME (İsteğe Bağlı)

Bu özellikler projeyi "script"ten "platform"a çevirir. İlk tamamlandıktan sonra eklenir:

### 12.1 Multi-Tenant Yapı
- Kullanıcı tablosu (users): username, telegram_chat_id, do_api_key
- Her kullanıcının kendi ayarları ve sunucuları
- Dashboard'da çoklu sunucu görünümü

### 12.2 Multi-Cloud Desteği
- Hetzner API adaptörü
- Vultr API adaptörü
- AWS EC2 adaptörü (opsiyonel)
- Tümü `BaseProvider` soyut sınıfından türetilmiş

### 12.3 Haftalık Rapor
- Her Pazar otomatik PDF rapor
- "Bu hafta X tasarruf edildi / edilebilirdi"
- Email veya Telegram'a gönderim

### 12.4 CI/CD Pipeline
- GitHub Actions ile her PR'da otomatik test
- Linting (ruff/black)
- Type checking (mypy)

---

*Bu dosya AI coding agent'a verildiğinde, projenin tüm kodu eksiksiz olarak yazılacaktır.*
