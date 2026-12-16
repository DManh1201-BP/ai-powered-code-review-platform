# Benchmark
python benchmark.py ghi reports/<UTC>.json. So khớp file, dòng, category, rule và severity. Chỉ Ruff và Bandit. Mẫu tổng hợp có các biến thể cùng loại lỗi, không suy rộng ra LLM. Đo riêng FPR trên file sạch và tỷ lệ cảnh báo ngoài nhãn. Ngưỡng toàn cục precision và recall ≥80%, cả hai tỷ lệ báo sai <30%.
B: 50 lỗi, 22 sạch, TP44 FP7 FN6, F1 87,13%. Refactor 0/5. Hash agent chỉ ghi phiên bản nguồn, chưa đo prompt thực.
