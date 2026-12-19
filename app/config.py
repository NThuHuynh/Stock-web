# Trọng số nhân với tín hiệu của từng thành phần (rsi, ema, macd, bb: ±1; sma: ±1; pattern: điểm mô hình nến đã gồm độ tin cậy và độ mới)
WEIGHTS = {"rsi": 1.0, "ema": 1.0, "macd": 1.0, 
           "bb": 1.0, "sma50": 0.5, "sma200": 0.5, 
           "pattern": 1.0}

# None = dùng cả 14 mô hình; hoặc một tập khóa, ví dụ {"bullish_engulfing", "bearish_engulfing"}
PATTERN_WHITELIST = None
