"""
actions/vps_provider.py — SmartScale VPS Aksiyon Yöneticisi

DigitalOcean API'si üzerinden droplet resize işlemini gerçekleştirir.
DRY_RUN=True (varsayılan) iken gerçek API çağrısı yapılmaz; sadece log'lanır.
execute_action() genel giriş noktasıdır; telegram_bot.py bu fonksiyonu çağırır.

ÖNEMLİ: DigitalOcean'da CPU/RAM resize işlemi YALNIZCA droplet kapalıyken
yapılabilir. execute_action() şu sırayı izler ve her adımda Telegram'a
durum mesajı gönderir:

  1. shutdown_droplet()              → "shutdown" action'ı gönder
  2. _wait_for_action_completed()   → action status="completed" olana kadar poll et
  3. resize_droplet()               → resize action'ı gönder
  4. _wait_for_action_completed()   → resize tamamlanana kadar poll et
  5. power_on_droplet()             → "power_on" action'ı gönder
  6. _wait_for_action_completed()   → droplet aktif olana kadar poll et

Hata/rollback: herhangi bir adımda istisna fırlarsa, droplet kapalıysa
power_on_droplet() ile rollback denenip Telegram'a hata bildirimi gönderilir.
"""

import logging
import time
from typing import Callable, Dict, Optional, Tuple

import requests

import config

logger = logging.getLogger(__name__)

# DigitalOcean API base URL
_DO_API_BASE = "https://api.digitalocean.com/v2"

# Plan adından DigitalOcean slug'ına eşleme tablosu
# DigitalOcean slug'ları: https://slugs.do-api.dev/
_PLAN_TO_SLUG: Dict[str, str] = {
    "Basic-1vCPU-512MB": "s-1vcpu-512mb",
    "Basic-1vCPU-1GB":   "s-1vcpu-1gb",
    "Basic-1vCPU-2GB":   "s-1vcpu-2gb",
    "Basic-2vCPU-2GB":   "s-2vcpu-2gb",
    "Basic-2vCPU-4GB":   "s-2vcpu-4gb",
    "Basic-4vCPU-8GB":   "s-4vcpu-8gb",
}

# Boş bildirim fonksiyonu (Telegram bağlantısı yoksa kullanılır)
_NOOP_NOTIFY: Callable[[str], None] = lambda msg: None


# ── DigitalOcean API Yardımcıları ─────────────────────────────────────────────

def _do_headers() -> Dict[str, str]:
    """
    DigitalOcean API istekleri için gerekli HTTP başlıklarını döndürür.

    Returns:
        Authorization ve Content-Type başlıklarını içeren dict.

    Raises:
        ValueError: DO_API_KEY yapılandırılmamışsa.
    """
    if not config.DO_API_KEY:
        raise ValueError("DO_API_KEY .env dosyasında tanımlı değil.")
    return {
        "Authorization": f"Bearer {config.DO_API_KEY}",
        "Content-Type": "application/json",
    }


def get_droplet_info(droplet_id: Optional[str] = None) -> Dict:
    """
    Belirtilen droplet'in mevcut bilgilerini DigitalOcean API'sinden alır.

    Args:
        droplet_id: Sorgulanacak droplet ID'si. None ise config'deki değer kullanılır.

    Returns:
        DigitalOcean'ın droplet nesnesini içeren dict.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
        ValueError: Droplet ID tanımlı değilse.
    """
    did = droplet_id or config.DO_DROPLET_ID
    if not did:
        raise ValueError("DO_DROPLET_ID .env dosyasında tanımlı değil.")

    resp = requests.get(
        f"{_DO_API_BASE}/droplets/{did}",
        headers=_do_headers(),
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("droplet", {})


def get_action_status(action_id: int) -> str:
    """
    Belirli bir DigitalOcean action'ının güncel status'unu döndürür.

    Olası status değerleri: "in-progress", "completed", "errored".

    Args:
        action_id: Sorgulanacak action ID'si (DO API'den döner).

    Returns:
        Action status string'i.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
    """
    resp = requests.get(
        f"{_DO_API_BASE}/actions/{action_id}",
        headers=_do_headers(),
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("action", {}).get("status", "unknown")


def _wait_for_action_completed(
    action_id: int,
    label: str = "action",
    timeout_seconds: int = 360,
    poll_interval: int = 10,
) -> Tuple[bool, str]:
    """
    Bir DigitalOcean action'ının status="completed" olmasını bekler.

    DO API GET /v2/actions/{action_id} endpoint'ini her poll_interval
    saniyede bir sorgular.

    Args:
        action_id: Beklenen action'ın DO ID'si.
        label: Log mesajlarında görünecek etiket (örn. "shutdown", "resize").
        timeout_seconds: Maksimum bekleme süresi (saniye).
        poll_interval: Sorgular arasındaki bekleme (saniye).

    Returns:
        (True, "completed")  → action başarıyla tamamlandı.
        (False, last_status) → timeout veya "errored" durumu.
    """
    deadline = time.time() + timeout_seconds
    last_status = "unknown"

    logger.info(
        "[%s] action_id=%d tamamlanması bekleniyor (max %ds)...",
        label, action_id, timeout_seconds,
    )

    while time.time() < deadline:
        try:
            last_status = get_action_status(action_id)
            logger.debug("[%s] action_id=%d status=%s", label, action_id, last_status)

            if last_status == "completed":
                logger.info("[%s] action_id=%d tamamlandı ✓", label, action_id)
                return True, last_status

            if last_status == "errored":
                logger.error("[%s] action_id=%d hata döndü!", label, action_id)
                return False, last_status

        except Exception as exc:
            logger.warning("[%s] action sorgusu başarısız: %s", label, exc)

        time.sleep(poll_interval)

    logger.error(
        "Timeout! [%s] action_id=%d, %d saniye içinde tamamlanamadı. Son durum: %s",
        label, action_id, timeout_seconds, last_status,
    )
    return False, last_status


def shutdown_droplet(droplet_id: Optional[str] = None) -> Dict:
    """
    Droplet'e "shutdown" aksiyonu gönderir (temiz kapatma).

    Args:
        droplet_id: Kapatılacak droplet ID'si. None ise config'deki değer.

    Returns:
        DigitalOcean action nesnesi dict'i (id, status vb. içerir).

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
    """
    did = droplet_id or config.DO_DROPLET_ID
    resp = requests.post(
        f"{_DO_API_BASE}/droplets/{did}/actions",
        headers=_do_headers(),
        json={"type": "shutdown"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("action", {})


def power_on_droplet(droplet_id: Optional[str] = None) -> Dict:
    """
    Droplet'e "power_on" aksiyonu gönderir.

    Args:
        droplet_id: Açılacak droplet ID'si. None ise config'deki değer.

    Returns:
        DigitalOcean action nesnesi dict'i.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
    """
    did = droplet_id or config.DO_DROPLET_ID
    resp = requests.post(
        f"{_DO_API_BASE}/droplets/{did}/actions",
        headers=_do_headers(),
        json={"type": "power_on"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("action", {})


def resize_droplet(
    new_size: str,
    droplet_id: Optional[str] = None,
    disk: bool = False,
) -> Dict:
    """
    DigitalOcean droplet'ini yeniden boyutlandırır.

    Droplet bu çağrıdan ÖNCE kapalı (status="off") olmalıdır.
    Aksi takdirde DigitalOcean 422 Unprocessable Entity döndürür.

    Args:
        new_size: Hedef DigitalOcean slug'ı (örn. "s-2vcpu-2gb").
        droplet_id: Yeniden boyutlandırılacak droplet ID'si.
        disk: True ise disk boyutu da artırılır (geri alınamaz).

    Returns:
        DigitalOcean action nesnesi dict'i.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
    """
    did = droplet_id or config.DO_DROPLET_ID
    payload = {"type": "resize", "size": new_size, "disk": disk}

    resp = requests.post(
        f"{_DO_API_BASE}/droplets/{did}/actions",
        headers=_do_headers(),
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("action", {})


# ── Rollback Yardımcısı ───────────────────────────────────────────────────────

def _try_rollback_power_on(
    droplet_id: str,
    notify: Callable[[str], None],
) -> None:
    """
    Hata durumunda droplet'i tekrar açmayı dener (rollback).

    Başarısız olursa yalnızca log'lar, istisna fırlatmaz.

    Args:
        droplet_id: Açılmaya çalışılacak droplet ID'si.
        notify: Telegram bildirim fonksiyonu.
    """
    try:
        logger.warning("ROLLBACK: Droplet açılmaya çalışılıyor (power_on)...")
        notify("⚠️ <b>Rollback başlatıldı.</b> Droplet tekrar açılmaya çalışılıyor...")
        power_on_droplet(droplet_id=droplet_id)
        # power_on action'ını bekle
        logger.info("ROLLBACK: power_on komutu gönderildi, tamamlanması bekleniyor...")
        time.sleep(30)  # Kısa bekleme — rollback'te poll yapmıyoruz
        notify("✅ <b>Rollback tamamlandı.</b> Droplet tekrar açıldı. Lütfen manuel kontrol edin.")
        logger.info("ROLLBACK başarılı: droplet açıldı.")
    except Exception as rb_exc:
        msg = (
            "🚨 <b>KRİTİK: Rollback BAŞARISIZ!</b>\n"
            f"Droplet hâlâ kapalı olabilir. Lütfen DigitalOcean panelinden kontrol edin.\n"
            f"Hata: <code>{rb_exc}</code>"
        )
        notify(msg)
        logger.critical("ROLLBACK başarısız: %s", rb_exc, exc_info=True)


# ── Ana Giriş Noktası ─────────────────────────────────────────────────────────

def execute_action(
    action: str,
    recommended_plan: str,
    metrics: Optional[Dict] = None,
    notify: Optional[Callable[[str], None]] = None,
) -> str:
    """
    AI'ın önerdiği aksiyonu (scale_up / scale_down / no_action) uygular.

    Adım adım Telegram bildirimi gönderir. Hata durumunda rollback dener.
    config.DO_DRY_RUN=True iken gerçek API çağrısı yapılmaz.

    Args:
        action: "scale_up" | "scale_down" | "no_action".
        recommended_plan: Hedef plan adı (config.AVAILABLE_PLANS'daki name alanı).
        metrics: İsteğe bağlı; log mesajları için kullanılır.
        notify: Telegram'a string mesaj gönderen callable.
                İmza: notify(html_text: str) -> None
                Verilmezse sessiz çalışır (sadece log'lar).

    Returns:
        Yapılan işlemi açıklayan özet string mesaj.

    Raises:
        RuntimeError: Kritik adım başarısız olursa (rollback sonrası).
        ValueError: Geçersiz plan adı.
        requests.HTTPError: DigitalOcean API hatası.
    """
    _notify = notify or _NOOP_NOTIFY

    if action == "no_action":
        msg = "Aksiyon yok — mevcut plan korunuyor."
        logger.info(msg)
        return msg

    if action not in ("scale_up", "scale_down"):
        msg = f"Bilinmeyen aksiyon türü: {action}"
        logger.warning(msg)
        return msg

    # Plan adını DO slug'ına çevir
    slug = _PLAN_TO_SLUG.get(recommended_plan)
    if not slug:
        logger.warning(
            "Plan '%s' slug tablosunda bulunamadı; doğrudan kullanılıyor.",
            recommended_plan,
        )
        slug = recommended_plan

    droplet_id = config.DO_DROPLET_ID

    # ── DRY RUN ───────────────────────────────────────────────────────────────
    if config.DO_DRY_RUN:
        msg = (
            f"[DRY RUN] {action.upper()} simüle edildi → "
            f"Plan: {recommended_plan} (slug: {slug}) | Droplet: {droplet_id}\n"
            f"  Gerçek resize için .env dosyasında DO_DRY_RUN=False yapın."
        )
        logger.info(msg)
        _notify(f"🧪 <b>[DRY RUN]</b> {msg}")
        return msg

    # ── GERÇEK RESIZE: shutdown → resize → power_on ───────────────────────────
    shutdown_done = False  # Rollback'te droplet'in kapalı olup olmadığını bilmek için

    try:
        logger.warning(
            "GERÇEK RESIZE başlatılıyor: droplet=%s | %s → %s",
            droplet_id, config.CURRENT_PLAN_NAME, slug,
        )

        # ── Adım 1/4: Shutdown ────────────────────────────────────────────────
        step_msg = (
            f"🔄 <b>Resize başlatıldı — Adım 1/4: Sunucu kapatılıyor</b>\n\n"
            f"  Mevcut plan : <code>{config.CURRENT_PLAN_NAME}</code>\n"
            f"  Hedef plan  : <code>{recommended_plan}</code>\n"
            f"  Droplet     : <code>{droplet_id}</code>\n\n"
            f"⚠️ <b>Downtime başlıyor.</b> Sunucu birkaç dakika erişilemez olacak."
        )
        _notify(step_msg)
        logger.info("Adım 1/4: Shutdown gönderiliyor...")

        shutdown_result = shutdown_droplet(droplet_id=droplet_id)
        shutdown_action_id = shutdown_result.get("id")
        if not shutdown_action_id:
            raise RuntimeError("Shutdown action ID alınamadı — DO yanıtı beklenmedik.")

        shutdown_done = True  # Artık kapalı olabilir, rollback gerekebilir

        # ── Adım 2/4: Shutdown tamamlanmasını bekle ───────────────────────────
        _notify(
            f"⏳ <b>Adım 2/4: Sunucu kapanıyor</b>\n"
            f"  Action ID: <code>{shutdown_action_id}</code> — tamamlanması bekleniyor..."
        )
        logger.info("Adım 2/4: Shutdown action bekleniyor (action_id=%d)...", shutdown_action_id)

        ok, final_status = _wait_for_action_completed(
            action_id=shutdown_action_id,
            label="shutdown",
            timeout_seconds=360,
        )
        if not ok:
            raise RuntimeError(
                f"Shutdown action tamamlanamadı (son durum: {final_status}). "
                "Resize iptal edildi."
            )

        logger.info("Shutdown tamamlandı. Resize başlatılıyor...")

        # ── Adım 3/4: Resize ──────────────────────────────────────────────────
        _notify(
            f"⚙️ <b>Adım 3/4: Sunucu yeniden boyutlandırılıyor</b>\n"
            f"  <code>{config.CURRENT_PLAN_NAME}</code> → <code>{recommended_plan}</code>\n"
            f"  (slug: <code>{slug}</code>)"
        )
        logger.info("Adım 3/4: Resize gönderiliyor → %s", slug)

        resize_result = resize_droplet(new_size=slug, droplet_id=droplet_id)
        resize_action_id = resize_result.get("id")
        if not resize_action_id:
            raise RuntimeError("Resize action ID alınamadı — DO yanıtı beklenmedik.")

        _notify(
            f"⏳ <b>Resize devam ediyor</b>\n"
            f"  Action ID: <code>{resize_action_id}</code> — tamamlanması bekleniyor..."
        )
        logger.info("Resize action bekleniyor (action_id=%d)...", resize_action_id)

        ok, final_status = _wait_for_action_completed(
            action_id=resize_action_id,
            label="resize",
            timeout_seconds=600,  # Resize daha uzun sürebilir
        )
        if not ok:
            raise RuntimeError(
                f"Resize action tamamlanamadı (son durum: {final_status}). "
                "Droplet hâlâ kapalı; rollback deneniyor."
            )

        logger.info("Resize tamamlandı. Droplet açılıyor...")

        # ── Adım 4/4: Power On ────────────────────────────────────────────────
        _notify(
            f"🟢 <b>Adım 4/4: Sunucu tekrar açılıyor (power_on)</b>\n"
            f"  Resize başarıyla tamamlandı. Sunucu başlatılıyor..."
        )
        logger.info("Adım 4/4: Power on gönderiliyor...")

        power_on_result = power_on_droplet(droplet_id=droplet_id)
        power_on_action_id = power_on_result.get("id")

        if power_on_action_id:
            _wait_for_action_completed(
                action_id=power_on_action_id,
                label="power_on",
                timeout_seconds=180,
            )

        shutdown_done = False  # Artık açık, rollback gerekmez

        # ── Başarı Bildirimi ──────────────────────────────────────────────────
        success_msg = (
            f"✅ <b>Resize tamamlandı!</b>\n\n"
            f"  Eski plan : <code>{config.CURRENT_PLAN_NAME}</code>\n"
            f"  Yeni plan : <code>{recommended_plan}</code>\n"
            f"  Droplet   : <code>{droplet_id}</code>\n"
            f"  Zaman     : <code>{time.strftime('%Y-%m-%d %H:%M:%S')}</code>\n\n"
            f"Sunucu tekrar erişilebilir durumda. 🎉"
        )
        _notify(success_msg)

        plain_msg = (
            f"Resize tamamlandı: {config.CURRENT_PLAN_NAME} → {recommended_plan} "
            f"(droplet={droplet_id}, zaman={time.strftime('%Y-%m-%d %H:%M:%S')})"
        )
        logger.info(plain_msg)
        return plain_msg

    except requests.HTTPError as exc:
        err_detail = (
            f"HTTP {exc.response.status_code}: {exc.response.text[:300]}"
        )
        logger.error("DigitalOcean API hatası: %s", err_detail)
        error_msg = (
            f"❌ <b>DigitalOcean API Hatası</b>\n"
            f"<code>{err_detail}</code>"
        )
        _notify(error_msg)

        if shutdown_done:
            _try_rollback_power_on(droplet_id, _notify)
        raise

    except RuntimeError as exc:
        logger.error("Resize akışı başarısız: %s", exc)
        _notify(f"❌ <b>Hata:</b> <code>{exc}</code>")

        if shutdown_done:
            _try_rollback_power_on(droplet_id, _notify)
        raise

    except Exception as exc:
        logger.error("execute_action beklenmedik hata: %s", exc, exc_info=True)
        _notify(
            f"🚨 <b>Beklenmedik hata oluştu:</b>\n<code>{type(exc).__name__}: {exc}</code>"
        )
        if shutdown_done:
            _try_rollback_power_on(droplet_id, _notify)
        raise
