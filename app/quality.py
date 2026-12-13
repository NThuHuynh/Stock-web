"""Kiểm tra chất lượng dữ liệu giá.

HOSE giới hạn biên độ ±7%/phiên. Một phiên đóng cửa lệch > 7,5% so với phiên trước thường là DẤU HIỆU giá chưa được điều chỉnh
cho chia tách / cổ phiếu thưởng / cổ tức (hoặc phiên chào sàn). Nếu không xử lý, backtest sẽ thấy "tín hiệu" giả.
"""
import numpy as np
import pandas as pd

LIMIT = 0.075


def flag_series(close) -> np.ndarray:
    c = np.asarray(close, float)
    f = np.zeros(len(c), bool)
    f[1:] = np.abs(c[1:] / c[:-1] - 1) > LIMIT
    return f


def data_quality(df: pd.DataFrame) -> dict:
    f = flag_series(df["close"])
    idx = np.where(f)[0]
    c = df["close"].to_numpy(float)
    return {"n_sessions": int(len(df)), "n_flags": int(f.sum()), "limit_pct": LIMIT * 100,
            "zero_volume_days": int((df["volume"] <= 0).sum()),
            "flags": [{"time": df["time"].iloc[i].strftime("%Y-%m-%d"), "ret_pct": round(float(c[i] / c[i - 1] - 1) * 100, 1)}
                      for i in idx[-10:]]}
