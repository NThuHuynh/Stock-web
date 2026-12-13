"""Mô hình giá cổ điển (2 đỉnh/2 đáy, vai-đầu-vai, tam giác, nêm, cờ, cờ đuôi nheo, hình chữ nhật, đáy vòng cung, cốc & tay cầm).

NHÂN QUẢ: kết quả tại phiên t chỉ dùng nến <= t. Đỉnh/đáy (pivot) cần k nến SAU nó mới được xác nhận (i + k <= t).
TÍN HIỆU: "Mua"/"Bán" CHỈ ở phiên đầu tiên giá ĐÓNG CỬA vượt đường kích hoạt (cổ/đường biên) = xác nhận; khớp lệnh ở giá mở cửa phiên sau.
          "Giữ" = mô hình đang hình thành, chưa xác nhận (theo dõi, chờ vượt đường kích hoạt).
CÁCH VIẾT GỌN: chỉ viết bộ nhận diện cho phía TĂNG; phía GIẢM chạy lại trên chuỗi đã lật dấu (high<->-low, close<->-close).
"""
import numpy as np

from .trend import _is_pivot, _sig

# khóa -> (tên tiếng Việt, hướng)
NAMES = {
    "double_bottom": ("Hai đáy (W)", 1), "double_top": ("Hai đỉnh (M)", -1),
    "inverse_head_shoulders": ("Vai-đầu-vai ngược", 1), "head_shoulders": ("Vai-đầu-vai", -1),
    "ascending_triangle": ("Tam giác tăng (hướng lên)", 1), "descending_triangle": ("Tam giác giảm (hướng xuống)", -1),
    "symmetrical_triangle_up": ("Tam giác cân (bứt phá lên)", 1), "symmetrical_triangle_down": ("Tam giác cân (phá xuống)", -1),
    "falling_wedge": ("Nêm hướng xuống", 1), "rising_wedge": ("Nêm hướng lên", -1),
    "rectangle_up": ("Hình chữ nhật (bứt phá lên)", 1), "rectangle_down": ("Hình chữ nhật (phá xuống)", -1),
    "bull_flag": ("Cờ chữ nhật tăng", 1), "bear_flag": ("Cờ chữ nhật giảm", -1),
    "bull_pennant": ("Cờ đuôi nheo tăng", 1), "bear_pennant": ("Cờ đuôi nheo giảm", -1),
    "rounding_bottom": ("Đáy vòng cung", 1), "rounding_top": ("Đỉnh vòng cung", -1),
    "cup_handle": ("Cốc và tay cầm", 1), "cup_handle_inverted": ("Cốc và tay cầm ngược", -1),
}
_MIRROR = {"double_bottom": "double_top", "inverse_head_shoulders": "head_shoulders", "ascending_triangle": "descending_triangle",
           "symmetrical_triangle_up": "symmetrical_triangle_down", "falling_wedge": "rising_wedge", "rectangle_up": "rectangle_down",
           "bull_flag": "bear_flag", "bull_pennant": "bear_pennant", "rounding_bottom": "rounding_top", "cup_handle": "cup_handle_inverted"}
MAX_AGE = 25
# độ "đặc trưng": mô hình nào đứng trước thì thắng khi nhiều mô hình cùng xác nhận trong một phiên, một hướng
_RANK = ["cup_handle", "inverse_head_shoulders", "double_bottom", "rounding_bottom", "bull_flag", "bull_pennant",
         "ascending_triangle", "falling_wedge", "symmetrical_triangle_up", "rectangle_up"]
_MIRROR_INV = {v: k for k, v in _MIRROR.items()}


def _status(c, lv, i0, t, tol, sc=1.0):
    """lv = giá trị đường kích hoạt tại các phiên i0..t. 'confirmed' nếu t là phiên đầu tiên đóng cửa vượt; 'forming' nếu chưa vượt."""
    if t - i0 > MAX_AGE * sc or i0 > t:
        return None
    if c[t] > lv[-1] and (len(lv) == 1 or (c[i0:t] <= lv[:-1] + tol).all()):
        return "confirmed"
    return "forming" if (c[i0:t + 1] <= lv + tol).all() else None


def _double_bottom(h, l, c, PL, t, tol, sc=1.0):
    best = None
    for x in range(max(0, len(PL) - 4), len(PL)):
        for y in range(x + 1, len(PL)):
            ia, ib = PL[x], PL[y]
            if not 8 * sc <= ib - ia <= 45 * sc or abs(l[ia] - l[ib]) > 2 * tol:
                continue
            neck, low = h[ia:ib + 1].max(), min(l[ia], l[ib])
            if neck - low < 3 * tol or c[ib:t + 1].min() < low - tol or l[ia:ib + 1].min() < low - tol:
                continue   # không được có đáy thấp hơn nằm giữa hai đáy (đó là vai-đầu-vai)
            st = _status(c, np.full(t - ib, neck), ib + 1, t, tol, sc)
            if st and (best is None or ib > best["start_b"]):
                best = {"key": "double_bottom", "status": st, "trigger": neck, "target": neck + (neck - (l[ia] + l[ib]) / 2),
                        "stop": low - tol, "start_b": ib, "start": ia, "seg": [[(ia, l[ia]), (ib, l[ib])], [(ia, neck), (t, neck)]]}
    return best


def _inverse_hs(h, l, c, PL, t, tol, sc=1.0):
    if len(PL) < 3:
        return None
    ia, ib, ic = PL[-3:]
    pa, pb, pc = l[ia], l[ib], l[ic]
    if not (pb < min(pa, pc) - 2 * tol and abs(pa - pc) <= 2.5 * tol and 5 * sc <= ib - ia <= 35 * sc and 5 * sc <= ic - ib <= 35 * sc):
        return None
    i1, i2 = ia + int(np.argmax(h[ia:ib + 1])), ib + int(np.argmax(h[ib:ic + 1]))
    slope = (h[i2] - h[i1]) / (i2 - i1) if i2 > i1 else 0.0
    neck = lambda i: h[i1] + slope * (i - i1)
    if neck(ib) - pb < 3 * tol or c[ic:t + 1].min() < pc - tol:
        return None
    st = _status(c, neck(np.arange(ic + 1, t + 1)), ic + 1, t, tol, sc)
    if not st:
        return None
    return {"key": "inverse_head_shoulders", "status": st, "trigger": float(neck(t)), "target": float(neck(t) + neck(ib) - pb),
            "stop": pc - tol, "start": ia, "seg": [[(i1, h[i1]), (t, neck(t))], [(ia, pa), (ib, pb)], [(ib, pb), (ic, pc)]]}


def _converging(h, l, c, PH, PL, t, tol, sc=1.0):
    """Tam giác / nêm / hình chữ nhật từ 2 đỉnh gần nhất và 2 đáy gần nhất. Chỉ xét phía bứt phá LÊN."""
    PH = [i for i in PH if i >= t - 45 * sc]; PL = [i for i in PL if i >= t - 45 * sc]
    if len(PH) < 2 or len(PL) < 2:
        return None
    h1, h2, l1, l2 = PH[-2], PH[-1], PL[-2], PL[-1]
    if t - max(h2, l2) > 20 * sc or h2 - h1 < 4 or l2 - l1 < 4:
        return None
    su, sl = (h[h2] - h[h1]) / (h2 - h1), (l[l2] - l[l1]) / (l2 - l1)
    U = lambda i: h[h2] + su * (i - h2)
    L = lambda i: l[l2] + sl * (i - l2)
    s = min(h1, l1)
    if t - s < 15 * sc:
        return None
    xs = np.arange(s, t)
    if (c[s:t] > U(xs) + tol).any() or (c[s:t] < L(xs) - tol).any():
        return None                                         # đã bị phá trước đó
    w0, w1, du, dl = U(s) - L(s), U(t) - L(t), U(t) - U(s), L(t) - L(s)
    if w0 <= 0 or w1 <= 0 or c[t] < L(t) - tol:
        return None
    flat, up, dn = (lambda d: abs(d) <= 1.5 * tol), (lambda d: d > 1.5 * tol), (lambda d: d < -1.5 * tol)
    conv = w1 <= 0.7 * w0
    key = ("ascending_triangle" if flat(du) and up(dl) and conv else
           "symmetrical_triangle_up" if dn(du) and up(dl) and conv else
           "falling_wedge" if dn(du) and dn(dl) and conv else
           "rectangle_up" if flat(du) and flat(dl) and abs(w1 - w0) <= 0.2 * w0 and w0 >= 4 * tol else None)
    if not key:
        return None
    return {"key": key, "status": "confirmed" if c[t] > U(t) else "forming", "trigger": float(U(t)), "target": float(U(t) + w0),
            "stop": float(L(t) - tol), "start": int(s), "seg": [[(s, U(s)), (t, U(t))], [(s, L(s)), (t, L(t))]]}


def _flag(h, l, c, sig, t, tolm, sc=1.0):
    """Cột cờ (tăng mạnh) + vùng tích lũy ngắn rồi bứt phá lên. Cờ: kênh song song; đuôi nheo: hội tụ."""
    for p in [int(x * sc) for x in (12, 8, 5)]:
        for q in [int(x * sc) for x in (14, 10, 6)]:
            e = t - q
            if e - p < 0:
                continue
            pole = c[e] - c[e - p]
            if pole < 2.5 * sig[t] * abs(c[t]) * np.sqrt(p):
                continue
            tol = tolm * sig[e - p] * abs(c[t])         # nhiễu nền đo TRƯỚC cột cờ (độ biến động phiên t đã bị cột cờ làm phồng)
            x = np.arange(q)
            hh, ll = h[e:t], l[e:t]
            ah, bh = np.polyfit(x, hh, 1); al, bl = np.polyfit(x, ll, 1)
            bh += (hh - (ah * x + bh)).max(); bl += (ll - (al * x + bl)).min()     # đường bao
            ws, we = bh - bl, (ah - al) * q + bh - bl
            if ws <= 0 or we <= 0 or hh.max() - ll.min() > 0.5 * pole or ll.min() < c[e - p] + 0.5 * pole:
                continue
            if ah > 0.1 * pole / p or al > 0.1 * pole / p:
                continue                                                           # phải đi ngang hoặc nghiêng xuống
            key = ("bull_flag" if abs(we - ws) <= max(0.3 * ws, 2 * tol) else            # kênh song song
                   "bull_pennant" if we <= 0.65 * ws and ws > tol else None)   # hội tụ
            if not key:
                continue
            up_t = ah * q + bh
            if (c[e:t] > ah * x + bh + tol).any():                                  # đã bứt phá trước đó
                continue
            return {"key": key, "status": "confirmed" if c[t] > up_t else "forming", "trigger": float(up_t), "target": float(c[t] + pole),
                    "stop": float(al * q + bl - tol), "start": int(e - p),
                    "seg": [[(e - p, c[e - p]), (e, c[e])], [(e, bh), (t, up_t)], [(e, bl), (t, al * q + bl)]]}
    return None


def _r2_bowl(seg):
    x = np.linspace(0, 1, len(seg))
    a, b, c0 = np.polyfit(x, seg, 2)
    if a <= 0 or not 0.3 <= -b / (2 * a) <= 0.7:
        return 0.0
    ss = ((seg - seg.mean()) ** 2).sum()
    return float(1 - ((seg - (a * x * x + b * x + c0)) ** 2).sum() / ss) if ss > 0 else 0.0


def _bowl_ok(bowl, tol):
    rim, low = bowl[:4].max(), bowl.min()
    depth = rim - low
    return (rim, low, depth) if (depth >= 6 * tol and bowl[:4].mean() >= low + 0.6 * depth and bowl[-3:].mean() >= low + 0.6 * depth
                                  and _r2_bowl(bowl) >= 0.8) else None


def _rounding(h, l, c, t, tol, sc=1.0):
    for m in [int(x * sc) for x in (25, 40, 55)]:
        if t - m < 0:
            continue
        bowl = c[t - m:t]
        ok = _bowl_ok(bowl, tol)
        if not ok or (bowl[4:] > ok[0] + tol).any():
            continue
        rim, low, depth = ok
        st = "confirmed" if c[t] > rim else "forming" if c[t] >= low + 0.8 * depth else None
        if st:
            return {"key": "rounding_bottom", "status": st, "trigger": float(rim), "target": float(rim + depth), "stop": float(low),
                    "start": t - m, "seg": [[(t - m, bowl[0]), (t - 1, bowl[-1])], [(t - m, rim), (t, rim)]]}
    return None


def _cup_handle(h, l, c, t, tol, sc=1.0):
    for q in [int(x * sc) for x in (12, 8, 5)]:
        for m in [int(x * sc) for x in (45, 35, 25)]:
            if t - q - m < 0:
                continue
            bowl = c[t - q - m:t - q]
            ok = _bowl_ok(bowl, tol)
            if not ok or (bowl[4:] > ok[0] + tol).any():
                continue
            rim, low, depth = ok
            hh, ll = h[t - q:t], l[t - q:t]
            trig = max(rim, hh.max())
            drop = hh.max() - ll.min()
            if ll.min() < low + 0.5 * depth or not tol <= drop <= depth / 3 or c[t - q:t].max() > rim + tol:
                continue
            st = "confirmed" if c[t] > trig else "forming" if c[t] <= trig + tol else None
            if st:
                return {"key": "cup_handle", "status": st, "trigger": float(trig), "target": float(trig + depth), "stop": float(ll.min() - tol),
                        "start": t - q - m, "seg": [[(t - q - m, bowl[0]), (t - q - 1, bowl[-1])], [(t - q - m, rim), (t, trig)]]}
    return None


def _bull(h, l, c, ph, pl, sig, t, k, tolm, window=63):
    lo = max(0, t - window + 1)
    sc = max(1.0, window / 63)               # cửa sổ dài hơn 3 tháng thì cho phép mô hình lớn hơn tương ứng
    tol = tolm * sig[t] * abs(c[t])          # abs: chuỗi lật dấu có giá âm
    PH = lo + np.where(ph[lo:t - k + 1])[0]
    PL = lo + np.where(pl[lo:t - k + 1])[0]
    out = [_double_bottom(h, l, c, PL, t, tol, sc), _inverse_hs(h, l, c, PL, t, tol, sc), _converging(h, l, c, PH, PL, t, tol, sc),
           _flag(h, l, c, sig, t, tolm, sc), _rounding(h, l, c, t, tol, sc), _cup_handle(h, l, c, t, tol, sc)]
    return [d for d in out if d]


def prepare_series(df, k, window=63):
    """Mảng dùng chung cho mọi phiên: (thuận, lật dấu) + độ biến động."""
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    ph, pl = _is_pivot(h, k, True), _is_pivot(l, k, False)
    return {"up": (h, l, c, ph, pl), "dn": (-l, -h, -c, pl, ph), "sig": _sig(c), "k": k, "window": window}


def detect_at(S, t, tolm):
    """Mọi mô hình xác nhận/đang hình thành tại phiên t (chỉ dùng dữ liệu <= t)."""
    if t < 30 or np.isnan(S["sig"][t]):
        return []
    out = []
    for sgn, name in ((1, "up"), (-1, "dn")):
        for d in _bull(*S[name], S["sig"], t, S["k"], tolm, S["window"]):
            if d["start"] < t - S["window"] + 1:
                continue                          # mô hình phải nằm TRỌN trong cửa sổ đang xem
            key = d["key"] if sgn == 1 else _MIRROR[d["key"]]
            d = dict(d, key=key, dir=sgn, trigger=sgn * d["trigger"], target=sgn * d["target"], stop=sgn * d["stop"],
                     seg=[[(i, sgn * p) for i, p in s] for s in d["seg"]])
            d["name_vi"] = NAMES[key][0]
            out.append(d)
    best = {}
    for d in out:                                  # khử trùng các tín hiệu XÁC NHẬN (giữ nguyên danh sách "đang hình thành")
        if d["status"] == "confirmed":
            r = _RANK.index(d["key"] if d["dir"] == 1 else _MIRROR_INV[d["key"]])
            if d["dir"] not in best or r < best[d["dir"]][0]:
                best[d["dir"]] = (r, d)
    return [d for d in out if d["status"] != "confirmed"] + [b[1] for b in best.values()]


def events(df, k, tolm, start=200, window=63):
    """Danh sách (t, key, hướng) các tín hiệu XÁC NHẬN lịch sử. Mỗi phiên chỉ dùng dữ liệu đến chính phiên đó."""
    S = prepare_series(df, k, window)
    return [(t, d["key"], d["dir"]) for t in range(start, len(df)) for d in detect_at(S, t, tolm) if d["status"] == "confirmed"]
