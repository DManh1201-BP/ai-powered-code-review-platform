import os
import re
import time
from typing import Any

import httpx
import jwt


class GitHub:
    def __init__(
        self, repo: str, installation: int, client: httpx.Client | None = None
    ):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError()
        self.http = client or httpx.Client(
            base_url="https://api.github.com", timeout=15
        )
        self.base = f"/repos/{repo}"
        now = int(time.time())
        token = jwt.encode(
            {"iat": now - 60, "exp": now + 540, "iss": os.environ["APP_ID"]},
            os.environ["PRIVATE_KEY"].replace("\\n", "\n"),
            algorithm="RS256",
        )
        self.http.headers["Authorization"] = "Bearer " + token
        access = self.request(
            "POST", f"/app/installations/{installation}/access_tokens"
        ).json()["token"]
        self.http.headers["Authorization"] = "Bearer " + access

    def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        for i in range(3):
            try:
                r = self.http.request(method, path, **kwargs)
                if (
                    method != "GET"
                    or r.status_code not in (429, 502, 503, 504)
                    or i == 2
                ):
                    return r.raise_for_status()
            except httpx.TransportError:
                if i == 2 or method != "GET":
                    raise
            time.sleep(2**i)
        raise RuntimeError()

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", self.base + path, **kwargs).json()

    def pages(self, path: str, limit: int = 10) -> list[dict[str, Any]]:
        rows = []
        for n in range(1, limit + 1):
            page = self.get(path, params={"page": n, "per_page": 100})
            rows.extend(page)
            if len(page) < 100:
                break
        return rows

    def files(self, number: int) -> list[dict[str, Any]]:
        return self.pages(f"/pulls/{number}/files", 1)

    def has_check(self, sha: str, key: str) -> bool:
        page = 1
        while True:
            data = self.get(
                f"/commits/{sha}/check-runs",
                params={
                    "check_name": "Review Desk",
                    "filter": "all",
                    "app_id": os.environ["APP_ID"],
                    "per_page": 100,
                    "page": page,
                },
            )
            if any(row.get("external_id") == key for row in data["check_runs"]):
                return True
            if page * 100 >= data["total_count"]:
                return False
            page += 1

    def publish(
        self, number: int, sha: str, body: str, comments: list[dict[str, Any]]
    ) -> None:
        self.request(
            "POST",
            self.base + f"/pulls/{number}/reviews",
            json={
                "commit_id": sha,
                "event": "COMMENT",
                "body": body,
                "comments": comments,
            },
        )
