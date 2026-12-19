"""Test quy trình mô hình: không rò rỉ, chia dữ liệu đúng, cổng kiểm định hoạt động, lưu/nạp/dự đoán."""
import numpy as np
import pandas as pd
import pytest

from app import model as md
from app import research as rs
from app.backtest import components
from app.indicators import compute_indicators
from app.patterns import detect_patterns
from app.quality import data_quality, flag_series
from app.synthetic import from_closes, make_ohlcv


def ctxs_of(kind, seed, k=8, n=1300):
    return [rs.prepare(compute_indicators(make_ohlcv(n, kind, seed=seed * 100 + i))) for i in range(k)]


def test_feature_chi_dung_du_lieu_den_phien_t():
    df = make_ohlcv(600, "random", seed=3)
    full = md.features(rs.prepare(compute_indicators(df)))[0]
    for t in (300, 450):
        cut = md.features(rs.prepare(compute_indicators(df.iloc[: t + 1].reset_index(drop=True))))[0]
        assert np.allclose(full[t], cut[t], equal_nan=True), t


def test_chia_du_lieu_theo_thoi_gian_va_purge_nhan():
    dates = pd.bdate_range("2020-01-01", periods=600).to_numpy("datetime64[D]")
    folds = md.make_folds(dates, 252, 63, 63)
    assert len(folds) >= 4
    for f in folds:
        assert f["tr"][1] < f["va"][0] <= f["va"][1] < f["te"][0] <= f["te"][1]  # train < validation < test, không chồng
    h, valid = 10, np.ones(len(dates), bool)
    f = folds[0]
    for key in ("tr", "va"):
        rows = md._rows(dates, valid, h, *f[key], purge=True)
        end = dates[np.minimum(rows + 1 + h, len(dates) - 1)]
        assert len(rows) and (end <= f[key][1]).all()   # nhãn kết thúc TRƯỚC khi khối kế tiếp bắt đầu
    assert len(md._rows(dates, valid, h, *f["te"], purge=False)) > len(md._rows(dates, valid, h, *f["te"], purge=True))


def test_logistic_tim_lai_trong_so():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(4000, 5))
    w_true = np.array([1.5, -1.0, 0.0, 0.5, 0.0])
    y = (rng.random(4000) < 1 / (1 + np.exp(-(X @ w_true - 0.2)))).astype(float)
    w = md.fit_logistic(X, y, 1e-4)
    assert np.corrcoef(w[1:], w_true)[0, 1] > 0.98
    p = md.predict_logistic(X, w)
    assert md.logloss(p, y) < md.logloss(np.full_like(p, y.mean()), y) and md.auc(p, y) > 0.7


def test_cong_kiem_dinh_ngau_nhien_vs_co_tin_hieu():
    fp = [md.run_model(ctxs_of("random", s), 10, "cls", n_null=100)["passes"] for s in range(5)]
    tp = [md.run_model(ctxs_of("planted", s), 10, "cls", n_null=100)["passes"] for s in range(5)]
    assert sum(fp) <= 1, fp
    assert sum(tp) >= 4, tp


def test_luu_nap_du_doan_va_chi_hien_thi_khi_vuot_kiem_dinh(tmp_path=None):
    import tempfile, pathlib
    tmp = pathlib.Path(tempfile.mkdtemp())
    ctxs = ctxs_of("planted", 1, k=4)
    params = md.fit_production(ctxs, 10, 0.01)
    d = ctxs[0]["d"]
    pats = detect_patterns(d)
    good, bad, missing = tmp / "good.json", tmp / "bad.json", tmp / "none.json"
    md.save_model(params, {"passes": True, "auc": 0.7, "p_value": 0.01}, good)
    md.save_model(params, {"passes": False, "auc": 0.5, "p_value": 0.6}, bad)
    s = md.model_status(d, pats, good)
    assert s["status"] == "validated" and 0 <= s["p_profit"] <= 100 and "p_profit" in s
    assert md.model_status(d, pats, bad)["status"] == "not_validated" and "p_profit" not in md.model_status(d, pats, bad)
    assert md.model_status(d, pats, missing)["status"] == "none"


def test_chat_luong_du_lieu_va_loai_mau_nhiem():
    c = np.full(60, 50.0); c[30:] = 60.0   # +20% trong 1 phiên (giống chưa điều chỉnh giá / chia tách)
    df = from_closes(c)
    q = data_quality(df)
    assert q["n_flags"] == 1 and q["flags"][0]["ret_pct"] == pytest.approx(20.0, abs=0.1)
    flag = flag_series(c)
    bad = rs.contaminated(flag, 5)
    assert bad[25] and bad[29] and not bad[20] and not bad[31]
    g = rs._gross_hold(df["open"].to_numpy(float), 5, flag)
    assert np.isnan(g[27]) and not np.isnan(g[10])


def test_payload_co_model_va_chat_luong_du_lieu_va_json_hop_le():
    import json
    from app import data_service, payload
    orig = data_service.fetch_history
    data_service.fetch_history = lambda s, d=700: make_ohlcv(500, "random", seed=7)
    try:
        payload._cache.clear()
        p = payload.build_payload("aaa")
        json.dumps(p, allow_nan=False)
        assert "n_flags" in p["data_quality"] and p["model"]["status"] in ("none", "not_validated", "validated", "insufficient")
    finally:
        data_service.fetch_history = orig
        payload._cache.clear()
