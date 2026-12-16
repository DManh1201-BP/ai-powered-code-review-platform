# A — Kiểm chứng GitHub
Worker local đang thiếu APP_ID, PRIVATE_KEY, WEBHOOK_SECRET và LLM_KEY. Chưa có PR thật.
Dùng kho thử riêng có App đã cài, webhook HTTPS và mã tổng hợp. Mỗi dòng tạo một PR.
1. Python import thừa F401
2. JS biến chưa khai báo
3. TS sai kiểu
4. Python sạch
5. JS sạch từ fork
6. Chỉ đổi lock
7. Chỉ đổi binary
8. Patch trên 100 KB
9. Force-push rồi khôi phục SHA
10. Commit rỗng trên nhánh có PR, sau đó trả cây về base
Ghi URL, SHA, thời gian, review ID, vị trí inline, kết quả Apply suggestion trên nhánh thử, số trùng và issue bug/milestone A. Với ca không có diff ghi lại nếu GitHub từ chối tạo PR.
Chạy python -m tools.evidence owner/repo 1 2 với GH_READ_TOKEN chỉ đọc PR. Kiểm tra thủ công các dòng và suggestion trước khi đánh dấu đạt.
