# Phân tích cổ phiếu HOSE

Ứng dụng web (FastAPI + HTML/JS thuần) phân tích cổ phiếu sàn HOSE bằng dữ liệu thật từ API công khai của VCI và TCBS:
chỉ báo (RSI, SMA, EMA, MACD, Bollinger, Volume), 14 mô hình nến và kiến nghị Mua / Bán / Chờ.
Giá tính theo **nghìn đồng** (60.5 = 60.500đ). **Chỉ mang tính tham khảo, không phải lời khuyên đầu tư.**

## Chạy trong VS Code (từng bước)
1. Cài **Python 3.10+** (https://www.python.org/downloads/), tick "Add to PATH" trên Windows.
2. VS Code: *File → Open Folder…* chọn thư mục `vn-stock-analyzer`.
3. Mở Terminal (Ctrl+`) và tạo môi trường ảo: `python -m venv .venv`
4. Kích hoạt:
   - Windows PowerShell: `.venv\Scripts\Activate.ps1` (nếu bị chặn: `Set-ExecutionPolicy -Scope Process Bypass`)
   - macOS/Linux: `source .venv/bin/activate`
5. Chọn interpreter: Ctrl+Shift+P → *Python: Select Interpreter* → chọn `.venv`.
6. Cài thư viện: `pip install -r requirements.txt`
7. Kiểm tra nguồn dữ liệu: `python scripts/demo_data.py`
8. Chạy server: `uvicorn app.main:app --reload --port 8000` hoặc nhấn **F5** (cấu hình trong `.vscode/launch.json`).
9. Mở http://localhost:8000 (cần Internet để tải biểu đồ từ CDN và dữ liệu từ VCI/TCBS).

Test: `pip install -r requirements-dev.txt` rồi `pytest -v`.

## API
- `GET /api/health` → `{"status":"ok"}`
- `GET /api/stock/{symbol}?days=700` → chỉ báo, mô hình nến, kiến nghị và nến (NaN → null). Mã không có dữ liệu → HTTP 404 kèm `detail` tiếng Việt.
- `GET /api/backtest/{symbol}?days=1800` → so sánh các ngưỡng điểm (±1, 1,5, 2, 2,5, 3) trên lịch sử + các tình huống tương tự phiên hiện tại.
- `GET /api/backtest-multi?symbols=VCB,FPT,HPG` → gộp backtest nhiều mã (tối đa 10, chạy lâu hơn) để có mẫu lớn hơn.

## Backtest hoạt động thế nào
- Điểm Mua/Bán tại **mọi phiên quá khứ** được tính bằng đúng quy tắc của thẻ kiến nghị (test tự động kiểm tra khớp với `recommend()` chạy trên dữ liệu cắt đến từng phiên, nên không nhìn trước tương lai).
- Với mỗi ngưỡng: thống kê giá thay đổi sau 5/10/20 phiên kể từ lúc có tín hiệu (so với trung bình mọi phiên), và một chiến lược chỉ mua: mua khi điểm ≥ ngưỡng, bán khi điểm ≤ −ngưỡng, khớp ở giá mở cửa phiên sau, đã tính phí mua 0,15% và bán 0,25% (gồm thuế).
- Kết quả tách **nửa đầu / nửa sau** lịch sử để nhận ra ngưỡng chỉ "đẹp" do trùng hợp.
- **Tình huống tương tự**: so bức tranh kỹ thuật hiện tại (RSI, vị trí so với SMA20/50/200, MACD histogram, vị trí trong dải Bollinger, volume, lợi suất 5 và 20 phiên) với từng phiên quá khứ, lấy 8 phiên giống nhất (cách nhau ≥ 10 phiên) và xem 20 phiên sau đó giá đi thế nào. Có thể vẽ trung vị và khoảng 25–75% lên biểu đồ giá.
- Giới hạn: mẫu nhỏ, tín hiệu liên tiếp trùng nhau, phí/thuế là ước lượng, quá khứ không đảm bảo tương lai. Chỉ mang tính tham khảo.

## Kết quả mẫu
Điền output THẬT bằng lệnh: `pip install httpx` rồi `python scripts/capture_samples.py` (cần Internet).
<!-- SAMPLE:START -->
_Chưa có output thật: README này được tạo trong môi trường không có Internet nên chưa gọi được nguồn dữ liệu thật._
<!-- SAMPLE:END -->

## Triển khai lên Render
Repo phải có `requirements.txt`, `render.yaml`, `.python-version`, thư mục `app/` và `frontend/` **ở thư mục gốc** (không bọc trong thư mục con).

**Cách 1 – Blueprint (khuyên dùng):** đẩy code lên GitHub → Render Dashboard → *New → Blueprint* → chọn repo. Render đọc `render.yaml`.

**Cách 2 – Tạo thủ công:** *New → Web Service* → chọn repo, rồi điền:
- Runtime: `Python 3`; Root Directory: để trống
- Build Command: `pip install --upgrade pip && pip install -r requirements.txt`
- Start Command: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Environment: `PYTHON_VERSION` = `3.11.9`
- Health Check Path: `/api/health`

Sau khi deploy, mở `https://<tên-service>.onrender.com/api/health` (phải ra `{"status":"ok"}`) rồi mở trang chủ.

**Lưu ý**
- Gói Free ngủ sau ~15 phút không dùng; lần đầu mở lại mất ~30–60 giây. Kết quả mỗi mã được cache 10 phút trong RAM.
- Ứng dụng gọi API công khai không chính thức của VCI và TCBS. Một số nguồn có thể chặn hoặc giới hạn IP của máy chủ cloud; khi đó API trả 404 kèm thông báo tiếng Việt và chi tiết lỗi từng nguồn. Hãy xem *Logs* trên Render.
- Lỗi `No module named uvicorn` lúc chạy thường do: Build Command trống/khác `pip install -r requirements.txt`, `requirements.txt` không nằm ở thư mục gốc (hoặc Root Directory sai), hoặc đổi Python version mà chưa *Clear build cache & deploy*. Lỗi `No module named backend` do Start Command còn là `backend.main` – phải là `app.main`.


## Kiểm định phương pháp (theo nhận xét của giảng viên)
Chạy trên máy có Internet: `python scripts/run_research.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI --h 10` → ghi `reports/research.md` và `reports/research.json`.
Hoặc gọi API (nặng, có thể mất vài chục giây): `GET /api/research?symbols=VCB,FPT,HPG&h=10`.

| Nhận xét | Đã làm ở đâu |
|---|---|
| Mua giữ trong bao lâu | `fixed_hold()`: mua ở tín hiệu Mua, giữ cố định 3/5/10/20/30 phiên, khớp giá mở cửa, có phí và thuế |
| Test data, set price, giả định return theo tín hiệu | `app/synthetic.py`: dữ liệu ngẫu nhiên, momentum, mean-revert, và `planted` (lợi suất đặt theo tín hiệu EMA); `from_closes()` để tự đặt giá |
| Chỉnh weight, tối ưu loss | `app/config.py` (trọng số) + `ridge_fit()` (cực tiểu hóa MSE có phạt ridge) |
| Train/validation 1–3 tháng rồi test giai đoạn kế tiếp | `walk_forward()`: cửa sổ 1/2/3 tháng, nhãn train kết thúc trước khi test bắt đầu, lăn tiếp |
| Benchmark ngẫu nhiên, không vượt thì dừng | `random_benchmark()` (rút ngày ngẫu nhiên) và dịch lệch thời gian chuỗi điểm; mọi bảng đều có "verdict" và phần "Kết luận chung" |
| Chỉ giữ mô hình nến quan trọng | `pattern_importance()`: edge, t-stat, ổn định hai nửa lịch sử, đề xuất `PATTERN_WHITELIST` |
| Chọn số nến hợp lý | nhóm theo độ dài mô hình (1/2/3 nến) và `trend_lookback_search()` dò độ dài xu hướng trước mô hình (chọn bằng nửa đầu, báo cáo nửa sau) |

Chỉ dán trọng số / danh sách mô hình đề xuất vào `app/config.py` khi báo cáo cho thấy phương pháp **vượt benchmark ngẫu nhiên**.

## Thiết kế học máy: đâu là train / validation / test, target, features, loss
Dự án có **hai lớp** với mức độ "học" khác nhau:

| Lớp | Có học từ dữ liệu không? | Nằm ở đâu |
|---|---|---|
| Điểm Mua/Bán chỉnh tay (RSI, EMA, MACD, Bollinger, SMA, mô hình nến) | Không, là luật cố định; chỉ có trọng số và ngưỡng ±2 đặt tay | `app/recommendation.py`, `app/config.py` |
| Mô hình xác suất (hồi quy logistic) | Có, huấn luyện theo quy trình train → validation → test | `app/model.py`, `scripts/train_model.py` |

Kiểm định điểm chỉnh tay (có train/test nhưng chưa có validation riêng) nằm ở `app/research.py` (`walk_forward`); backtest ngưỡng ở `app/backtest.py`.

| Thành phần | Mô hình xác suất (`app/model.py`) |
|---|---|
| **Target** | `cls`: y = 1 nếu lệnh mua ở giá mở cửa t+1, bán ở giá mở cửa t+1+h **lãi sau phí và thuế**. `reg`: lợi suất gộp chia cho (biến động 20 phiên × √h) |
| **Features** (`features()`) | 11 feature liên tục, chuẩn hóa theo biến động, chỉ dùng dữ liệu đến phiên t: `rsi, bb_pos, ema_gap, macd_h, d_sma20, d_sma50, d_sma200, ret5, ret20, vol_ratio, pattern` |
| **Data splitting** (`make_folds`, `_rows`) | Cửa sổ lăn theo thời gian `[train 12 tháng │ validation 3 tháng │ test 3 tháng]`; nhãn của train và validation phải kết thúc trước khi khối kế tiếp bắt đầu (purge); có thể đổi sang cửa sổ 1–3 tháng bằng tham số |
| **Train** | Hồi quy logistic trên khối train, gộp tất cả mã; chuẩn hóa feature bằng trung bình/độ lệch của train |
| **Validation** | Chọn siêu tham số λ (L2) và ngưỡng ra quyết định (lãi ròng trung bình, cần ≥ 15 lệnh) |
| **Test** | Khối ngay sau validation, dùng đúng một lần để báo cáo AUC, log-loss, hiệu chuẩn, lệnh |
| **Model choice** | Hồi quy logistic có L2 (cls) và ridge (reg): tuyến tính, ít tham số, dễ giải thích; phù hợp dữ liệu ít và nhiễu |
| **Loss** | cls: log-loss + λ‖w‖²; reg: MSE + λ‖w‖² |
| **Benchmark** | Dịch vòng chuỗi dự đoán lệch thời gian (p-value của AUC/IC), so với dự đoán bằng tỷ lệ nền, so lệnh với rút ngày ngẫu nhiên; Bonferroni khi thử nhiều h. Không vượt thì DỪNG |

Quy trình dùng: `python scripts/train_model.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI` (≥ 8 mã) → ghi `app/model_params.json` → commit lên GitHub. Ứng dụng **chỉ hiển thị xác suất khi `passes = true`**.

Cải tiến thực tế thị trường: T+2 (không bán trước 3 phiên), phí mua 0,15% và bán 0,25% (gồm thuế), khớp lệnh ở giá mở cửa phiên sau, bỏ các mẫu có phiên biến động > 7,5% (nghi giá chưa điều chỉnh chia tách/cổ tức; hiển thị cảnh báo trên trang).

Giới hạn còn lại: chỉ dùng các mã đang niêm yết (thiên lệch sống sót), nguồn dữ liệu không chính thức và chưa kiểm chứng việc điều chỉnh giá, chưa mô hình hóa thanh khoản/trượt giá, các mẫu liền kề trùng cửa sổ nên p-value có thể lạc quan.

## Đường xu hướng 3 tháng, 3 kịch bản, vùng mua/bán (`app/trend.py`)
- **Chỉ 3 tháng gần nhất:** trang chỉ hiển thị 63 phiên cuối (chỉ báo vẫn tính trên toàn bộ lịch sử để đủ dữ liệu khởi động).
- **Đường quan trọng:** tối đa 1 hỗ trợ + 1 kháng cự; mỗi đường ≥ 3 điểm chạm, chưa bị phá, gần giá (≤ 12%).
- **Kịch bản:** giảm (mục tiêu = hỗ trợ − độ rộng kênh), đi ngang (giữ giá hiện tại), tăng (kháng cự + độ rộng kênh). Vùng mua = 25% dưới của kênh, vùng bán = 25% trên, cắt lỗ dưới hỗ trợ một biên dung sai.
- **Không rò rỉ dữ liệu:** đỉnh/đáy cần k nến sau nó để được xác nhận; độ biến động và xu hướng chỉ dùng dữ liệu đến phiên t (test cắt dữ liệu kiểm chứng điều này).
- **Train / validation / test** (`run_trend`): cửa sổ lăn [12 tháng train │ 3 tháng validation │ 3 tháng test], nhãn được purge. Bảng xác suất kịch bản theo "trạng thái" (vị trí trong kênh × xu hướng) fit trên train; (k, tol, m) chọn trên validation; test dùng một lần.
- **Cổng kiểm định (Bonferroni, 3 phép thử):** (1) xác suất kịch bản phải tốt hơn dự đoán nền VÀ tốt hơn bảng chỉ-có-xu-hướng ≥ 0,5% VÀ vượt benchmark dịch vòng; (2) vùng mua và (3) vùng bán phải vượt rút ngày ngẫu nhiên. Thành phần nào không vượt thì trang ghi "chưa vượt kiểm định, chỉ minh họa" và không hiển thị xác suất.
- Chạy: `python scripts/train_trend.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI` (≥ 8 mã) → `app/trend_params.json` + `reports/trend.md`; commit file json lên GitHub.
- Ngày tương lai của kịch bản tính theo ngày thường, chưa trừ ngày lễ.

## Mô hình giá cổ điển + backtest (`app/chartpatterns.py`, `app/pattern_bt.py`)
**Nhận diện (10 họ x 2 chiều = 20 mô hình):** hai đáy / hai đỉnh, vai-đầu-vai ngược / vai-đầu-vai, tam giác tăng (hướng lên) / tam giác giảm (hướng xuống), tam giác cân (bứt phá lên hoặc phá xuống),
nêm hướng xuống / nêm hướng lên, hình chữ nhật, cờ chữ nhật tăng / giảm, cờ đuôi nheo tăng / giảm, đáy vòng cung / đỉnh vòng cung, cốc và tay cầm / ngược. (Các tên "tam giác hướng lên / đi lên" và "hướng xuống / đi xuống" là cùng một mô hình nên gộp chung.)

**Tín hiệu:** *Mua* / *Bán* chỉ khi giá đóng cửa vượt đường kích hoạt (cổ, đường biên) LẦN ĐẦU TIÊN; *Giữ* = mô hình đang hình thành, chờ xác nhận. Kèm kích hoạt, mục tiêu (đo theo chiều cao mô hình) và cắt lỗ; mục tiêu/cắt lỗ chỉ là mức tham khảo, chưa kiểm định riêng.

**Không rò rỉ dữ liệu:** đỉnh/đáy cần k nến sau nó mới được dùng; tín hiệu ở phiên t chỉ dùng nến <= t (test: bỏ dữ liệu sau t thì tín hiệu không đổi); vào lệnh ở giá mở cửa phiên t+1.

**Backtest train / validation / test** (`run_patterns`): chia theo ngày chung của mọi mã 50% / 20% / 30%; mẫu train và validation chỉ nhận nếu nhãn kết thúc trước khối kế tiếp (purge).
Train: giữ mô hình có lợi suất TB > 0 (>= 5 mẫu). Validation: chỉ giữ mô hình vẫn > 0 (>= 3 mẫu) và chọn (k, dung sai, thời gian giữ 5/10/20 phiên). Test: dùng đúng một lần.
Kiểm định bằng cách so với rút ngày ngẫu nhiên trong khối test (cùng số lệnh, không chồng lệnh), 4 phép thử (Mua / Bán x toàn bộ / đã lọc) với Bonferroni; cần >= 30 lệnh. Phía Bán đo "nên tránh/bán" = -lợi suất của việc giữ tiếp (không bán khống).

Chạy: `python scripts/train_chartpatterns.py --symbols VCB,FPT,HPG,VNM,VIC,MWG,TCB,SSI` (>= 8 mã, >= 6 năm) -> `app/chartpat_params.json` + `reports/chartpatterns.md`; commit file json lên GitHub.
Trang chỉ gắn nhãn "đã vượt kiểm định" cho phía (Mua/Bán) nào thật sự vượt benchmark ngẫu nhiên; còn lại ghi "chưa vượt kiểm định, chỉ minh họa".

**Độ nhạy nhận diện trên hình dạng giả có nhiễu:** khoảng 80% (cờ đuôi nheo và tam giác tăng thấp hơn). Mô hình giá trong đời thực mơ hồ hơn hình mẫu, nên đây là cận trên.
