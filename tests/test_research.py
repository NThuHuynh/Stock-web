"""Test kiểm định bằng dữ liệu GIẢ có tín hiệu / không tín hiệu (biết trước đáp án)."""
import json

import numpy as np
import pytest

from app import backtest as bt
from app import config, data_service
from app import research as rs
from app.indicators import compute_indicators, explain_latest
from app.patterns import detect_patterns
from app.recommendation import recommend
from app.synthetic import from_closes, make_ohlcv
from tests.test_backtest import fake_df
from tests.test_patterns import CASES, DOWN, UP, make_df


def ctxs_of(kind, seed, k=2):
    return [rs.prepare(compute_indicators(make_ohlcv(1000, kind, seed=seed * 10 + i))) for i in range(k)]


def test_du_lieu_ngau_nhien_phai_bi_dung_lai_con_du_lieu_co_tin_hieu_thi_vuot():
    # Tỷ lệ "dương tính giả" trên dữ liệu ngẫu nhiên phải thấp; dữ liệu có tín hiệu đặt sẵn phải vượt benchmark.
    fp = [rs.walk_forward(ctxs_of("random", s), 10, 63, n_null=100)["verdict_default"].startswith("Vượt") for s in range(10)]
    tp = [rs.walk_forward(ctxs_of("planted", s), 10, 63, n_null=100)["verdict_default"].startswith("Vượt") for s in range(10)]
    assert sum(fp) / len(fp) <= 0.2, fp
    assert sum(tp) / len(tp) >= 0.8, tp


def test_giu_co_dinh_h_phien_random_vs_planted():
    fp = [rs.fixed_hold(ctxs_of("random", s), 2.0, holds=[10], n_sim=200)["10"].get("passes", False) for s in range(8)]
    tp = [rs.fixed_hold(ctxs_of("planted", s), 2.0, holds=[10], n_sim=200)["10"].get("passes", False) for s in range(8)]
    assert sum(fp) <= 2, fp
    assert sum(tp) >= 6, tp


def test_ridge_tim_lai_trong_so_that():
    rng = np.random.default_rng(0)
    F = rng.choice([-1.0, 0.0, 1.0], size=(3000, 7))
    w_true = np.array([0.5, 0, 1.0, 0, -0.3, 0, 0.2])
    y = F @ w_true * 0.01 + rng.normal(0, 0.01, 3000)
    w, a = rs.ridge_fit(F, y, alpha=0.01)
    assert np.corrcoef(w, w_true)[0, 1] > 0.98


def test_dat_gia_thu_cong_va_hold_return_dung():
    df = from_closes(np.linspace(10, 20, 50))  # giá tăng đều do ta tự đặt
    r = rs._hold_returns(df["open"].to_numpy(float), 5)
    t = 10
    want = df["open"][t + 1 + 5] / df["open"][t + 1] * (1 - bt.COST_BUY) * (1 - bt.COST_SELL) - 1
    assert r[t] == pytest.approx(want) and np.isnan(r[-1])


def test_chon_mo_hinh_giu_hay_bo():
    rng = np.random.default_rng(1)
    ev = [("bullish_engulfing", float(x), i < 60, 2) for i, x in enumerate(rng.normal(0.012, 0.01, 120))]
    ev += [("hammer", float(x), i < 60, 1) for i, x in enumerate(rng.normal(0.0, 0.01, 120))]
    ev += [("morning_star", float(x), i < 5, 3) for i, x in enumerate(rng.normal(0.02, 0.01, 10))]  # quá ít mẫu
    rows, groups = rs._pattern_stats(ev)
    keep = {r["key"]: r["keep"] for r in rows}
    assert keep == {"bullish_engulfing": True, "hammer": False, "morning_star": False}
    assert set(groups) == {"1", "2", "3"}


def test_tham_so_do_dai_xu_huong():
    key, trend, candles = next(c for c in CASES if c[0] == "hammer")
    df = make_df(trend, candles)
    p8 = [p for p in detect_patterns(df, trend_lookback=8) if p["index"] == len(df) - 1 and p["key"] == "hammer"]
    assert p8 and "8 phiên trước" in p8[0]["context"]


def test_trong_so_va_whitelist_van_khop_recommend():
    old_w, old_wl = dict(config.WEIGHTS), config.PATTERN_WHITELIST
    try:
        config.WEIGHTS.update({"rsi": 0.3, "ema": 2.0, "macd": 0.0, "bb": 1.5, "sma50": 1.0, "sma200": 0.2, "pattern": 2.0})
        config.PATTERN_WHITELIST = {"bullish_engulfing", "bearish_engulfing", "hammer", "doji"}
        d = compute_indicators(fake_df(seed=5))
        pats = detect_patterns(d)
        full = bt.score_series(d, pats)
        for t in (260, 420, 600):
            cut = d.iloc[: t + 1].reset_index(drop=True)
            rec = recommend(cut, explain_latest(cut), detect_patterns(cut))
            assert full[t] == pytest.approx(rec["score"], abs=0.011), (t, full[t], rec["score"])
    finally:
        config.WEIGHTS.clear(); config.WEIGHTS.update(old_w); config.PATTERN_WHITELIST = old_wl


def test_run_research_tra_json_hop_le():
    bt._cache.clear()
    orig = data_service.fetch_history
    data_service.fetch_history = lambda s, d=700: make_ohlcv(900, "planted" if s.upper() == "AAA" else "random", seed=len(s) + ord(s[0]))
    try:
        r = rs.run_research(["aaa", "bbb"], 1800, 10, 2.0, n_sim=100)
        json.dumps(r, allow_nan=False)
        assert r["symbols_ok"] == ["AAA", "BBB"] and set(r["walk_forward"]) == {"1_thang", "2_thang", "3_thang"}
        assert r["overall"] and r["patterns"]["patterns"] is not None
    finally:
        data_service.fetch_history = orig
        bt._cache.clear()


def test_khong_chon_nham_mo_hinh_tren_du_lieu_ngau_nhien():
    # Dữ liệu ngẫu nhiên: không mô hình nào thật sự có ích -> tỷ lệ lần chạy giữ lại >= 1 mô hình phải thấp
    wrong = 0
    for s in range(12):
        r = rs.pattern_importance(ctxs_of("random", s + 100, k=4), 10)
        wrong += bool(r["suggested_whitelist"])
    assert wrong / 12 <= 0.25, wrong
