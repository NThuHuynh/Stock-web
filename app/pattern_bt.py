"""Backtest mô hình giá cổ điển: TRAIN -> VALIDATION -> TEST theo thời gian, không rò rỉ.

SỰ KIỆN: phiên t có tín hiệu XÁC NHẬN (đóng cửa vượt đường kích hoạt lần đầu). Mua: vào giá mở cửa t+1, bán mở cửa t+1+h (đã trừ phí/thuế, T+2).
          Bán: đo "nên tránh/bán" = -lợi suất gộp của việc giữ tiếp h phiên (không bán khống).
CHIA DỮ LIỆU: theo NGÀY chung của mọi mã: 50% đầu = train, 20% kế = validation, 30% cuối = test (không đảo thứ tự, không trộn mã khác thời điểm).
          Mẫu train/validation chỉ nhận nếu NHÃN kết thúc trước khi khối kế tiếp bắt đầu (purge). Mẫu hiếm nên dùng MỘT lần chia, không lăn.
HỌC / CHỌN: train: lọc mô hình (>= 5 mẫu, lợi suất TB > 0). validation: giữ lại chỉ mô hình vẫn > 0 ở validation (>= 3 mẫu), chọn (k, tol, h).
          test: dùng đúng MỘT lần cho cấu hình đã chọn.
KIỂM ĐỊNH: so với rút ngày ngẫu nhiên trong chính khối test (cùng số lệnh, không chồng lệnh); 4 giả thuyết (Mua/Bán x toàn bộ/đã lọc) -> Bonferroni.
"""
import json
from pathlib import Path

import numpy as np

from .backtest import START
from .chartpatterns import NAMES, detect_at, events, prepare_series
from .model import _greedy
from .research import _clean, _gross_hold, _hold_returns, random_benchmark

GRID = [(3, 0.5), (3, 1.0), (5, 1.0)]
HOLDS = [5, 10, 20]
FRACS = (0.5, 0.2)            # train 50%, validation 20%, test = phần còn lại
MIN_TEST = 30
def params_path(months):
    return Path(__file__).with_name(f"chartpat_params_{months}m.json")


def cut_dates(ctxs):
    dates = np.unique(np.concatenate([c["dates"][START:] for c in ctxs]))
    return dates[int(FRACS[0] * len(dates))], dates[int((FRACS[0] + FRACS[1]) * len(dates))]   # ngày đầu của validation, ngày đầu của test


def block_of(dates, t, h, c1, c2):
    """0 = train, 1 = validation, 2 = test, -1 = loại. Train/validation yêu cầu nhãn kết thúc TRƯỚC khối kế tiếp (purge)."""
    n = len(dates)
    if t + 1 + h >= n:
        return -1
    d, end = dates[t], dates[t + 1 + h]
    if d < c1:
        return 0 if end < c1 else -1
    if d < c2:
        return 1 if end < c2 else -1
    return 2


def _stats(v):
    return {"n": len(v), "avg_pct": round(float(np.mean(v)) * 100, 2) if len(v) else None}


def run_patterns(ctxs, n_sim=1000, alpha=0.05, grid=GRID, holds=HOLDS, window=63) -> dict:
    c1, c2 = cut_dates(ctxs)
    ev = {g: [events(c["d"], g[0], g[1], window=window) for c in ctxs] for g in grid}
    ret = {h: [(_hold_returns(c["op"], h, c["flag"]), _gross_hold(c["op"], h, c["flag"])) for c in ctxs] for h in holds}

    def rows(g, h):
        out = []
        for ci, (c, e) in enumerate(zip(ctxs, ev[g])):
            net, gross = ret[h][ci]
            for t, key, d in e:
                v = net[t] if d > 0 else -gross[t]
                b = block_of(c["dates"], t, h, c1, c2)
                if b >= 0 and not np.isnan(v):
                    out.append((ci, t, key, d, float(v), b))
        return out

    best = None
    for g in grid:
        for h in holds:
            R = rows(g, h)
            by = lambda key, b: [r[4] for r in R if r[2] == key and r[5] == b]
            keep = sorted(k for k in NAMES if len(by(k, 0)) >= 5 and np.mean(by(k, 0)) > 0 and len(by(k, 1)) >= 3 and np.mean(by(k, 1)) > 0)
            vsel = [r[4] for r in R if r[5] == 1 and r[2] in keep]
            score = float(np.mean(vsel)) if len(vsel) >= 15 else None
            if score is not None and (best is None or score > best[0]):
                best = (score, g, h, keep)
    if best is None:   # không có cấu hình đủ mẫu validation: dùng cấu hình mặc định, danh sách lọc rỗng
        best = (None, grid[0], holds[1], [])
    _, g, h, keep = best
    R = rows(g, h)
    table = [{"key": k, "name_vi": NAMES[k][0], "dir": NAMES[k][1], "train": _stats([r[4] for r in R if r[2] == k and r[5] == 0]),
              "validation": _stats([r[4] for r in R if r[2] == k and r[5] == 1]), "test": _stats([r[4] for r in R if r[2] == k and r[5] == 2]),
              "kept": k in keep} for k in NAMES]
    a = alpha / 4
    res = {"window": window, "config": {"k": g[0], "tol": g[1], "h": h}, "whitelist": keep, "split": {"validation_from": str(c1), "test_from": str(c2)},
           "alpha_each": round(a, 4), "table": table}
    for name, side, only in (("mua_all", 1, False), ("ban_all", -1, False), ("mua_sel", 1, True), ("ban_sel", -1, True)):
        sig, pool = [], []
        for ci, c in enumerate(ctxs):
            net, gross = ret[h][ci]
            r = net if side > 0 else -gross
            t_idx = np.arange(len(r))
            in_test = (c["dates"] >= c2) & ~np.isnan(r)
            pool.append(r[in_test])
            mask = np.zeros(len(r), bool)
            for (cj, t, key, d, v, b) in R:
                if cj == ci and b == 2 and d == side and (not only or key in keep):
                    mask[t] = True
            sig += [r[t] for t in _greedy(mask, in_test, h)]
        pool = np.concatenate(pool)
        b = random_benchmark(float(np.mean(sig)), pool, len(sig), n_sim) if sig else None
        res[name] = {"n": len(sig), "avg_pct": round(float(np.mean(sig)) * 100, 2) if sig else None,
                     "base_pct": round(float(pool.mean()) * 100, 3), "p": b and b["p"]}
        res[f"passes_{name}"] = bool(b and len(sig) >= MIN_TEST and b["p"] < a and np.mean(sig) > pool.mean())
    any_ok = any(res[f"passes_{k}"] for k in ("mua_all", "ban_all", "mua_sel", "ban_sel"))
    res["verdict"] = ("Có thành phần vượt benchmark ngẫu nhiên (xem passes_*); phần không vượt chỉ là minh họa" if any_ok else
                      "KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, tín hiệu mô hình giá chỉ mang tính minh họa")
    return _clean(res)


def save_params(res, path):
    keep = {k: res[k] for k in res if k.startswith(("passes_", "mua_", "ban_")) or k in ("verdict", "alpha_each")}
    Path(path).write_text(json.dumps({**res["config"], "window": res["window"], "whitelist": res["whitelist"], "split": res["split"], "validation": keep},
                                     ensure_ascii=False, indent=1), encoding="utf-8")


def load_params(path):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ------------------------------------------------------------------ PHỤC VỤ
def _clip(seg, lo, times):
    """Đoạn thẳng (i0,p0)-(i1,p1) cắt về i >= lo (nội suy) rồi đổi sang ngày; None nếu nằm hẳn ngoài cửa sổ."""
    (i0, p0), (i1, p1) = seg[0], seg[-1]
    if i1 < lo or i1 == i0:
        return None
    if i0 < lo:
        p0, i0 = p0 + (p1 - p0) * (lo - i0) / (i1 - i0), lo
    return [{"time": times[int(i)], "value": round(float(p), 2)} for i, p in ((i0, p0), (i1, p1))]


def chart_view(df, params=None, max_age=2, window=63) -> dict:
    """Mô hình giá của phiên cuối: xác nhận trong `max_age+1` phiên gần nhất + đang hình thành. Mỗi phiên chỉ dùng dữ liệu <= phiên đó."""
    if params and params.get("window", 63) != window:   # kiểm định cho cửa sổ khác -> không được coi là đã kiểm định
        params = None
    k, tolm = (params["k"], params["tol"]) if params else GRID[0]
    v, wl = (params or {}).get("validation", {}), set((params or {}).get("whitelist", []))
    S = prepare_series(df, k, window)
    n = len(df)
    times = df["time"].dt.strftime("%Y-%m-%d").tolist()
    items = []
    for age in range(max_age + 1):
        for d in detect_at(S, n - 1 - age, tolm):
            if (d["status"] == "confirmed") or (age == 0 and d["status"] == "forming"):
                side = "mua" if d["dir"] > 0 else "ban"
                ok = bool(v.get(f"passes_{side}_all") or (d["key"] in wl and v.get(f"passes_{side}_sel")))
                items.append({"key": d["key"], "name_vi": d["name_vi"], "status": d["status"], "age": age,
                              "signal": ("Mua" if d["dir"] > 0 else "Bán") if d["status"] == "confirmed" else "Giữ",
                              "dir": d["dir"], "trigger": round(float(d["trigger"]), 2), "target": round(float(d["target"]), 2),
                              "stop": round(float(d["stop"]), 2), "validated": ok, "in_whitelist": d["key"] in wl,
                              "segments": [seg for seg in (_clip(s, n - window, times) for s in d["seg"]) if seg]})
    items.sort(key=lambda x: (x["status"] != "confirmed", x["age"], not x["validated"]))
    conf = [x for x in items if x["status"] == "confirmed"]
    if not items:
        action = "Không có mô hình"
    elif conf:
        first = [x for x in conf if x["age"] == conf[0]["age"]]
        action = conf[0]["signal"] if len({x["signal"] for x in first}) == 1 else "Giữ (tín hiệu trái chiều)"
    else:
        action = "Giữ (chờ xác nhận)"
    return {"action": action, "items": items[:6], "config": {"k": k, "tol": tolm},
            "validation": {"passes_mua": bool(v.get("passes_mua_all")), "passes_ban": bool(v.get("passes_ban_all")),
                           "has_params": bool(params), "verdict": v.get("verdict")}}
