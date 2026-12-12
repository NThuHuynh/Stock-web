"""Mô hình học máy có quy trình kiểm định đầy đủ: TRAIN -> VALIDATION -> TEST, theo thời gian, có "purge".

BÀI TOÁN
- Mỗi (mã, phiên t) là một mẫu. Quan sát đến hết phiên t; vào lệnh ở giá MỞ CỬA t+1, bán ở giá mở cửa t+1+h (h >= 3 do T+2).
- TARGET:
    cls: y = 1 nếu lệnh LÃI SAU PHÍ (lợi suất ròng > 0)           -> xác suất "lệnh mua hôm nay có lãi"
    reg: y = lợi suất gộp / (độ biến động 20 phiên * sqrt(h))     -> lợi suất đã chuẩn hóa theo biến động
- FEATURES (11, liên tục, chuẩn hóa theo biến động để so sánh giữa mã và giữa các giai đoạn, chỉ dùng dữ liệu đến phiên t):
    rsi, bb_pos, ema_gap, macd_h, d_sma20, d_sma50, d_sma200, ret5, ret20, vol_ratio, pattern
- DATA SPLITTING: cửa sổ lăn theo thời gian [ train | validation | test ], test ngay sau validation. Nhãn của train/validation
  phải KẾT THÚC trước khi khối kế tiếp bắt đầu (purge) -> không rò rỉ nhãn tương lai.
- LEARNING SETUP: mỗi vòng, huấn luyện trên train (gộp tất cả mã), chọn siêu tham số (lambda L2) và ngưỡng ra quyết định trên
  VALIDATION, rồi đánh giá một lần trên TEST. Chuẩn hóa feature bằng thống kê của train.
- MODEL: hồi quy logistic có L2 (cls) hoặc hồi quy ridge (reg). Tuyến tính, ít tham số, dễ giải thích; phù hợp dữ liệu ít và nhiễu.
- LOSS: cls = log-loss (cross-entropy) + lambda*||w||^2 ; reg = MSE + lambda*||w||^2.
- BENCHMARK NGẪU NHIÊN: dịch vòng chuỗi dự đoán lệch thời gian (giữ tự tương quan, phá sự trùng khớp) -> p-value của AUC / IC;
  thêm so sánh log-loss với dự đoán bằng tỷ lệ nền của train, và so sánh lệnh với rút ngày ngẫu nhiên. Không vượt thì DỪNG.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .backtest import COST_BUY, COST_SELL, START, components
from .research import (MONTH, _clean, _gross_hold, contaminated, prepare, random_benchmark, ridge_fit)

FEATURES = ["rsi", "bb_pos", "ema_gap", "macd_h", "d_sma20", "d_sma50", "d_sma200", "ret5", "ret20", "vol_ratio", "pattern"]
MODEL_PATH = Path(__file__).with_name("model_params.json")
NET = lambda g: (1 + g) * (1 - COST_BUY) * (1 - COST_SELL) - 1


# ------------------------------------------------------------------ FEATURES + TARGET
def features(ctx):
    """Ma trận feature (n x 11) và độ biến động 20 phiên. Mọi giá trị tại phiên t chỉ dùng dữ liệu đến t."""
    d, c = ctx["d"], ctx["d"]["close"]
    sig = c.pct_change().rolling(20).std().clip(lower=0.004)
    cl = lambda s, k: s.clip(-k, k)
    rng = (d["bb_upper"] - d["bb_lower"]).replace(0, np.nan)
    X = pd.DataFrame({
        "rsi": (d["rsi14"] - 50) / 25,
        "bb_pos": cl((c - d["bb_lower"]) / rng * 2 - 1, 2),
        "ema_gap": cl((d["ema12"] - d["ema26"]) / c / sig, 5),
        "macd_h": cl(d["macd_hist"] / c / sig, 5),
        "d_sma20": cl((c / d["sma20"] - 1) / sig, 6),
        "d_sma50": cl((c / d["sma50"] - 1) / sig, 8),
        "d_sma200": cl((c / d["sma200"] - 1) / sig, 10),
        "ret5": cl(c.pct_change(5) / (sig * np.sqrt(5)), 4),
        "ret20": cl(c.pct_change(20) / (sig * np.sqrt(20)), 4),
        "vol_ratio": np.log((d["volume"] + 1) / (d["vol_avg20"] + 1)).clip(-2, 2),
        "pattern": pd.Series(ctx["F"][:, 6], index=d.index).clip(-3, 3)})[FEATURES]
    return X.replace([np.inf, -np.inf], np.nan).to_numpy(float), sig.to_numpy(float)


def targets(ctx, h, sig):
    g = _gross_hold(ctx["op"], h, ctx["flag"])   # NaN nếu cửa sổ có phiên nghi chưa điều chỉnh giá
    net = NET(g)
    y_cls = np.where(np.isnan(g), np.nan, (net > 0).astype(float))
    y_reg = np.clip(g / (sig * np.sqrt(h)), -4, 4)
    return y_cls, y_reg, net


# ------------------------------------------------------------------ MODEL + LOSS
def fit_logistic(X, y, lam, iters=40):
    """Cực tiểu hóa log-loss trung bình + lam*||w||^2 (không phạt bias) bằng Newton. X đã chuẩn hóa."""
    n, k = X.shape
    A = np.c_[np.ones(n), X]
    P = np.diag([0.0] + [2 * lam] * k)
    w = np.zeros(k + 1)
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(A @ w, -30, 30)))
        grad = A.T @ (p - y) / n + P @ w
        H = (A * (p * (1 - p))[:, None]).T @ A / n + P + 1e-9 * np.eye(k + 1)
        step = np.linalg.solve(H, grad)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict_logistic(X, w):
    return 1 / (1 + np.exp(-np.clip(np.c_[np.ones(len(X)), X] @ w, -30, 30)))


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def auc(p, y):
    n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = pd.Series(p).rank().to_numpy()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# ------------------------------------------------------------------ DATA SPLITTING
def make_folds(dates, train_len, val_len, test_len):
    """Các khối theo thời gian [train | validation | test], lăn tiếp mỗi test_len phiên."""
    out, p = [], 0
    while p + train_len + val_len + test_len <= len(dates):
        out.append({"tr": (dates[p], dates[p + train_len - 1]),
                    "va": (dates[p + train_len], dates[p + train_len + val_len - 1]),
                    "te": (dates[p + train_len + val_len], dates[p + train_len + val_len + test_len - 1])})
        p += test_len
    return out


def _rows(ctx_dates, valid, h, lo, hi, purge):
    """Chỉ số các hàng thuộc khối [lo, hi]. Với train/validation (purge=True): nhãn phải kết thúc <= hi."""
    n = len(ctx_dates)
    t = np.arange(n)
    in_block = valid & (ctx_dates >= lo) & (ctx_dates <= hi)
    if purge:
        end = ctx_dates[np.minimum(t + 1 + h, n - 1)]   # ngày nhãn kết thúc (giá mở cửa t+1+h)
        in_block &= (t + 1 + h < n) & (end <= hi)
    return np.where(in_block)[0]


def _pooled(fn, a_list, b_list):
    a, b = [], []
    for x, y in zip(a_list, b_list):
        ok = ~np.isnan(x) & ~np.isnan(y)
        a.append(x[ok]); b.append(y[ok])
    a, b = np.concatenate(a), np.concatenate(b)
    return fn(a, b), a, b


def _greedy(mask, ok, H):
    """Chọn các ngày vào lệnh, không chồng lệnh (mỗi lệnh chiếm H phiên)."""
    pick, last = [], -1
    for t in np.where(mask & ok)[0]:
        if t > last:
            pick.append(t); last = t + 1 + H
    return pick


# ------------------------------------------------------------------ TRAIN -> VALIDATION -> TEST
def run_model(ctxs, h=10, task="cls", train_len=12 * MONTH, val_len=3 * MONTH, test_len=3 * MONTH,
              lams=(1e-3, 1e-2, 1e-1, 1.0), n_null=300, alpha=0.05, seed=0) -> dict:
    assert h >= 3, "T+2: h >= 3"
    cls = task == "cls"
    D = []
    for c in ctxs:
        X, sig = features(c)
        yc, yr, net = targets(c, h, sig)
        y = yc if cls else yr
        n = len(y)
        valid = ~np.isnan(X).any(1) & ~np.isnan(y) & (np.arange(n) >= START)
        D.append({"X": X, "y": y, "net": net, "valid": valid, "dates": c["dates"], "op": c["op"],
                  "pred": np.full(n, np.nan), "base": np.full(n, np.nan), "trade": np.zeros(n, bool), "test": np.zeros(n, bool)})
    dates = np.unique(np.concatenate([d["dates"][START:] for d in D]))
    folds = make_folds(dates, train_len, val_len, test_len)
    chosen_lam, used = [], 0
    grid = list(lams) if cls else [0.1, 1.0, 10.0]
    thr_grid = [0.50, 0.55, 0.60] if cls else [0.0, 0.1, 0.2]
    for f in folds:
        sel = {k: [(d, _rows(d["dates"], d["valid"], h, *f[k], purge=(k != "te"))) for d in D] for k in ("tr", "va", "te")}
        cat = lambda k, key: np.concatenate([d[key][r] for d, r in sel[k]])
        Xtr, ytr, Xva, yva = cat("tr", "X"), cat("tr", "y"), cat("va", "X"), cat("va", "y")
        if len(ytr) < 100 or len(yva) < 20 or sum(len(r) for _, r in sel["te"]) < 20:
            continue
        mu, sd = Xtr.mean(0), Xtr.std(0); sd[sd == 0] = 1
        Z = lambda X_: (X_ - mu) / sd
        best = None
        for lam in grid:  # siêu tham số chọn trên VALIDATION
            if cls:
                w = fit_logistic(Z(Xtr), ytr, lam); s_va = predict_logistic(Z(Xva), w); loss = logloss(s_va, yva)
            else:
                w, a = ridge_fit(Z(Xtr), ytr, lam); s_va = Z(Xva) @ w + a; loss = float(np.mean((s_va - yva) ** 2))
            if best is None or loss < best[0]:
                best = (loss, lam, w, (None if cls else a))
        _, lam, w, a = best
        chosen_lam.append(lam)
        pred = (lambda X_: predict_logistic(Z(X_), w)) if cls else (lambda X_: Z(X_) @ w + a)
        net_va = cat("va", "net"); s_va = pred(Xva)
        thr, top = None, -1e9      # ngưỡng ra quyết định cũng chọn trên VALIDATION (lãi ròng TB, cần >= 15 lệnh)
        for th in thr_grid:
            m = (s_va >= th) & ~np.isnan(net_va)
            if m.sum() >= 15 and net_va[m].mean() > top:
                thr, top = th, float(net_va[m].mean())
        p0 = float(ytr.mean()) if cls else float(ytr.mean())
        for d, r in sel["te"]:  # TEST: dùng đúng một lần, không chỉnh gì thêm
            if len(r):
                d["pred"][r] = pred(d["X"][r]); d["base"][r] = p0; d["test"][r] = True
                if thr is not None:
                    d["trade"][r] = d["pred"][r] >= thr
        used += 1
    if used == 0:
        return {"folds": 0, "verdict": "Không đủ dữ liệu cho cấu hình này."}

    preds, ys, bases = [d["pred"] for d in D], [d["y"] for d in D], [d["base"] for d in D]
    rng = np.random.default_rng(seed)
    res = {"task": task, "h": h, "folds": used, "split": {"train": train_len, "validation": val_len, "test": test_len},
           "lambda_chosen": chosen_lam, "alpha": alpha}
    if cls:
        a_, p, y = _pooled(auc, preds, ys)
        _, pb, _ = _pooled(lambda x, z: 0, bases, ys)
        ll, llb = logloss(p, y), logloss(pb, y)
        stat = lambda pl: _pooled(auc, pl, ys)[0]
        res.update({"test_rows": int(len(y)), "auc": round(a_, 4), "logloss": round(ll, 4), "logloss_baseline": round(llb, 4),
                    "brier": round(float(np.mean((p - y) ** 2)), 4), "base_rate_test": round(float(y.mean()), 4)})
        q = pd.qcut(p, 5, duplicates="drop") if len(np.unique(p)) > 5 else pd.Series(0, index=range(len(p)))
        cal = pd.DataFrame({"p": p, "y": y, "b": q}).groupby("b", observed=True).agg(p=("p", "mean"), y=("y", "mean"), n=("y", "size"))
        res["calibration"] = [{"pred": round(float(r.p), 3), "realized": round(float(r.y), 3), "n": int(r.n)} for r in cal.itertuples()]
        better = ll < llb
    else:
        a_, p, y = _pooled(lambda x, z: float(np.corrcoef(x, z)[0, 1]) if x.std() > 0 and z.std() > 0 else float("nan"), preds, ys)
        _, pb, _ = _pooled(lambda x, z: 0, bases, ys)
        mse_m, mse_b = float(np.mean((p - y) ** 2)), float(np.mean((pb - y) ** 2))
        stat = lambda pl: _pooled(lambda x, z: float(np.corrcoef(x, z)[0, 1]) if x.std() > 0 and z.std() > 0 else float("nan"), pl, ys)[0]
        res.update({"test_rows": int(len(y)), "ic": round(a_, 4), "mse": round(mse_m, 5), "mse_baseline": round(mse_b, 5)})
        better = mse_m < mse_b
    null = []
    for _ in range(n_null):  # BENCHMARK NGẪU NHIÊN: dịch vòng chuỗi dự đoán lệch thời gian
        offs = [int(rng.integers(30, max(31, len(x) - 30))) for x in preds]
        null.append(stat([np.roll(x, o) for x, o in zip(preds, offs)]))
    null = np.array(null, float)
    pv = round((1 + int(np.sum(null >= a_))) / (1 + len(null)), 4)
    res["p_value"], res["null_p95"] = pv, round(float(np.nanpercentile(null, 95)), 4)
    # Lệnh theo ngưỡng chọn ở validation vs rút ngày ngẫu nhiên
    sig_r, pool = [], []
    for c, d in zip(ctxs, D):
        r = d["net"].copy()
        ok = d["test"] & ~np.isnan(r)
        pool.append(r[ok])
        sig_r += [r[t] for t in _greedy(d["trade"], ok, h)]
    pool = np.concatenate(pool)
    if sig_r:
        b = random_benchmark(float(np.mean(sig_r)), pool, len(sig_r), 1000, seed)
        res["trades"] = {"n": len(sig_r), "avg_net_pct": round(float(np.mean(sig_r)) * 100, 2), "win_pct": round(float(np.mean(np.array(sig_r) > 0)) * 100, 1),
                         "base_avg_pct": round(float(pool.mean()) * 100, 3), "p_vs_random": b and b["p"]}
    else:
        res["trades"] = {"n": 0}
    good = (a_ > 0.5 if cls else a_ > 0) and pv < alpha and better
    res["passes"] = bool(good)
    res["verdict"] = ("Vượt benchmark ngẫu nhiên và tốt hơn dự đoán nền → có thể xét dùng" if good else
                      "KHÔNG vượt benchmark ngẫu nhiên / không tốt hơn dự đoán nền → DỪNG, không dùng mô hình này")
    return _clean(res)


# ------------------------------------------------------------------ HUẤN LUYỆN SẢN XUẤT + PHỤC VỤ
def fit_production(ctxs, h, lam, window=2 * 252):
    """Huấn luyện lại (cls) trên `window` phiên gần nhất của tất cả mã (chỉ các nhãn đã đầy đủ)."""
    Xs, ys = [], []
    for c in ctxs:
        X, sig = features(c)
        y, _, _ = targets(c, h, sig)
        n = len(y)
        ok = ~np.isnan(X).any(1) & ~np.isnan(y) & (np.arange(n) >= max(START, n - window))
        Xs.append(X[ok]); ys.append(y[ok])
    X, y = np.concatenate(Xs), np.concatenate(ys)
    mu, sd = X.mean(0), X.std(0); sd[sd == 0] = 1
    w = fit_logistic((X - mu) / sd, y, lam)
    return {"features": FEATURES, "h": h, "lam": lam, "mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist(),
            "rows": int(len(y)), "base_rate": round(float(y.mean()), 4),
            "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d")}


def save_model(params, validation, path=MODEL_PATH):
    keep = {k: validation.get(k) for k in ("task", "h", "auc", "p_value", "logloss", "logloss_baseline", "passes", "verdict", "split", "alpha", "trades")}
    Path(path).write_text(json.dumps({**params, "validation": keep}, ensure_ascii=False, indent=1), encoding="utf-8")


_loaded: dict = {}


def load_model(path=MODEL_PATH):
    p = Path(path)
    if not p.exists():
        return None
    m = p.stat().st_mtime
    hit = _loaded.get(str(p))
    if not hit or hit[0] != m:
        hit = (m, json.loads(p.read_text(encoding="utf-8")))
        _loaded[str(p)] = hit
    return hit[1]


def model_status(d, patterns, path=MODEL_PATH) -> dict:
    """Thông tin mô hình cho một mã (d: DataFrame đã có chỉ báo). CHỈ trả xác suất khi mô hình đã vượt kiểm định."""
    params = load_model(path)
    if not params:
        return {"status": "none", "message": "Mô hình xác suất chưa được huấn luyện (chạy scripts/train_model.py)."}
    v = params["validation"]
    if not v.get("passes"):
        return {"status": "not_validated", "message": "Mô hình xác suất đã huấn luyện nhưng KHÔNG vượt kiểm định ngẫu nhiên nên không hiển thị dự đoán."}
    X, _ = features({"d": d, "F": components(d, patterns)})
    x = X[-1]
    if np.isnan(x).any():
        return {"status": "insufficient", "message": "Chưa đủ dữ liệu để tính xác suất cho mã này."}
    w, mu, sd = np.array(params["w"]), np.array(params["mu"]), np.array(params["sd"])
    p = float(predict_logistic(((x - mu) / sd)[None, :], w)[0])
    return {"status": "validated", "h": params["h"], "p_profit": round(p * 100, 1), "base_rate": round(params["base_rate"] * 100, 1),
            "auc_test": v.get("auc"), "p_value": v.get("p_value"),
            "message": (f"Xác suất lệnh mua hôm nay có lãi sau {params['h']} phiên (sau phí): {p * 100:.0f}% "
                        f"(tỷ lệ nền {params['base_rate'] * 100:.0f}%). AUC kiểm định ngoài mẫu {v.get('auc')}, p = {v.get('p_value')}. "
                        f"Chỉ mang tính tham khảo.")}
