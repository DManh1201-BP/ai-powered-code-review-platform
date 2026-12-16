# Benchmark
python benchmark.py ghi reports/<UTC>.json. So khớp file, dòng, category, rule và severity. Chỉ Ruff và Bandit. Mẫu tổng hợp có các biến thể cùng loại lỗi, không suy rộng ra LLM. Đo riêng FPR trên file sạch và tỷ lệ cảnh báo ngoài nhãn. Ngưỡng toàn cục precision và recall ≥80%, cả hai tỷ lệ báo sai <30%.
B: 50 lỗi, 22 sạch, TP44 FP7 FN6, F1 87,13%. Refactor 0/5. Hash agent chỉ ghi phiên bản nguồn, chưa đo prompt thực.

## Đo model theo yêu cầu (P0-04)
Chỉ chạy trên dữ liệu tổng hợp sau khi phê duyệt nhà cung cấp và ngân sách. Cấu hình LLM_MODEL, LLM_KEY, LLM_URL (HTTPS), INPUT_USD_PER_MILLION và OUTPUT_USD_PER_MILLION qua secret manager. Để trống LLM_SMALL_MODEL. Thiết lập hạn mức cứng tại nhà cung cấp vì tham số max-usd chỉ giữ chỗ ước tính cho từng lần chạy, tính cả retry.

```powershell
$env:GITHUB_SHA = git rev-parse HEAD
uv run python -m tools.live_benchmark --mode llm --max-usd $BudgetUSD
uv run python -m tools.live_benchmark --mode hybrid --max-usd $BudgetUSD
```

Chọn một chế độ mỗi lần. Hybrid cần Docker và image scanner. Dữ liệu gồm 72 mẫu Python và 6 mẫu JS/TS/Go. So khớp file, dòng đầu và category, không phụ thuộc tên rule. Đọc các trường missed và unexpected trong reports/live-*.json, đối chiếu fixture trước khi kết luận. Báo cáo không ghi code hay nội dung model. Khi thiếu ngân sách, lỗi agent hoặc phát hiện chuỗi đánh dấu giả trong finding, dừng và không xuất điểm tổng. Test chuỗi đánh dấu chỉ là một phần của đánh giá bảo mật.
