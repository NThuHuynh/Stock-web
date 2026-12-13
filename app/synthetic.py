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


# ---------------------------------------------------------------- Hình dạng mô hình giá (dữ liệu giả có đáp án biết trước)
def _pl(points, n=None):
    xs, ys = zip(*points)
    return np.interp(np.arange(n or int(xs[-1]) + 1), xs, ys)


def _bowl(m, top=100.0, low=84.0, end=99.3):
    x = np.linspace(0, 1, m)
    return end + (top - end) * (1 - x) + (low - (top + end) / 2) * 4 * x * (1 - x)


SHAPES = {   # các hình dạng TĂNG (nến cuối = phiên đầu tiên đóng cửa vượt đường kích hoạt); hình GIẢM = lật dấu
    "double_bottom": lambda: _pl([(0, 110), (12, 90), (22, 104), (32, 90), (38, 104), (41, 108)]),
    "inverse_head_shoulders": lambda: _pl([(0, 104), (10, 92), (17, 104), (24, 84), (31, 104), (38, 92), (45, 104), (48, 109)]),
    "ascending_triangle": lambda: _pl([(0, 90), (5, 100), (12, 86), (18, 100), (24, 92), (31, 100), (36, 98), (38, 100.5), (41, 105)]),
    "symmetrical_triangle_up": lambda: _pl([(0, 100), (5, 110), (11, 90), (17, 106), (23, 94), (29, 102), (35, 98), (38, 101.5), (41, 104)]),
    "falling_wedge": lambda: _pl([(0, 105), (5, 112), (11, 88), (17, 103.6), (23, 85.6), (29, 95.2), (35, 83.2), (38, 92), (41, 96)]),
    "rectangle_up": lambda: _pl([(0, 95), (8, 100), (14, 90), (20, 100), (26, 90), (32, 100), (38, 90), (44, 100), (47, 104)]),
    "bull_flag": lambda: _pl([(0, 80), (9, 100), (18, 95), (19, 101)]),
    "bull_pennant": lambda: _pl([(0, 80), (9, 100), (11, 96), (13, 99), (15, 96.5), (17, 98), (18, 97), (19, 101)]),
    "rounding_bottom": lambda: np.r_[_bowl(40), 101.8],
    "cup_handle": lambda: np.r_[_bowl(35), _pl([(0, 99.3), (4, 96.5), (7, 99.2)]), 101.5],
}


def shape_closes(kind, seed=0, mirror=False, noise=0.003, lead=45, start=100.0):
    """Chuỗi giá đóng cửa: đoạn dẫn ngẫu nhiên + hình dạng (có nhiễu). Nến cuối là phiên bứt phá đầu tiên."""
    rng = np.random.default_rng(seed)
    path = SHAPES[kind]() * (1 + rng.normal(0, noise, len(SHAPES[kind]())))
    walk = np.cumsum(rng.normal(0, 0.006, lead))
    lead_p = path[0] * np.exp(walk - walk[-1])      # đoạn dẫn kết thúc đúng ở giá bắt đầu hình
    c = np.r_[lead_p, path] * start / path[0]
    return 2 * start - c if mirror else c


def pattern_world(n=1300, seed=0, strength=0.0, hold=10, sigma=0.01):
    """Chuỗi dài gồm nhiều hình dạng nối tiếp; sau phiên bứt phá giá trôi `strength`/ngày THEO HƯỚNG mô hình (đặt lợi suất theo tín hiệu).
    strength=0 là đối chứng ÂM (mô hình không có giá trị dự báo); strength>0 là đối chứng DƯƠNG."""
    rng = np.random.default_rng(seed)
    kinds = list(SHAPES)
    price, out = 100.0, [100.0]
    while len(out) < n:
        kind, mirror = kinds[rng.integers(len(kinds))], bool(rng.integers(2))
        seg = shape_closes(kind, int(rng.integers(1 << 30)), mirror, lead=40, start=price)
        out += list(seg)
        price = out[-1]
        drift = strength * (-1 if mirror else 1)
        for _ in range(hold):
            price *= float(np.exp(drift + rng.normal(0, sigma))); out.append(price)
        for _ in range(int(rng.integers(15, 40))):
            price *= float(np.exp(rng.normal(0, sigma))); out.append(price)
    return from_closes(np.array(out[:n]), seed=seed + 1)
