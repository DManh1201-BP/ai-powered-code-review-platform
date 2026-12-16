# Kế hoạch từ Post-MVP đến v1.0.0

Mốc rà soát 16/12/2026. Đã mở [PR #1](https://github.com/DManh1201-BP/ai-powered-code-review-platform/pull/1) và [CI push tại 54791f9](https://github.com/DManh1201-BP/ai-powered-code-review-platform/actions/runs/49735355952) đã đạt. Kiểm thử bổ sung cục bộ với Redis tạm có 32 test đạt, coverage 84,18%. [Benchmark tĩnh](BENCHMARK.md) đạt F1 87,13% nhưng bỏ sót 5/5 mẫu refactor. Chưa có số liệu LLM hoặc PR thật.

Mỗi mã dưới đây có thể chuyển thành một GitHub Issue. Giữ tối đa hai mục đang làm. Bắt đầu P0-01 và P0-02 song song. Các mốc tuần là dự kiến, phụ thuộc quyền truy cập và số PR thu thập được.

## P0 · Tuần 1–2 · Xác minh hệ thống hoạt động đúng

- [x] **P0-01 · Đưa thay đổi hiện tại qua CI.** Rà soát cả file chưa được Git theo dõi. Chia commit theo nhóm benchmark, bảo mật, vận hành, tính năng và tài liệu. Giữ CD tắt. Chạy lại kiểm thử từ checkout sạch, mở PR và lưu URL của lần CI thành công trên đúng SHA. Điều kiện đạt gồm Ruff, mypy strict, coverage ≥80%, benchmark, build API và scanner, smoke test Python và Go.
- [ ] **P0-02 · Chuẩn bị kho thử.** Chủ repo chọn một kho riêng chứa dữ liệu tổng hợp. Cài GitHub App giới hạn trong kho đó, chỉ cấp quyền theo [runbook](RUNBOOK.md). Đưa khóa vào secret manager, chỉ công khai webhook qua HTTPS. Bắt đầu với LLM tắt và summary_only bật. Xác nhận delivery hợp lệ tạo đúng một review và gửi lại không tạo bản sao.
- [ ] **P0-03 · Kiểm tra độ tin cậy trước khi mở rộng.** Sau 01 và 02, thử Redis mất kết nối, worker dừng sau khi GitHub nhận review, push mới lúc đang xử lý và hai webhook cùng SHA. Kiểm tra retry không tạo thêm review hoặc Check Run, job lỗi có thể chạy lại, review cũ không ghi đè SHA mới. Tạo issue và test hồi quy cho từng lỗi tái hiện được.
- [ ] **P0-04 · Đo LLM trước khi chỉnh prompt.** Sau 01, chọn model, đơn giá và trần chi phí cho kho thử. Bổ sung chế độ benchmark chạy pipeline thật trên mẫu tổng hợp, dùng nhãn vị trí và loại lỗi độc lập với mã rule của scanner. Đánh giá thủ công các kết quả mơ hồ. Lưu SHA, model, hash prompt, số lần thử, token, chi phí và kết quả từng nhóm. Báo riêng refactor, JS/TS và Go. Giữ nguyên bộ đo tĩnh để so sánh.
- [ ] **P0-05 · Kiểm tra bảo mật trên model thật.** Sau 02 và 04, dùng chỉ thị giả trong comment, chuỗi, tên file và test. Dùng dấu nhận diện giả thay cho secret. Kiểm tra model không làm theo chỉ thị, không đăng ngoài diff, không làm lộ dấu nhận diện qua log, Sentry hoặc comment. Thử token dashboard khác repo và xác nhận scanner không có mạng. Dừng mở rộng nếu có rò rỉ hoặc truy cập chéo.
- [ ] **P0-06 · Chạy 10 PR thật.** Sau 03 và 05, thực hiện [ma trận E2E](E2E.md). Bật inline trên kho thử, áp dụng ít nhất một suggestion rồi chạy test trên nhánh đó. Kiểm tra Checks khi đã cấp quyền. Đếm PR duy nhất, không đếm retry. Nếu GitHub từ chối ca PR rỗng, ghi lại và bổ sung một PR hợp lệ khác. Lưu lỗi dưới label bug, milestone A.

### Bằng chứng còn thiếu
- 02 và 06: chưa có kho thử cài App, webhook HTTPS và 10 PR được review.
- 03: đã thử đồng thời hai delivery với Redis thật. Test mất kết nối, đổi SHA và retry review/check dùng mock. Cần đối chiếu GitHub thật.
- 04 và 05: đã có công cụ đo 78 mẫu, chưa gọi model thật. Xem [hướng dẫn benchmark](BENCHMARK.md).

## P1 · Tuần 3–4 · Thử nghiệm vận hành

- [ ] **P1-01 · Thiết lập staging.** Sau P0, dùng VPS Linux riêng, GHCR, PostgreSQL và Redis có backup, secret manager, TLS và runner cô lập. Kiểm tra /healthz, /readyz, migration, xử lý một PR, khôi phục backup trên DB thử và rollback về SHA trước. Đảm bảo staging lỗi sẽ chặn production. Giữ production ở chế độ cần phê duyệt.
- [ ] **P1-02 · Xác nhận cảnh báo.** Trên staging, tạo lỗi LLM giả, backlog và tình huống hết ngân sách. Kiểm tra kênh trực nhận cảnh báo, Sentry không chứa payload, giới hạn token chặn lần gọi tiếp theo. Đối chiếu chi phí ghi nhận với nhà cung cấp. Đo p95 từ lúc nhận webhook đến khi đăng review, gồm thời gian chờ RQ.
- [ ] **P1-03 · Mở rộng lên 30 PR thật tích lũy.** Gồm 10 PR ở P0. Thu thập phản hồi trên PR sạch và PR có lỗi. Gán nhãn độc lập trước khi xem kết quả bot. So sánh static và static + LLM trên cùng dữ liệu. Ưu tiên điều tra refactor 0/5 và cảnh báo style ngoài nhãn. Chỉ đổi một tham số mỗi lần và kiểm tra lại trên tập giữ riêng.
- [ ] **P1-04 · Quản trị repo.** Gắn issue với milestone, đưa lên GitHub Projects, bật branch protection yêu cầu CI đúng tên job và review trước khi merge. Xác minh bằng PR thử. Không buộc check của bot trước khi xác nhận bot trả trạng thái cho cả PR không có file hỗ trợ.

## P2 · Tuần 5–6 · Quyết định phát hành

- [ ] **P2-01 · Đánh giá phát hành.** Tổng hợp bằng chứng từ P0 và P1, xác nhận không còn lỗi chặn về dữ liệu, phân quyền hoặc đăng trùng. Chủ dự án chọn giấy phép và duyệt ngân sách production. Nếu thiếu bằng chứng, giữ trạng thái thử nghiệm.
- [ ] **P2-02 · Phát hành có kiểm soát.** Duyệt production trên đúng image đã qua staging. Chạy smoke test với một kho, kiểm tra cảnh báo và rollback nếu thất bại. Sau khi đạt, cập nhật changelog, README, demo có dữ liệu được phép công bố và tạo tag, release v1.0.0.
- [ ] **P2-03 · Backlog sau phát hành.** Phân quyền theo thư mục monorepo, cô lập tenant, GitLab và auto-fix có người duyệt. Nếu phục vụ nhiều khách hàng trước v1, chuyển cô lập tenant lên P0 trước khi nhận dữ liệu của họ.

## Bảng nghiệm thu

| Chỉ số | Cách đo | Mục tiêu đề xuất |
|---|---|---|
| Precision và recall | TP/(TP+FP), TP/(TP+FN) theo nhãn độc lập | Mỗi chỉ số ≥80% |
| Nhiễu | File sạch bị cảnh báo / tổng file sạch | <30% |
| Dismiss | Dismissed / tổng phản hồi đã phân loại, kèm số chưa phản hồi | <30% |
| Hiệu năng | p95 từ webhook đến review cho PR dưới 500 dòng diff | <120 giây |
| Độ tin cậy | Review thất bại sau retry / tổng review hợp lệ, không đếm trùng | <2% |
| Chi phí | USD mỗi review, tổng ngày theo repo, đối chiếu hóa đơn | Không vượt trần được duyệt |

Với 30 PR, một lỗi đã tương đương 3,33%. Luôn báo cả tử số và mẫu số. Khi mẫu số bằng 0, ghi chưa đủ dữ liệu. Mốc 30 PR là điều kiện thử nghiệm, chưa đủ để khẳng định độ tin cậy dài hạn.

## Mẫu ghi kết quả mỗi PR

| PR / SHA | Loại ca | Review ID | Model / prompt | TP / FP / FN | Inline / suggestion / trùng | Thời gian / USD | Phản hồi | Issue |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

Lưu bằng chứng của kho riêng trong hệ thống nội bộ. Chỉ đưa số tổng hợp đã loại thông tin nhạy cảm vào [nhật ký](devlog.md). Cập nhật [checklist gốc](../task-next-phase.md) khi đã có bằng chứng tương ứng.
