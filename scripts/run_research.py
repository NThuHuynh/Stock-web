"""Chạy kiểm định trên dữ liệu thật (cần Internet) và ghi báo cáo Markdown + JSON.

Chạy từ thư mục gốc:  python scripts/run_research.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI --h 10
Kết quả: reports/research.md và reports/research.json
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.research import run_research  # noqa: E402


def md(r):
    L = [f"# Báo cáo kiểm định\n", f"- Mã: {', '.join(r['symbols_ok'])}  (lỗi: {r['errors'] or 'không'})",
         f"- Số phiên mỗi mã: {r['sessions']} | chân trời dự đoán h = {r['h']} phiên | ngưỡng T = ±{r['T']}\n",
         f"## Kết luận chung\n**{r['overall']}**\n",
         "## 1. Giữ bao lâu? (mua ở tín hiệu Mua, giữ cố định H phiên, có phí/thuế; so với rút ngẫu nhiên cùng số lệnh)\n",
         "| H | số lệnh | TB %/lệnh | thắng % | tệ nhất % | TB mọi phiên % | p-value | kết luận |", "|---|---|---|---|---|---|---|---|"]
    for H, v in r["fixed_hold"].items():
        L.append(f"| {H} | {v.get('n')} | {v.get('avg')} | {v.get('win')} | {v.get('worst')} | {v.get('base_avg')} | {v.get('p')} | {v['verdict']} |")
    L += ["\n## 2. Train rồi test giai đoạn kế tiếp (walk-forward)\n",
          "| Cửa sổ | số vòng | IC mặc định | p | IC ridge | p | MSE ratio | kết luận (mặc định) |", "|---|---|---|---|---|---|---|---|"]
    for k, v in r["walk_forward"].items():
        if v.get("folds"):
            L.append(f"| {k} | {v['folds']} | {v['default']['ic']} | {v['p_default']} | {v['fitted']['ic']} | {v['p_fitted']} | {v['mse_ratio_fitted']} | {v['verdict_default']} |")
    w3 = r["walk_forward"].get("3_thang", {})
    if w3.get("weights_mean"):
        L.append(f"\nTrọng số ridge trung bình (cửa sổ 3 tháng, đã quy đổi cùng thang với trọng số mặc định): {w3['weights_mean']}")
    L += ["\n## 3. Mô hình nến nào đáng giữ?\n", "| Mô hình | số nến | n | edge % | t | nửa đầu | nửa sau | giữ? |", "|---|---|---|---|---|---|---|---|"]
    for p in r["patterns"]["patterns"]:
        L.append(f"| {p['name_vi']} | {p['n_candles']} | {p['n']} | {p['edge']} | {p['t']} | {p['edge_first_half']} | {p['edge_second_half']} | {'✔' if p['keep'] else ''} |")
    L += [f"\nĐề xuất giữ: {r['patterns']['suggested_whitelist'] or 'không mô hình nào đạt tiêu chí'}",
          f"\nTheo số nến của mô hình: {r['patterns']['by_candle_count']}", f"\n_{r['patterns']['note']}_",
          "\n## 4. Độ dài xu hướng trước mô hình (chọn bằng nửa đầu, báo cáo nửa sau)\n", "| số phiên | n train | edge train % | n test | edge test % |", "|---|---|---|---|---|"]
    for x in r["trend_lookback"]["rows"]:
        L.append(f"| {x['lookback']} | {x['n_train']} | {x['edge_train']} | {x['n_test']} | {x['edge_test']} |")
    t = r["trend_lookback"]
    L += [f"\nChọn theo train: {t['chosen_by_train']} phiên → edge test {t['test_edge_of_chosen']} (mặc định 5 phiên: {t['test_edge_of_default_5']}).",
          "\n> Chỉ áp dụng trọng số/mô hình đề xuất vào app/config.py khi phần 1 hoặc 2 VƯỢT benchmark ngẫu nhiên. Nếu không, dừng và xem lại phương pháp."]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default="ACB, BID, CTG, DGC, DIG, DXG, EIB, EVF, FPT, FRT, GEX, GMD, HAG, HCM, HDB, HPG, HSG, KBC, KDH, LPB, MBB, MSB, MSN, MWG, NAB, NLG, OCB, PDR, PNJ, REE, SBT, SHB, SSB, SSI, STB, TCB, TPB, VCB, VCG, VCI, VHM, VIB, VIC, VIX, VJC, VND, VNM, VPB, VPI, VRE")
    ap.add_argument("--h", type=int, default=10)
    ap.add_argument("--days", type=int, default=3000)
    ap.add_argument("--T", type=float, default=2.0)
    a = ap.parse_args()
    res = run_research([s.strip() for s in a.symbols.split(",") if s.strip()], a.days, a.h, a.T)
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    (out / "research.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "research.md").write_text(md(res), encoding="utf-8")
    print(md(res))
