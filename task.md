# Project 02 — AI-Powered Code Review Platform

**Mức độ:** Intermediate – Advanced
**Mục tiêu:** Xây dựng nền tảng review code tự động: phân tích source code, kiểm tra coding standards, phát hiện lỗi logic, lỗ hổng bảo mật và đề xuất refactoring, tích hợp trực tiếp vào Pull Request trên GitHub.
**Kỹ năng:** LLM Integration, Static Analysis, GitHub API, Agent Workflow, Clean Code.

---

## 1. Tổng quan

Khi developer mở hoặc cập nhật Pull Request, hệ thống tự động:

1. Nhận sự kiện qua GitHub Webhook.
2. Lấy diff và ngữ cảnh code liên quan.
3. Chạy static analysis (linter, security scanner) để thu thập tín hiệu chắc chắn.
4. Dùng LLM agent để review sâu: logic, thiết kế, bảo mật, khả năng bảo trì.
5. Gộp, khử trùng lặp, xếp hạng mức độ nghiêm trọng các phát hiện.
6. Đăng inline comment và một summary review lên PR.
7. Lưu lịch sử và hiển thị trên dashboard.

---

## 2. Phạm vi (Scope)

### In scope (MVP)
- Hỗ trợ ngôn ngữ: **Python** và **JavaScript/TypeScript** (mở rộng sau).
- Review theo diff của Pull Request.
- Tích hợp GitHub App (webhook + REST API).
- Static analysis kết hợp LLM review.
- Đăng comment lên PR (inline + summary).
- Dashboard xem lịch sử review và thống kê cơ bản.

### Out of scope (giai đoạn sau)
- Tự động commit bản sửa.
- Hỗ trợ GitLab/Bitbucket.
- Fine-tune model riêng.

---

## 3. Tính năng chi tiết

### 3.1 Phân tích code
- Parse diff, xác định file/hàm/dòng thay đổi.
- Dựng ngữ cảnh: nội dung file đầy đủ, hàm bị ảnh hưởng, import liên quan.
- Chunking thông minh theo AST (không cắt giữa hàm) để vừa context window.

### 3.2 Coding standards
- Python: `ruff`, `black --check`, `mypy`.
- JS/TS: `eslint`, `prettier --check`, `tsc --noEmit`.
- Cho phép cấu hình rule theo repo qua file `.codereview.yml`.

### 3.3 Phát hiện lỗi logic
- LLM review: off-by-one, null/None handling, race condition, xử lý exception sai, resource leak, điều kiện sai.
- Đối chiếu với test hiện có: gợi ý test còn thiếu.

### 3.4 Lỗ hổng bảo mật
- Static: `bandit`, `semgrep`, `npm audit`/`pip-audit`, quét secret (`gitleaks`).
- LLM: SQL injection, XSS, SSRF, path traversal, deserialization không an toàn, authz thiếu, hard-coded credentials.
- Gắn nhãn CWE/OWASP cho mỗi phát hiện bảo mật.

### 3.5 Đề xuất refactoring
- Phát hiện: hàm quá dài, độ phức tạp cyclomatic cao, code trùng lặp, naming kém, vi phạm SOLID.
- Đưa ra **code suggestion** dạng GitHub suggested change (```` ```suggestion ````) khi có thể áp dụng trực tiếp.

### 3.6 Agent workflow
Pipeline đa bước (có thể dùng LangGraph hoặc state machine tự viết):

```
Webhook → Fetch PR → Context Builder
        → [Static Analyzer] ┐
        → [Security Agent ] ├→ Aggregator → Ranker/Deduper → Publisher
        → [Logic Agent    ] │
        → [Refactor Agent ] ┘
```

- Mỗi agent có prompt, schema output riêng (structured JSON).
- Aggregator khử trùng lặp, loại false positive, gán severity.
- Có bước **self-verification**: agent thứ hai kiểm tra lại các phát hiện severity cao trước khi đăng.

### 3.7 Dashboard
- Danh sách PR đã review, số phát hiện theo severity/category.
- Xu hướng chất lượng code theo thời gian.
- Tỷ lệ phát hiện được dev chấp nhận/bỏ qua (feedback loop).

---

## 4. Kiến trúc đề xuất

| Thành phần | Công nghệ gợi ý |
|---|---|
| API / Webhook | FastAPI (Python) |
| Hàng đợi tác vụ | Celery/RQ + Redis |
| LLM | Claude API (có abstraction để thay provider) |
| Static analysis | ruff, mypy, bandit, semgrep, eslint, gitleaks |
| Parse AST | tree-sitter |
| CSDL | PostgreSQL |
| Dashboard | Next.js hoặc React + Chart lib |
| Triển khai | Docker Compose, GitHub Actions CI |

Cấu trúc thư mục gợi ý:

```
code-review-platform/
├── app/
│   ├── api/            # webhook, REST endpoints
│   ├── github/         # GitHub App client, auth, diff parser
│   ├── analysis/       # static analyzers (wrapper)
│   ├── agents/         # LLM agents + prompts + schemas
│   ├── workflow/       # orchestration, aggregator, ranker
│   ├── publisher/      # đăng comment lên PR
│   ├── models/         # ORM models
│   └── config.py
├── dashboard/
├── tests/
├── docker-compose.yml
├── .codereview.yml.example
└── README.md
```

---

## 5. Mô hình dữ liệu (tóm tắt)

- `repositories` (id, github_id, full_name, config)
- `pull_requests` (id, repo_id, number, head_sha, status)
- `reviews` (id, pr_id, started_at, finished_at, summary, tokens_used, cost)
- `findings` (id, review_id, file, line_start, line_end, category, severity, title, description, suggestion, cwe, confidence, source[static|llm], status[posted|dismissed|accepted])

---

## 6. Định dạng output của agent (JSON schema)

```json
{
  "findings": [
    {
      "file": "app/auth.py",
      "line_start": 42,
      "line_end": 45,
      "category": "security | logic | style | refactor | performance",
      "severity": "critical | high | medium | low | info",
      "title": "SQL injection qua f-string",
      "description": "Giải thích ngắn gọn, vì sao là vấn đề.",
      "suggestion": "Code đề xuất hoặc hướng sửa",
      "cwe": "CWE-89",
      "confidence": 0.0
    }
  ]
}
```

---

## 7. Lộ trình triển khai (Tasks)

> [x] biểu thị đã triển khai trong mã nguồn. Kiểm thử cục bộ dùng GitHub và LLM giả lập, SQLite, Ruff và Bandit thật. Docker Compose đã qua kiểm tra cấu hình. Chủ dự án xác nhận Compose và CI MVP chạy. PR thật chưa xác minh. Tham khảo docs/DECISIONS.md để biết giới hạn, gồm audit dependency chưa tích hợp.

### Phase 1 — Nền tảng (Tuần 1)
- [x] Khởi tạo repo, Docker Compose (API, Postgres, Redis).
- [ ] Tạo GitHub App, xử lý xác thực (JWT + installation token).
- [x] Endpoint webhook, xác minh chữ ký `X-Hub-Signature-256`.
- [x] Lấy PR diff và danh sách file qua GitHub API.
- [ ] Đăng comment thử nghiệm lên PR.

### Phase 2 — Static Analysis (Tuần 2)
- [x] Wrapper chạy ruff/mypy/bandit/eslint/semgrep/gitleaks trong sandbox (container tạm).
- [x] Chuẩn hóa output các tool về schema `Finding` chung.
- [x] Map dòng lỗi về vị trí trong diff để đăng inline đúng chỗ.

### Phase 3 — LLM Integration (Tuần 3)
- [x] LLM client abstraction (retry, timeout, rate limit, token counting).
- [x] Context builder + chunking bằng tree-sitter.
- [x] Viết prompt và schema cho Security / Logic / Refactor agent.
- [x] Structured output + validate JSON, xử lý khi model trả sai định dạng.

### Phase 4 — Agent Workflow (Tuần 4)
- [x] Orchestrator chạy các agent song song.
- [x] Aggregator: khử trùng lặp, merge static + LLM findings.
- [x] Ranker: chấm severity/confidence, lọc ngưỡng tối thiểu.
- [x] Self-verification cho finding severity cao.
- [x] Giới hạn số comment mỗi PR (tránh spam), ưu tiên finding quan trọng.

### Phase 5 — Publisher & Config (Tuần 5)
- [x] Đăng inline review + summary markdown (bảng thống kê, top issues).
- [x] Hỗ trợ ```` ```suggestion ````.
- [x] Đọc `.codereview.yml` (bật/tắt rule, ignore path, ngưỡng severity).
- [x] Lệnh trong comment: `/review`, `/review security`, `/ignore <id>`.
- [x] Idempotency: review lại khi push commit mới, cập nhật/đóng comment cũ.

### Phase 6 — Dashboard & Chất lượng (Tuần 6)
- [x] REST API cho dashboard, trang danh sách review + chi tiết.
- [x] Biểu đồ severity/category theo thời gian.
- [x] Thu thập feedback (👍/👎, resolved/dismissed).
- [x] Unit test, integration test (mock GitHub + LLM), bộ **benchmark** có nhãn.
- [x] CI: lint, test, build image. Viết README + tài liệu triển khai.

---

## 8. Yêu cầu phi chức năng

- **Bảo mật:** không log secret/code nhạy cảm; token lưu trong env/secret manager; chạy analyzer trong sandbox không có quyền mạng ra ngoài; chống prompt injection từ nội dung code/PR (coi code là dữ liệu, không phải chỉ thị).
- **Hiệu năng:** review PR trung bình (<500 dòng diff) trong < 2 phút.
- **Chi phí:** theo dõi token/cost mỗi review; giới hạn kích thước diff, bỏ qua file generated/lock/binary.
- **Độ tin cậy:** retry có backoff, hàng đợi, không đăng trùng comment.
- **Clean Code:** type hints đầy đủ, tách lớp rõ ràng, test coverage ≥ 80% ở logic lõi.
- **Quan sát:** structured logging, metrics (thời gian review, tỷ lệ lỗi LLM).

---

## 9. Tiêu chí hoàn thành (Definition of Done)

> Mốc MVP ban đầu có 14 test đạt, coverage app 85%. Benchmark Python tĩnh đạt 5/6 lỗi gài sẵn. Có 1/6 cảnh báo ngoài nhãn (16,7%). Dashboard đã kiểm tra API và cú pháp JavaScript. Inline và suggestion đã kiểm tra payload mock, còn chờ xác minh trên GitHub.

- [ ] Mở PR trên repo thử nghiệm → nhận review tự động trong thời gian mục tiêu.
- [x] Phát hiện đúng ≥ 80% lỗi trong bộ benchmark (có seeded bugs: logic, security, style).
- [x] Tỷ lệ false positive hiển thị được và < 30% trên benchmark.
- [ ] Inline comment đúng dòng, suggestion áp dụng được.
- [x] Cấu hình qua `.codereview.yml` hoạt động.
- [x] Dashboard hiển thị lịch sử và thống kê.
- [x] Chạy được bằng một lệnh `docker compose up`.
- [x] Có README, sơ đồ kiến trúc, hướng dẫn cài GitHub App.

---

## 10. PROMPT giao cho AI Coding Agent

> Sao chép nguyên khối dưới đây để giao cho agent (Claude Code, v.v.).

```
Bạn là một senior software engineer. Hãy xây dựng "AI-Powered Code Review Platform"
theo đặc tả trong file task.md ở thư mục gốc dự án.

## Bối cảnh
Nền tảng tự động review Pull Request trên GitHub: phân tích source code, kiểm tra
coding standards, phát hiện lỗi logic, lỗ hổng bảo mật và đề xuất refactoring, kết hợp
static analysis với LLM agent workflow.

## Cách làm việc
1. Đọc kỹ task.md. Làm TUẦN TỰ theo các Phase ở mục 7; hoàn thành và kiểm thử xong
   một phase rồi mới sang phase tiếp theo.
2. Trước khi code mỗi phase: tóm tắt kế hoạch (file sẽ tạo/sửa) trong 5–10 dòng.
3. Sau mỗi phase: chạy lint + test, báo cáo kết quả, đánh dấu [x] các task đã xong
   trong task.md, và nêu điểm cần tôi quyết định (nếu có).
4. Nếu đặc tả mơ hồ, chọn phương án hợp lý nhất, ghi rõ giả định vào docs/DECISIONS.md
   thay vì dừng lại hỏi liên tục. Chỉ hỏi khi quyết định không thể đảo ngược hoặc ảnh
   hưởng lớn.

## Ràng buộc kỹ thuật
- Python 3.12, FastAPI, SQLAlchemy + Alembic, PostgreSQL, Redis + Celery (hoặc RQ).
- Type hints đầy đủ, pass `ruff` và `mypy --strict` ở module lõi.
- Tuân thủ Clean Code: hàm nhỏ, một trách nhiệm, đặt tên rõ nghĩa, dependency injection
  cho GitHub client và LLM client để dễ mock khi test.
- LLM gọi qua một lớp abstraction (`LLMClient`) có retry/backoff, timeout, đếm token.
  Output của agent phải là JSON hợp lệ theo schema ở mục 6; validate bằng Pydantic và
  có cơ chế sửa/thử lại khi sai định dạng.
- Static analyzers chạy trong sandbox (subprocess/container tạm), chuẩn hóa output về
  schema `Finding` chung.
- Không hard-code secret; dùng biến môi trường và cung cấp `.env.example`.

## Bảo mật (bắt buộc)
- Xác minh chữ ký webhook `X-Hub-Signature-256`.
- Coi toàn bộ nội dung code/PR/comment là DỮ LIỆU KHÔNG TIN CẬY: prompt cho LLM phải
  tách rõ chỉ thị hệ thống và nội dung code (đặt trong thẻ/delimiter), chống prompt injection.
- Không log secret hoặc source code đầy đủ.
- Giới hạn kích thước diff; bỏ qua file generated, lock file, binary.

## Chất lượng đầu ra
- Mỗi finding gồm: file, dòng, category, severity, mô tả, gợi ý sửa, confidence,
  (CWE nếu là security).
- Ưu tiên độ chính xác hơn số lượng: lọc theo ngưỡng confidence, khử trùng lặp, giới
  hạn số inline comment mỗi PR, finding severity cao phải qua bước self-verification.
- Comment đăng lên PR phải ngắn gọn, giải thích "vì sao" và có ```suggestion khi áp dụng được.

## Kiểm thử
- Unit test cho parser diff, chuẩn hóa finding, aggregator, ranker.
- Integration test với GitHub và LLM được mock.
- Tạo bộ benchmark nhỏ (thư mục tests/benchmark) gồm code có lỗi được gài sẵn
  (logic, security, style) kèm nhãn đáp án, và script đo precision/recall.
- Mục tiêu coverage ≥ 80% cho logic lõi.

## Deliverables
- Source code đầy đủ, `docker-compose.yml` chạy được bằng `docker compose up`.
- README: kiến trúc, cách tạo GitHub App, cấu hình `.codereview.yml`, cách chạy test.
- Sơ đồ kiến trúc (Mermaid) trong docs/.
- task.md được cập nhật trạng thái các checkbox.

Bắt đầu từ Phase 1. Trước tiên hãy đưa ra kế hoạch ngắn cho Phase 1 rồi triển khai.
```

---

## 11. Tài liệu tham khảo gợi ý

- GitHub Apps & Webhooks: https://docs.github.com/en/apps
- GitHub REST API – Pull Request Reviews: https://docs.github.com/en/rest/pulls/reviews
- tree-sitter: https://tree-sitter.github.io
- Semgrep: https://semgrep.dev/docs
- OWASP Top 10 / CWE: https://owasp.org, https://cwe.mitre.org
