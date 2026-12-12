"""Test đường xu hướng: nhân quả (không rò rỉ), phát hiện kênh, cổng kiểm định, phục vụ."""
import json
import pathlib
import tempfile

import numpy as np
import pytest

from app import data_service, payload
from app import research as rs
from app import trend as tr
from app.indicators import compute_indicators
from app.synthetic import from_closes, make_ohlcv


def test_trang_thai_chi_dung_du_lieu_den_phien_t():
    df = make_ohlcv(700, "range", seed=4)
    full = tr.compute_states(rs.prepare(compute_indicators(df)), 3, 0.5)
    for t in (300, 500):
        cut = tr.compute_states(rs.prepare(compute_indicators(df.iloc[: t + 1].reset_index(drop=True))), 3, 0.5)
        for key in ("pos", "bucket", "trend"):
            assert np.array_equal(full[key][t:t + 1], cut[key][t:t + 1], equal_nan=True), (key, t)


def test_pivot_can_k_nen_xac_nhan_sau_no():
    x = np.array([1, 2, 3, 9, 3, 2, 1, 2, 3, 4.0])
    f = tr._is_pivot(x, 2, True)
    assert f[3] and f.sum() == 1                      # đỉnh ở chỉ số 3 cần nến 4,5 để xác nhận
    assert not tr._is_pivot(x[:5], 2, True).any()     # mới có 1 nến sau đỉnh -> chưa xác nhận


def test_tim_dung_kenh_hoi_tu_hai_dau():
    t = np.arange(200)
    df = from_closes(100 + 10 * np.sin(2 * np.pi * t / 20))   # kênh 90-110
    c = df["close"].to_numpy(float); h = df["high"].to_numpy(float); l = df["low"].to_numpy(float)
    ph, pl, sig = tr._is_pivot(h, 3, True), tr._is_pivot(l, 3, False), tr._sig(c)
    S, R, p, bucket, trend = tr.state_at(h, l, c, ph, pl, sig, 190, 3, 1.0)
    assert S and R and S["touches"] >= 3 and R["touches"] >= 3
    assert 85 < S["val"] < 95 and 105 < R["val"] < 115 and bucket > 0


def test_xu_huong_thang_tap_khong_co_duong_quan_trong():
    df = from_closes(np.linspace(50, 100, 200))
    c = df["close"].to_numpy(float); h = df["high"].to_numpy(float); l = df["low"].to_numpy(float)
    S, R, p, bucket, _ = tr.state_at(h, l, c, tr._is_pivot(h, 3, True), tr._is_pivot(l, 3, False), tr._sig(c), 190, 3, 0.5)
    assert bucket == 0 and np.isnan(p)


def _ctxs(kind, seed, k=5, **kw):
    return [rs.prepare(compute_indicators(make_ohlcv(1100, kind, seed=seed * 100 + i, **kw))) for i in range(k)]


def test_cong_kiem_dinh_ngau_nhien_vs_cau_truc_manh():
    # Seed cố định -> kết quả xác định. Ngẫu nhiên: không thành phần nào được vượt; cấu trúc hồi quy mạnh: vùng mua phải vượt.
    fp = [any(tr.run_trend(_ctxs("random", s, k=5), n_null=40)[x] for x in ("passes_prob", "passes_buy", "passes_sell")) for s in (1, 2)]
    tp = [tr.run_trend(_ctxs("range", s, k=5, kappa=0.15), n_null=40)["passes_buy"] for s in (1, 2)]
    assert sum(fp) == 0, fp
    assert sum(tp) == 2, tp


def test_luu_nap_va_chi_hien_xac_suat_khi_da_kiem_dinh():
    ctxs = _ctxs("range", 9, k=4)
    params = tr.fit_production(ctxs, 20, (3, 0.5), 20)
    d = ctxs[0]["d"]
    tmp = pathlib.Path(tempfile.mkdtemp())
    for name, v in (("ok", {"passes_prob": True, "passes_buy": True, "passes_sell": False}), ("no", {"passes_prob": False})):
        tr.save_params(params, v, tmp / f"{name}.json")
    # chọn một thời điểm chắc chắn có kênh để kiểm tra (đủ dữ liệu giả để tìm)
    for end in range(900, 1090, 7):
        view_ok = tr.trend_view(d.iloc[:end].reset_index(drop=True), tr.load_params(tmp / "ok.json"))
        if view_ok["levels"]:
            break
    assert view_ok["levels"], "không tìm được kênh trong dữ liệu giả"
    view_no = tr.trend_view(d.iloc[:end].reset_index(drop=True), tr.load_params(tmp / "no.json"))
    json.dumps(view_ok, allow_nan=False)
    L = view_ok["levels"]
    assert L["stop"] < L["support"] < L["buy_zone"][1] < L["sell_zone"][0] < L["resistance"]
    assert all(len(s["points"]) == tr.HORIZON + 1 for s in view_ok["scenarios"])
    assert all(s["prob"] is not None for s in view_ok["scenarios"]) and abs(sum(s["prob"] for s in view_ok["scenarios"]) - 100) < 0.5
    assert all(s["prob"] is None for s in view_no["scenarios"])


def test_payload_chi_giu_3_thang_va_chi_so_mo_hinh_hop_le():
    orig = data_service.fetch_history
    data_service.fetch_history = lambda s, d=700: make_ohlcv(500, "range", seed=5)
    try:
        payload._cache.clear()
        p = payload.build_payload("aaa")
        json.dumps(p, allow_nan=False)
        n = len(p["candles"])
        assert n == tr.WINDOW and p["count"] == n
        for q in p["patterns"]:
            assert 0 <= q["index"] - q["n_candles"] + 1 and q["index"] < n and p["candles"][q["index"]]["time"] == q["time"]
        assert "trend" in p and set(p["trend"]["validated"]) <= {"prob", "buy", "sell"}
    finally:
        data_service.fetch_history = orig
        payload._cache.clear()
