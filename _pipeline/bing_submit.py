"""Submit sitemap URLs to the Bing URL Submission API.

Bing caps how many URLs a site can submit per day (a brand-new site gets a very
small quota). Submitting the whole 48-page sitemap on every push therefore used
to fail the job with HTTP 400 / ErrorCode 8 ("Quota remaining for today: N").
That is a quota condition, not a defect, so this script now:

1. submits the pages that actually changed in this push first (git diff), and
2. asks Bing for the remaining quota and submits at most that many URLs, and
3. exits 0 with a warning when the quota is exhausted — IndexNow still covers
   the deploy

Only a real error (bad/expired key, unknown response) fails the job.
"""
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

BASE = "https://funnelcompare.com"
SITE_URL = BASE + "/"
API = "https://ssl.bing.com/webmaster/api.svc/json/"
HERE = os.path.dirname(os.path.abspath(__file__))
SITEMAP = os.path.join(HERE, "..", "sitemap.xml")
REPO_ROOT = os.path.dirname(HERE)

key = os.environ.get("BING_API_KEY", "").strip()
dry_run = "--dry-run" in sys.argv
if not key and not dry_run:
    print("BING_API_KEY not set — skipping Bing submission (IndexNow still covers this deploy).")
    sys.exit(0)

with open(SITEMAP, encoding="utf-8") as f:
    all_urls = re.findall(r"<loc>(.*?)</loc>", f.read())
if not all_urls:
    print("sitemap.xml has no <loc> entries")
    sys.exit(1)


def changed_urls():
    """URLs whose HTML file changed in the last commit (empty set = submit all)."""
    try:
        out = subprocess.run(
            ["git", "-C", REPO_ROOT, "diff", "--name-only", "HEAD^", "HEAD"],
            check=True, capture_output=True, text=True, timeout=30,
        ).stdout
    except Exception:  # shallow clone, first commit, git missing
        return None
    urls = set()
    for path in out.splitlines():
        path = path.strip().replace("\\", "/")
        if not path.endswith(".html"):
            continue
        rel = path[:-len("index.html")] if path.endswith("index.html") else path[:-len(".html")] + "/"
        urls.add(BASE + "/" + rel)
    return {u for u in urls if u in set(all_urls)}


def api(path, query=None, payload=None):
    params = dict(query or {})
    params["apikey"] = key
    url = API + path + "?" + urllib.parse.urlencode(params)
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    if data:
        req.add_header("Content-Type", "application/json; charset=utf-8")
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode("utf-8", "ignore").strip()
        return r.status, body


def remaining_quota():
    """Bing's daily submission quota left, or None when it cannot be read."""
    try:
        status, body = api("GetUrlSubmissionQuota", {"siteUrl": SITE_URL})
        data = json.loads(body)
        if isinstance(data.get("d"), dict):
            data = data["d"]
        for k in ("DailyQuota", "dailyQuota", "Quota"):
            if k in data:
                return int(data[k])
        print("quota response had no quota field: %s" % body[:200])
    except Exception as exc:  # noqa: BLE001
        print("quota check skipped: %s" % exc)
    return None


if "--all" in sys.argv:
    # A fixed order would keep resubmitting the same head of the list: Bing takes
    # at most `quota` URLs a day, so targets[:quota] never reaches the tail.
    # Rotate by day-of-year so repeated runs walk the whole sitemap.
    offset = date.today().toordinal() % len(all_urls)
    targets = all_urls[offset:] + all_urls[:offset]
    print(
        "submitting every sitemap URL (manual run), rotated by %d so repeated "
        "runs cover the tail of the list" % offset
    )
else:
    changed = changed_urls()
    if changed is None:
        print("change set unknown — treating every page as needing submission")
        targets = list(all_urls)
    elif changed:
        print("%d page(s) changed in this push: %s" % (len(changed), ", ".join(sorted(changed))))
        targets = sorted(changed)
    else:
        print("no page HTML changed in this push — nothing to submit")
        sys.exit(0)

if dry_run:
    print("dry run: would submit %d URL(s) of %d in sitemap" % (len(targets), len(all_urls)))
    sys.exit(0)

quota = remaining_quota()
if quota is not None:
    print("Bing daily submission quota left: %d" % quota)
    if quota <= 0:
        print("quota exhausted for today — skipping (IndexNow still covers this deploy).")
        sys.exit(0)
    if len(targets) > quota:
        print("capping submission at %d URL(s) to stay inside today's quota" % quota)
        targets = targets[:quota]

ok = 0
for i in range(0, len(targets), 500):
    batch = targets[i:i + 500]
    try:
        status, body = api(
            "SubmitUrlbatch", payload={"siteUrl": SITE_URL, "urlList": batch}
        )
        print("batch %d: HTTP %s %s" % (i // 500 + 1, status, body[:200]))
        ok += len(batch)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "ignore")
        print("batch %d: HTTP %s %s" % (i // 500 + 1, exc.code, raw[:300]))
        left = re.search(r"Quota remaining for today:\s*(\d+)", raw)
        if exc.code == 400 and left:
            n = int(left.group(1))
            if n > 0:
                print("daily quota allows %d more URL(s) — submitting those" % n)
                try:
                    status, body = api(
                        "SubmitUrlbatch",
                        payload={"siteUrl": SITE_URL, "urlList": batch[:n]},
                    )
                    print("retry: HTTP %s %s" % (status, body[:200]))
                    ok += min(n, len(batch))
                except urllib.error.HTTPError as exc2:
                    print("retry failed: HTTP %s (ignored)" % exc2.code)
            print("quota reached — stopping here (not a workflow failure).")
            sys.exit(0)
        if exc.code == 400 and "Quota" in raw:
            print("quota reached — stopping here (not a workflow failure).")
            sys.exit(0)
        if exc.code in (400, 401, 403):
            sys.exit(1)
        raise
    except Exception as exc:  # noqa: BLE001
        print("batch %d: %s" % (i // 500 + 1, exc))
        sys.exit(1)

print("submitted %d/%d URLs to Bing URL Submission API" % (ok, len(all_urls)))
