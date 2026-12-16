import json
import os
import re
import sys

import httpx


def evidence(reviews):
    markers = [
        m[1]
        for r in reviews
        if r["user"]["type"] == "Bot"
        and (m := re.search(r"<!-- review-platform:([a-f0-9-]+) -->", r["body"] or ""))
    ]
    return {"markers": markers, "duplicates": len(markers) - len(set(markers))}


if __name__ == "__main__":
    repo = sys.argv[1]
    if not re.fullmatch(r"[\w-]+/[\w.-]+", repo):
        raise ValueError()
    for n in map(int, sys.argv[2:]):
        url = f"https://api.github.com/repos/{repo}/pulls/{n}/reviews?per_page=100"
        data = (
            httpx.get(
                url, headers={"Authorization": "Bearer " + os.environ["GH_READ_TOKEN"]}
            )
            .raise_for_status()
            .json()
        )
        print(
            json.dumps(
                {"pr": n, **evidence(data), "possibly_truncated": len(data) == 100}
            )
        )
