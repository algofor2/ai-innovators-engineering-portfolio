"""
collector/noise_filter.py — SmartScale Noise Filter

Processes metric data through a fixed threshold-based pipeline:
  1. Instantaneous measurement -> 'high', 'low', 'normal' status
  2. Debounce -> Produces an action ('scale_out', 'scale_in') if a specific
     status is seen consecutively.
"""

import logging
from typing import List

import config

logger = logging.getLogger(__name__)


def check_thresholds(cpu_avg: float, ram_avg: float) -> str:
    """
    Compares instantaneous CPU and RAM averages against fixed thresholds in config.
    
    Args:
        cpu_avg: Average CPU usage (%)
        ram_avg: Average RAM usage (%)
        
    Returns:
        'high', 'low' or 'normal'
    """
    if cpu_avg >= config.HARD_CPU_THRESHOLD or ram_avg >= config.HARD_RAM_THRESHOLD:
        return "high"
        
    if cpu_avg <= config.SCALE_IN_CPU_THRESHOLD:
        return "low"
        
    return "normal"


def get_action_required(history: List[str], required_count: int = None) -> str:
    """
    Returns 'scale_out', 'scale_in' or 'no_action' based on consecutive status history.
    Applies debounce logic.

    Args:
        history: List of status values from `check_thresholds()` for each measurement.
        required_count: Number of consecutive statuses required. If None, reads from config.

    Returns:
        'scale_out' -> Scale up required.
        'scale_in' -> Scale down required.
        'no_action' -> Wait.
    """
    count = required_count if required_count is not None else config.DEBOUNCE_COUNT
    if len(history) < count:
        return "no_action"
        
    recent = list(history)[-count:]
    
    if all(status == "high" for status in recent):
        logger.warning(f"Debounce passed: HIGH resource usage detected in last {count} measurements -> SCALE_OUT")
        return "scale_out"
        
    # For scale_in, maybe we could use a longer debounce, but for now same logic
    if all(status == "low" for status in recent):
        logger.info(f"Debounce passed: LOW resource usage detected in last {count} measurements -> SCALE_IN")
        return "scale_in"

    return "no_action"
