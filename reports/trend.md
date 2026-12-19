# Kiểm định đường xu hướng theo số tháng
- Mã: 50 (lỗi: không) | Bonferroni trên 4 mức x 3 phép thử

## 1 tháng (21 phiên), 24 vòng, mức ý nghĩa mỗi phép thử 0.0042
- Xác suất kịch bản: log-loss đường 1.1369 vs chỉ-xu-hướng 1.1372 vs nền 1.1335, p = 1.0 → KHÔNG ĐẠT
- Vùng mua: {'n': 388, 'avg_pct': -0.91, 'base_pct': 0.37, 'p': 0.999} → KHÔNG ĐẠT
- Vùng bán: {'n': 302, 'avg_pct': -0.36, 'base_pct': -0.773, 'p': 0.1808} → KHÔNG ĐẠT
- KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, chỉ hiển thị đường xu hướng mang tính minh họa

## 3 tháng (63 phiên), 24 vòng, mức ý nghĩa mỗi phép thử 0.0042
- Xác suất kịch bản: log-loss đường 1.1573 vs chỉ-xu-hướng 1.1524 vs nền 1.1335, p = 1.0 → KHÔNG ĐẠT
- Vùng mua: {'n': 1329, 'avg_pct': -0.0, 'base_pct': 0.37, 'p': 0.954} → KHÔNG ĐẠT
- Vùng bán: {'n': 1318, 'avg_pct': -0.54, 'base_pct': -0.773, 'p': 0.1459} → KHÔNG ĐẠT
- KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, chỉ hiển thị đường xu hướng mang tính minh họa

## 6 tháng (126 phiên), 24 vòng, mức ý nghĩa mỗi phép thử 0.0042
- Xác suất kịch bản: log-loss đường 1.1737 vs chỉ-xu-hướng 1.1663 vs nền 1.1335, p = 1.0 → KHÔNG ĐẠT
- Vùng mua: {'n': 1895, 'avg_pct': -0.23, 'base_pct': 0.37, 'p': 1.0} → KHÔNG ĐẠT
- Vùng bán: {'n': 1995, 'avg_pct': -0.68, 'base_pct': -0.773, 'p': 0.2867} → KHÔNG ĐẠT
- KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, chỉ hiển thị đường xu hướng mang tính minh họa

## 12 tháng (252 phiên), 24 vòng, mức ý nghĩa mỗi phép thử 0.0042
- Xác suất kịch bản: log-loss đường 1.1638 vs chỉ-xu-hướng 1.1572 vs nền 1.1351, p = 1.0 → KHÔNG ĐẠT
- Vùng mua: {'n': 2006, 'avg_pct': -0.08, 'base_pct': 0.37, 'p': 0.996} → KHÔNG ĐẠT
- Vùng bán: {'n': 2175, 'avg_pct': -0.68, 'base_pct': -0.773, 'p': 0.2727} → KHÔNG ĐẠT
- KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, chỉ hiển thị đường xu hướng mang tính minh họa
