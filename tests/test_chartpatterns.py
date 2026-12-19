"""Test mô hình giá: nhận diện đúng hình, không rò rỉ (nhân quả), chia train/validation/test, cổng kiểm định, phục vụ."""
import json

import numpy as np
import pytest

from app import chartpatterns as cp
from app import data_service, payload
from app import pattern_bt as pb
from app import research as rs
from app.indicators import compute_indicators
from app.synthetic import SHAPES, make_ohlcv, pattern_world, shape_closes, from_closes

ROBUST = ["double_bottom", "inverse_head_shoulders", "symmetrical_triangle_up", "falling_wedge", "bull_flag", "rounding_bottom"]


def _hits(kind, mirror, seeds=range(10)):
    want = cp._MIRROR[kind] if mirror else kind
    return sum(want in {k for _, k, _ in cp.events(from_closes(shape_closes(kind, s, mirror), seed=s), 3, 1.0, start=45)} for s in seeds)


def test_nhan_dien_hinh_tang_va_hinh_giam():
    for kind in ROBUST:
        assert _hits(kind, False) >= 7, (kind, "tăng")
        assert _hits(kind, True) >= 7, (kind, "giảm")


def test_tin_hieu_dung_huong():
    for kind in ROBUST:
        for mirror in (False, True):
            ev = cp.events(from_closes(shape_closes(kind, 1, mirror), seed=1), 3, 1.0, start=45)
            want = cp._MIRROR[kind] if mirror else kind
            assert all(d == cp.NAMES[k][1] for _, k, d in ev), (kind, mirror)
            assert any(k == want for _, k, _ in ev), (kind, mirror)


def test_khong_ro_ri_du_lieu_tuong_lai():
    # Tín hiệu ở phiên t phải GIỐNG HỆT dù có hay không có dữ liệu sau t.
    df = pattern_world(700, seed=3, strength=0.0)
    full = {(t, k) for t, k, _ in cp.events(df, 3, 1.0, start=60)}
    for cut in (400, 550):
        part = {(t, k) for t, k, _ in cp.events(df.iloc[:cut].reset_index(drop=True), 3, 1.0, start=60)}
        assert part == {e for e in full if e[0] < cut}, cut


def test_phan_khoi_train_validation_test_co_purge():
    dates = np.arange("2020-01-01", "2020-12-31", dtype="datetime64[D]")
    c1, c2, h = dates[100], dates[200], 10
    blocks = [pb.block_of(dates, t, h, c1, c2) for t in range(len(dates))]
    # train: ngày < c1 VÀ nhãn kết thúc < c1; validation tương tự; test từ c2
    for t, b in enumerate(blocks):
        if b == 0:
            assert dates[t] < c1 and dates[t + 1 + h] < c1
        if b == 1:
            assert c1 <= dates[t] < c2 and dates[t + 1 + h] < c2
        if b == 2:
            assert dates[t] >= c2
    # h=10: mẫu t=89..99 có nhãn kết thúc từ ngày 100 trở đi -> bị loại khỏi train (purge); tương tự t=189..199 với validation
    assert blocks[88] == 0 and blocks[89] == -1 and blocks[99] == -1 and blocks[100] == 1
    assert blocks[188] == 1 and blocks[189] == -1 and blocks[199] == -1 and blocks[200] == 2 and blocks[250] == 2
    order = [b for b in blocks if b >= 0]
    assert order == sorted(order)                                                              # không đảo thứ tự thời gian


def _ctxs(kind, k=6, n=1800, **kw):
    mk = (lambda i: pattern_world(n, seed=i + 1, **kw)) if kind == "world" else (lambda i: make_ohlcv(n, "random", seed=i + 1))
    return [rs.prepare(compute_indicators(mk(i))) for i in range(k)]


def test_cong_kiem_dinh_doi_chung_am_va_duong():
    keys = ("passes_mua_all", "passes_ban_all", "passes_mua_sel", "passes_ban_sel")
    for name, ctxs in (("ngẫu nhiên", _ctxs("random")), ("hình dạng nhưng không có lợi thế", _ctxs("world", strength=0.0))):
        r = pb.run_patterns(ctxs, n_sim=300)
        assert not any(r[k] for k in keys), (name, {k: r[k] for k in keys})
    r = pb.run_patterns(_ctxs("world", strength=0.01), n_sim=300)   # lợi suất ĐẶT THEO hướng mô hình sau phiên bứt phá
    assert any(r[k] for k in keys), {k: r[k] for k in keys}


def test_phuc_vu_va_payload():
    import pathlib, tempfile
    df = compute_indicators(pattern_world(900, seed=2, strength=0.0))
    v = pb.chart_view(df, None)
    json.dumps(v, allow_nan=False)
    assert v["validation"]["has_params"] is False and all(not x["validated"] for x in v["items"])
    tmp = pathlib.Path(tempfile.mkdtemp()) / "p.json"
    res = {"window": 63, "config": {"k": 3, "tol": 1.0}, "whitelist": ["double_bottom"], "split": {}, "passes_mua_all": True, "mua_all": {"n": 40}}
    pb.save_params(res, tmp)
    params = pb.load_params(tmp)
    assert params["k"] == 3 and params["validation"]["passes_mua_all"] is True
    # đoạn vẽ luôn nằm trong cửa sổ 3 tháng hiển thị
    times = set(df["time"].dt.strftime("%Y-%m-%d").tolist()[-63:])
    for it in pb.chart_view(df, params, max_age=2)["items"]:
        assert all(p["time"] in times for seg in it["segments"] for p in seg)
    orig = data_service.fetch_history
    data_service.fetch_history = lambda s, d=700: make_ohlcv(500, "range", seed=5)
    try:
        payload._cache.clear()
        p = payload.build_payload("aaa")
        json.dumps(p, allow_nan=False)
        assert "chart_patterns" in p and p["chart_patterns"]["action"]
    finally:
        data_service.fetch_history = orig
        payload._cache.clear()
