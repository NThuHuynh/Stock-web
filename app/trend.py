"""Đường xu hướng trong 3 tháng gần nhất (WINDOW phiên), dự phóng 3 kịch bản, vùng mua/bán - có kiểm định train/validation/test.

NHÂN QUẢ (không rò rỉ): đường tại phiên t chỉ dùng nến <= t. Một đỉnh/đáy cần k nến SAU nó để được xác nhận
(pivot i hợp lệ ở phiên t chỉ khi i + k <= t). Độ biến động, xu hướng cửa sổ cũng chỉ dùng dữ liệu đến t.
ĐƯỜNG "QUAN TRỌNG": tối đa 1 hỗ trợ + 1 kháng cự, mỗi đường >= 3 điểm chạm, chưa bị phá, đang gần giá (<= 12%).
HỌC (rất đơn giản): bảng xác suất 3 kịch bản (giảm/đi ngang/tăng sau h phiên) theo "trạng thái" = (vị trí giá trong kênh, hướng xu hướng).
  Fit trên TRAIN; chọn (k, tol, m) trên VALIDATION; báo cáo trên TEST một lần. Nhãn dùng purge như app/model.py.
KIỂM ĐỊNH: (1) bảng xác suất phải thắng dự đoán nền VÀ bảng chỉ có xu hướng (đường có thật sự thêm giá trị không?) VÀ benchmark dịch vòng;
  (2) vùng mua / vùng bán phải thắng rút ngày ngẫu nhiên. Mức ý nghĩa chia Bonferroni cho 3 phép thử.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .backtest import START
from .model import _greedy, _rows, make_folds
from .research import MONTH, _clean, _gross_hold, _hold_returns, random_benchmark

WINDOW, MIN_TOUCH, MAX_DIST, ZONE, HORIZON = 63, 3, 0.12, 0.25, 20
MONTHS = (1, 3, 6, 12)                                # các mức người dùng được chọn; MỖI mức kiểm định riêng


def window_of(months):
    return months * 21                                # ~21 phiên / tháng


def params_path(months):
    return Path(__file__).with_name(f"trend_params_{months}m.json")
GRID = [(2, 0.5), (3, 0.5), (3, 1.0), (5, 1.0)]     # (k nến xác nhận pivot, tol * độ biến động)
M_GRID = [5, 20, 50]                                  # độ co về xác suất nền
PARAMS_PATH = Path(__file__).with_name("trend_params.json")
DEFAULT_GRID = GRID[1]


def _sig(c):
    return pd.Series(c).pct_change().rolling(20).std().clip(lower=0.004).to_numpy()


def _is_pivot(x, k, high):
    out = np.zeros(len(x), bool)
    for i in range(k, len(x) - k):
        seg = x[i - k:i + k + 1]
        out[i] = x[i] >= seg.max() if high else x[i] <= seg.min()
    return out


def _best(idx, px, c, t, lo, tol, kind, window=WINDOW):
    best = None
    for a in range(len(idx)):
        for b in range(a + 1, len(idx)):
            i0, i1 = idx[a], idx[b]
            if i1 - i0 < 5:
                continue
            slope = (px[i1] - px[i0]) / (i1 - i0)
            touches = [m for m in idx if abs(px[m] - (px[i0] + slope * (m - i0))) <= tol]
            if len(touches) < MIN_TOUCH:
                continue
            lv = px[i0] + slope * (np.arange(i0, t + 1) - i0)
            seg = c[i0:t + 1]
            if (seg < lv - tol).any() if kind == "support" else (seg > lv + tol).any():
                continue                                  # đã bị phá -> bỏ
            val = lv[-1]
            if abs(c[t] - val) > MAX_DIST * c[t]:
                continue                                  # quá xa giá hiện tại -> không hữu ích cho quyết định
            score = len(touches) + (max(touches) - lo) / window   # nhiều điểm chạm + chạm gần đây
            if best is None or score > best["score"]:
                best = {"kind": kind, "i0": int(i0), "p0": float(px[i0]), "slope": float(slope), "val": float(val),
                        "touches": len(touches), "score": float(score)}
    return best


def state_at(h, l, c, ph, pl, sig, t, k, tol_mult, window=WINDOW):
    """(hỗ trợ, kháng cự, vị trí p trong kênh, bucket, xu hướng) tại phiên t. Chỉ dùng dữ liệu <= t."""
    lo = t - window + 1
    if lo < 0 or np.isnan(sig[t]):
        return None, None, np.nan, 0, -1
    y = np.log(c[lo:t + 1])
    x = np.arange(window) - (window - 1) / 2
    drift = x @ (y - y.mean()) / (x @ x) * (window - 1)
    thr = 0.5 * sig[t] * np.sqrt(window)
    trend = 2 if drift > thr else 0 if drift < -thr else 1
    tol = tol_mult * sig[t] * c[t]
    S = _best(lo + np.where(pl[lo:t - k + 1])[0], l, c, t, lo, tol, "support", window)
    R = _best(lo + np.where(ph[lo:t - k + 1])[0], h, c, t, lo, tol, "resistance", window)
    if S and R and R["val"] > S["val"]:
        p = (c[t] - S["val"]) / (R["val"] - S["val"])
        return S, R, float(p), (1 if p < 0 else 2 if p < 1 / 3 else 3 if p < 2 / 3 else 4 if p <= 1 else 5), trend
    return S, R, np.nan, 0, trend


def compute_states(ctx, k, tol_mult, window=WINDOW):
    d = ctx["d"]
    h, l, c = (d[x].to_numpy(float) for x in ("high", "low", "close"))
    n, sig = len(c), _sig(c)
    ph, pl = _is_pivot(h, k, True), _is_pivot(l, k, False)
    pos, bucket, trend = np.full(n, np.nan), np.zeros(n, int), np.full(n, -1)
    for t in range(window - 1, n):
        _, _, pos[t], bucket[t], trend[t] = state_at(h, l, c, ph, pl, sig, t, k, tol_mult, window)
    return {"pos": pos, "bucket": bucket, "trend": trend, "state": bucket * 3 + np.maximum(trend, 0), "sig": sig}


def labels(ctx, sig, h):
    """0 = giảm, 1 = đi ngang, 2 = tăng: lợi suất h phiên (mua mở cửa t+1, bán mở cửa t+1+h) so với ±0,5*sigma*sqrt(h)."""
    g = _gross_hold(ctx["op"], h, ctx["flag"])
    thr = 0.5 * sig * np.sqrt(h)
    return np.where(np.isnan(g) | np.isnan(thr), -1, np.where(g > thr, 2, np.where(g < -thr, 0, 1)))


def fit_table(state, y, n_states, m):
    prior = np.bincount(y, minlength=3) / len(y)
    cnt = np.zeros((n_states, 3))
    np.add.at(cnt, (state, y), 1)
    return (cnt + m * prior) / (cnt.sum(1, keepdims=True) + m), prior


def _ll(P, y):
    return float(-np.mean(np.log(np.clip(P[np.arange(len(y)), y], 1e-6, 1))))


# ------------------------------------------------------------------ TRAIN -> VALIDATION -> TEST
def run_trend(ctxs, h=HORIZON, hold=10, train_len=12 * MONTH, val_len=3 * MONTH, test_len=3 * MONTH,
              n_null=300, alpha=0.05, seed=0, window=WINDOW) -> dict:
    a = alpha / 3  # Bonferroni: 3 giả thuyết (xác suất kịch bản, vùng mua, vùng bán)
    D = []
    for c in ctxs:
        per = {g: compute_states(c, g[0], g[1], window) for g in GRID}
        n = len(c["cl"])
        D.append({"per": per, "y": labels(c, per[GRID[0]]["sig"], h), "net": _hold_returns(c["op"], hold, c["flag"]),
                  "gross": _gross_hold(c["op"], hold, c["flag"]), "dates": c["dates"], "n": n,
                  "PL": np.full((n, 3), np.nan), "PT": np.full((n, 3), np.nan), "PU": np.full((n, 3), np.nan),
                  "pos": np.full(n, np.nan), "test": np.zeros(n, bool)})
    dates = np.unique(np.concatenate([d["dates"][START:] for d in D]))
    chosen, used = [], 0
    for f in make_folds(dates, train_len, val_len, test_len):
        def rows(g, k, purge):
            out = []
            for d in D:
                v = (d["y"] >= 0) & (d["per"][g]["trend"] >= 0) & (np.arange(d["n"]) >= START)
                out.append(_rows(d["dates"], v, h, *f[k], purge))
            return out
        best = None
        for g in GRID:
            rt, rv = rows(g, "tr", True), rows(g, "va", True)
            st = np.concatenate([d["per"][g]["state"][r] for d, r in zip(D, rt)]); yt = np.concatenate([d["y"][r] for d, r in zip(D, rt)])
            sv = np.concatenate([d["per"][g]["state"][r] for d, r in zip(D, rv)]); yv = np.concatenate([d["y"][r] for d, r in zip(D, rv)])
            if len(yt) < 100 or len(yv) < 20:
                continue
            for m in M_GRID:
                P, _ = fit_table(st, yt, 18, m)
                loss = _ll(P[sv], yv)
                if best is None or loss < best[0]:
                    best = (loss, g, m)
        if best is None:
            continue
        _, g, m = best
        rt, rte = rows(g, "tr", True), rows(g, "te", False)
        if sum(len(r) for r in rte) < 20:
            continue
        st = np.concatenate([d["per"][g]["state"][r] for d, r in zip(D, rt)]); yt = np.concatenate([d["y"][r] for d, r in zip(D, rt)])
        tt = np.concatenate([d["per"][g]["trend"][r] for d, r in zip(D, rt)])
        PL, prior = fit_table(st, yt, 18, m)
        PT, _ = fit_table(tt, yt, 3, m)
        for d, r in zip(D, rte):
            d["PL"][r], d["PT"][r], d["PU"][r] = PL[d["per"][g]["state"][r]], PT[d["per"][g]["trend"][r]], prior
            d["pos"][r], d["test"][r] = d["per"][g]["pos"][r], True
        chosen.append({"k": g[0], "tol": g[1], "m": m}); used += 1
    if used == 0:
        return {"folds": 0, "verdict": "Không đủ dữ liệu cho cấu hình này."}

    def pooled(key):
        ok = [~np.isnan(d[key][:, 0]) & (d["y"] >= 0) for d in D]
        return np.concatenate([d[key][o] for d, o in zip(D, ok)]), np.concatenate([d["y"][o] for d, o in zip(D, ok)])
    (PL, y), (PT, _), (PU, _) = pooled("PL"), pooled("PT"), pooled("PU")
    ll_l, ll_t, ll_u = _ll(PL, y), _ll(PT, y), _ll(PU, y)
    rng, null = np.random.default_rng(seed), []
    for _ in range(n_null):  # BENCHMARK NGẪU NHIÊN: dịch vòng xác suất lệch thời gian so với nhãn
        Ps, ys = [], []
        for d in D:
            o = int(rng.integers(30, max(31, d["n"] - 30)))
            P = np.roll(d["PL"], o, axis=0); ok = ~np.isnan(P[:, 0]) & (d["y"] >= 0)
            Ps.append(P[ok]); ys.append(d["y"][ok])
        null.append(_ll(np.concatenate(Ps), np.concatenate(ys)))
    p_prob = round((1 + int(np.sum(np.array(null) <= ll_l))) / (1 + n_null), 4)
    res = {"window": window, "h": h, "hold": hold, "folds": used, "chosen": chosen, "test_rows": int(len(y)), "alpha_each": round(a, 4),
           "logloss_lines": round(ll_l, 4), "logloss_trend_only": round(ll_t, 4), "logloss_baseline": round(ll_u, 4), "p_null": p_prob}
    # Đường phải thêm giá trị THẬT: tốt hơn dự đoán nền và tốt hơn bảng chỉ-có-xu-hướng ít nhất 0,5% (kích thước hiệu ứng), và vượt benchmark dịch vòng
    res["passes_prob"] = bool(ll_l < ll_u and ll_l <= 0.995 * ll_t and p_prob < a)
    for name, side in (("buy", "buy"), ("sell", "sell")):  # vùng mua / vùng bán vs rút ngày ngẫu nhiên
        sig, pool = [], []
        for d in D:
            r = d["net"] if side == "buy" else -d["gross"]
            ok = d["test"] & ~np.isnan(r)
            pool.append(r[ok])
            m = (d["pos"] >= 0) & (d["pos"] <= ZONE) if side == "buy" else (d["pos"] >= 1 - ZONE) & (d["pos"] <= 1)
            sig += [r[t] for t in _greedy(m & d["test"], ok, hold)]
        pool = np.concatenate(pool)
        b = random_benchmark(float(np.mean(sig)), pool, len(sig), 1000, seed) if len(sig) else None
        res[name] = {"n": len(sig), "avg_pct": round(float(np.mean(sig)) * 100, 2) if sig else None,
                     "base_pct": round(float(pool.mean()) * 100, 3) if len(pool) else None, "p": b and b["p"]}
        res[f"passes_{name}"] = bool(b and len(sig) >= 30 and b["p"] < a and np.mean(sig) > pool.mean())
    ok_any = res["passes_prob"] or res["passes_buy"] or res["passes_sell"]
    res["verdict"] = ("Có thành phần vượt benchmark ngẫu nhiên (xem passes_*); thành phần không vượt thì không hiển thị/ghi chú chưa kiểm định"
                      if ok_any else "KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, chỉ hiển thị đường xu hướng mang tính minh họa")
    return _clean(res)


# ------------------------------------------------------------------ SẢN XUẤT + PHỤC VỤ
def fit_production(ctxs, h, g, m, window=504, win=WINDOW):
    st, y = [], []
    for c in ctxs:
        S = compute_states(c, g[0], g[1], win); lb = labels(c, S["sig"], h); n = len(lb)
        ok = (lb >= 0) & (S["trend"] >= 0) & (np.arange(n) >= max(START, n - window))
        st.append(S["state"][ok]); y.append(lb[ok])
    P, prior = fit_table(np.concatenate(st), np.concatenate(y), 18, m)
    return {"window": win, "h": h, "k": g[0], "tol": g[1], "m": m, "table": P.tolist(), "prior": prior.tolist(),
            "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d")}


def save_params(params, v, path=PARAMS_PATH):
    keep = {k: v.get(k) for k in ("passes_prob", "passes_buy", "passes_sell", "p_null", "logloss_lines", "logloss_trend_only",
                                  "logloss_baseline", "buy", "sell", "verdict", "alpha_each")}
    Path(path).write_text(json.dumps({**params, "validation": keep}, ensure_ascii=False, indent=1), encoding="utf-8")


def load_params(path=PARAMS_PATH):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def trend_view(df, params=None, window=WINDOW) -> dict:
    """Đường xu hướng + 3 kịch bản + vùng mua/bán cho phiên cuối. df: OHLC đầy đủ lịch sử."""
    if params and params.get("window", WINDOW) != window:   # tham số kiểm định cho cửa sổ khác -> KHÔNG được coi là đã kiểm định
        params = None
    k, tolm = (params["k"], params["tol"]) if params else DEFAULT_GRID
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    n, t = len(c), len(c) - 1
    sig = _sig(c)
    ph, pl = _is_pivot(h, k, True), _is_pivot(l, k, False)
    S, R, p, bucket, trend = state_at(h, l, c, ph, pl, sig, t, k, tolm, window)
    v = (params or {}).get("validation", {})
    flags = {"prob": bool(v.get("passes_prob")), "buy": bool(v.get("passes_buy")), "sell": bool(v.get("passes_sell"))}
    times = df["time"].dt.strftime("%Y-%m-%d").tolist()
    out = {"window": window, "validated": flags, "lines": [], "scenarios": [], "levels": None, "action": None,
           "message": None}
    for ln in (S, R):
        if ln:
            xs = range(ln["i0"], t + 1)
            out["lines"].append({"kind": ln["kind"], "touches": ln["touches"],
                                 "points": [{"time": times[i], "value": round(ln["p0"] + ln["slope"] * (i - ln["i0"]), 2)} for i in (ln["i0"], t)]})
    if not (S and R and R["val"] > S["val"]):
        out["message"] = "Không có cặp đường hỗ trợ/kháng cự đủ quan trọng (≥3 điểm chạm, chưa bị phá, gần giá) trong 3 tháng gần nhất."
        out["action"] = "Chờ"
        return out
    s_t, r_t, w = S["val"], R["val"], R["val"] - S["val"]
    tol = tolm * sig[t] * c[t]
    fut = pd.bdate_range(pd.Timestamp(times[-1]) + pd.Timedelta(days=1), periods=HORIZON).strftime("%Y-%m-%d").tolist()
    probs = None
    if flags["prob"] and params:
        probs = params["table"][bucket * 3 + trend]       # [giảm, đi ngang, tăng]
    targets = {"down": ("Giảm", s_t - w, probs and probs[0]), "flat": ("Đi ngang", c[t], probs and probs[1]), "up": ("Tăng", r_t + w, probs and probs[2])}
    for key, (label, tgt, pr) in targets.items():
        path = np.linspace(c[t], tgt, HORIZON + 1)[1:]
        out["scenarios"].append({"key": key, "label": label, "target": round(float(tgt), 2),
                                 "prob": None if pr is None else round(float(pr) * 100, 1),
                                 "points": [{"time": times[-1], "value": round(float(c[t]), 2)}] + [{"time": d, "value": round(float(v), 2)} for d, v in zip(fut, path)]})
    out["levels"] = {"support": round(s_t, 2), "resistance": round(r_t, 2), "pos": round(p, 2),
                     "buy_zone": [round(s_t, 2), round(s_t + ZONE * w, 2)], "sell_zone": [round(r_t - ZONE * w, 2), round(r_t, 2)],
                     "stop": round(s_t - tol, 2), "breakout": round(r_t, 2)}
    out["action"] = ("Thủng hỗ trợ: tránh/bán" if p < 0 else "Vượt kháng cự: chờ xác nhận" if p > 1 else
                     "Vùng mua" if p <= ZONE else "Vùng bán" if p >= 1 - ZONE else "Chờ")
    return out
