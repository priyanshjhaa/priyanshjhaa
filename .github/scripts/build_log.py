"""Rewrite the build-log block in README.md from recent public GitHub activity."""
import json
import os
import re
import urllib.request
from collections import OrderedDict

USER = "priyanshjhaa"
SKIP = {f"{USER}/{USER}"}  # the profile repo itself
MAX_ROWS = 8


def events():
    req = urllib.request.Request(f"https://api.github.com/users/{USER}/events/public?per_page=100",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "build-log"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def summarise(evts):
    repos = OrderedDict()
    for e in evts:
        name = e["repo"]["name"]
        if name in SKIP:
            continue
        r = repos.setdefault(name, dict(date=e["created_at"][:10], push=0, pr=0, release=0, new=False))
        r["date"] = max(r["date"], e["created_at"][:10])
        t, p = e["type"], e.get("payload", {})
        if t == "PushEvent":
            r["push"] += 1
        elif t == "PullRequestEvent" and p.get("action") == "closed" and p.get("pull_request", {}).get("merged"):
            r["pr"] += 1
        elif t == "ReleaseEvent" and p.get("action") == "published":
            r["release"] += 1
        elif t == "CreateEvent" and p.get("ref_type") == "repository":
            r["new"] = True
    rows = []
    for name, r in sorted(repos.items(), key=lambda kv: kv[1]["date"], reverse=True):
        bits = []
        if r["new"]:
            bits.append("new repo")
        if r["push"]:
            bits.append(f"{r['push']} push{'es' if r['push'] > 1 else ''}")
        if r["pr"]:
            bits.append(f"{r['pr']} PR{'s' if r['pr'] > 1 else ''} merged")
        if r["release"]:
            bits.append(f"{r['release']} release{'s' if r['release'] > 1 else ''}")
        if bits:
            rows.append(f"{r['date']}  {name.split('/')[1].lower():<18}{' · '.join(bits)}")
        if len(rows) == MAX_ROWS:
            break
    return rows


def main():
    rows = summarise(events()) or ["(quiet stretch: nothing public in the last 90 days)"]
    block = "```text\n" + "\n".join(rows) + "\n```"
    path = "README.md"
    src = open(path, encoding="utf-8").read()
    new = re.sub(r"(<!-- BUILD-LOG:START -->\n).*?(\n<!-- BUILD-LOG:END -->)",
                 lambda m: m.group(1) + block + m.group(2), src, flags=re.S)
    if new != src:
        open(path, "w", encoding="utf-8").write(new)
        print("README updated")
    else:
        print("no change")


if __name__ == "__main__":
    main()
