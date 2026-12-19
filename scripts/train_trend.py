"""Kiểm định đường xu hướng trên dữ liệu thật (cần Internet) CHO TỪNG MỨC 1/3/6/12 tháng.

Chạy từ thư mục gốc:  python scripts/train_trend.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI
Mỗi mức tháng là một giả thuyết riêng -> ghi app/trend_params_<m>m.json và hiệu chỉnh Bonferroni (mức ý nghĩa chia cho số mức).
Không chọn mức "đẹp nhất" trên khối test: trang chỉ gắn nhãn "đã vượt kiểm định" cho đúng mức đã vượt.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.backtest import _analyze  # noqa: E402
from app.research import prepare  # noqa: E402
from app.trend import MONTHS, fit_production, params_path, run_trend, save_params, window_of  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--symbols", default="ACB, BID, CTG, DGC, DIG, DXG, EIB, EVF, FPT, FRT, GEX, GMD, HAG, HCM, HDB, HPG, HSG, KBC, KDH, LPB, MBB, MSB, MSN, MWG, NAB, NLG, OCB, PDR, PNJ, REE, SBT, SHB, SSB, SSI, STB, TCB, TPB, VCB, VCG, VCI, VHM, VIB, VIC, VIX, VJC, VND, VNM, VPB, VPI, VRE")
ap.add_argument("--days", type=int, default=3000)
ap.add_argument("--months", default=",".join(map(str, MONTHS)))
a = ap.parse_args()
months = [int(x) for x in a.months.split(",")]
ctxs, errors = [], {}
for s in [x.strip() for x in a.symbols.split(",") if x.strip()]:
    try:
        ctxs.append(prepare(_analyze(s, a.days)["d"]))
    except ValueError as e:
        errors[s] = str(e)[:150]
if len(ctxs) < 4:
    sys.exit(f"Chỉ lấy được {len(ctxs)} mã (lỗi: {errors}). Cần ít nhất 4, khuyến nghị >= 8.")
out = ROOT / "reports"
out.mkdir(exist_ok=True)
lines, allres = [f"# Kiểm định đường xu hướng theo số tháng\n- Mã: {len(ctxs)} (lỗi: {errors or 'không'}) | Bonferroni trên {len(months)} mức x 3 phép thử\n"], {}
for m in months:
    res = run_trend(ctxs, window=window_of(m), alpha=0.05 / len(months))
    allres[m] = res
    if not res.get("folds"):
        lines.append(f"## {m} tháng\n{res['verdict']}\n"); continue
    mode = Counter((c["k"], c["tol"]) for c in res["chosen"]).most_common(1)[0][0]
    save_params(fit_production(ctxs, res["h"], mode, int(np.median([c["m"] for c in res["chosen"]])), win=window_of(m)), res, params_path(m))
    lines.append(f"## {m} tháng ({window_of(m)} phiên), {res['folds']} vòng, mức ý nghĩa mỗi phép thử {res['alpha_each']}\n"
                 f"- Xác suất kịch bản: log-loss đường {res['logloss_lines']} vs chỉ-xu-hướng {res['logloss_trend_only']} vs nền {res['logloss_baseline']}, p = {res['p_null']} → {'ĐẠT' if res['passes_prob'] else 'KHÔNG ĐẠT'}\n"
                 f"- Vùng mua: {res['buy']} → {'ĐẠT' if res['passes_buy'] else 'KHÔNG ĐẠT'}\n- Vùng bán: {res['sell']} → {'ĐẠT' if res['passes_sell'] else 'KHÔNG ĐẠT'}\n- {res['verdict']}\n")
(out / "trend.json").write_text(json.dumps(allres, ensure_ascii=False, indent=1), encoding="utf-8")
(out / "trend.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
