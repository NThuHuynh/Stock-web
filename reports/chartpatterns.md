# Backtest mô hình giá theo số tháng
- Mã: 50 (lỗi: không) | Bonferroni trên 4 mức x 4 phép thử

## 1 tháng (21 phiên)
- validation từ 2023-04-04, test từ 2024-09-26 | cấu hình chọn trên validation: {'k': 5, 'tol': 1.0, 'h': 20} | mức ý nghĩa mỗi phép thử 0.0031
- Mô hình giữ lại (train > 0 và validation > 0): ['bull_flag', 'double_bottom']

| Phép thử (TEST) | số lệnh | TB %/lệnh | mốc ngẫu nhiên % | p | kết luận |
|---|---|---|---|---|---|
| Mua, mọi mô hình | 179 | -0.45 | 0.272 | 0.8371 | KHÔNG ĐẠT |
| Bán (tránh), mọi mô hình | 174 | -0.82 | -0.675 | 0.5882 | KHÔNG ĐẠT |
| Mua, mô hình đã lọc | 160 | -0.34 | 0.272 | 0.7721 | KHÔNG ĐẠT |
| Bán, mô hình đã lọc | 0 | None | -0.675 | None | KHÔNG ĐẠT |

| Mô hình | hướng | train n / TB% | validation n / TB% | test n / TB% | giữ |
|---|---|---|---|---|---|
| Hai đáy (W) | Mua | 297 / 2.05 | 147 / 1.76 | 281 / 0.39 | ✔ |
| Hai đỉnh (M) | Bán | 264 / -0.68 | 83 / -3.31 | 217 / -1.1 |  |
| Vai-đầu-vai ngược | Mua | 0 / None | 0 / None | 0 / None |  |
| Vai-đầu-vai | Bán | 0 / None | 0 / None | 0 / None |  |
| Tam giác tăng (hướng lên) | Mua | 8 / 8.5 | 1 / 4.46 | 5 / -3.01 |  |
| Tam giác giảm (hướng xuống) | Bán | 3 / 2.12 | 1 / 3.52 | 7 / 2.93 |  |
| Tam giác cân (bứt phá lên) | Mua | 19 / -5.58 | 6 / 8.76 | 11 / -1.65 |  |
| Tam giác cân (phá xuống) | Bán | 7 / -4.49 | 5 / -10.56 | 9 / 4.08 |  |
| Nêm hướng xuống | Mua | 7 / -2.87 | 1 / 5.63 | 24 / -5.53 |  |
| Nêm hướng lên | Bán | 23 / -6.13 | 0 / None | 13 / 1.99 |  |
| Hình chữ nhật (bứt phá lên) | Mua | 3 / 4.08 | 1 / 1.8 | 0 / None |  |
| Hình chữ nhật (phá xuống) | Bán | 1 / 13.64 | 2 / -21.21 | 4 / 5.91 |  |
| Cờ chữ nhật tăng | Mua | 14 / 4.32 | 11 / 3.72 | 14 / 4.49 | ✔ |
| Cờ chữ nhật giảm | Bán | 49 / -4.08 | 5 / 0.64 | 26 / -2.65 |  |
| Cờ đuôi nheo tăng | Mua | 0 / None | 1 / -7.29 | 1 / -13.68 |  |
| Cờ đuôi nheo giảm | Bán | 7 / 1.84 | 1 / 10.93 | 2 / -6.64 |  |
| Đáy vòng cung | Mua | 0 / None | 0 / None | 0 / None |  |
| Đỉnh vòng cung | Bán | 0 / None | 0 / None | 0 / None |  |
| Cốc và tay cầm | Mua | 0 / None | 0 / None | 0 / None |  |
| Cốc và tay cầm ngược | Bán | 0 / None | 0 / None | 0 / None |  |

KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, tín hiệu mô hình giá chỉ mang tính minh họa

## 3 tháng (63 phiên)
- validation từ 2023-04-04, test từ 2024-09-26 | cấu hình chọn trên validation: {'k': 5, 'tol': 1.0, 'h': 20} | mức ý nghĩa mỗi phép thử 0.0031
- Mô hình giữ lại (train > 0 và validation > 0): ['bull_flag', 'double_bottom', 'falling_wedge', 'rounding_top']

| Phép thử (TEST) | số lệnh | TB %/lệnh | mốc ngẫu nhiên % | p | kết luận |
|---|---|---|---|---|---|
| Mua, mọi mô hình | 408 | -0.31 | 0.272 | 0.8736 | KHÔNG ĐẠT |
| Bán (tránh), mọi mô hình | 402 | 0.44 | -0.675 | 0.017 | KHÔNG ĐẠT |
| Mua, mô hình đã lọc | 346 | -0.29 | 0.272 | 0.8551 | KHÔNG ĐẠT |
| Bán, mô hình đã lọc | 9 | -0.89 | -0.675 | 0.5552 | KHÔNG ĐẠT |

| Mô hình | hướng | train n / TB% | validation n / TB% | test n / TB% | giữ |
|---|---|---|---|---|---|
| Hai đáy (W) | Mua | 911 / 1.67 | 516 / 1.01 | 582 / 0.71 | ✔ |
| Hai đỉnh (M) | Bán | 577 / -0.25 | 257 / -3.54 | 459 / -0.22 |  |
| Vai-đầu-vai ngược | Mua | 57 / 2.53 | 30 / -1.19 | 34 / -3.26 |  |
| Vai-đầu-vai | Bán | 36 / 4.0 | 37 / -5.9 | 60 / 1.08 |  |
| Tam giác tăng (hướng lên) | Mua | 45 / 4.23 | 12 / -1.91 | 20 / -2.79 |  |
| Tam giác giảm (hướng xuống) | Bán | 32 / 3.68 | 14 / -7.32 | 52 / 1.18 |  |
| Tam giác cân (bứt phá lên) | Mua | 188 / -2.16 | 66 / 0.1 | 118 / -0.29 |  |
| Tam giác cân (phá xuống) | Bán | 139 / -0.03 | 95 / -4.12 | 115 / 1.33 |  |
| Nêm hướng xuống | Mua | 183 / 1.36 | 70 / 2.7 | 200 / -1.55 | ✔ |
| Nêm hướng lên | Bán | 302 / -2.95 | 140 / -4.11 | 160 / 0.9 |  |
| Hình chữ nhật (bứt phá lên) | Mua | 16 / 0.19 | 2 / 1.29 | 3 / 0.67 |  |
| Hình chữ nhật (phá xuống) | Bán | 2 / 6.91 | 4 / -9.39 | 11 / 1.99 |  |
| Cờ chữ nhật tăng | Mua | 36 / 3.13 | 13 / 3.13 | 22 / 2.03 | ✔ |
| Cờ chữ nhật giảm | Bán | 76 / -1.3 | 9 / -0.07 | 39 / -1.38 |  |
| Cờ đuôi nheo tăng | Mua | 1 / -9.3 | 1 / -7.29 | 1 / -13.68 |  |
| Cờ đuôi nheo giảm | Bán | 8 / 4.35 | 1 / 10.93 | 2 / -6.64 |  |
| Đáy vòng cung | Mua | 39 / 1.4 | 2 / -10.07 | 2 / -13.97 |  |
| Đỉnh vòng cung | Bán | 63 / 5.26 | 8 / 0.43 | 10 / -0.48 | ✔ |
| Cốc và tay cầm | Mua | 4 / 8.37 | 0 / None | 1 / -2.55 |  |
| Cốc và tay cầm ngược | Bán | 4 / 19.52 | 2 / 7.39 | 4 / -4.22 |  |

KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, tín hiệu mô hình giá chỉ mang tính minh họa

## 6 tháng (126 phiên)
- validation từ 2023-04-04, test từ 2024-09-26 | cấu hình chọn trên validation: {'k': 3, 'tol': 0.5, 'h': 20} | mức ý nghĩa mỗi phép thử 0.0031
- Mô hình giữ lại (train > 0 và validation > 0): ['bull_flag', 'double_bottom', 'inverse_head_shoulders']

| Phép thử (TEST) | số lệnh | TB %/lệnh | mốc ngẫu nhiên % | p | kết luận |
|---|---|---|---|---|---|
| Mua, mọi mô hình | 113 | -0.07 | 0.272 | 0.6187 | KHÔNG ĐẠT |
| Bán (tránh), mọi mô hình | 130 | 0.04 | -0.675 | 0.2439 | KHÔNG ĐẠT |
| Mua, mô hình đã lọc | 89 | 0.69 | 0.272 | 0.3463 | KHÔNG ĐẠT |
| Bán, mô hình đã lọc | 0 | None | -0.675 | None | KHÔNG ĐẠT |

| Mô hình | hướng | train n / TB% | validation n / TB% | test n / TB% | giữ |
|---|---|---|---|---|---|
| Hai đáy (W) | Mua | 186 / 1.43 | 87 / 1.34 | 94 / 1.61 | ✔ |
| Hai đỉnh (M) | Bán | 104 / -0.83 | 39 / -3.64 | 104 / 0.41 |  |
| Vai-đầu-vai ngược | Mua | 16 / 5.47 | 4 / 2.98 | 12 / -1.55 | ✔ |
| Vai-đầu-vai | Bán | 16 / -3.55 | 3 / 2.45 | 4 / 1.16 |  |
| Tam giác tăng (hướng lên) | Mua | 5 / 1.58 | 1 / -2.77 | 2 / -3.51 |  |
| Tam giác giảm (hướng xuống) | Bán | 3 / 4.21 | 1 / -5.53 | 0 / None |  |
| Tam giác cân (bứt phá lên) | Mua | 40 / -0.16 | 5 / 2.59 | 17 / -3.61 |  |
| Tam giác cân (phá xuống) | Bán | 32 / 1.25 | 14 / -4.57 | 15 / 1.14 |  |
| Nêm hướng xuống | Mua | 16 / -0.91 | 8 / 3.89 | 14 / 2.38 |  |
| Nêm hướng lên | Bán | 45 / -1.83 | 18 / -3.21 | 28 / -8.84 |  |
| Hình chữ nhật (bứt phá lên) | Mua | 2 / 20.83 | 0 / None | 0 / None |  |
| Hình chữ nhật (phá xuống) | Bán | 0 / None | 0 / None | 0 / None |  |
| Cờ chữ nhật tăng | Mua | 30 / 0.71 | 6 / 4.58 | 22 / 3.42 | ✔ |
| Cờ chữ nhật giảm | Bán | 90 / -6.12 | 6 / 2.46 | 43 / 3.67 |  |
| Cờ đuôi nheo tăng | Mua | 3 / 9.22 | 1 / 5.75 | 0 / None |  |
| Cờ đuôi nheo giảm | Bán | 3 / 1.89 | 0 / None | 1 / -3.15 |  |
| Đáy vòng cung | Mua | 22 / 1.85 | 2 / 6.36 | 3 / -5.63 |  |
| Đỉnh vòng cung | Bán | 24 / 10.66 | 4 / -1.2 | 7 / -0.13 |  |
| Cốc và tay cầm | Mua | 2 / -16.77 | 2 / 8.43 | 0 / None |  |
| Cốc và tay cầm ngược | Bán | 3 / -19.12 | 1 / 8.06 | 1 / 1.71 |  |

KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, tín hiệu mô hình giá chỉ mang tính minh họa

## 12 tháng (252 phiên)
- validation từ 2023-04-04, test từ 2024-09-26 | cấu hình chọn trên validation: {'k': 5, 'tol': 1.0, 'h': 10} | mức ý nghĩa mỗi phép thử 0.0031
- Mô hình giữ lại (train > 0 và validation > 0): ['double_bottom', 'falling_wedge', 'head_shoulders', 'symmetrical_triangle_up']

| Phép thử (TEST) | số lệnh | TB %/lệnh | mốc ngẫu nhiên % | p | kết luận |
|---|---|---|---|---|---|
| Mua, mọi mô hình | 60 | 0.05 | -0.1 | 0.4413 | KHÔNG ĐẠT |
| Bán (tránh), mọi mô hình | 65 | 1.1 | -0.3 | 0.0555 | KHÔNG ĐẠT |
| Mua, mô hình đã lọc | 46 | -0.47 | -0.1 | 0.6422 | KHÔNG ĐẠT |
| Bán, mô hình đã lọc | 0 | None | -0.3 | None | KHÔNG ĐẠT |

| Mô hình | hướng | train n / TB% | validation n / TB% | test n / TB% | giữ |
|---|---|---|---|---|---|
| Hai đáy (W) | Mua | 172 / 1.18 | 90 / 1.09 | 73 / -0.48 | ✔ |
| Hai đỉnh (M) | Bán | 62 / 4.19 | 47 / -0.95 | 51 / 0.9 |  |
| Vai-đầu-vai ngược | Mua | 10 / 0.11 | 11 / -3.33 | 1 / -6.09 |  |
| Vai-đầu-vai | Bán | 6 / 3.15 | 6 / 4.41 | 0 / None | ✔ |
| Tam giác tăng (hướng lên) | Mua | 1 / -0.98 | 0 / None | 0 / None |  |
| Tam giác giảm (hướng xuống) | Bán | 0 / None | 0 / None | 0 / None |  |
| Tam giác cân (bứt phá lên) | Mua | 8 / 4.9 | 3 / 1.74 | 6 / -5.51 | ✔ |
| Tam giác cân (phá xuống) | Bán | 5 / -1.8 | 1 / -0.37 | 6 / 8.35 |  |
| Nêm hướng xuống | Mua | 5 / 6.68 | 4 / 2.03 | 3 / -0.23 | ✔ |
| Nêm hướng lên | Bán | 10 / -5.58 | 4 / 7.09 | 3 / 8.93 |  |
| Hình chữ nhật (bứt phá lên) | Mua | 0 / None | 0 / None | 0 / None |  |
| Hình chữ nhật (phá xuống) | Bán | 0 / None | 0 / None | 0 / None |  |
| Cờ chữ nhật tăng | Mua | 19 / -3.24 | 8 / -0.67 | 20 / 4.09 |  |
| Cờ chữ nhật giảm | Bán | 119 / 0.28 | 7 / -8.56 | 43 / 6.38 |  |
| Cờ đuôi nheo tăng | Mua | 1 / 3.72 | 0 / None | 0 / None |  |
| Cờ đuôi nheo giảm | Bán | 0 / None | 0 / None | 0 / None |  |
| Đáy vòng cung | Mua | 5 / -3.22 | 3 / 13.45 | 2 / 3.52 |  |
| Đỉnh vòng cung | Bán | 12 / -3.94 | 5 / -7.6 | 7 / 1.52 |  |
| Cốc và tay cầm | Mua | 1 / -7.64 | 0 / None | 0 / None |  |
| Cốc và tay cầm ngược | Bán | 0 / None | 0 / None | 4 / -2.6 |  |

KHÔNG thành phần nào vượt benchmark ngẫu nhiên → DỪNG, tín hiệu mô hình giá chỉ mang tính minh họa
