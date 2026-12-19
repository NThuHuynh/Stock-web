"""Ghép dữ liệu + chỉ báo + mô hình + kiến nghị thành JSON trả về cho frontend."""
import threading
import time

import pandas as pd

from . import data_service
from .indicators import compute_indicators, explain_latest
from .pattern_bt import chart_view, load_params as load_cp_params, params_path as cp_path
from .patterns import detect_patterns
from .model import model_status
from .quality import data_quality
from .recommendation import recommend
from .trend import MONTHS, load_params, params_path, trend_view, window_of

_IND_COLS = ["rsi14", "sma20", "sma50", "sma200", "ema12", "ema26", "macd", "macd_signal", "macd_hist",
             "bb_mid", "bb_upper", "bb_lower", "vol_avg20"]

# Cache trong RAM: giảm số lần gọi nguồn dữ liệu (tránh bị giới hạn request, nhanh hơn trên Render free)
_TTL_SECONDS = 600
_MAX_ENTRIES = 64
_cache: dict = {}
_lock = threading.Lock()


def build_payload(symbol: str, days: int = 700, months: int = 3) -> dict:
    if months not in MONTHS:
        raise ValueError(f"months phải thuộc {MONTHS}")
    window = window_of(months)
    days = max(days, int((window + 260) * 1.5))   # đủ phiên cho SMA200 + cửa sổ đang xem
    df = data_service.fetch_history(symbol, days)
    if len(df) < 30:
        raise ValueError(f"Không lấy được dữ liệu cho mã '{symbol}': chỉ có {len(df)} phiên, quá ít để phân tích.")
    df = compute_indicators(df)
    analysis = explain_latest(df)
    patterns = detect_patterns(df)
    rec = recommend(df, analysis, patterns)

    c = df.copy()
    c["time"] = c["time"].dt.strftime("%Y-%m-%d")
    c[_IND_COLS] = c[_IND_COLS].round(4)
    c["volume"] = c["volume"].astype("int64")
    # NaN -> None (JSON null)
    candles = c.astype(object).where(pd.notna(c), None).to_dict("records")
    last = df.iloc[-1]
    off = max(0, len(df) - window)  # chỉ hiển thị `months` tháng gần nhất (chỉ báo/mô hình đã tính trên toàn bộ lịch sử để đủ dữ liệu khởi động)
    candles = candles[off:]
    shown = [dict(p, index=p["index"] - off) for p in patterns if p["index"] - p["n_candles"] + 1 >= off]
    try:
        trend = trend_view(df, load_params(params_path(months)), window)
    except Exception as e:
        trend = {"lines": [], "scenarios": [], "validated": {}, "levels": None, "action": "Chờ",
                 "message": f"Không tính được đường xu hướng ({type(e).__name__})."}
    try:
        chart_patterns = chart_view(df, load_cp_params(cp_path(months)), window=window)
    except Exception as e:
        chart_patterns = {"action": "Không có mô hình", "items": [], "validation": {"has_params": False},
                          "message": f"Không nhận diện được mô hình giá ({type(e).__name__})."}
    try:
        model = model_status(df, patterns)
    except Exception as e:  # mô hình hỏng không được làm sập cả trang
        model = {"status": "error", "message": f"Không đọc được mô hình xác suất ({type(e).__name__})."}
    return {"symbol": symbol.strip().upper(), "count": len(candles),
            "last_date": df["time"].iloc[-1].strftime("%Y-%m-%d"),
            "last_close": round(float(last["close"]), 2),
            "analysis": analysis, "patterns": shown, "recommendation": rec, "candles": candles,
            "data_quality": data_quality(df), "model": model, "trend": trend, "chart_patterns": chart_patterns, "months": months}


def get_payload(symbol: str, days: int = 700, months: int = 3) -> dict:
    """build_payload có cache theo (mã, days, months). Lỗi không được cache."""
    key = (symbol.strip().upper(), days, months)
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < _TTL_SECONDS:
            return hit[1]
    result = build_payload(symbol, days, months)
    with _lock:
        _cache[key] = (now, result)
        while len(_cache) > _MAX_ENTRIES:
            _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
    return result
