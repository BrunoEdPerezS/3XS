"""Progreso de separacion: estado global + hook sobre el tqdm de msst."""

from __future__ import annotations

import threading
import time
from typing import Any

_lock = threading.RLock()
_enabled = False
_orig_tqdm = None
_state: dict[str, Any] = {
    "stage": "",
    "message": "",
    "pct": 0.0,
    "eta_s": None,
    "elapsed_s": 0.0,
    "active": False,
    "_base": 0.0,
    "_span": 1.0,
    "_t0": 0.0,
    "_passes": 1,
    "_pass_index": 0,
}


def enabled() -> bool:
    return _enabled


def begin(label: str, base: float = 0.0, span: float = 1.0) -> None:
    with _lock:
        _state.update(
            stage=label,
            message=label,
            pct=base * 100.0,
            eta_s=None,
            elapsed_s=0.0,
            active=True,
            _base=base,
            _span=span,
            _t0=time.time(),
            _passes=1,
            _pass_index=-1,
        )


def message(text: str) -> None:
    with _lock:
        _state["message"] = text


def finish() -> None:
    with _lock:
        _state.update(pct=100.0, eta_s=0.0, active=False)


def reset() -> None:
    with _lock:
        _state.update(
            stage="", message="", pct=0.0, eta_s=None, elapsed_s=0.0,
            active=False, _base=0.0, _span=1.0, _t0=0.0, _passes=1, _pass_index=-1,
        )


def snapshot() -> dict[str, Any]:
    with _lock:
        elapsed = time.time() - _state["_t0"] if _state["active"] else _state["elapsed_s"]
        return {
            "stage": _state["stage"],
            "message": _state["message"],
            "pct": round(float(_state["pct"]), 1),
            "eta_s": _state["eta_s"],
            "elapsed_s": round(elapsed, 1),
            "active": _state["active"],
        }


def _report(desc: str, n: float, total: float | None, created: bool) -> None:
    desc = desc or ""
    now = time.time()
    with _lock:
        if total and total > 0:
            if "BigShifts" in desc:
                _state["_passes"] = int(total)
                frac = min(1.0, float(n) / float(total))
            elif "Processing" in desc:
                if created:
                    _state["_pass_index"] += 1
                passes = max(1, int(_state["_passes"]))
                inner = min(1.0, float(n) / float(total))
                frac = (max(0, _state["_pass_index"]) + inner) / passes
            else:
                return
        else:
            return
        frac = max(0.0, min(1.0, frac))
        elapsed = now - _state["_t0"] if _state["_t0"] else 0.0
        _state["pct"] = (_state["_base"] + _state["_span"] * frac) * 100.0
        _state["elapsed_s"] = elapsed
        if frac > 0.01 and elapsed > 0.5:
            _state["eta_s"] = round(elapsed * (1.0 - frac) / frac, 1)
        _state["active"] = True


class _ProgressTqdm:
    """Reemplazo mínimo de tqdm que reporta al estado global y no imprime."""

    def __init__(self, iterable=None, total=None, desc=None, leave=False, **kwargs):
        self.iterable = iterable
        self.desc = desc or ""
        if total is None and iterable is not None:
            try:
                total = len(iterable)
            except TypeError:
                total = None
        self.total = total
        self.n = 0
        self.closed = False
        _report(self.desc, 0, self.total, created=True)

    def __iter__(self):
        if self.iterable is None:
            return iter(())
        for item in self.iterable:
            yield item
            self.n += 1
            _report(self.desc, self.n, self.total, created=False)

    def update(self, n=1):
        self.n += n
        _report(self.desc, self.n, self.total, created=False)

    def set_description(self, desc=None, refresh=True):
        if desc:
            self.desc = desc

    def set_postfix(self, *args, **kwargs):
        return None

    def write(self, *args, **kwargs):
        return None

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def __len__(self):
        return int(self.total or 0)


def enable() -> None:
    global _enabled, _orig_tqdm
    if _enabled:
        return
    try:
        import msst.utils.model_utils as mu

        _orig_tqdm = mu.tqdm
        mu.tqdm = _ProgressTqdm
    except Exception:  # noqa: BLE001
        _orig_tqdm = None
        return
    try:
        import msst._inference as inf

        inf.tqdm = _ProgressTqdm
    except Exception:  # noqa: BLE001
        pass
    _enabled = True


def disable() -> None:
    global _enabled, _orig_tqdm
    if _orig_tqdm is not None:
        try:
            import msst.utils.model_utils as mu

            mu.tqdm = _orig_tqdm
        except Exception:  # noqa: BLE001
            pass
    _orig_tqdm = None
    _enabled = False
