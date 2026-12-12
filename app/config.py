"""Cấu hình điểm kiến nghị. Giá trị mặc định = quy tắc ban đầu (chưa tinh chỉnh).

Sau khi chạy kiểm định (scripts/run_research.py) và thấy phương pháp VƯỢT benchmark ngẫu nhiên,
bạn có thể dán trọng số / danh sách mô hình nến được đề xuất vào đây.
"""

# Trọng số nhân với tín hiệu của từng thành phần (rsi, ema, macd, bb: ±1; sma: ±1; pattern: điểm mô hình nến đã gồm độ tin cậy và độ mới)
WEIGHTS = {"rsi": 1.0, "ema": 1.0, "macd": 1.0, "bb": 1.0, "sma50": 0.5, "sma200": 0.5, "pattern": 1.0}

# None = dùng cả 14 mô hình; hoặc một tập khóa, ví dụ {"bullish_engulfing", "bearish_engulfing"}
PATTERN_WHITELIST = None
