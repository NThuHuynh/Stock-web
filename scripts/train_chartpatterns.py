"""Backtest + kiểm định mô hình giá cổ điển trên dữ liệu thật (cần Internet); ghi app/chartpat_params.json và reports/chartpatterns.md.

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
from app.pattern_bt import run_patterns, save_params  # noqa: E402
from app.research import prepare  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--symbols", default="VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI")
ap.add_argument("--days", type=int, default=3000)
a = ap.parse_args()
ctxs, errors = [], {}
for s in [x.strip() for x in a.symbols.split(",") if x.strip()]:
    try:
        ctxs.append(prepare(_analyze(s, a.days)["d"]))
    except ValueError as e:
        errors[s] = str(e)[:150]
if len(ctxs) < 4:
    sys.exit(f"Chỉ lấy được {len(ctxs)} mã (lỗi: {errors}). Cần ít nhất 4, khuyến nghị >= 8.")
res = run_patterns(ctxs)
save_params(res)
out = ROOT / "reports"
out.mkdir(exist_ok=True)
(out / "chartpatterns.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
L = [f"# Backtest mô hình giá", f"- Mã: {len(ctxs)} (lỗi: {errors or 'không'}) | validation từ {res['split']['validation_from']}, test từ {res['split']['test_from']}",
     f"- Cấu hình chọn trên validation: {res['config']} | mức ý nghĩa mỗi phép thử {res['alpha_each']} (Bonferroni 4 phép thử)",
     f"- Danh sách mô hình giữ lại (train > 0 và validation > 0): {res['whitelist'] or 'không có'}", "",
     "| Phép thử (TEST) | số lệnh | TB %/lệnh | mốc ngẫu nhiên % | p | kết luận |", "|---|---|---|---|---|---|"]
for k, name in (("mua_all", "Mua, mọi mô hình"), ("ban_all", "Bán (tránh), mọi mô hình"), ("mua_sel", "Mua, mô hình đã lọc"), ("ban_sel", "Bán, mô hình đã lọc")):
    r = res[k]
    L.append(f"| {name} | {r['n']} | {r['avg_pct']} | {r['base_pct']} | {r['p']} | {'ĐẠT' if res['passes_' + k] else 'KHÔNG ĐẠT'} |")
L += ["", "| Mô hình | hướng | train n / TB% | validation n / TB% | test n / TB% | giữ |", "|---|---|---|---|---|---|"]
for t in res["table"]:
    L.append(f"| {t['name_vi']} | {'Mua' if t['dir'] > 0 else 'Bán'} | {t['train']['n']} / {t['train']['avg_pct']} | {t['validation']['n']} / {t['validation']['avg_pct']} | {t['test']['n']} / {t['test']['avg_pct']} | {'✔' if t['kept'] else ''} |")
L += ["", res["verdict"]]
(out / "chartpatterns.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
