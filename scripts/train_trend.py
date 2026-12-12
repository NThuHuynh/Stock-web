"""Kiểm định đường xu hướng trên dữ liệu thật (cần Internet), ghi app/trend_params.json và reports/trend.md.

Chạy từ thư mục gốc:  python scripts/train_trend.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI
Dùng >= 8 mã. Ứng dụng chỉ hiển thị xác suất kịch bản / gắn nhãn "đã vượt kiểm định" cho thành phần nào thật sự vượt benchmark ngẫu nhiên.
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
from app.trend import PARAMS_PATH, fit_production, run_trend, save_params  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--symbols", default="VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI")
ap.add_argument("--days", type=int, default=2500)
a = ap.parse_args()
ctxs, errors = [], {}
for s in [x.strip() for x in a.symbols.split(",") if x.strip()]:
    try:
        ctxs.append(prepare(_analyze(s, a.days)["d"]))
    except ValueError as e:
        errors[s] = str(e)[:150]
if len(ctxs) < 4:
    sys.exit(f"Chỉ lấy được {len(ctxs)} mã (lỗi: {errors}). Cần ít nhất 4, khuyến nghị >= 8.")
res = run_trend(ctxs)
if not res.get("folds"):
    sys.exit(res["verdict"])
mode = Counter((c["k"], c["tol"]) for c in res["chosen"]).most_common(1)[0][0]
params = fit_production(ctxs, res["h"], mode, int(np.median([c["m"] for c in res["chosen"]])))
save_params(params, res)
out = ROOT / "reports"
out.mkdir(exist_ok=True)
(out / "trend.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
txt = (f"# Kiểm định đường xu hướng\n- Mã: {len(ctxs)} (lỗi: {errors or 'không'}) | {res['folds']} vòng train/validation/test | mức ý nghĩa mỗi phép thử {res['alpha_each']}\n"
       f"- Xác suất kịch bản: log-loss đường {res['logloss_lines']} vs chỉ-xu-hướng {res['logloss_trend_only']} vs nền {res['logloss_baseline']}, p = {res['p_null']} → "
       f"{'ĐẠT' if res['passes_prob'] else 'KHÔNG ĐẠT'}\n- Vùng mua: {res['buy']} → {'ĐẠT' if res['passes_buy'] else 'KHÔNG ĐẠT'}\n"
       f"- Vùng bán: {res['sell']} → {'ĐẠT' if res['passes_sell'] else 'KHÔNG ĐẠT'}\n\n{res['verdict']}\n")
(out / "trend.md").write_text(txt, encoding="utf-8")
print(txt)
