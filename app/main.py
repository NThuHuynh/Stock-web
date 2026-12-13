"""FastAPI: API /api/* + phục vụ frontend tĩnh tại '/'.

Chạy local:   uvicorn app.main:app --reload --port 8000
Chạy Render:  python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT
"""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from .backtest import get_backtest, get_backtest_multi
from .payload import get_payload
from .research import run_research
from .trend import MONTHS

app = FastAPI(title="Phân tích cổ phiếu HOSE")
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/stock/{symbol}")
def stock(symbol: str, days: int = Query(700, ge=60, le=3000), months: int = Query(3)):
    if months not in MONTHS:
        raise HTTPException(status_code=400, detail=f"months phải thuộc {list(MONTHS)}")
    try:
        return get_payload(symbol, days, months)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/backtest/{symbol}")
def backtest(symbol: str, days: int = Query(1800, ge=500, le=3500)):
    """So sánh các ngưỡng điểm + tìm tình huống tương tự trong quá khứ cho một mã."""
    try:
        return get_backtest(symbol, days)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/backtest-multi")
def backtest_multi(symbols: str = Query(..., description="VD: VCB,FPT,HPG"), days: int = Query(1800, ge=500, le=3500)):
    """Gộp backtest nhiều mã (tối đa 10) để có mẫu lớn hơn, đáng tin hơn một mã."""
    lst = [x.strip() for x in symbols.split(",") if x.strip()][:10]
    if not lst:
        raise HTTPException(status_code=400, detail="Cần ít nhất một mã, ví dụ: VCB,FPT,HPG")
    try:
        return get_backtest_multi(lst, days)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/research")
def research(symbols: str = Query("VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI"), h: int = Query(10, ge=1, le=60),
             days: int = Query(1800, ge=500, le=3500), T: float = Query(2.0, ge=0.5, le=5)):
    """Kiểm định phương pháp (NẶNG: có thể mất vài chục giây). Xem app/research.py để biết phương pháp."""
    lst = [x.strip() for x in symbols.split(",") if x.strip()][:10]
    if not lst:
        raise HTTPException(status_code=400, detail="Cần ít nhất một mã, ví dụ: VCB,FPT,HPG")
    try:
        return run_research(lst, days, h, T)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# Phải mount SAU các route /api
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")

if __name__ == "__main__":  # python -m app.main  (đọc cổng từ biến PORT của Render)
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
