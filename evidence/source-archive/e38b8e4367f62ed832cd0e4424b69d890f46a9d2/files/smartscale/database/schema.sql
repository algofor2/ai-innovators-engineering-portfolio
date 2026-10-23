-- schema.sql — SmartScale Veritabanı Şeması
-- SQLite uyumlu; db_manager.py tarafından uygulama başlangıcında çalıştırılır.

-- Sunucular tablosu (Çoklu sunucu yönetimi için)
CREATE TABLE IF NOT EXISTS servers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    server_key  TEXT UNIQUE NOT NULL,    -- Benzersiz sunucu kimliği/token'ı
    name        TEXT NOT NULL,           -- Sunucu adı (örn: "Production-Web-01")
    provider    TEXT DEFAULT 'digitalocean', -- Provider ("digitalocean", "aws", "hetzner", "local")
    ip_address  TEXT,                    -- IP Adresi
    status      TEXT DEFAULT 'active',   -- "active" | "inactive"
    created_at  INTEGER NOT NULL         -- Kayıt tarihi (epoch)
);

-- Ham metrikler: her ~1 dakikada bir satır eklenir.
CREATE TABLE IF NOT EXISTS raw_metrics (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id   INTEGER NOT NULL DEFAULT 1, -- Sunucu referansı
    timestamp   INTEGER NOT NULL,       -- Unix epoch (saniye)
    cpu_avg     REAL,                   -- Örnekleme periyodunun CPU ortalaması (%)
    cpu_max     REAL,                   -- Örnekleme periyodunun CPU maksimumu (%)
    ram_avg     REAL,                   -- RAM ortalaması (%)
    ram_max     REAL,                   -- RAM maksimumu (%)
    disk_io     REAL,                   -- Toplam disk I/O (MB/s ortalaması)
    net_io      REAL,                   -- Toplam network I/O (MB/s ortalaması)
    top_process TEXT,                   -- JSON: en yoğun 3 process [{name, cpu, mem}]
    FOREIGN KEY(server_id) REFERENCES servers(id)
);

-- Saatlik özetler: raw_metrics'ten türetilir, 48 saatten eski raw veriler buraya taşınır.
CREATE TABLE IF NOT EXISTS hourly_summary (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id   INTEGER NOT NULL DEFAULT 1,
    hour_start  INTEGER NOT NULL,       -- Unix epoch (o saatin başı)
    cpu_avg     REAL,
    cpu_p95     REAL,                   -- 95. persentil
    cpu_max     REAL,
    ram_avg     REAL,
    ram_p95     REAL,
    ram_max     REAL,
    FOREIGN KEY(server_id) REFERENCES servers(id)
);

-- Günlük özetler: hourly_summary'den türetilir, 90 günden eski saatlik veriler buraya taşınır.
CREATE TABLE IF NOT EXISTS daily_summary (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id   INTEGER NOT NULL DEFAULT 1,
    day_start   INTEGER NOT NULL,       -- Unix epoch (o günün başı, UTC 00:00)
    cpu_avg     REAL,
    cpu_max     REAL,
    ram_avg     REAL,
    ram_max     REAL,
    FOREIGN KEY(server_id) REFERENCES servers(id)
);

-- Önemli olaylar: AI analizleri, onaylar, alınan aksiyonlar.
CREATE TABLE IF NOT EXISTS events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id    INTEGER NOT NULL DEFAULT 1,
    timestamp    INTEGER NOT NULL,      -- Unix epoch
    event_type   TEXT,                  -- "ai_analysis" | "user_approved" | "action_taken" | "alert"
    severity     TEXT,                  -- "info" | "warning" | "critical"
    raw_snapshot TEXT,                  -- O anki metrik özeti (JSON)
    ai_comment   TEXT,                  -- AI'ın tam JSON çıktısı
    action_taken TEXT,                  -- Gerçekten yapılan aksiyon (varsa)
    FOREIGN KEY(server_id) REFERENCES servers(id)
);

-- Sorgulama hızlandırıcı indeksler
CREATE INDEX IF NOT EXISTS idx_raw_metrics_timestamp    ON raw_metrics (timestamp);
CREATE INDEX IF NOT EXISTS idx_raw_metrics_server       ON raw_metrics (server_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_hourly_summary_hour      ON hourly_summary (hour_start);
CREATE INDEX IF NOT EXISTS idx_daily_summary_day        ON daily_summary (day_start);
CREATE INDEX IF NOT EXISTS idx_events_timestamp         ON events (timestamp);
CREATE INDEX IF NOT EXISTS idx_events_server            ON events (server_id, timestamp);

