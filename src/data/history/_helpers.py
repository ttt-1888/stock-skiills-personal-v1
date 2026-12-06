"""Internal helpers for history store (KIK-512 split).

Contains serialization helpers.
"""

import json
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _safe_filename(s: str) -> str:
    """Replace '.' and '/' with '_' for filesystem-safe filenames."""
    return s.replace(".", "_").replace("/", "_")


def _history_dir(category: str, base_dir: str) -> Path:
    """Return category sub-directory, creating it if needed."""
    d = Path(base_dir) / category
    d.mkdir(parents=True, exist_ok=True)
    return d


class _HistoryEncoder(json.JSONEncoder):
    """Custom encoder for numpy types and NaN/Inf values."""

    def default(self, obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            if np.isnan(obj) or np.isinf(obj):
                return None
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def _sanitize(obj):
    """Recursively convert numpy types and NaN/Inf to JSON-safe values."""
    import math
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return float(obj)
    if isinstance(obj, np.ndarray):
        return _sanitize(obj.tolist())
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
    return obj
