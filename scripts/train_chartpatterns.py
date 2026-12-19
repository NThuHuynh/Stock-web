"""Backtest + kiểm định mô hình giá cổ điển trên dữ liệu thật (cần Internet) CHO TỪNG MỨC 1/3/6/12 tháng.
Ghi app/chartpat_params_<m>m.json và reports/chartpatterns.md. Mỗi mức là một giả thuyết riêng -> Bonferroni theo số mức.

Chạy từ thư mục gốc:  python scripts/train_chartpatterns.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI
Dùng >= 8 mã và >= 6 năm dữ liệu: mô hình giá hiếm, ít mẫu thì kiểm định không đủ sức mạnh.
Ứng dụng chỉ gắn nhãn "đã vượt kiểm định" cho thành phần nào thật sự vượt benchmark ngẫu nhiên ở khối TEST.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.backtest import _analyze  # noqa: E402
from app.pattern_bt import params_path, run_patterns, save_params  # noqa: E402
from app.trend import MONTHS, window_of  # noqa: E402
from app.research import prepare  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--symbols", default="ACB, BID, CTG, DGC, DIG, DXG, EIB, EVF, FPT, FRT, GEX, GMD, HAG, HCM, HDB, HPG, HSG, KBC, KDH, LPB, MBB, MSB, MSN, MWG, NAB, NLG, OCB, PDR, PNJ, REE, SBT, SHB, SSB, SSI, STB, TCB, TPB, VCB, VCG, VCI, VHM, VIB, VIC, VIX, VJC, VND, VNM, VPB, VPI, VRE")
ap.add_argument("--days", type=int, default=3000)
ap.add_argument("--months", default=",".join(map(str, MONTHS)))
a = ap.parse_args()
ctxs, errors = [], {}
for s in [x.strip() for x in a.symbols.split(",") if x.strip()]:
    try:
        ctxs.append(prepare(_analyze(s, a.days)["d"]))
    except ValueError as e:
        errors[s] = str(e)[:150]
if len(ctxs) < 4:
    sys.exit(f"Chỉ lấy được {len(ctxs)} mã (lỗi: {errors}). Cần ít nhất 4, khuyến nghị >= 8.")
months = [int(x) for x in a.months.split(",")]
out = ROOT / "reports"
out.mkdir(exist_ok=True)
L, allres = [f"# Backtest mô hình giá theo số tháng", f"- Mã: {len(ctxs)} (lỗi: {errors or 'không'}) | Bonferroni trên {len(months)} mức x 4 phép thử", ""], {}
for m in months:
    res = run_patterns(ctxs, n_sim=2000, alpha=0.05 / len(months), window=window_of(m))
    allres[m] = res
    save_params(res, params_path(m))
    L += [f"## {m} tháng ({window_of(m)} phiên)", f"- validation từ {res['split']['validation_from']}, test từ {res['split']['test_from']} | cấu hình chọn trên validation: {res['config']} | mức ý nghĩa mỗi phép thử {res['alpha_each']}",
          f"- Mô hình giữ lại (train > 0 và validation > 0): {res['whitelist'] or 'không có'}", "",
          "| Phép thử (TEST) | số lệnh | TB %/lệnh | mốc ngẫu nhiên % | p | kết luận |", "|---|---|---|---|---|---|"]
    for k, name in (("mua_all", "Mua, mọi mô hình"), ("ban_all", "Bán (tránh), mọi mô hình"), ("mua_sel", "Mua, mô hình đã lọc"), ("ban_sel", "Bán, mô hình đã lọc")):
        r = res[k]
        L.append(f"| {name} | {r['n']} | {r['avg_pct']} | {r['base_pct']} | {r['p']} | {'ĐẠT' if res['passes_' + k] else 'KHÔNG ĐẠT'} |")
    L += ["", "| Mô hình | hướng | train n / TB% | validation n / TB% | test n / TB% | giữ |", "|---|---|---|---|---|---|"]
    for t in res["table"]:
        L.append(f"| {t['name_vi']} | {'Mua' if t['dir'] > 0 else 'Bán'} | {t['train']['n']} / {t['train']['avg_pct']} | {t['validation']['n']} / {t['validation']['avg_pct']} | {t['test']['n']} / {t['test']['avg_pct']} | {'✔' if t['kept'] else ''} |")
    L += ["", res["verdict"], ""]
(out / "chartpatterns.json").write_text(json.dumps(allres, ensure_ascii=False, indent=1), encoding="utf-8")
(out / "chartpatterns.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
