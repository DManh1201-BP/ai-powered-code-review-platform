# Demo 4 phút
1. Phút 1 mở sơ đồ kiến trúc. Giải thích webhook và sandbox. Chạy python -m tools.demo rồi mở .tools/demo.html để xem dữ liệu minh họa tĩnh, chỉ review #42 có minh họa chi tiết. Các nút không lưu phản hồi.
2. Phút 2 cho xem PR mẫu thêm import os thừa tại cart.py dòng 1. Nếu chưa có GitHub App dùng ảnh demo, nêu rõ không phải kết quả PR thật.
3. Phút 3 chọn nhóm lỗi, đọc F401, giải thích cách xóa import và vai trò của phản hồi.
4. Phút 4 chạy python benchmark.py, mở JSON, chỉ ra 5 mẫu refactor bỏ sót và giới hạn kiểm thử.

## Mô tả CV
Xây dựng nền tảng review PR bằng FastAPI, RQ và PostgreSQL, kết hợp phân tích tĩnh trong Docker với agent LLM. Thiết kế CI đo chất lượng trên 72 mẫu Python tổng hợp, đạt F1 tĩnh 87,13%.

## Bài giới thiệu
Tôi bắt đầu với câu hỏi một bot review bỏ sót điều gì. Trên 50 lỗi gài sẵn, Ruff và Bandit phát hiện 44 lỗi nhưng bỏ sót cả 5 mẫu refactor. Tôi tách phép đo theo nhóm, thêm 22 mẫu sạch và đưa ngưỡng chất lượng vào CI. Bước tiếp theo là đối chiếu với phản hồi trên PR thực tế.
