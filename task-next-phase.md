# Project 02 — Kế hoạch giai đoạn tiếp theo (Post-MVP)

**Điều kiện xuất phát:** `docker compose up` chạy ổn, CI trên GitHub Actions pass, code đã push.
**Mục tiêu giai đoạn này:** biến bản chạy được thành sản phẩm **đáng tin cậy, đo lường được, triển khai được và có thể demo/vận hành thật**.

> Nguyên tắc: "chạy không lỗi" chưa có nghĩa là "review đúng". Ưu tiên **chất lượng review (đo bằng số)** trước khi thêm tính năng mới.

---

> Cập nhật 16/12/2026. Dấu [x] ở mục 2 ghi nhận phần đã triển khai cục bộ. Các tích hợp GitHub, Sentry, LLM dùng mock. CD tắt mặc định, chưa triển khai production. Đã build Docker, kiểm tra Python, Go và pattern Semgrep trong container. Benchmark tĩnh chi tiết trong docs/BENCHMARK.md. Chưa đo chất lượng LLM thật.

## 1. Thứ tự ưu tiên

| Ưu tiên | Hạng mục | Lý do |
|---|---|---|
| P0 | Kiểm chứng end-to-end trên PR thật | Test mock pass chưa chứng minh hoạt động thật |
| P0 | Benchmark & đo chất lượng review | Biết precision/recall, có số liệu để cải thiện |
| P0 | Bảo mật & chống prompt injection | Hệ thống đọc code không tin cậy |
| P1 | Triển khai production (deploy) | Có URL thật, webhook thật |
| P1 | Quan sát & kiểm soát chi phí | Tránh cháy token, dễ debug |
| P1 | Giảm false positive, feedback loop | Dev bỏ dùng nếu bot spam |
| P2 | Mở rộng ngôn ngữ / tính năng | Làm sau khi lõi ổn định |
| P2 | Tài liệu, demo, portfolio | Hoàn thiện sản phẩm |

---

## 2. Danh sách Task

### Giai đoạn A — Kiểm chứng thực tế (Tuần 1)
- [ ] Cài GitHub App lên 1–2 repo thử nghiệm thật (không dùng mock).
- [ ] Mở ít nhất 10 PR đa dạng (nhỏ/lớn, Python/JS, có lỗi gài sẵn, PR sạch) và ghi lại kết quả.
- [ ] Kiểm tra: comment đúng dòng, suggestion áp dụng được, không đăng trùng khi push commit mới.
- [ ] Kiểm tra các trường hợp biên: PR rỗng, PR chỉ đổi file lock/binary, diff cực lớn, force-push, PR từ fork.
- [ ] Ghi lỗi tìm được vào GitHub Issues (label `bug`, gắn milestone).

### Giai đoạn B — Đo chất lượng (Tuần 1–2)
- [x] Mở rộng bộ benchmark: ≥ 50 case có nhãn (logic, security, style, refactor) + ≥ 20 case code sạch để đo false positive.
- [x] Script đo **precision / recall / F1** theo từng category và severity.
- [x] Chạy benchmark trong CI (nightly hoặc khi đổi prompt/model); fail nếu tụt dưới ngưỡng.
- [x] Lưu kết quả mỗi lần chạy để so sánh phiên bản prompt (prompt versioning).
- [x] Mục tiêu: recall ≥ 80%, false positive < 30% (điều chỉnh theo dữ liệu thực).

### Giai đoạn C — Bảo mật & độ tin cậy (Tuần 2)
- [ ] Red-team prompt injection: đưa comment/string trong code kiểu "ignore previous instructions", kiểm tra bot không bị điều khiển.
- [ ] Rà soát: không log secret/code đầy đủ, token lưu ở secret manager, quyền GitHub App tối thiểu (least privilege).
- [x] Rate limit webhook, chống replay, xác minh chữ ký (kiểm tra lại bằng test).
- [x] Sandbox analyzer: không có quyền mạng, giới hạn CPU/RAM/thời gian.
- [x] Chạy quét phụ thuộc và secret trên chính repo này (`pip-audit`, `gitleaks`, Dependabot).
- [x] Idempotency, retry/backoff, dead-letter queue cho job lỗi.

### Giai đoạn D — Triển khai production (Tuần 3)
- [x] Chọn nền tảng deploy (Railway / Fly.io / Render / VPS + Docker / Kubernetes nhỏ).
- [x] Tách cấu hình môi trường: `dev` / `staging` / `prod`.
- [ ] Quản lý secret (GitHub App private key, LLM API key) qua secret manager, không để trong repo.
- [ ] Managed Postgres + Redis, bật backup tự động, migration bằng Alembic trong pipeline.
- [ ] CD: tự động build image, push registry, deploy khi merge vào `main` (có bước approve cho prod).
- [ ] HTTPS, domain, health check `/healthz`, readiness probe.
- [x] Kế hoạch rollback (giữ image phiên bản trước, migration có down).

### Giai đoạn E — Quan sát & chi phí (Tuần 3–4)
- [x] Structured logging (JSON) kèm `review_id`, `pr`, `repo`.
- [x] Metrics: thời gian review, tỉ lệ lỗi LLM, số finding/PR, token & cost/review (Prometheus + Grafana hoặc dịch vụ managed).
- [x] Error tracking (Sentry).
- [x] Cảnh báo (alert): tỉ lệ lỗi cao, hàng đợi tồn đọng, chi phí vượt ngân sách.
- [x] Kiểm soát chi phí: ngân sách token theo repo/ngày, cache kết quả theo `head_sha`, bỏ qua file không cần review, chọn model nhỏ cho bước đơn giản.

### Giai đoạn F — Giảm nhiễu & feedback loop (Tuần 4–5)
- [x] Ghi nhận phản hồi: 👍/👎, resolved/dismissed, `/ignore` → lưu vào `findings.status`.
- [x] Dùng dữ liệu phản hồi để chỉnh ngưỡng confidence, tắt rule hay bị bỏ qua.
- [x] Cho phép cấu hình theo repo nâng cao: severity tối thiểu, path ignore, rule custom (semgrep rules riêng).
- [x] Chế độ "chỉ đăng summary" để dùng thử trước khi bật inline comment.
- [x] Review incremental: chỉ review phần diff mới sau mỗi commit.

### Giai đoạn G — Mở rộng (Tuần 5–6, sau khi lõi ổn định)
- [x] Thêm ngôn ngữ: Go / Java (thêm analyzer + prompt + benchmark tương ứng).
- [x] Tích hợp CI check (GitHub Checks API): trạng thái pass/fail theo severity.
- [x] Tự động đề xuất test còn thiếu / sinh test mẫu.
- [ ] Hỗ trợ monorepo, nhiều tổ chức (multi-tenant) và phân quyền dashboard.
- [ ] Tuỳ chọn: GitLab, `auto-fix` tạo PR sửa lỗi (cần review của người).

### Giai đoạn H — Hoàn thiện & công bố (Tuần 6)
- [x] README đầy đủ: kiến trúc (Mermaid), cài đặt GitHub App, cấu hình, FAQ.
- [x] Ảnh/GIF demo, kịch bản demo 3–5 phút với PR có lỗi gài sẵn.
- [ ] `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, issue/PR templates.
- [ ] Release `v1.0.0` có changelog (Semantic Versioning).
- [x] Viết bài giới thiệu / mô tả dự án cho CV, LinkedIn.

---

## 3. Quản lý dự án

### 3.1 Công cụ
- **GitHub Projects (board Kanban)**: cột `Backlog → Ready → In Progress → In Review → Done`.
- **Milestones**: mỗi giai đoạn A–H là một milestone có ngày hạn.
- **Issues** theo template: `bug`, `feature`, `chore`, `security`, `research`.
- **Labels**: `P0/P1/P2`, `area:agents`, `area:github`, `area:infra`, `area:dashboard`, `good-first-issue`.

### 3.2 Quy trình làm việc (workflow)
- **Branching:** trunk-based hoặc GitHub Flow — nhánh ngắn `feat/…`, `fix/…`, merge vào `main` qua PR.
- **Quy tắc PR:**
  - Nhỏ (< 400 dòng diff), một mục đích, liên kết issue (`Closes #id`).
  - Bắt buộc CI xanh (lint, type check, test, benchmark gate) mới được merge.
  - Có ít nhất 1 review (dùng chính bot của dự án để "dogfooding").
- **Branch protection cho `main`:** cấm push trực tiếp, yêu cầu status check, yêu cầu linear history.
- **Commit:** Conventional Commits (`feat:`, `fix:`, `docs:`…) để sinh changelog tự động.
- **Phát hành:** tag `vX.Y.Z`, GitHub Releases, deploy staging trước prod.

### 3.3 Nhịp làm việc (cadence)
- Sprint 1 tuần: lập kế hoạch đầu tuần (chọn issue từ backlog theo P0→P2), review/retro cuối tuần.
- Daily log ngắn (3 dòng: hôm qua / hôm nay / vướng mắc) trong `docs/devlog.md`.
- Giới hạn WIP: tối đa 2–3 issue `In Progress` cùng lúc.

### 3.4 Chỉ số theo dõi (KPI)
| Nhóm | Chỉ số | Mục tiêu tham khảo |
|---|---|---|
| Chất lượng review | Precision / Recall (benchmark) | ≥ 80% / ≥ 80% |
| Độ ồn | Tỉ lệ finding bị dismiss | < 30% |
| Hiệu năng | Thời gian review PR < 500 dòng | < 2 phút (p95) |
| Chi phí | Cost trung bình / review | Đặt ngân sách, theo dõi hằng tuần |
| Độ tin cậy | Tỉ lệ review thất bại | < 2% |
| Kỹ thuật | Test coverage logic lõi | ≥ 80% |
| Tiến độ | Burndown theo milestone | Đúng hạn ±1 tuần |

### 3.5 Quản lý rủi ro
| Rủi ro | Giảm thiểu |
|---|---|
| False positive nhiều → dev bỏ dùng | Ngưỡng confidence, self-verification, feedback loop, giới hạn số comment |
| Prompt injection từ code | Tách chỉ thị/dữ liệu, sandbox, red-team test |
| Chi phí LLM tăng nhanh | Ngân sách, cache theo `head_sha`, model phân tầng |
| Lệ thuộc 1 nhà cung cấp LLM | Giữ lớp abstraction `LLMClient`, test với model thay thế |
| Lộ secret / code nhạy cảm | Secret manager, least privilege, không log nội dung code |
| Rate limit GitHub/LLM | Queue, backoff, caching |

### 3.6 Tài liệu cần duy trì
- `docs/DECISIONS.md` (ADR: quyết định kiến trúc và lý do).
- `docs/RUNBOOK.md` (xử lý sự cố, rollback, quay vòng secret).
- `docs/BENCHMARK.md` (phương pháp và lịch sử kết quả đo).
- `CHANGELOG.md`.

---

## 4. Definition of Done cho giai đoạn này

- [ ] Hệ thống chạy trên môi trường production với domain + HTTPS, có staging.
- [ ] Đã review ≥ 30 PR thật; có số liệu precision/recall và tỉ lệ dismiss.
- [x] Benchmark chạy trong CI và có ngưỡng chặn regression.
- [x] Dashboard/metrics hiển thị thời gian, lỗi, chi phí; có alert cơ bản.
- [ ] Đã qua red-team prompt injection, quét phụ thuộc/secret sạch.
- [ ] Branch protection + GitHub Projects được dùng nhất quán.
- [ ] Release `v1.0.0`, README + demo hoàn chỉnh.

---

## 5. PROMPT giao cho AI Coding Agent (giai đoạn tiếp theo)

```
Bạn là senior engineer. Dự án "AI-Powered Code Review Platform" đã có MVP chạy được
(docker compose up OK, CI xanh). Hãy đọc task.md và task-next-phase.md ở thư mục gốc,
rồi triển khai GIAI ĐOẠN TIẾP THEO theo thứ tự ưu tiên P0 → P1 → P2.

Cách làm:
1. Bắt đầu bằng việc rà soát repo hiện tại: liệt kê những gì đã làm, còn thiếu gì so với
   task.md, và các rủi ro/nợ kỹ thuật. Trình bày ngắn gọn trước khi code.
2. Làm theo từng Giai đoạn A → H. Mỗi giai đoạn: nêu kế hoạch (file sẽ đổi), triển khai,
   chạy lint/test/benchmark, báo cáo kết quả, tích các checkbox đã xong trong
   task-next-phase.md.
3. Ưu tiên đo lường trước khi tối ưu: mở rộng benchmark và script precision/recall
   trước khi chỉnh prompt hay model.
4. Mỗi thay đổi nhỏ, có test; không phá vỡ hành vi hiện có. Giữ CI xanh.
5. Với việc cần quyết định (chọn nền tảng deploy, ngân sách token...), ghi giả định vào
   docs/DECISIONS.md và chọn phương án hợp lý nhất; chỉ hỏi khi không thể đảo ngược.

Ràng buộc:
- Giữ nguyên stack hiện tại; thêm công cụ mới phải có lý do ghi trong DECISIONS.md.
- Bảo mật bắt buộc: chống prompt injection, least-privilege cho GitHub App, không log
  secret/code đầy đủ, sandbox analyzer.
- Không commit secret; cung cấp .env.example và hướng dẫn secret manager.

Deliverables mỗi giai đoạn: code + test + tài liệu cập nhật + tóm tắt 5–10 dòng
(đã làm gì, số liệu đo được, việc còn lại).

Bắt đầu bằng bước rà soát repo (mục 1).
```
