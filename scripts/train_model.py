"""Huấn luyện + kiểm định mô hình xác suất trên dữ liệu thật (cần Internet) rồi ghi app/model_params.json.

Chạy từ thư mục gốc:  python scripts/train_model.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI
- Dùng từ 8 mã trở lên: với ít mã, kiểm định thiếu sức mạnh thống kê (test trên dữ liệu giả: 4 mã bắt được tín hiệu 7/8 lần, 8 mã 8/8).
- Mỗi chân trời h được kiểm riêng nên mức ý nghĩa được hiệu chỉnh Bonferroni (0,05 / số h).
- Ứng dụng CHỈ hiển thị xác suất khi mô hình vượt kiểm định (passes = true).
Sau khi chạy: commit app/model_params.json lên GitHub để Render dùng.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.backtest import _analyze  # noqa: E402
from app.model import MODEL_PATH, fit_production, run_model, save_model  # noqa: E402
from app.research import MONTH, prepare  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default="ACB, BID, CTG, DGC, DIG, DXG, EIB, EVF, FPT, FRT, GEX, GMD, HAG, HCM, HDB, HPG, HSG, KBC, KDH, LPB, MBB, MSB, MSN, MWG, NAB, NLG, OCB, PDR, PNJ, REE, SBT, SHB, SSB, SSI, STB, TCB, TPB, VCB, VCG, VCI, VHM, VIB, VIC, VIX, VJC, VND, VNM, VPB, VPI, VRE")
    ap.add_argument("--days", type=int, default=3000)
    ap.add_argument("--hs", default="5,10,20")
    ap.add_argument("--train-months", type=int, default=12)
    ap.add_argument("--val-months", type=int, default=3)
    ap.add_argument("--test-months", type=int, default=3)
    a = ap.parse_args()
    hs = [int(x) for x in a.hs.split(",")]
    ctxs, errors = [], {}
    for s in [x.strip() for x in a.symbols.split(",") if x.strip()]:
        try:
            ctxs.append(prepare(_analyze(s, a.days)["d"]))
        except ValueError as e:
            errors[s] = str(e)[:150]
    if len(ctxs) < 4:
        sys.exit(f"Chỉ lấy được {len(ctxs)} mã (lỗi: {errors}). Cần ít nhất 4 mã, khuyến nghị >= 8.")
    results = {h: run_model(ctxs, h, "cls", a.train_months * MONTH, a.val_months * MONTH, a.test_months * MONTH,
                            alpha=0.05 / len(hs)) for h in hs}
    ok = {h: r for h, r in results.items() if r.get("folds")}
    if not ok:
        sys.exit("Không đủ dữ liệu cho bất kỳ chân trời nào.")
    passing = {h: r for h, r in ok.items() if r["passes"]}
    best_h = max(passing or ok, key=lambda h: (passing or ok)[h]["auc"])
    best = ok[best_h]
    params = fit_production(ctxs, best_h, float(np.median(best["lambda_chosen"])))
    save_model(params, best)
    lines = ["# Báo cáo mô hình xác suất", f"- Mã: {len(ctxs)} (lỗi: {errors or 'không'}) | chia dữ liệu (phiên): {best['split']}", "",
             "| h | số vòng | AUC | log-loss | log-loss nền | p-value | lệnh | lãi ròng TB % | kết luận |", "|---|---|---|---|---|---|---|---|---|"]
    for h, r in ok.items():
        t = r["trades"]
        lines.append(f"| {h} | {r['folds']} | {r['auc']} | {r['logloss']} | {r['logloss_baseline']} | {r['p_value']} | {t.get('n')} | {t.get('avg_net_pct')} | {r['verdict']} |")
    lines += ["", f"Chọn h = {best_h} ({'ĐẠT' if best['passes'] else 'KHÔNG ĐẠT'} kiểm định). Hiệu chỉnh Bonferroni: alpha = {best['alpha']:.4f}.",
              "", "Hiệu chuẩn trên tập test (xác suất dự đoán vs tần suất thực tế):", "| dự đoán | thực tế | n |", "|---|---|---|"]
    lines += [f"| {c['pred']} | {c['realized']} | {c['n']} |" for c in best["calibration"]]
    lines += ["", f"Đã lưu {MODEL_PATH.name}. " + ("Ứng dụng sẽ hiển thị xác suất." if best["passes"] else "Mô hình KHÔNG vượt kiểm định nên ứng dụng sẽ KHÔNG hiển thị dự đoán.")]
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    (out / "model.md").write_text("\n".join(lines), encoding="utf-8")
    (out / "model.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
