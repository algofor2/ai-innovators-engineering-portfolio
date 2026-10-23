"""
analyzer/trend_analyzer.py — SmartScale Pandas Tabanlı Trend Analizi

pandas kullanarak zaman serisi analizi yapar:
  - Saatlik/Günlük özet verileri
  - Z-score ile anomali tespiti
  - Lineer regresyon ile trend tahmini
  - İstatistiksel özet raporlama

predictive scaling altyapısını sağlar.
"""

import logging
import time
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np

from database import db_manager

logger = logging.getLogger(__name__)


def get_metrics_dataframe(since_ts: int, until_ts: Optional[int] = None) -> pd.DataFrame:
    """
    Ham metrik verilerini DataFrame olarak döndürür.

    Args:
        since_ts: Başlangıç zamanı (Unix epoch).
        until_ts: Bitiş zamanı (Unix epoch). None ise şimdi.

    Returns:
        pd.DataFrame: timestamp, cpu_avg, cpu_max, ram_avg, ram_max, disk_io, net_io sütunları.
    """
    until = until_ts or int(time.time())
    rows = db_manager.get_raw_metrics(since_ts=since_ts, until_ts=until)

    if not rows:
        return pd.DataFrame(columns=["timestamp", "cpu_avg", "cpu_max", "ram_avg", "ram_max", "disk_io", "net_io"])

    data = []
    for row in rows:
        data.append({
            "timestamp": row["timestamp"],
            "cpu_avg": row["cpu_avg"],
            "cpu_max": row["cpu_max"],
            "ram_avg": row["ram_avg"],
            "ram_max": row["ram_max"],
            "disk_io": row["disk_io"],
            "net_io": row["net_io"],
        })

    df = pd.DataFrame(data)
    df["datetime"] = pd.to_datetime(df["timestamp"], unit="s")
    return df


def get_hourly_dataframe(since_ts: int, until_ts: Optional[int] = None) -> pd.DataFrame:
    """
    Saatlik özet verilerini DataFrame olarak döndürür.

    Args:
        since_ts: Başlangıç zamanı (Unix epoch).
        until_ts: Bitiş zamanı (Unix epoch). None ise şimdi.

    Returns:
        pd.DataFrame: hour_start, cpu_avg, cpu_p95, cpu_max, ram_avg, ram_p95, ram_max sütunları.
    """
    until = until_ts or int(time.time())
    rows = db_manager.get_hourly_summaries(since_ts=since_ts, until_ts=until)

    if not rows:
        return pd.DataFrame(columns=["hour_start", "cpu_avg", "cpu_p95", "cpu_max", "ram_avg", "ram_p95", "ram_max"])

    data = []
    for row in rows:
        data.append({
            "hour_start": row["hour_start"],
            "cpu_avg": row["cpu_avg"],
            "cpu_p95": row["cpu_p95"],
            "cpu_max": row["cpu_max"],
            "ram_avg": row["ram_avg"],
            "ram_p95": row["ram_p95"],
            "ram_max": row["ram_max"],
        })

    df = pd.DataFrame(data)
    df["datetime"] = pd.to_datetime(df["hour_start"], unit="s")
    return df


def calculate_z_scores(df: pd.DataFrame, column: str, window: int = 20) -> pd.DataFrame:
    """
    Hareketli ortalama ve z-score hesaplar.

    Args:
        df: Veri çerçevesi.
        column: Z-score hesaplanacak sütun adı.
        window: Hareketli pencere boyutu (varsayılan: 20).

    Returns:
        pd.DataFrame: z_score sütunu eklenmiş DataFrame.
    """
    if df.empty or column not in df.columns:
        df["z_score"] = 0.0
        return df

    df = df.copy()
    df["rolling_mean"] = df[column].rolling(window=window, min_periods=1).mean()
    df["rolling_std"] = df[column].rolling(window=window, min_periods=1).std()
    df["rolling_std"] = df["rolling_std"].replace(0, np.nan).fillna(method="bfill").fillna(0.1)
    df["z_score"] = (df[column] - df["rolling_mean"]) / df["rolling_std"]
    return df


def detect_anomalies(df: pd.DataFrame, column: str, threshold: float = 2.5) -> pd.DataFrame:
    """
    Z-score ile anomali tespiti yapar.

    Args:
        df: Veri çerçevesi.
        column: Anomali kontrolü yapılacak sütun.
        threshold: Z-score eşiği (varsayılan: 2.5).

    Returns:
        pd.DataFrame: is_anomaly sütunu eklenmiş DataFrame.
    """
    df = calculate_z_scores(df, column)
    df["is_anomaly"] = df["z_score"].abs() > threshold
    return df


def predict_trend(values: List[float], periods_ahead: int = 1) -> Dict:
    """
    Lineer regresyon ile gelecek değer tahmini yapar.

    Args:
        values: Zaman serisi değerleri.
        periods_ahead: Kaç dönem ilerisi için tahmin yapılacağı.

    Returns:
        dict: slope, intercept, predicted_value, confidence bilgileri.
    """
    if len(values) < 3:
        return {
            "slope": 0.0,
            "intercept": 0.0,
            "predicted_value": values[-1] if values else 0.0,
            "confidence": "low",
            "r_squared": 0.0,
        }

    x = np.arange(len(values))
    y = np.array(values)

    # Lineer regresyon
    coeffs = np.polyfit(x, y, 1)
    slope, intercept = coeffs

    # R-kare hesaplama
    y_pred = slope * x + intercept
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0

    # Tahmin
    predicted = slope * (len(values) + periods_ahead - 1) + intercept

    # Güven seviyesi
    if r_squared > 0.7:
        confidence = "high"
    elif r_squared > 0.4:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "slope": round(float(slope), 4),
        "intercept": round(float(intercept), 4),
        "predicted_value": round(float(predicted), 2),
        "confidence": confidence,
        "r_squared": round(float(r_squared), 4),
    }


def get_hourly_pattern(df: pd.DataFrame) -> Dict[int, Dict]:
    """
    Saatlik desen analizi yapar (hangi saatlerde yoğunluk var).

    Args:
        df: Saatlik veri çerçevesi.

    Returns:
        dict: {saat: {"avg_cpu": float, "avg_ram": float, "count": int}}
    """
    if df.empty:
        return {}

    df = df.copy()
    df["hour"] = df["datetime"].dt.hour

    pattern = {}
    for hour in range(24):
        hour_data = df[df["hour"] == hour]
        if not hour_data.empty:
            pattern[hour] = {
                "avg_cpu": round(float(hour_data["cpu_avg"].mean()), 2),
                "avg_ram": round(float(hour_data["ram_avg"].mean()), 2),
                "count": len(hour_data),
            }
    return pattern


def generate_trend_report(days: int = 7) -> Dict:
    """
    Belirtilen gün sayısı için kapsamlı trend raporu oluşturur.

    Args:
        days: Kaç günlük analiz yapılacağı (varsayılan: 7).

    Returns:
        dict: Kapsamlı trend raporu.
    """
    now = int(time.time())
    since = now - (days * 24 * 3600)

    # Ham veri
    raw_df = get_metrics_dataframe(since_ts=since)
    hourly_df = get_hourly_dataframe(since_ts=since)

    report = {
        "period_days": days,
        "total_raw_samples": len(raw_df),
        "total_hourly_samples": len(hourly_df),
    }

    if raw_df.empty:
        report["status"] = "no_data"
        return report

    # CPU Analizi
    cpu_stats = raw_df["cpu_avg"].describe()
    report["cpu"] = {
        "mean": round(float(cpu_stats.get("mean", 0)), 2),
        "std": round(float(cpu_stats.get("std", 0)), 2),
        "min": round(float(cpu_stats.get("min", 0)), 2),
        "max": round(float(cpu_stats.get("max", 0)), 2),
        "p95": round(float(raw_df["cpu_avg"].quantile(0.95)), 2),
    }

    # RAM Analizi
    ram_stats = raw_df["ram_avg"].describe()
    report["ram"] = {
        "mean": round(float(ram_stats.get("mean", 0)), 2),
        "std": round(float(ram_stats.get("std", 0)), 2),
        "min": round(float(ram_stats.get("min", 0)), 2),
        "max": round(float(ram_stats.get("max", 0)), 2),
        "p95": round(float(raw_df["ram_avg"].quantile(0.95)), 2),
    }

    # Trend Tahmini (son 100 örneklem)
    recent_cpu = raw_df["cpu_avg"].tail(100).tolist()
    recent_ram = raw_df["ram_avg"].tail(100).tolist()

    report["cpu_trend"] = predict_trend(recent_cpu, periods_ahead=6)
    report["ram_trend"] = predict_trend(recent_ram, periods_ahead=6)

    # Anomali Tespiti
    cpu_anomalies = detect_anomalies(raw_df, "cpu_avg")
    ram_anomalies = detect_anomalies(raw_df, "ram_avg")

    report["anomalies"] = {
        "cpu_anomaly_count": int(cpu_anomalies["is_anomaly"].sum()),
        "ram_anomaly_count": int(ram_anomalies["is_anomaly"].sum()),
        "cpu_anomaly_pct": round(float(cpu_anomalies["is_anomaly"].mean() * 100), 2),
        "ram_anomaly_pct": round(float(ram_anomalies["is_anomaly"].mean() * 100), 2),
    }

    # Saatlik Desen
    if not hourly_df.empty:
        report["hourly_pattern"] = get_hourly_pattern(hourly_df)

    # Disk I/O Ortalaması
    report["disk_io_avg"] = round(float(raw_df["disk_io"].mean()), 4)
    report["net_io_avg"] = round(float(raw_df["net_io"].mean()), 4)

    report["status"] = "ok"
    logger.info("Trend raporu oluşturuldu: %d gün, %d ham örneklem", days, len(raw_df))
    return report


def get_scaling_recommendation(report: Dict) -> Dict:
    """
    Trend raporuna dayanarak ölçekleme önerisi üretir.

    Args:
        report: generate_trend_report() çıktısı.

    Returns:
        dict: action, confidence, reasoning, predicted_cpu, predicted_ram.
    """
    if report.get("status") != "ok":
        return {
            "action": "no_action",
            "confidence": "low",
            "reasoning": "Yeterli veri yok.",
            "predicted_cpu": 0,
            "predicted_ram": 0,
        }

    cpu_trend = report.get("cpu_trend", {})
    ram_trend = report.get("ram_trend", {})
    cpu_stats = report.get("cpu", {})

    predicted_cpu = cpu_trend.get("predicted_value", 0)
    predicted_ram = ram_trend.get("predicted_value", 0)
    cpu_slope = cpu_trend.get("slope", 0)
    confidence = cpu_trend.get("confidence", "low")

    # Karar mantığı
    if predicted_cpu > 85 or cpu_stats.get("max", 0) > 95:
        return {
            "action": "scale_out",
            "confidence": confidence,
            "reasoning": f"CPU tahmini %{predicted_cpu:.1f} — kritik eşik aşıldı.",
            "predicted_cpu": predicted_cpu,
            "predicted_ram": predicted_ram,
        }
    elif predicted_cpu > 70 and cpu_slope > 0.5:
        return {
            "action": "scale_out",
            "confidence": confidence,
            "reasoning": f"CPU yükseliş trendinde: eğim={cpu_slope:.2f}, tahmin=%{predicted_cpu:.1f}.",
            "predicted_cpu": predicted_cpu,
            "predicted_ram": predicted_ram,
        }
    elif predicted_cpu < 20 and cpu_stats.get("mean", 0) < 25:
        return {
            "action": "scale_in",
            "confidence": confidence,
            "reasoning": f"CPU çok düşük: tahmin=%{predicted_cpu:.1f}, ortalama=%{cpu_stats.get('mean', 0):.1f}.",
            "predicted_cpu": predicted_cpu,
            "predicted_ram": predicted_ram,
        }
    else:
        return {
            "action": "no_action",
            "confidence": confidence,
            "reasoning": f"Mevcut kaynaklar yeterli: CPU tahmini=%{predicted_cpu:.1f}.",
            "predicted_cpu": predicted_cpu,
            "predicted_ram": predicted_ram,
        }
