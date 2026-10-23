"""Post-internship check: reconstruction matches the existing policy at stated settings."""
import random
import sys
from pathlib import Path
from unittest.mock import patch

import config
from collector.noise_filter import check_thresholds, get_action_required

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from run_benchmark import policy


def test_offline_reconstruction_matches_source_policy():
    rng = random.Random(42)
    samples = [(85, 0), (85, 0), (85, 0), (20, 0), (20, 0), (20, 0), (50, 90)]
    samples += [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(1000)]
    original_history, reconstructed_history = [], []
    with patch.object(config, 'HARD_CPU_THRESHOLD', 85), patch.object(config, 'HARD_RAM_THRESHOLD', 90), patch.object(config, 'SCALE_IN_CPU_THRESHOLD', 20):
        for cpu, ram in samples:
            original_history.append(check_thresholds(cpu, ram))
            expected = get_action_required(original_history, required_count=3)
            assert policy(cpu, ram, reconstructed_history) == expected
