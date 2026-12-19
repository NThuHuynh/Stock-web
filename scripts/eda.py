"""Phân tích dữ liệu khám phá (EDA) trên dữ liệu thật (cần Internet), ghi reports/eda.md và reports/eda.json.

Chạy từ thư mục gốc:  python scripts/eda.py            (mặc định 50 mã, h = 10)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.backtest import START, _analyze  # noqa: E402
from app.research import _hold_returns, prepare  # noqa: E402

SYMBOLS = ("ACB,BID,CTG,DGC,DIG,DXG,EIB,EVF,FPT,FRT,GEX,GMD,HAG,HCM,HDB,HPG,HSG,KBC,KDH,LPB,MBB,MSB,MSN,MWG,NAB,"
           "NLG,OCB,PDR,PNJ,REE,SBT,SHB,SSB,SSI,STB,TCB,TPB,VCB,VCG,VCI,VHM,VIB,VIC,VIX,VJC,VND,VNM,VPB,VPI,VRE")


def eda(symbols, days=3000, h=10):
    rows, rets, base, errors = [], {}, [], {}
    for s in symbols:
        try:
            ctx = prepare(_analyze(s, days)["d"])
        except ValueError as e:
            errors[s] = str(e)[:150]
            continue
        d, c = ctx["d"], ctx["cl"]
        r = pd.Series(c).pct_change().dropna()
        rets[s] = pd.Series(r.values, index=d["time"].iloc[1:].values)
        net = _hold_returns(ctx["op"], h, ctx["flag"])[START:]
        base.append(net[~np.isnan(net)])
        rows.append({"symbol": s, "sessions": len(d), "from": str(d["time"].iloc[0].date()), "to": str(d["time"].iloc[-1].date()),
                     "ret_std_pct": r.std() * 100, "skew": r.skew(), "kurt": r.kurt(),
                     "flags": int(ctx["flag"].sum()), "zero_vol": int((d["volume"] <= 0).sum()),
                     "ac1_ret": r.autocorr(1), "ac1_abs": r.abs().autocorr(1)})
    if not rows:
        sys.exit(f"Không lấy được mã nào (lỗi: {errors}).")
    base = np.concatenate(base)
    corr = pd.DataFrame(rets).corr().values
    t = pd.DataFrame(rows)
    summary = {"so_ma_dung_duoc": len(t), "so_ma_du_dinh": len(symbols), "tu_ngay": t["from"].min(), "den_ngay": t["to"].max(),
               "so_phien_tb": t["sessions"].mean(), "ret_std_pct_tb": t["ret_std_pct"].mean(), "kurt_tb": t["kurt"].mean(),
               "tong_phien_co": int(t["flags"].sum()), "tong_phien_vol0": int(t["zero_vol"].sum()),
               "ac1_ret_tb": t["ac1_ret"].mean(), "ac1_abs_tb": t["ac1_abs"].mean(),
               "tuong_quan_cap_tb": float(corr[np.triu_indices_from(corr, 1)].mean()) if len(rets) > 1 else None,
               f"ty_le_nen_P(net>0)_h{h}_pct": float((base > 0).mean() * 100), f"loi_suat_rong_tb_h{h}_pct": float(base.mean() * 100)}
    return t, summary, errors


def md_table(df):
    cols = list(df.columns)
    fmt = lambda v: f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v)
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] +
                     ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default=SYMBOLS)
    ap.add_argument("--days", type=int, default=3000)
    ap.add_argument("--h", type=int, default=10)
    a = ap.parse_args()
    t, s, errors = eda([x.strip() for x in a.symbols.split(",") if x.strip()], a.days, a.h)
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    (out / "eda.json").write_text(json.dumps({"summary": s, "errors": errors, "per_symbol": t.to_dict("records")}, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    lines = ["# Phân tích dữ liệu khám phá (EDA)", f"- Lỗi: {errors or 'không'}", "", "## Tóm tắt (điền vào Bảng 3.1)", "", "| Chỉ tiêu | Giá trị |", "|---|---|"]
    lines += [f"| {k} | {(round(v, 4) if isinstance(v, float) else v)} |" for k, v in s.items()]
    lines += ["", "## Theo từng mã", "", md_table(t)]
    (out / "eda.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))