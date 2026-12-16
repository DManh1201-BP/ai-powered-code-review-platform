# Luồng review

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
