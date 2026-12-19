# Báo cáo kiểm định

- Mã: ACB, BID, CTG, DGC, DIG, DXG, EIB, EVF, FPT, FRT, GEX, GMD, HAG, HCM, HDB, HPG, HSG, KBC, KDH, LPB, MBB, MSB, MSN, MWG, NAB, NLG, OCB, PDR, PNJ, REE, SBT, SHB, SSB, SSI, STB, TCB, TPB, VCB, VCG, VCI, VHM, VIB, VIC, VIX, VJC, VND, VNM, VPB, VPI, VRE  (lỗi: không)
- Số phiên mỗi mã: [2046, 2051, 2051, 2045, 2051, 2051, 2051, 2043, 2051, 2051, 2051, 2051, 2051, 2051, 2051, 2051, 2051, 2051, 2051, 2041, 2051, 1492, 2051, 2051, 1539, 2051, 1467, 2051, 2051, 2051, 2051, 2048, 1433, 2051, 2051, 2051, 2051, 2051, 2046, 2051, 2051, 2044, 2051, 2044, 2051, 2045, 2051, 2051, 2051, 2051] | chân trời dự đoán h = 10 phiên | ngưỡng T = ±2.0

## Kết luận chung
**Có dấu hiệu vượt benchmark ngẫu nhiên ở: giữ 30 phiên, 1_thang, 2_thang, 3_thang. Vẫn cần kiểm tra thêm bằng dữ liệu ngoài mẫu và nhiều mã hơn.**

## 1. Giữ bao lâu? (mua ở tín hiệu Mua, giữ cố định H phiên, có phí/thuế; so với rút ngẫu nhiên cùng số lệnh)

| H | số lệnh | TB %/lệnh | thắng % | tệ nhất % | TB mọi phiên % | p-value | kết luận |
|---|---|---|---|---|---|---|---|
| 3 | 4107 | -0.06 | 45.6 | -25.6 | -0.183 | 0.02 | KHÔNG vượt benchmark ngẫu nhiên → dừng, không dùng tín hiệu này |
| 5 | 3617 | 0.18 | 47.9 | -35.5 | -0.038 | 0.01 | KHÔNG vượt benchmark ngẫu nhiên → dừng, không dùng tín hiệu này |
| 10 | 2894 | 0.54 | 48.3 | -33.2 | 0.331 | 0.0758 | KHÔNG vượt benchmark ngẫu nhiên → dừng, không dùng tín hiệu này |
| 20 | 2116 | 1.28 | 50.7 | -41.5 | 1.094 | 0.2096 | KHÔNG vượt benchmark ngẫu nhiên → dừng, không dùng tín hiệu này |
| 30 | 1643 | 2.72 | 52.8 | -49.6 | 1.887 | 0.006 | Vượt benchmark ngẫu nhiên |

## 2. Train rồi test giai đoạn kế tiếp (walk-forward)

| Cửa sổ | số vòng | IC mặc định | p | IC ridge | p | MSE ratio | kết luận (mặc định) |
|---|---|---|---|---|---|---|---|
| 1_thang | 87 | 0.0416 | 0.004 | -0.0368 | 1.0 | 1.0149 | Vượt benchmark ngẫu nhiên (IC) |
| 2_thang | 43 | 0.0419 | 0.004 | -0.0472 | 1.0 | 1.0135 | Vượt benchmark ngẫu nhiên (IC) |
| 3_thang | 28 | 0.0409 | 0.004 | -0.051 | 1.0 | 1.0107 | Vượt benchmark ngẫu nhiên (IC) |

Trọng số ridge trung bình (cửa sổ 3 tháng, đã quy đổi cùng thang với trọng số mặc định): {'rsi': -0.12, 'ema': -0.37, 'macd': -0.37, 'bb': 0.1, 'sma50': -0.25, 'sma200': 0.18, 'pattern': 0.06}

## 3. Mô hình nến nào đáng giữ?

| Mô hình | số nến | n | edge % | t | nửa đầu | nửa sau | giữ? |
|---|---|---|---|---|---|---|---|
| Ba chàng lính trắng (Three White Soldiers) | 3 | 90 | 0.795 | 0.81 | 2.439 | -0.923 |  |
| Búa ngược (Inverted Hammer) | 1 | 621 | 0.281 | 0.72 | -0.552 | 1.201 |  |
| Nhấn chìm tăng (Bullish Engulfing) | 2 | 582 | -0.038 | -0.09 | -1.005 | 0.999 |  |
| Harami giảm (Bearish Harami) | 2 | 835 | -0.026 | -0.1 | -0.707 | 0.966 |  |
| Ba con quạ đen (Three Black Crows) | 3 | 314 | -0.235 | -0.59 | 0.218 | -0.497 |  |
| Sao hôm (Evening Star) | 3 | 436 | -0.517 | -1.27 | -1.125 | 0.142 |  |
| Xuyên thấu (Piercing Line) | 2 | 382 | -0.782 | -1.61 | -1.556 | 0.017 |  |
| Mây đen che phủ (Dark Cloud Cover) | 2 | 482 | -0.753 | -1.88 | -1.625 | 0.149 |  |
| Sao băng (Shooting Star) | 1 | 532 | -0.749 | -2.06 | -0.906 | -0.569 |  |
| Sao mai (Morning Star) | 3 | 336 | -0.982 | -2.38 | -1.146 | -0.826 |  |
| Nhấn chìm giảm (Bearish Engulfing) | 2 | 716 | -0.862 | -2.55 | -1.743 | -0.029 |  |
| Harami tăng (Bullish Harami) | 2 | 1054 | -0.676 | -2.63 | -1.554 | 0.105 |  |
| Búa (Hammer) | 1 | 610 | -1.144 | -3.29 | -1.761 | -0.467 |  |

Đề xuất giữ: không mô hình nào đạt tiêu chí

Theo số nến của mô hình: {'1': {'n': 1763, 'edge': -0.523}, '2': {'n': 4051, 'edge': -0.502}, '3': {'n': 1176, 'edge': -0.474}}

_Doji (trung lập) không có hướng nên không đánh giá. Vì thử 14 mô hình cùng lúc, ngưỡng t phải cao (mặc định 3, gần với hiệu chỉnh Bonferroni) để tránh chọn nhầm do may mắn: test trên dữ liệu ngẫu nhiên cho thấy ngưỡng t=2 vẫn chọn nhầm. Ngoài ra mô hình phải ổn định ở cả hai nửa lịch sử và đủ mẫu._

## 4. Độ dài xu hướng trước mô hình (chọn bằng nửa đầu, báo cáo nửa sau)

| số phiên | n train | edge train % | n test | edge test % |
|---|---|---|---|---|
| 3 | 3043 | -0.748 | 1956 | 0.201 |
| 5 | 3775 | -0.856 | 2648 | -0.005 |
| 8 | 4426 | -0.516 | 3146 | -0.128 |
| 10 | 4749 | -0.53 | 3358 | -0.097 |
| 15 | 5206 | -0.435 | 3844 | 0.007 |

Chọn theo train: 15 phiên → edge test 0.007 (mặc định 5 phiên: -0.005).

> Chỉ áp dụng trọng số/mô hình đề xuất vào app/config.py khi phần 1 hoặc 2 VƯỢT benchmark ngẫu nhiên. Nếu không, dừng và xem lại phương pháp.