"""Test lựa chọn số tháng 1/3/6/12: kích thước cửa sổ, kiểm định riêng từng mức, không rò rỉ."""
import json
import pathlib
import tempfile

import numpy as np
import pytest

from app import chartpatterns as cp
from app import data_service, payload
from app import pattern_bt as pb
from app import research as rs
from app import trend as tr
from app.indicators import compute_indicators
from app.synthetic import make_ohlcv, pattern_world


def _fetch(kind="range", n=1500, seed=5):
    return lambda s, d=700: (make_ohlcv(n, kind, seed=seed) if kind != "world" else pattern_world(n, seed=seed))


def test_so_nen_hien_thi_theo_tung_muc_thang():
    orig = data_service.fetch_history
    data_service.fetch_history = _fetch()
    try:
        for months in tr.MONTHS:
            payload._cache.clear()
            p = payload.build_payload("aaa", months=months)
            json.dumps(p, allow_nan=False)
            assert len(p["candles"]) == tr.window_of(months) and p["months"] == months and p["trend"]["window"] == tr.window_of(months)
            for q in p["patterns"]:
                assert 0 <= q["index"] - q["n_candles"] + 1 and q["index"] < len(p["candles"])
            times = {c["time"] for c in p["candles"]}
            for it in p["chart_patterns"]["items"]:
                assert all(pt["time"] in times for seg in it["segments"] for pt in seg)
        with pytest.raises(ValueError):
            payload.build_payload("aaa", months=2)
    finally:
        data_service.fetch_history = orig
        payload._cache.clear()


def test_tham_so_kiem_dinh_cua_cua_so_khac_khong_duoc_coi_la_da_kiem_dinh():
    df = compute_indicators(make_ohlcv(900, "range", seed=2))
    params = tr.fit_production([rs.prepare(df)], 20, (3, 0.5), 20, win=63)
    params["validation"] = {"passes_prob": True, "passes_buy": True, "passes_sell": True}
    assert params["window"] == 63
    same = tr.trend_view(df, params, 63)
    other = tr.trend_view(df, params, 126)
    assert all(same["validated"].values()) or not same["levels"]            # cùng cửa sổ: giữ nguyên nhãn
    assert not any(other["validated"].values())                              # khác cửa sổ: KHÔNG được coi là đã kiểm định
    cps = {"k": 3, "tol": 1.0, "window": 63, "whitelist": [], "validation": {"passes_mua_all": True, "passes_ban_all": True}}
    assert pb.chart_view(df, cps, window=63)["validation"]["passes_mua"] is True
    assert pb.chart_view(df, cps, window=126)["validation"]["passes_mua"] is False


def test_moi_muc_thang_co_tep_tham_so_rieng():
    assert len({tr.params_path(m) for m in tr.MONTHS}) == 4 and len({pb.params_path(m) for m in tr.MONTHS}) == 4


def test_khong_ro_ri_voi_cua_so_khac_nhau():
    df = pattern_world(900, seed=4, strength=0.0)
    for window in (21, 126):
        full = {(t, k) for t, k, _ in cp.events(df, 3, 1.0, start=140, window=window)}
        for cut in (500, 700):
            part = {(t, k) for t, k, _ in cp.events(df.iloc[:cut].reset_index(drop=True), 3, 1.0, start=140, window=window)}
            assert part == {e for e in full if e[0] < cut}, (window, cut)
    d = compute_indicators(make_ohlcv(900, "range", seed=3))
    ctx = rs.prepare(d)
    for window in (21, 126):
        full = tr.compute_states(ctx, 3, 0.5, window)
        cut = tr.compute_states(rs.prepare(compute_indicators(make_ohlcv(900, "range", seed=3).iloc[:650].reset_index(drop=True))), 3, 0.5, window)
        for key in ("pos", "bucket", "trend"):
            assert np.array_equal(full[key][600:601], cut[key][600:601], equal_nan=True), (window, key)


def test_mo_hinh_phai_nam_tron_trong_cua_so():
    df = pattern_world(1200, seed=6, strength=0.0)
    for window in (21, 63, 126):
        S = cp.prepare_series(df, 3, window)
        for t in range(150, 1200, 7):
            for d in cp.detect_at(S, t, 1.0):
                assert d["start"] >= t - window + 1, (window, t, d["key"], d["start"])


def test_thread_window_qua_backtest():
    ctxs = [rs.prepare(compute_indicators(make_ohlcv(1100, "random", seed=i + 1))) for i in range(4)]
    r = tr.run_trend(ctxs, n_null=30, window=126)
    assert r["window"] == 126 and r.get("folds", 0) >= 1
    r2 = pb.run_patterns([rs.prepare(compute_indicators(pattern_world(1500, seed=i + 1))) for i in range(4)], n_sim=100, window=126)
    assert r2["window"] == 126
    tmp = pathlib.Path(tempfile.mkdtemp()) / "x.json"
    pb.save_params(r2, tmp)
    assert pb.load_params(tmp)["window"] == 126
