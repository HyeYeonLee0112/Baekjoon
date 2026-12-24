"""Sync newly uploaded BaekjoonHub README files to the Notion study dashboard."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

# Parent of the first tracked upload (7785). Retry missed pushes without
# importing pre-course history. Korean dates in the README are authoritative.
BASE = "1891a54344fd06ba118eb7257120783c78959871"
PATH = re.compile(r"(?:^|/)백준/[^/]+/(\d+)\.\s*([^/]+)/README\.md$")
URL = re.compile(r"https?://(?:www\.)?acmicpc\.net/problem/(\d+)/?(?:[?#].*)?$")
DATE = re.compile(r"^###\s+제출\s*일자\s+(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일", re.M)


def submissions():
    output = subprocess.check_output([
        "git", "diff", "--name-only", "-z", "--no-renames", "--diff-filter=AM",
        BASE, "HEAD", "--", ":(glob)**/백준/*/*/README.md",
    ])
    found = {}
    for path in output.decode("utf-8").split("\0"):
        match = PATH.search(path)
        if not match:
            continue
        number, name = match.groups()
        file = Path(path)
        if file.resolve() != file.absolute() or file.stat().st_size > 2_000_000:
            raise ValueError("Unexpected README path or size")
        content = file.read_text(encoding="utf-8-sig")
        date = DATE.search(content)
        link = re.search(r"https?://(?:www\.)?acmicpc\.net/problem/(\d+)\b", content)
        if not date or not link or link[1] != number:
            raise ValueError(f"Check submission date and link in README for BOJ {number}")
        solved = dt.date(*map(int, date.groups())).isoformat()
        title = " ".join(name.split())
        if number not in found or solved < found[number][0]:
            found[number] = (solved, title)
    return found


def notion(method, endpoint, data=None):
    headers = {
        "Authorization": "Bearer " + os.environ["NOTION_TOKEN"].strip(),
        "Notion-Version": "2025-09-03",
        "Content-Type": "application/json",
    }
    payload = json.dumps(data).encode() if data is not None else None
    req = Request("https://api.notion.com/v1/" + endpoint, data=payload,
                  headers=headers, method=method)
    for attempt in range(5):
        time.sleep(0.36)
        try:
            with urlopen(req, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            # Never blindly retry a page creation after an ambiguous response.
            if attempt < 4 and (error.code == 429 or
                                (error.code >= 500 and endpoint != "pages")):
                time.sleep(max(2 ** attempt, int(error.headers.get("Retry-After", "1"))))
                continue
            reason = {401: "Check NOTION_TOKEN", 403: "Check connection capabilities",
                      404: "Share the dashboard and child databases with BOJ Sync"}.get(
                          error.code, "Check the database schema and request")
            raise RuntimeError(f"Notion HTTP {error.code}. {reason}.") from None


def read_index(source):
    body = {"page_size": 100}
    rows = {}
    while True:
        batch = notion("POST", f"data_sources/{source}/query", body)
        for page in batch["results"]:
            props = page["properties"]
            link = URL.fullmatch((props["링크"]["url"] or "").strip())
            if not link:
                continue
            if link[1] in rows:
                raise ValueError(f"Ambiguous Notion entries for BOJ {link[1]}")
            rows[link[1]] = (page["id"], (props["푼 날"]["date"] or {}).get("start"))
        if not batch.get("has_more"):
            return rows
        body["start_cursor"] = batch["next_cursor"]


def sync(config, problems, dry_run):
    course = read_index(config["course"])
    extra = read_index(config["extras"])
    if not course or "7785" not in course:
        raise RuntimeError("Unexpected course database. No changes made.")
    if course.keys() & extra.keys():
        raise RuntimeError("Duplicate problem in course and extra databases.")
    changes = 0
    for number, (date, name) in problems.items():
        existing = course.get(number) or extra.get(number)
        if existing and existing[1]:
            continue
        props = {"푼 날": {"date": {"start": date}}}
        if number in course:
            props["풀이 상태"] = {"select": {"name": "해결"}}
        if existing:
            action = ("PATCH", "pages/" + existing[0], {"properties": props})
        else:
            props.update({
                "문제": {"title": [{"text": {"content": f"{number} {name}"}}]},
                "링크": {"url": f"https://acmicpc.net/problem/{number}"},
                "학습 카드": {"relation": [{"id": card} for card in config["cards"]]},
            })
            action = ("POST", "pages", {
                "parent": {"type": "data_source_id", "data_source_id": config["extras"]},
                "properties": props,
            })
        if not dry_run:
            result = notion(*action)
            if result["properties"]["푼 날"]["date"]["start"] != date:
                raise RuntimeError("Unexpected saved date")
        changes += 1
    print(f"Checked {len(problems)} unique problems. Changes: {changes}. Dry run: {dry_run}.")


if __name__ == "__main__":
    problems = submissions()
    if "7785" not in problems:
        raise SystemExit("Baseline problem 7785 not found. Check the repository history.")
    if not os.environ.get("NOTION_TOKEN", "").strip():
        print(f"Parsed {len(problems)} problems. No Notion writes.")
        if os.environ.get("DRY_RUN") == "true":
            print("::warning::Offline preview only. NOTION_TOKEN is missing.")
            raise SystemExit(0)
        raise SystemExit("Set the NOTION_TOKEN repository secret and run this workflow again.")
    config = json.loads(os.environ["BOJ_NOTION_CONFIG"])
    sync(config, problems, os.environ.get("DRY_RUN") == "true")
