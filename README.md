# AI-Powered Code Review Platform

Dịch vụ review pull request Python, JavaScript/TypeScript và Go bằng FastAPI, RQ, PostgreSQL, tree-sitter, scanner tĩnh và LLM. [Sơ đồ](docs/architecture.md) · [Giới hạn và quyết định](docs/DECISIONS.md) · [Trạng thái](task.md)

## Chạy với Docker

Cần Docker Engine chạy Linux containers và Docker Compose v2.24 trở lên. Từ thư mục gốc, tạo cấu hình bằng PowerShell nếu chưa có.

```powershell
Copy-Item .env.example .env
```

Đặt DASHBOARD_TOKEN và POSTGRES_PASSWORD bằng chuỗi ngẫu nhiên riêng, dùng ký tự chữ và số để mật khẩu hợp lệ trong URL. Đặt trước lần khởi tạo volume DB. Khai báo các biến GitHub bên dưới rồi chạy

```sh
docker compose up
```

Mở http://127.0.0.1:8000 và nhập DASHBOARD_TOKEN. GET /health kiểm tra API. Thiếu token thì API lịch sử trả 401. Thiếu WEBHOOK_SECRET thì webhook trả 503. Hai container migrate và scanner kết thúc với mã 0 khi khởi tạo thành công. Worker tạo một container scanner riêng cho mỗi lần phân tích. Dùng `docker compose up --build` sau khi thay mã và `docker compose logs worker` để theo dõi.

**Triển khai** chỉ chuyển tiếp HTTPS công khai đến POST /webhook, giới hạn body 2 MB. Giữ dashboard, Redis và PostgreSQL trong mạng riêng. Worker có quyền điều khiển Docker qua socket, nên triển khai trên máy chuyên biệt. Không cấp socket cho container scanner. Sao lưu volume PostgreSQL và quản lý bí mật ngoài Git. Dữ liệu review có thể chứa đoạn mã trong suggestion.

## Kết nối GitHub App

1. Trong Settings → Developer settings → GitHub Apps, tạo app mới, khai báo Homepage URL và Webhook URL dạng `https://review.example.org/webhook`. Bật webhook, đặt secret ngẫu nhiên trùng WEBHOOK_SECRET.
2. Cấp Contents read, Pull requests read/write, Issues read. Chọn sự kiện Pull request và Issue comment. Cài app trên repository thử nghiệm.
3. Ghi App ID vào APP_ID. Tạo private key, đặt PRIVATE_KEY trong .env dạng một dòng trong nháy đơn, thay từng xuống dòng PEM bằng ký tự `\n`. Không commit file .pem hoặc .env.
4. Muốn dùng LLM, đặt LLM_KEY, LLM_MODEL và LLM_URL đến endpoint HTTPS tương thích Chat Completions có JSON mode và usage. Giá INPUT_USD_PER_MILLION và OUTPUT_USD_PER_MILLION dùng để ước lượng USD. Mặc định giá 0. Khi bật LLM, mã nguồn và test sẽ được gửi tới nhà cung cấp. Chỉ bật với kho và nhà cung cấp đã được phép. Không có key sẽ chạy static và ghi rõ giới hạn trong summary.
5. Chạy lại Compose sau khi thay .env. Mở PR thêm `import os` chưa sử dụng trong file Python mới. Kiểm tra delivery trả 202, review trỏ đúng dòng, dashboard có lịch sử. Gửi lại delivery để kiểm tra tránh trùng, rồi push commit mới để kiểm tra nhãn Superseded. Đo thời gian từ delivery tới lúc nhận review.

## Quy tắc và lệnh

Sao chép [.codereview.yml.example](.codereview.yml.example) thành `.codereview.yml` ở gốc nhánh đích. ignore là danh sách glob, disabled nhận tên tool, agent (security, logic, refactor) hoặc mã rule. min_severity từ info tới critical, min_confidence từ 0 đến 1, max_comments từ 1 đến 30. Cấu hình sai sẽ làm job thất bại.

Chủ kho, thành viên và cộng tác viên có thể viết riêng một lệnh trong comment PR.

- `/review` yêu cầu review lại.
- `/review security` giới hạn kết quả ở bảo mật.
- `/ignore <id>` đánh dấu bỏ qua ID ghi trong inline comment, áp dụng cho PR đó.

API dùng `Authorization: Bearer <DASHBOARD_TOKEN>`. GET /api/reviews trả 200 lượt mới nhất với thời lượng, token, chi phí và tỷ lệ lỗi LLM. GET /api/reviews/{id} trả summary và findings. POST /api/reviews/{id}/{finding_id}/{status} nhận accepted, dismissed, resolved hoặc posted. Dashboard tính tỷ lệ chấp nhận trên các phản hồi đã phân loại.

## Kiểm thử

Cài uv và chạy tại thư mục dự án.

```sh
uv sync --frozen --python 3.12
uv run ruff check app tests tools migrations benchmark.py
uv run mypy --strict app
uv run alembic upgrade head
uv run pytest --cov=app --cov-fail-under=80
uv run python benchmark.py
```

Nếu không cấu hình DATABASE_URL, Alembic dùng SQLite cục bộ. CI có bước build và chạy thử scanner bằng Docker. [Phương pháp benchmark](docs/BENCHMARK.md) · [Runbook](docs/RUNBOOK.md) · [Demo](docs/DEMO.md) · [Kịch bản PR thật](docs/E2E.md)


```mermaid
flowchart LR
  GitHub -->|Webhook HMAC| API[FastAPI]
  API --> Redis
  Redis --> RQ[Worker]
  RQ -->|JWT / installation token| GitHub
  RQ --> Context[Diff và AST]
  Context --> Static[Container scanner không mạng]
  Context --> Agents[Security / Logic / Refactor]
  Agents --> Merge[Lọc và xếp hạng]
  Static --> Merge
  Merge --> Verify[Xác minh high và critical]
  Verify --> Publish[Publisher]
  Publish --> GitHub
  Publish --> PG[(PostgreSQL)]
  UI[Dashboard] --> API
  API <--> PG
```
## FAQ
**Vì sao chỉ có summary?** Kiểm tra summary_only, dòng thêm, ngưỡng, thông báo partial và trạng thái xác minh LLM.
**Bật tính năng mới ở đâu?** Xem .codereview.yml.example và docs/DECISIONS.md. Chỉ bật checks sau khi cấp Checks write. incremental chỉ xét dòng mới giữa hai lần review tự động. adapt_feedback lọc rule style dựa trên phản hồi.
**Kiểm tra tình trạng dịch vụ thế nào?** Dùng /healthz, /readyz và /api/metrics với token quản trị. Xem docs/RUNBOOK.md để thiết lập secret manager và deploy.
![Dashboard với dữ liệu tổng hợp](docs/demo.png)
