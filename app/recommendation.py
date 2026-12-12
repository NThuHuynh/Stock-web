"""Kiến nghị Mua / Bán / Chờ bằng hệ thống cộng điểm đơn giản (trọng số lấy từ app/config.py)."""
import pandas as pd

from . import config

DISCLAIMER = ("Kết quả do thuật toán đơn giản tạo ra từ dữ liệu quá khứ, chỉ mang tính tham khảo, "
              "không phải lời khuyên đầu tư.")
_SIGN = {"Mua": 1, "Bán": -1, "Chờ": 0}
_CONF_W = {"cao": 1.5, "trung bình": 1.0, "thấp": 0.5}
_AGE_W = [1.0, 0.7, 0.5]  # phiên cuối, trước đó 1, trước đó 2


def recommend(df: pd.DataFrame, analysis: dict, patterns: list) -> dict:
    W, wl = config.WEIGHTS, config.PATTERN_WHITELIST
    reasons, score = [], 0.0

    def add(source, pts, text):
        nonlocal score
        score += pts
        effect = "Mua" if pts > 0 else "Bán" if pts < 0 else "Chờ"
        reasons.append({"source": source, "effect": effect, "text": text})

    for src, key, wk in (("RSI 14", "rsi", "rsi"), ("EMA 12/26", "ema", "ema"),
                         ("MACD", "macd", "macd"), ("Bollinger", "bollinger", "bb")):
        a = analysis[key]
        add(src, W[wk] * _SIGN[a["signal"]], a["text"])

    last = df.iloc[-1]
    for n in (50, 200):
        v = last.get(f"sma{n}")
        if v is not None and not pd.isna(v):
            up = float(last["close"]) >= float(v)
            add(f"Giá so với SMA{n}", W[f"sma{n}"] * (1 if up else -1),
                f"Giá {'trên' if up else 'dưới'} SMA{n} ({float(v):.2f}).")

    n_rows = len(df)
    for p in patterns:
        age = n_rows - 1 - p["index"]
        if age > 2 or p["type"] == "neutral" or (wl is not None and p["key"] not in wl):
            continue
        pts = _CONF_W[p["confidence"]] * _AGE_W[age] * (1 if p["type"] == "bullish" else -1) * W["pattern"]
        add(f"Mô hình nến ({p['time']})", round(pts, 2),
            f"{p['name_vi']} – độ tin cậy {p['confidence']}, cách {age} phiên.")

    score = round(score, 2)
    action = "Mua" if score >= 2 else "Bán" if score <= -2 else "Chờ"
    a = abs(score)
    strength = "Mạnh" if a >= 3.5 else "Vừa phải" if a >= 2 else "Yếu"
    summary = {"Mua": "Đa số tín hiệu nghiêng về phía tăng giá.",
               "Bán": "Đa số tín hiệu nghiêng về phía giảm giá.",
               "Chờ": "Tín hiệu chưa rõ ràng hoặc trái chiều, nên quan sát thêm."}[action]
    return {"action": action, "score": score, "strength": strength, "summary": summary,
            "reasons": reasons, "disclaimer": DISCLAIMER}
