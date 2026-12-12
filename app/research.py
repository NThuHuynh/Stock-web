"""Kiểm định phương pháp theo nhận xét của giảng viên.

1. Giữ bao lâu?            -> fixed_hold(): mua theo tín hiệu, giữ cố định H phiên (3/5/10/20/30), có phí.
2. Giả định return theo tín hiệu / đặt giá trong test data -> app/synthetic.py + tests.
3. Chỉnh trọng số + tối ưu loss -> ridge_fit(): hồi quy ridge (MSE) lợi suất tương lai theo các thành phần điểm.
4. Train/validation rồi test giai đoạn kế tiếp -> walk_forward(): cửa sổ train 1/2/3 tháng, test cửa sổ ngay sau, lăn tiếp.
5. So với benchmark ngẫu nhiên, không vượt thì DỪNG -> random_benchmark() và các "verdict".
6. Chỉ giữ mô hình nến quan trọng -> pattern_importance().
7. Chọn số nến hợp lý -> nhóm theo độ dài mô hình (1/2/3 nến) và dò độ dài xu hướng trước mô hình.
Mọi thống kê đều dùng thông tin đến phiên t để dự đoán, khớp lệnh ở giá mở cửa phiên t+1, có phí và thuế.
"""
import numpy as np
import pandas as pd

from . import config
from .backtest import (COMP_NAMES, COST_BUY, COST_SELL, MIN_HOLD, START, _analyze, components)
from .patterns import META, detect_patterns
from .quality import flag_series

DEFAULT_W = np.array([config.WEIGHTS[k] for k in COMP_NAMES])
HOLDS = [3, 5, 10, 20, 30]
MONTH = 21  # số phiên ~ 1 tháng


def prepare(d: pd.DataFrame, trend_lookback: int = 5) -> dict:
    """d: DataFrame đã có chỉ báo (compute_indicators)."""
    pats = detect_patterns(d, trend_lookback)
    return {"d": d, "pats": pats, "F": components(d, pats), "op": d["open"].to_numpy(float),
            "cl": d["close"].to_numpy(float), "dates": d["time"].to_numpy("datetime64[D]"),
            "flag": flag_series(d["close"])}


def _fwd(cl, h):
    r = np.full(len(cl), np.nan)
    r[: len(cl) - h] = cl[h:] / cl[: len(cl) - h] - 1
    return r


def contaminated(flag, k):
    """True ở phiên t nếu có phiên "nghi chưa điều chỉnh giá" (|biến động| > 7,5%) trong các phiên t+1..t+1+k."""
    n = len(flag)
    cs = np.r_[0, np.cumsum(flag)]
    t = np.arange(n)
    a, b = np.minimum(t + 1, n), np.minimum(t + 1 + k, n - 1)
    return (cs[np.maximum(b + 1, a)] - cs[a]) > 0


def _fwd_clean(c, h):
    """Lợi suất h phiên, bỏ (NaN) các mẫu có cửa sổ chứa phiên nghi chưa điều chỉnh giá."""
    r = _fwd(c["cl"], h)
    r[contaminated(c["flag"], h - 1)] = np.nan
    return r


# ============================================================ 1 + 5. Giữ cố định H phiên + benchmark ngẫu nhiên
def _gross_hold(op, H, flag=None):
    """Lợi suất GỘP nếu có tín hiệu ở phiên t: mua mở cửa t+1, bán mở cửa t+1+H."""
    n = len(op)
    g = np.full(n, np.nan)
    g[: n - 1 - H] = op[1 + H:] / op[1: n - H] - 1
    if flag is not None:
        g[contaminated(flag, H)] = np.nan
    return g


def _hold_returns(op, H, flag=None):
    """Lợi suất RÒNG (đã trừ phí/thuế) của lệnh như trên."""
    return (1 + _gross_hold(op, H, flag)) * (1 - COST_BUY) * (1 - COST_SELL) - 1


def random_benchmark(actual_mean, pool, m, n_sim=1000, seed=0):
    """p-value một phía: xác suất rút NGẪU NHIÊN m ngày cho trung bình >= trung bình của tín hiệu."""
    if m == 0 or len(pool) < m:
        return None
    rng = np.random.default_rng(seed)
    sims = np.array([rng.choice(pool, m, replace=False).mean() for _ in range(n_sim)])
    return {"p": round((1 + int((sims >= actual_mean).sum())) / (1 + n_sim), 4),
            "random_mean": round(float(sims.mean()) * 100, 3), "random_p95": round(float(np.percentile(sims, 95)) * 100, 3)}


def fixed_hold(ctxs, T=2.0, holds=HOLDS, side="mua", n_sim=1000, alpha=0.05) -> dict:
    """Bảng theo H: số lệnh, lợi suất TB, thắng %, p-value so với ngẫu nhiên và verdict (dừng nếu không vượt)."""
    out = {}
    for H in holds:
        assert H >= MIN_HOLD, "T+2: không thể bán trước 3 phiên"
        sig, pool = [], []
        for c in ctxs:
            score = np.round(c["F"] @ DEFAULT_W, 2)
            n = len(score)
            mask = (score >= T) if side == "mua" else (score <= -T)
            r = _hold_returns(c["op"], H, c["flag"])
            if side == "ban":  # lợi suất (gộp, không phí) của việc GIỮ sau tín hiệu bán; đảo dấu: thấp hơn ngẫu nhiên là có ích
                r = -_gross_hold(c["op"], H, c["flag"])
            ok = (np.arange(n) >= START) & ~np.isnan(r)
            pool.append(r[ok])
            last_exit = -1
            for t in np.where(mask & ok & ~np.r_[False, (mask & ok)[:-1]])[0]:  # đầu mỗi cụm tín hiệu
                if t > last_exit:
                    sig.append(r[t]); last_exit = t + 1 + H  # không chồng lệnh
        sig, pool = np.array(sig), np.concatenate(pool) if pool else np.array([])
        if len(sig) == 0:
            out[str(H)] = {"n": 0, "verdict": "Không có tín hiệu."}
            continue
        b = random_benchmark(sig.mean(), pool, len(sig), n_sim)
        passes = bool(b and b["p"] < alpha and sig.mean() > pool.mean())
        out[str(H)] = {"n": int(len(sig)), "avg": round(float(sig.mean()) * 100, 2), "median": round(float(np.median(sig)) * 100, 2),
                       "win": round(float(np.mean(sig > 0)) * 100, 1), "worst": round(float(sig.min()) * 100, 1),
                       "base_avg": round(float(pool.mean()) * 100, 3), "p": b and b["p"], "random_p95": b and b["random_p95"],
                       "passes": passes,
                       "verdict": ("Vượt benchmark ngẫu nhiên" if passes else
                                   "KHÔNG vượt benchmark ngẫu nhiên → dừng, không dùng tín hiệu này") + (" (mẫu nhỏ <30)" if len(sig) < 30 else "")}
    return out


# ============================================================ 3. Tối ưu loss: hồi quy ridge
def ridge_fit(F, y, alpha=1.0):
    """Nghiệm đóng của min ||y - a - F w||^2 + lambda ||w||^2, lambda = alpha * số mẫu. Trả (w, a)."""
    Fm, ym = F.mean(0), y.mean()
    X = F - Fm
    w = np.linalg.solve(X.T @ X + alpha * len(F) * np.eye(F.shape[1]), X.T @ (y - ym))
    return w, ym - Fm @ w


def _rescale(w):  # đưa tổng |w| về bằng tổng |trọng số mặc định| để dùng cùng ngưỡng điểm
    s = np.abs(w).sum()
    return w * (np.abs(DEFAULT_W).sum() / s) if s > 0 else w


def _metrics(score, y, T):
    ic = float(np.corrcoef(score, y)[0, 1]) if score.std() > 0 and y.std() > 0 else float("nan")
    d = np.where(np.abs(score) >= T, np.sign(score), 0.0)
    act = d != 0
    return {"ic": round(ic, 4), "exposure": round(float(act.mean()) * 100, 1),
            "dir_ret": round(float((d * y)[act].mean()) * 100, 3) if act.any() else None,
            "hit": round(float(((d * y) > 0)[act].mean()) * 100, 1) if act.any() else None}


# ============================================================ 4. Walk-forward: train N tháng -> test N tháng kế tiếp
def _pooled_ic(preds, ys):
    a, b = [], []
    for p, y in zip(preds, ys):
        ok = ~np.isnan(p) & ~np.isnan(y)
        a.append(p[ok]); b.append(y[ok])
    a, b = np.concatenate(a), np.concatenate(b)
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 5 and a.std() > 0 and b.std() > 0 else float("nan")


def walk_forward(ctxs, h=10, train_len=3 * MONTH, test_len=None, T=2.0, alpha=1.0, n_null=300, seed=0, p_alpha=0.05) -> dict:
    """Mỗi vòng: huấn luyện ridge trên `train_len` phiên (nhãn kết thúc trước khi test bắt đầu), dự đoán `test_len` phiên kế tiếp,
    rồi lăn tiếp. Benchmark ngẫu nhiên: dịch vòng (circular shift) chuỗi dự đoán lệch thời gian so với lợi suất thật,
    giữ nguyên cấu trúc tự tương quan nhưng phá sự trùng khớp -> phân phối IC khi KHÔNG có quan hệ."""
    test_len = test_len or train_len
    dates = np.unique(np.concatenate([c["dates"][START:] for c in ctxs]))
    ys = [_fwd_clean(c, h) for c in ctxs]
    pred_fit = [np.full(len(y), np.nan) for y in ys]
    pred_def = [np.full(len(y), np.nan) for y in ys]
    mse_m, mse_b, W_list, folds, p = [], [], [], 0, 0
    while p + train_len + test_len <= len(dates):
        tr0, tr1 = dates[p], dates[p + train_len - 1]
        te0, te1 = dates[p + train_len], dates[p + train_len + test_len - 1]
        p += test_len
        Xtr, ytr, tes = [], [], []
        for c, y in zip(ctxs, ys):
            n, dt, t = len(y), c["dates"], np.arange(len(y))
            ok = (t >= START) & ~np.isnan(y)
            exit_dt = np.where(t + h < n, dt[np.minimum(t + h, n - 1)], np.datetime64("2262-01-01"))
            tr = ok & (dt >= tr0) & (dt <= tr1) & (exit_dt <= tr1)  # nhãn train phải kết thúc TRƯỚC khi test bắt đầu
            tes.append(ok & (dt >= te0) & (dt <= te1))
            Xtr.append(c["F"][tr]); ytr.append(y[tr])
        Xtr, ytr = np.concatenate(Xtr), np.concatenate(ytr)
        if len(ytr) < 20 or sum(m.sum() for m in tes) < 5:
            continue
        w, a = ridge_fit(Xtr, ytr, alpha)
        wr, ytest, ptest = _rescale(w), [], []
        for ci, (c, m) in enumerate(zip(ctxs, tes)):
            pred_fit[ci][m] = c["F"][m] @ wr
            pred_def[ci][m] = c["F"][m] @ DEFAULT_W
            ytest.append(ys[ci][m]); ptest.append(c["F"][m] @ w + a)
        ytest, ptest = np.concatenate(ytest), np.concatenate(ptest)
        mse_m.append(((ptest - ytest) ** 2).mean()); mse_b.append(((ytr.mean() - ytest) ** 2).mean())
        W_list.append(wr); folds += 1
    if folds == 0:
        return {"folds": 0, "verdict": "Không đủ dữ liệu cho cửa sổ này."}

    def cat(parts, y_=False):
        rows = [(pp, yy) for pp, yy in zip(parts, ys)]
        ok = [~np.isnan(pp) & ~np.isnan(yy) for pp, yy in rows]
        return np.concatenate([pp[o] for (pp, _), o in zip(rows, ok)]), np.concatenate([yy[o] for (_, yy), o in zip(rows, ok)])

    sf, y = cat(pred_fit); sd, _ = cat(pred_def)
    res = {"h": h, "train_len": train_len, "test_len": test_len, "folds": folds, "test_rows": int(len(y)),
           "default": _metrics(sd, y, T), "fitted": _metrics(sf, y, T),
           "long_always_ret": round(float(y.mean()) * 100, 3),
           "mse_ratio_fitted": round(float(np.mean(mse_m) / np.mean(mse_b)), 4),  # <1: tốt hơn dự đoán bằng trung bình train
           "weights_mean": {k: round(float(v), 2) for k, v in zip(COMP_NAMES, np.mean(W_list, 0))}}
    rng = np.random.default_rng(seed)
    null = {"default": [], "fitted": []}
    for _ in range(n_null):
        offs = [int(rng.integers(30, max(31, len(y_) - 30))) for y_ in ys]
        for name, preds in (("default", pred_def), ("fitted", pred_fit)):
            null[name].append(_pooled_ic([np.roll(pp, o) for pp, o in zip(preds, offs)], ys))
    for name in ("default", "fitted"):
        nl, ic = np.array(null[name], float), res[name]["ic"]
        res[f"null_ic_p95_{name}"] = round(float(np.nanpercentile(nl, 95)), 4)
        pv = round((1 + int(np.sum(nl >= ic))) / (1 + len(nl)), 4) if ic == ic else None
        res[f"p_{name}"] = pv
        res[f"verdict_{name}"] = ("Vượt benchmark ngẫu nhiên (IC)" if pv is not None and pv < p_alpha and ic > 0
                                  else "KHÔNG vượt benchmark ngẫu nhiên → dừng")
    return res


# ============================================================ 6 + 7. Mô hình nến nào quan trọng, bao nhiêu nến
def _pattern_stats(events, min_n=30, t_min=3.0):
    """events: [(key, excess, in_first_half, n_candles)]. excess = lợi suất theo hướng mô hình trừ mức nền."""
    by = {}
    for key, ex, half, nc in events:
        by.setdefault(key, []).append((ex, half))
    rows = []
    for key, v in by.items():
        ex = np.array([e for e, _ in v]); first = np.array([h for _, h in v])
        n = len(ex)
        t = float(ex.mean() / (ex.std(ddof=1) / np.sqrt(n))) if n > 2 and ex.std(ddof=1) > 0 else 0.0
        e1 = float(ex[first].mean()) if first.sum() >= 5 else None
        e2 = float(ex[~first].mean()) if (~first).sum() >= 5 else None
        keep = bool(n >= min_n and t >= t_min and e1 is not None and e2 is not None and e1 > 0 and e2 > 0)
        rows.append({"key": key, "name_vi": META[key][0], "type": META[key][2], "n_candles": next(nc for k, _, _, nc in events if k == key),
                     "n": n, "edge": round(float(ex.mean()) * 100, 3), "t": round(t, 2),
                     "edge_first_half": None if e1 is None else round(e1 * 100, 3),
                     "edge_second_half": None if e2 is None else round(e2 * 100, 3), "keep": keep})
    rows.sort(key=lambda r: -r["t"])
    by_len = {}
    for key, ex, half, nc in events:
        by_len.setdefault(nc, []).append(ex)
    groups = {str(k): {"n": len(v), "edge": round(float(np.mean(v)) * 100, 3)} for k, v in sorted(by_len.items())}
    return rows, groups


def _pattern_events(ctxs, h, pats_key="pats"):
    ev = []
    for c in ctxs:
        cl, n = c["cl"], len(c["cl"])
        r = _fwd_clean(c, h)
        base = float(np.nanmean(r[START:])) if n > START + h else 0.0
        for p in c[pats_key]:
            i = p["index"]
            if p["type"] == "neutral" or i + h >= n or np.isnan(r[i]):
                continue
            s = 1 if p["type"] == "bullish" else -1
            ev.append((p["key"], s * (r[i] - base), i < n / 2, p["n_candles"]))
    return ev


def pattern_importance(ctxs, h=10, min_n=30, t_min=3.0) -> dict:
    rows, groups = _pattern_stats(_pattern_events(ctxs, h), min_n, t_min)
    return {"h": h, "patterns": rows, "by_candle_count": groups,
            "suggested_whitelist": [r["key"] for r in rows if r["keep"]],
            "note": ("Doji (trung lập) không có hướng nên không đánh giá. Vì thử 14 mô hình cùng lúc, ngưỡng t phải cao "
                     "(mặc định 3, gần với hiệu chỉnh Bonferroni) để tránh chọn nhầm do may mắn: test trên dữ liệu ngẫu nhiên "
                     "cho thấy ngưỡng t=2 vẫn chọn nhầm. Ngoài ra mô hình phải ổn định ở cả hai nửa lịch sử và đủ mẫu.")}


def trend_lookback_search(dfs, h=10, lookbacks=(3, 5, 8, 10, 15), split=0.6, min_n=30) -> dict:
    """Chọn độ dài xu hướng trước mô hình BẰNG nửa đầu lịch sử, rồi báo kết quả ở nửa sau (chưa dùng để chọn)."""
    rows = []
    for L in lookbacks:
        ctxs = [prepare(d, L) for d in dfs]
        tr, te = [], []
        for c in ctxs:
            n, r = len(c["cl"]), _fwd_clean(c, h)
            base = float(np.nanmean(r[START:]))
            for p in c["pats"]:
                i = p["index"]
                if p["type"] == "neutral" or i + h >= n or i < START or np.isnan(r[i]):
                    continue
                ex = (1 if p["type"] == "bullish" else -1) * (r[i] - base)
                (tr if i < split * n else te).append(ex)
        rows.append({"lookback": L, "n_train": len(tr), "edge_train": round(float(np.mean(tr)) * 100, 3) if tr else None,
                     "n_test": len(te), "edge_test": round(float(np.mean(te)) * 100, 3) if te else None})
    cand = [r for r in rows if r["n_train"] >= min_n]
    best = max(cand, key=lambda r: r["edge_train"]) if cand else None
    return {"rows": rows, "chosen_by_train": best["lookback"] if best else None,
            "test_edge_of_chosen": best["edge_test"] if best else None,
            "test_edge_of_default_5": next((r["edge_test"] for r in rows if r["lookback"] == 5), None)}


# ============================================================ Điều phối
def _clean(o):
    """Đổi numpy -> Python và NaN/inf -> None để trả JSON hợp lệ."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating, np.bool_)) and not isinstance(o, bool):
        v = float(o)
        return v if np.isfinite(v) else None
    return o


def run_research(symbols, days=1800, h=10, T=2.0, n_sim=500) -> dict:
    dfs, ok, errors = [], [], {}
    for s in symbols:
        try:
            dfs.append(_analyze(s, days)["d"]); ok.append(s.strip().upper())
        except ValueError as e:
            errors[s.strip().upper()] = str(e)[:200]
    if not dfs:
        raise ValueError("Không lấy được dữ liệu cho bất kỳ mã nào. " + " | ".join(f"{k}: {v}" for k, v in errors.items()))
    ctxs = [prepare(d) for d in dfs]
    # Hiệu chỉnh Bonferroni: kiểm 3 cửa sổ walk-forward và len(HOLDS) mức giữ -> chia mức ý nghĩa tương ứng
    wf = {f"{m}_thang": walk_forward(ctxs, h, m * MONTH, T=T, n_null=n_sim // 2, p_alpha=0.05 / 3) for m in (1, 2, 3)}
    out = {"symbols_ok": ok, "errors": errors, "sessions": [len(d) for d in dfs], "h": h, "T": T,
           "fixed_hold": fixed_hold(ctxs, T, n_sim=n_sim, alpha=0.05 / len(HOLDS)), "alpha_note": "Mức ý nghĩa đã hiệu chỉnh Bonferroni (0,05 chia số phép thử).", "walk_forward": wf,
           "patterns": pattern_importance(ctxs, h), "trend_lookback": trend_lookback_search(dfs, h)}
    passes = [v.get("passes") for v in out["fixed_hold"].values()]
    wf_ok = [r.get("verdict_default", "").startswith("Vượt") for r in wf.values()]
    out["overall"] = ("Có dấu hiệu vượt benchmark ngẫu nhiên ở: " +
                      ", ".join([f"giữ {H} phiên" for H, v in out["fixed_hold"].items() if v.get("passes")] +
                                [k for k, r in wf.items() if r.get("verdict_default", "").startswith("Vượt")]) +
                      ". Vẫn cần kiểm tra thêm bằng dữ liệu ngoài mẫu và nhiều mã hơn.") if any(passes) or any(wf_ok) else \
        "Không cấu hình nào vượt benchmark ngẫu nhiên → DỪNG: chưa nên dùng điểm này để ra quyết định mua/bán."
    return _clean(out)
