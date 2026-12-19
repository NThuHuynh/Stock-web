import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import model as md, pattern_bt as pb, research as rs, trend as tr  # noqa: E402
from app.indicators import compute_indicators  # noqa: E402
from app.synthetic import make_ohlcv, pattern_world  # noqa: E402

prep = lambda df: rs.prepare(compute_indicators(df))
L = [f"# Kiểm chứng bộ kiểm định trên dữ liệu giả (chạy ngày {date.today():%d/%m/%Y})", ""]

# 1. walk-forward (IC của điểm mặc định) và giữ cố định 10 phiên
c2 = lambda kind, s: [prep(make_ohlcv(1000, kind, seed=s * 10 + i)) for i in range(2)]
for kind in ("random", "planted"):
    wf = sum(rs.walk_forward(c2(kind, s), 10, 63, n_null=100)["verdict_default"].startswith("Vượt") for s in range(10))
    fh = sum(rs.fixed_hold(c2(kind, s), 2.0, holds=[10], n_sim=200)["10"].get("passes", False) for s in range(8))
    L.append(f"- {kind}: walk-forward vượt {wf}/10; giữ cố định 10 phiên vượt {fh}/8")

# 2. mô hình xác suất
c8 = lambda kind, s: [prep(make_ohlcv(1300, kind, seed=s * 100 + i)) for i in range(8)]
for kind in ("random", "planted"):
    r = [md.run_model(c8(kind, s), 10, "cls", n_null=100) for s in range(4)]
    L.append(f"- {kind}: mô hình xác suất vượt {sum(x['passes'] for x in r)}/4; AUC {[x['auc'] for x in r]}; p {[x['p_value'] for x in r]}")

# 3. mô hình giá
keys = ("passes_mua_all", "passes_ban_all", "passes_mua_sel", "passes_ban_sel")
for strength in (0.0, 0.01):
    r = pb.run_patterns([prep(pattern_world(1800, seed=i + 1, strength=strength)) for i in range(6)], n_sim=300)
    L.append(f"- pattern_world strength={strength}: {sum(r[k] for k in keys)}/4 phép thử vượt; "
             f"mua_all {r['mua_all']}; ban_all {r['ban_all']}")

# 4. đường xu hướng
for name, kw in (("random", {}), ("range", {"kappa": 0.15})):
    r = tr.run_trend([prep(make_ohlcv(1100, name, seed=100 + i, **kw)) for i in range(5)], n_null=40)
    L.append(f"- trend {name}: " + ", ".join(f"{k}={r[k]}" for k in ("passes_prob", "passes_buy", "passes_sell")) + f"; vùng mua {r['buy']}")

out = ROOT / "reports"
out.mkdir(exist_ok=True)
(out / "synthetic.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))