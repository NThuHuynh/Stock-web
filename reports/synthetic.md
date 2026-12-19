# Kiểm chứng bộ kiểm định trên dữ liệu giả (chạy ngày 20/12/2026)

- random: walk-forward vượt 0/10; giữ cố định 10 phiên vượt 1/8
- planted: walk-forward vượt 9/10; giữ cố định 10 phiên vượt 8/8
- random: mô hình xác suất vượt 0/4; AUC [0.4774, 0.4709, 0.4831, 0.5087]; p [0.9307, 0.9109, 0.8416, 0.3168]
- planted: mô hình xác suất vượt 4/4; AUC [0.7957, 0.8233, 0.8456, 0.8588]; p [0.0099, 0.0099, 0.0099, 0.0099]
- pattern_world strength=0.0: 0/4 phép thử vượt; mua_all {'n': 49, 'avg_pct': 0.07, 'base_pct': -0.664, 'p': 0.2857}; ban_all {'n': 45, 'avg_pct': 1.54, 'base_pct': 0.265, 'p': 0.1262}
- pattern_world strength=0.01: 1/4 phép thử vượt; mua_all {'n': 47, 'avg_pct': 0.7, 'base_pct': -1.077, 'p': 0.1196}; ban_all {'n': 44, 'avg_pct': 4.23, 'base_pct': 0.68, 'p': 0.01}
- trend random: passes_prob=False, passes_buy=False, passes_sell=False; vùng mua {'n': 56, 'avg_pct': 0.08, 'base_pct': -0.578, 'p': 0.1079}
- trend range: passes_prob=False, passes_buy=True, passes_sell=True; vùng mua {'n': 101, 'avg_pct': 0.95, 'base_pct': -0.329, 'p': 0.002}