"""
collector/noise_filter.py — SmartScale Gürültü Filtresi

Metrik verilerini üç katmanlı sinyal işleme sürecinden geçirir:
  1. Moving average  — anlık titremeleri düzeltir.
  2. Z-score anomali tespiti — istatistiksel aykırı değerleri işaretler.
  3. Debounce        — gerçek trendi geçici spike'tan ayırır.
"""

import logging
import math
from typing import List

import config

logger = logging.getLogger(__name__)


# ── 1. Moving Average ─────────────────────────────────────────────────────────

def moving_average(values: List[float], window: int = 5) -> float:
    """
    Son `window` adet değerin aritmetik ortalamasını döndürür.

    Eğer liste `window`'dan kısaysa mevcut tüm değerlerin ortalaması alınır.
    Boş liste için 0.0 döner.

    Args:
        values: Tarihsel ölçüm listesi (en eski → en yeni).
        window: Kaç son ölçümün kullanılacağı.

    Returns:
        Kayan ortalama değeri.

    Example:
        >>> moving_average([10, 20, 30, 40, 50], window=3)
        40.0
    """
    if not values:
        return 0.0
    subset = values[-window:]
    return sum(subset) / len(subset)


# ── 2. Z-Score Anomali Tespiti ────────────────────────────────────────────────

def _mean(values: List[float]) -> float:
    """Listedeki değerlerin ortalamasını döndürür."""
    return sum(values) / len(values) if values else 0.0


def _std(values: List[float], mean: float) -> float:
    """Listedeki değerlerin standart sapmasını döndürür."""
    if len(values) < 2:
        return 0.0
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return math.sqrt(variance)


def z_score(value: float, history: List[float]) -> float:
    """
    Verilen değerin tarihsel dağılıma göre z-skorunu hesaplar.

    z = (value - mean) / std

    Standart sapma 0 veya tarih çok kısaysa 0.0 döner (anomali yok kabul edilir).

    Args:
        value: Anlık ölçüm.
        history: Referans alınacak tarihsel değerler listesi.

    Returns:
        Z-skoru (float). Pozitif = ortalama üstü, negatif = ortalama altı.
    """
    if len(history) < 5:
        # Yeterli tarih yoksa güvenli taraf: anomali yok
        return 0.0
    mu = _mean(history)
    sigma = _std(history, mu)
    if sigma < 1e-9:
        return 0.0
    return (value - mu) / sigma


def is_anomaly(value: float, history: List[float], threshold: float = None) -> bool:
    """
    Değerin istatistiksel anomali olup olmadığını döndürür.

    Args:
        value: Anlık ölçüm.
        history: Referans tarihsel değerler.
        threshold: Z-score eşiği. None ise config'den okunur.

    Returns:
        True → anomali, False → normal.
    """
    thr = threshold if threshold is not None else config.ANOMALY_ZSCORE_THRESHOLD
    score = abs(z_score(value, history))
    if score > thr:
        logger.debug("Anomali tespit edildi: value=%.2f, z=%.2f (eşik=%.2f)", value, score, thr)
        return True
    return False


# ── 3. Debounce (Gerçek Anomali Tespiti) ─────────────────────────────────────

def is_real_anomaly(history: List[bool], required_count: int = None) -> bool:
    """
    Ardışık anomali bayrağı listesine bakarak bu anomalinin gerçek
    (kalıcı) bir trend mi, yoksa geçici bir spike mı olduğunu belirler.

    Yalnızca listenin son `required_count` elemanının TÜMÜ True ise
    \"gerçek anomali\" sayılır.

    Args:
        history: Her ölçüm için `is_anomaly()` döndürdüğü bool değerlerinin listesi
                 (en eski → en yeni).
        required_count: Kaç ardışık True gerektiği. None ise config'den okunur.

    Returns:
        True → Gerçek anomali (aksiyon alınabilir).
        False → Geçici spike (yoksay).

    Example:
        >>> is_real_anomaly([False, True, True, True])
        True
        >>> is_real_anomaly([False, True, False, True])
        False
    """
    count = required_count if required_count is not None else config.DEBOUNCE_COUNT
    if len(history) < count:
        return False
    recent = list(history)[-count:]
    result = all(recent)
    if result:
        logger.info(
            "Debounce geçti: son %d ölçümde ardışık anomali onaylandı.", count
        )
    return result
