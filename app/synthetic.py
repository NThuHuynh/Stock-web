"""Dữ liệu giá giả để KIỂM TRA chính phương pháp kiểm định (biết trước dữ liệu có tín hiệu hay không).

- kind="random":      giá ngẫu nhiên thuần túy, KHÔNG có tín hiệu -> phương pháp phải KHÔNG vượt benchmark ngẫu nhiên.
- kind="momentum":    lợi suất hôm nay phụ thuộc cùng chiều vào hôm qua.
- kind="mean_revert": lợi suất hôm nay phụ thuộc ngược chiều hôm qua.
- kind="range":       giá dao động quanh một mức (hỗ trợ/kháng cự thật) -> vùng mua gần đáy phải có lợi.
- kind="planted":     lợi suất phiên t = strength * dấu(EMA12 - EMA26 tính đến phiên t-1) + nhiễu
                      (tức là "đặt" lợi suất theo tín hiệu dự đoán) -> phương pháp phải phát hiện được.
"""
import numpy as np
import pandas as pd


def from_closes(closes, seed: int = 0, start: str = "2020-01-01", volume_mean: float = 2_000_000) -> pd.DataFrame:
    """Dựng OHLCV từ chuỗi giá đóng cửa do bạn tự đặt (để viết test với giá xác định)."""
    rng = np.random.default_rng(seed)
    c = np.asarray(closes, float)
    n = len(c)
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.002, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.003, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.003, n)))
    v = rng.integers(int(volume_mean * 0.5), int(volume_mean * 1.5), n).astype(float)
    return pd.DataFrame({"time": pd.bdate_range(start, periods=n), "open": o, "high": h, "low": l, "close": c, "volume": v})


def make_ohlcv(n: int = 1200, kind: str = "random", seed: int = 0, strength: float = 0.004,
               sigma: float = 0.013, start_price: float = 60.0, kappa: float = 0.05) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    price, ef, es = start_price, start_price, start_price
    closes, r_prev = [], 0.0
    for _ in range(n):
        if kind == "random":
            mu = 0.0
        elif kind == "momentum":
            mu = 0.35 * r_prev
        elif kind == "mean_revert":
            mu = -0.35 * r_prev
        elif kind == "range":
            mu = -kappa * float(np.log(price / start_price))  # quay về giữa vùng -> có hỗ trợ/kháng cự thật
        elif kind == "planted":
            mu = strength * np.sign(ef - es)  # tín hiệu chỉ dùng dữ liệu đến phiên trước
        else:
            raise ValueError(f"kind không hợp lệ: {kind}")
        r = mu + rng.normal(0, sigma)
        price *= float(np.exp(r))
        ef += (price - ef) * 2 / 13
        es += (price - es) * 2 / 27
        closes.append(price); r_prev = r
    return from_closes(closes, seed=seed + 1000)
