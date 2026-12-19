# Báo cáo mô hình xác suất
- Mã: 50 (lỗi: không) | chia dữ liệu (phiên): {'train': 252, 'validation': 63, 'test': 63}

| h | số vòng | AUC | log-loss | log-loss nền | p-value | lệnh | lãi ròng TB % | kết luận |
|---|---|---|---|---|---|---|---|---|
| 5 | 24 | 0.4876 | 0.7002 | 0.6981 | 0.9967 | 3717 | -0.09 | KHÔNG vượt benchmark ngẫu nhiên / không tốt hơn dự đoán nền → DỪNG, không dùng mô hình này |
| 10 | 24 | 0.4619 | 0.7144 | 0.7083 | 1.0 | 3194 | 0.34 | KHÔNG vượt benchmark ngẫu nhiên / không tốt hơn dự đoán nền → DỪNG, không dùng mô hình này |
| 20 | 24 | 0.437 | 0.7316 | 0.7244 | 1.0 | 1922 | 0.42 | KHÔNG vượt benchmark ngẫu nhiên / không tốt hơn dự đoán nền → DỪNG, không dùng mô hình này |

Chọn h = 5 (KHÔNG ĐẠT kiểm định). Hiệu chỉnh Bonferroni: alpha = 0.0167.

Hiệu chuẩn trên tập test (xác suất dự đoán vs tần suất thực tế):
| dự đoán | thực tế | n |
|---|---|---|
| 0.417 | 0.5 | 14865 |
| 0.456 | 0.492 | 14865 |
| 0.485 | 0.457 | 14864 |
| 0.51 | 0.443 | 14865 |
| 0.576 | 0.491 | 14865 |

Đã lưu model_params.json. Mô hình KHÔNG vượt kiểm định nên ứng dụng sẽ KHÔNG hiển thị dự đoán.