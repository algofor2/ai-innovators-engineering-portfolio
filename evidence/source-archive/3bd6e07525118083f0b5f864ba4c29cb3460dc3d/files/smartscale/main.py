"""
main.py — SmartScale Ana Giriş Noktası

Tüm modülleri birleştirir ve üç paralel görevi başlatır:
  1. Metrik toplama  → MetricsCollector (thread, sürekli)
  2. AI analizi      → her saat başı schedule ile tetiklenir
  3. Housekeeping    → her gece 02:00'de schedule ile tetiklenir
  4. Telegram bot    → ayrı bir thread'de polling döngüsü çalışır

Çalıştırma:
    python main.py
"""

import logging
import signal
import sys
import threading
import time

import schedule

import config
from database import db_manager
from collector.metrics_collector import MetricsCollector
from analyzer.ai_client import get_ai_recommendation
from housekeeping.cleanup_job import run_cleanup
from notifier import notify_recommendation, create_all_notifiers

logger = logging.getLogger(__name__)

# ── Global: son metrik özeti (AI analizi için kullanılır) ─────────────────────
_last_metrics: dict = {}
_last_metrics_lock = threading.Lock()

# ── Global: Telegram bot nesnesi ─────────────────────────────────────────────
_bot = None  # notifier.telegram_bot.SmartScaleBot


# ── Callback: her flush'ta çağrılır ──────────────────────────────────────────

def _on_metrics_flush(summary: dict) -> None:
    """
    MetricsCollector'dan her dakika çağrılır; son metriği depolar.

    Args:
        summary: Metrik özeti (cpu_avg, ram_avg, is_real_anomaly vb.).
    """
    with _last_metrics_lock:
        _last_metrics.update(summary)

    # Gerçek anomali varsa anlık uyarı gönder (tüm platformlara)
    if summary.get("is_real_anomaly"):
        logger.warning("Gerçek anomali tespit edildi! Bildirim gönderiliyor...")
        try:
            rec = get_ai_recommendation(summary)
            # Multi-platform bildirim: Telegram varsa _bot ile, diğerleri notify_recommendation ile
            if _bot is not None:
                _bot.send_recommendation(summary, rec)
            # Discord/Slack varsa onlara da gönder
            notify_recommendation(summary, rec)
        except Exception as exc:
            logger.error("Anomali uyarısı gönderilemedi: %s", exc, exc_info=True)


# ── Zamanlanmış Görev: Saatlik AI Analizi ────────────────────────────────────

def _hourly_analysis() -> None:
    """
    Her saat başı çalışır. Son metrik özetini alır, AI'ya gönderir
    ve sonucu tüm platformlara iletir.
    """
    with _last_metrics_lock:
        metrics = dict(_last_metrics)

    if not metrics:
        logger.info("Saatlik analiz: henüz metrik verisi yok, atlanıyor.")
        return

    logger.info("Saatlik AI analizi başlatılıyor...")
    try:
        recommendation = get_ai_recommendation(metrics)
        # Tüm platformlara bildirim gönder
        notify_recommendation(metrics, recommendation)
        logger.info("Saatlik analiz bildirimi gönderildi.")
    except Exception as exc:
        logger.error("Saatlik analiz hatası: %s", exc, exc_info=True)


# ── Zamanlanmış Görev: Gece Housekeeping ─────────────────────────────────────

def _nightly_cleanup() -> None:
    """
    Her gece 02:00'de çalışır. Eski metrikleri özetleyip temizler.
    """
    logger.info("Gece temizliği başlatılıyor...")
    try:
        run_cleanup()
    except Exception as exc:
        logger.error("Housekeeping hatası: %s", exc, exc_info=True)


# ── Schedule Döngüsü (thread) ─────────────────────────────────────────────────

def _run_schedule_loop(stop_event: threading.Event) -> None:
    """
    schedule görevlerini çalıştıran thread fonksiyonu.

    Args:
        stop_event: Durdurma sinyali için Event nesnesi.
    """
    while not stop_event.is_set():
        try:
            schedule.run_pending()
        except Exception as exc:
            logger.error("schedule döngüsü hatası: %s", exc, exc_info=True)
        stop_event.wait(timeout=1)


# ── Telegram Bot Thread ───────────────────────────────────────────────────────

def _run_telegram_bot() -> None:
    """
    Telegram bot polling'ini çalıştıran thread fonksiyonu.
    Bot token yoksa sessizce atlar.
    """
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        logger.warning(
            "TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlı değil. "
            "Bot devre dışı."
        )
        return

    try:
        from notifier.telegram_bot import SmartScaleBot
        global _bot
        _bot = SmartScaleBot()
        logger.info("Telegram bot thread'i başlatılıyor...")
        _bot.run()  # Sonsuz polling — thread içinde bloklar
    except Exception as exc:
        logger.error("Telegram bot başlatılamadı: %s", exc, exc_info=True)


# ── Temiz Kapatma ─────────────────────────────────────────────────────────────

def _make_signal_handler(stop_event: threading.Event, collector: MetricsCollector):
    """
    SIGINT / SIGTERM sinyallerini yakalayan handler üretir.

    Args:
        stop_event: Schedule döngüsünü durdurmak için.
        collector: MetricsCollector nesnesi.

    Returns:
        signal handler fonksiyonu.
    """
    def handler(signum, frame):
        logger.info("Kapatma sinyali alındı (%s). Durduruluyor...", signum)
        stop_event.set()
        collector.stop()
        sys.exit(0)
    return handler


# ── Ana Fonksiyon ─────────────────────────────────────────────────────────────

def main() -> None:
    """
    Uygulamanın ana giriş noktası.

    Başlatma sırası:
      1. Logging konfigürasyonu
      2. Veritabanı başlatma
      3. MetricsCollector başlatma (thread)
      4. schedule görevlerini kaydetme
      5. Telegram bot thread'ini başlatma
      6. Schedule döngüsü (ana thread'de sonsuz döngü)
    """
    config.setup_logging()
    logger.info("=" * 60)
    logger.info("SmartScale başlatılıyor...")
    logger.info("=" * 60)

    # 0. Config doğrulama
    try:
        config.validate_config()
        logger.info("Yapılandırma doğrulandı.")
    except config.ConfigValidationError as exc:
        logger.critical("Yapılandırma hatası: %s", exc)
        sys.exit(1)

    # 1. Veritabanı
    db_manager.init_db()

    # 2. MetricsCollector
    collector = MetricsCollector(on_flush=_on_metrics_flush)
    collector.start()

    # 3. Kapatma sinyalleri için stop event
    stop_event = threading.Event()
    signal.signal(signal.SIGINT,  _make_signal_handler(stop_event, collector))
    signal.signal(signal.SIGTERM, _make_signal_handler(stop_event, collector))

    # 4. Schedule görevlerini kaydet
    schedule.every().hour.at(":00").do(_hourly_analysis)
    schedule.every().day.at("02:00").do(_nightly_cleanup)
    logger.info("Zamanlanmış görevler kaydedildi: saatlik analiz + gece 02:00 temizlik.")

    # 5. Telegram bot'u ayrı thread'de başlat
    bot_thread = threading.Thread(
        target=_run_telegram_bot,
        name="TelegramBot",
        daemon=True,
    )
    bot_thread.start()

    # 6. Schedule döngüsü — stop_event set edilene kadar çalışır
    logger.info("SmartScale hazır. Çıkmak için Ctrl+C.")
    _run_schedule_loop(stop_event)


if __name__ == "__main__":
    main()
